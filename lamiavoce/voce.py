"""Passi 4 e 5: voce clonata (Chatterbox Multilingual) con controllo Whisper, poi convertitore di voce.

Per ogni frase si provano i seed 5, 11 e 23: Whisper riascolta l'audio nella lingua
di arrivo e si tiene la prima versione con almeno il 97% delle parole giuste.
Se nessuna arriva al 97% si tiene la migliore e la frase finisce nel rapporto.
"""

from __future__ import annotations

import difflib
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .audio import leggi_wav, ricampiona, scrivi_wav

SEED = (5, 11, 23)
SOGLIA = 0.97
PARAMETRI = {"exaggeration": 0.5, "cfg_weight": 0.5, "temperature": 0.7}


def normalizza(testo: str) -> list[str]:
    """Parole in minuscolo, senza punteggiatura e senza accenti (per il confronto)."""
    testo = unicodedata.normalize("NFKD", testo.lower())
    testo = "".join(c for c in testo if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9ñ]+", testo)


def somiglianza(atteso: str, sentito: str) -> float:
    """Quota di parole attese ritrovate, nell'ordine giusto, in ciò che Whisper ha sentito."""
    a, b = normalizza(atteso), normalizza(sentito)
    if not a:
        return 1.0
    blocchi = difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_matching_blocks()
    giuste = sum(bl.size for bl in blocchi)
    # Penalizza anche le parole in più (frasi ripetute o inventate dalla voce).
    extra = max(0, len(b) - len(a))
    return max(0.0, (giuste - extra) / len(a))


@dataclass
class EsitoFrase:
    indice: int
    seed: int
    punteggio: float
    sentito: str
    file: Path


class Voce:
    def __init__(self, riferimento: Path, lingua: str):
        import torch
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS

        self.torch = torch
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.modello = ChatterboxMultilingualTTS.from_pretrained(device=self.device)
        self.riferimento = str(riferimento)
        self.lingua = lingua

    def genera(self, testo: str, seed: int) -> tuple[np.ndarray, int]:
        self.torch.manual_seed(seed)
        wav = self.modello.generate(
            testo, language_id=self.lingua, audio_prompt_path=self.riferimento, **PARAMETRI
        )
        return wav.squeeze().detach().cpu().numpy(), self.modello.sr

    def frase_controllata(self, indice: int, testo: str, uscita: Path, ascolta) -> EsitoFrase:
        """Genera con i diversi seed e tiene la prima versione sopra soglia (o la migliore)."""
        migliore: EsitoFrase | None = None
        migliore_audio = None
        for seed in SEED:
            audio, sr = self.genera(testo, seed)
            sentito = ascolta(ricampiona(audio, sr, 16000))
            punteggio = somiglianza(testo, sentito)
            if migliore is None or punteggio > migliore.punteggio:
                migliore = EsitoFrase(indice, seed, punteggio, sentito, uscita)
                migliore_audio = (audio, sr)
            if punteggio >= SOGLIA:
                break
        scrivi_wav(uscita, *migliore_audio)
        return migliore


class VoceQwen(Voce):
    """Motore alternativo: Qwen3-TTS Base 1.7B (Alibaba, licenza Apache 2.0).

    Clona la voce da pochi secondi e parla anche spagnolo e inglese. Vuole anche il
    testo detto nel riferimento (`testo_riferimento`): lo ricava Whisper.
    Da confrontare a orecchio con Chatterbox sulle stesse frasi (`--motore qwen`).
    """

    MODELLO = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"
    LINGUE = {"es": "Spanish", "en": "English", "it": "Italian"}

    def __init__(self, riferimento: Path, lingua: str, testo_riferimento: str):
        import torch
        from qwen_tts import Qwen3TTSModel

        self.torch = torch
        self.device = "cuda:0" if torch.cuda.is_available() else "cpu"
        opzioni = {"device_map": self.device}
        if self.device != "cpu":
            opzioni["dtype"] = torch.bfloat16
            try:
                import flash_attn  # noqa: F401

                opzioni["attn_implementation"] = "flash_attention_2"
            except ImportError:
                pass
        self.modello = Qwen3TTSModel.from_pretrained(self.MODELLO, **opzioni)
        self.riferimento = str(riferimento)
        self.testo_riferimento = testo_riferimento
        self.lingua = lingua

    def genera(self, testo: str, seed: int) -> tuple[np.ndarray, int]:
        self.torch.manual_seed(seed)
        wavs, sr = self.modello.generate_voice_clone(
            text=testo,
            language=self.LINGUE[self.lingua],
            ref_audio=self.riferimento,
            ref_text=self.testo_riferimento,
        )
        return np.asarray(wavs[0], dtype=np.float32).reshape(-1), sr


