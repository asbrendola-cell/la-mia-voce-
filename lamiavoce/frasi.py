"""Unisce i pezzi di Whisper in frasi complete, prima della traduzione.

Whisper spezza il parlato dove fa una pausa, spesso a metà frase. Tradurre mezze
frasi una alla volta fa perdere il senso (soggetto in un pezzo, verbo nell'altro)
e rende la voce clonata meno naturale. Qui si riuniscono i pezzi finché:
1. la frase finisce con un punto, un punto interrogativo o esclamativo, oppure
2. tra un pezzo e l'altro c'è una pausa lunga (Walter ha smesso di parlare), oppure
3. la frase supererebbe la durata massima (per non avere blocchi troppo lunghi).
"""

from __future__ import annotations

FINE_FRASE = (".", "?", "!", "…", '."', '?"', '!"', ".»", "?»", "!»")
PAUSA_MAX = 1.2  # secondi: oltre questa pausa la frase si chiude comunque
DURATA_MAX = 14.0  # secondi: oltre questa durata non si aggiungono altri pezzi


def finisce_frase(testo: str) -> bool:
    return testo.rstrip().endswith(FINE_FRASE)


def unisci_in_frasi(pezzi: list[dict], pausa_max: float = PAUSA_MAX, durata_max: float = DURATA_MAX) -> list[dict]:
    """Riunisce i segmenti di Whisper ({start, end, text}) in frasi complete. Funzione pura."""
    frasi: list[dict] = []
    corrente: dict | None = None
    for p in pezzi:
        testo = p["text"].strip()
        if not testo:
            continue
        if corrente is not None:
            pausa = p["start"] - corrente["end"]
            troppo_lunga = p["end"] - corrente["start"] > durata_max
            if finisce_frase(corrente["text"]) or pausa > pausa_max or troppo_lunga:
                frasi.append(corrente)
                corrente = None
        if corrente is None:
            corrente = {"start": p["start"], "end": p["end"], "text": testo}
        else:
            corrente["end"] = p["end"]
            corrente["text"] = f"{corrente['text']} {testo}"
    if corrente is not None:
        frasi.append(corrente)
    return frasi
