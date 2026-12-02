"""Separazione della voce dallo sfondo con Demucs (licenza MIT).

Serve a due cose:
1. Whisper trascrive meglio la voce pulita (meno errori su nomi e versetti);
2. nel video doppiato restano musica, canti, applausi e ambiente della sala:
   si sostituisce solo la voce di Walter, come fanno Rask ed ElevenLabs.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path


def separa(audio: Path, cartella: Path, modello: str = "htdemucs") -> tuple[Path, Path]:
    """Restituisce (voce.wav, sfondo.wav). Se esistono già non rifà il lavoro."""
    voce = cartella / "voce_originale.wav"
    sfondo = cartella / "sfondo.wav"
    if voce.exists() and sfondo.exists():
        return voce, sfondo
    tmp = cartella / "demucs"
    cmd = [sys.executable, "-m", "demucs", "--two-stems", "vocals", "-n", modello, "-o", str(tmp), str(audio)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Demucs non riuscito (pip install demucs):\n{res.stderr[-2000:]}")
    uscita = tmp / modello / audio.stem
    shutil.move(str(uscita / "vocals.wav"), voce)
    shutil.move(str(uscita / "no_vocals.wav"), sfondo)
    shutil.rmtree(tmp, ignore_errors=True)
    return voce, sfondo