class VoceElevenLabs(Voce):
    """Motore a pagamento: ElevenLabs Text to Speech, con la voce di Walter clonata nel suo account.

    Serve a confrontare a orecchio la voce migliore del mercato dentro la NOSTRA pipeline:
    trascrizione, frasi, traduzione, glossario, revisione e montaggio restano i nostri,
    ElevenLabs fa solo la voce. Prezzo API (pagina ufficiale, 03/12/2026): 0,08 $ ogni
    1.000 caratteri per v2 Multilingual, v3 e v4, cioè circa 0,08 $ al minuto di parlato.

    Variabili d'ambiente:
      ELEVENLABS_API_KEY   chiave API (obbligatoria)
      ELEVENLABS_VOICE_ID  id della voce di Walter creata in ElevenLabs (obbligatoria)
      ELEVENLABS_MODEL     modello, predefinito eleven_multilingual_v2 (stabile sui testi lunghi)
    """

    URL = "https://api.elevenlabs.io/v1/text-to-speech/{voce}"
    SR = 24000

    def __init__(self, lingua: str, chiave: str | None = None, voce_id: str | None = None, modello: str | None = None):
        import os

        self.chiave = chiave or os.environ.get("ELEVENLABS_API_KEY", "")
        self.voce_id = voce_id or os.environ.get("ELEVENLABS_VOICE_ID", "")
        self.modello = modello or os.environ.get("ELEVENLABS_MODEL", "eleven_multilingual_v2")
        if not self.chiave or not self.voce_id:
            raise SystemExit("Per --motore elevenlabs servono ELEVENLABS_API_KEY e ELEVENLABS_VOICE_ID (vedi .env.example).")
        self.lingua = lingua

    def richiesta(self, testo: str, seed: int) -> tuple[str, dict, dict]:
        """URL, intestazioni e corpo della chiamata (separato per poterlo provare senza rete)."""
        url = self.URL.format(voce=self.voce_id) + f"?output_format=pcm_{self.SR}"
        intestazioni = {"xi-api-key": self.chiave, "Content-Type": "application/json"}
        corpo = {
            "text": testo,
            "model_id": self.modello,
            "language_code": self.lingua,
            "seed": seed,
            "voice_settings": {"stability": 0.5, "similarity_boost": 0.85, "style": 0.0, "use_speaker_boost": True},
        }
        return url, intestazioni, corpo

    def genera(self, testo: str, seed: int) -> tuple[np.ndarray, int]:
        import requests

        url, intestazioni, corpo = self.richiesta(testo, seed)
        r = requests.post(url, headers=intestazioni, json=corpo, timeout=120)
        if r.status_code == 400 and "language_code" in r.text:
            # Alcuni modelli non accettano language_code: si riprova senza.
            corpo.pop("language_code")
            r = requests.post(url, headers=intestazioni, json=corpo, timeout=120)
        r.raise_for_status()
        return pcm16_a_float(r.content), self.SR


def pcm16_a_float(dati: bytes) -> np.ndarray:
    """Audio PCM 16 bit (come lo manda ElevenLabs) in numeri tra -1 e 1."""
    return np.frombuffer(dati, dtype="<i2").astype(np.float32) / 32768.0


class ConvertitoreVoce:
    """Chatterbox VC: avvicina il timbro della frase generata a quello di Walter."""

    def __init__(self, riferimento: Path):
        import torch
        from chatterbox.vc import ChatterboxVC

        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.vc = ChatterboxVC.from_pretrained(device=self.device)
        self.riferimento = str(riferimento)

    def converti(self, entrata: Path, uscita: Path) -> Path:
        wav = self.vc.generate(str(entrata), target_voice_path=self.riferimento)
        return scrivi_wav(uscita, wav.squeeze().detach().cpu().numpy(), self.vc.sr)


def durata_wav(percorso: Path) -> float:
    a, sr = leggi_wav(percorso)
    return len(a) / sr
