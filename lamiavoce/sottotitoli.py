"""Passo 7: sottotitoli SRT e video finale con ffmpeg."""

from __future__ import annotations

from pathlib import Path

from .audio import ffmpeg

STILE = "FontName=DejaVu Sans,FontSize=16,Outline=2,Bold=1,MarginV=22"


def tempo_srt(secondi: float) -> str:
    ms = int(round(secondi * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


CARATTERI_RIGA = 42  # standard dei sottotitoli: al massimo 42 caratteri per riga, 2 righe


def _righe(parole: list[str], max_car: int) -> list[str]:
    righe, riga = [], ""
    for p in parole:
        if riga and len(riga) + 1 + len(p) > max_car:
            righe.append(riga)
            riga = p
        else:
            riga = f"{riga} {p}".strip()
    if riga:
        righe.append(riga)
    return righe


def dividi_sottotitolo(inizio: float, fine: float, testo: str, max_car: int = CARATTERI_RIGA) -> list[tuple[float, float, str]]:
    """Divide una frase lunga in blocchi da 2 righe; il tempo è diviso in proporzione ai caratteri."""
    righe = _righe(testo.split(), max_car)
    blocchi = ["\n".join(righe[i : i + 2]) for i in range(0, len(righe), 2)] or [""]
    if len(blocchi) == 1:
        return [(inizio, fine, blocchi[0])]
    totale = sum(len(b) for b in blocchi)
    out, t = [], inizio
    for b in blocchi:
        durata = (fine - inizio) * len(b) / totale
        out.append((round(t, 3), round(t + durata, 3), b))
        t += durata
    return out


def scrivi_srt(voci: list[tuple[float, float, str]], percorso: Path) -> Path:
    blocchi = []
    divise = [pezzo for a, b, testo in voci for pezzo in dividi_sottotitolo(a, b, testo.strip())]
    for i, (a, b, testo) in enumerate(divise, 1):
        blocchi.append(f"{i}\n{tempo_srt(a)} --> {tempo_srt(b)}\n{testo}\n")
    percorso.write_text("\n".join(blocchi), encoding="utf-8")
    return percorso


def _percorso_filtro(p: Path) -> str:
    """Il filtro subtitles di ffmpeg vuole i caratteri speciali protetti."""
    return str(p.resolve()).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")


def video_finale(video: Path, voce: Path, srt: Path | None, uscita: Path, sfondo: Path | None = None) -> Path:
    """Unisce il video originale, la voce doppiata, lo sfondo (se dato) e i sottotitoli impressi."""
    args = ["-i", str(video), "-i", str(voce)]
    if sfondo is not None:
        # Musica, canti e ambiente originali sotto la voce nuova.
        args += ["-i", str(sfondo), "-filter_complex", "[1:a][2:a]amix=inputs=2:normalize=0:duration=first[a]"]
        audio = "[a]"
    else:
        audio = "1:a:0"
    if srt is not None:
        args += ["-vf", f"subtitles='{_percorso_filtro(srt)}':force_style='{STILE}'"]
        args += ["-c:v", "libx264", "-crf", "20"]
    else:
        args += ["-c:v", "copy"]
    args += ["-map", "0:v:0", "-map", audio, "-c:a", "aac", "-b:a", "160k", "-shortest", str(uscita)]
    ffmpeg(*args)
    return uscita
