"""Passo 3b: revisione della traduzione con Claude, con tutta la predica come contesto.

DeepL traduce una frase alla volta e non sa di cosa parla la predica: sbaglia il
"tu" e il "voi", i versetti, i termini di fede. Qui Claude legge TUTTA la predica
(italiano + traduzione) e corregge solo le frasi sbagliate, con tre regole:
1. senso fedele a Walter: niente aggiunte, niente versetti che Walter non dice;
2. citazioni bibliche nella Bibbia di riferimento del glossario (es. Reina-Valera 1960);
3. lunghezza simile all'italiano, perché la voce deve stare nei tempi (isocronia).

Ogni correzione resta scritta in `da_rivedere_<lingua>.txt`, con il motivo.
La chiave si legge SOLO dalle variabili d'ambiente (ANTHROPIC_API_KEY).
"""

from __future__ import annotations

import json

from .glossario import Glossario

MODELLO = "claude-opus-5-5"

NOMI_LINGUA = {"es": "spagnolo latinoamericano", "en": "inglese"}

SCHEMA = {
    "type": "object",
    "properties": {
        "correzioni": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "n": {"type": "integer"},
                    "testo": {"type": "string"},
                    "motivo": {"type": "string"},
                },
                "required": ["n", "testo", "motivo"],
                "additionalProperties": False,
            },
        },
        "dubbi": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"n": {"type": "integer"}, "domanda": {"type": "string"}},
                "required": ["n", "domanda"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["correzioni", "dubbi"],
    "additionalProperties": False,
}


def istruzioni(lingua: str, glossario: Glossario) -> str:
    bibbia = glossario.bibbia
    if not bibbia or bibbia.upper().startswith("DA SCEGLIERE"):
        bibbia = "non ancora scelta: traduci fedelmente e segnala ogni citazione nei dubbi"
    note = "\n".join(f"- {n}" for n in glossario.note)
    return f"""Sei un revisore di doppiaggio esperto di predicazione cristiana evangelica.
Ricevi la trascrizione italiana di una predica di Walter Biancalana, frase per frase, con la
traduzione automatica in {NOMI_LINGUA.get(lingua, lingua)}. Il testo tradotto verrà letto da una
voce sintetica e usato come sottotitolo.

Correggi SOLO le frasi tradotte che hanno un problema reale:
1. Senso diverso da quello di Walter, parti omesse o aggiunte. Non aggiungere mai frasi,
   spiegazioni o versetti che Walter non dice.
2. Citazioni bibliche: quando Walter cita o parafrasa un versetto, usa il testo della Bibbia di
   riferimento ({bibbia}), nella misura in cui Walter lo cita. Se Walter sbaglia il riferimento
   (capitolo o versetto), traduci quello che dice e metti la frase nei dubbi.
3. Registro: rispetta il "tu" e il "voi" di Walter (in spagnolo "ustedes", mai "vosotros").
   Tono parlato e caldo, come una predica, non da documento scritto.
4. Lunghezza: la frase tradotta deve poter essere detta nello stesso tempo dell'italiano.
   Se è molto più lunga, accorciala senza perdere il senso.
5. Errori evidenti della trascrizione italiana (parole capite male da Whisper): traduci il senso
   giusto se è chiaro dal contesto, altrimenti metti la frase nei dubbi.

Note del glossario:
{note or "- nessuna"}

Rispondi con le sole correzioni (numero della frase, testo nuovo completo, motivo in italiano
in poche parole) e con i dubbi da far controllare a una persona. Se una frase va bene, non
elencarla."""


def prepara_testo(frasi: list[dict]) -> str:
    righe = []
    for i, f in enumerate(frasi, 1):
        righe.append(f"#{i} [{f['end'] - f['start']:.1f}s]\nIT: {f['it']}\nTR: {f['text']}")
    return "\n\n".join(righe)


def applica_revisione(frasi: list[dict], risposta: dict) -> tuple[list[dict], int]:
    """Applica le correzioni di Claude. Funzione pura: restituisce nuove frasi e numero di modifiche."""
    nuove = [dict(f, avvisi=list(f.get("avvisi", [])), glossario=list(f.get("glossario", []))) for f in frasi]
    n = 0
    for c in risposta.get("correzioni", []):
        i = c["n"] - 1
        if 0 <= i < len(nuove) and c["testo"].strip() and c["testo"].strip() != nuove[i]["text"]:
            nuove[i].setdefault("deepl", nuove[i]["text"])
            nuove[i]["text"] = c["testo"].strip()
            nuove[i]["glossario"].append(f"revisione Claude: {c['motivo']}")
            n += 1
    for d in risposta.get("dubbi", []):
        i = d["n"] - 1
        if 0 <= i < len(nuove):
            nuove[i]["avvisi"].append(f"dubbio di Claude: {d['domanda']}")
    return nuove, n


def chiedi_a_claude(frasi: list[dict], lingua: str, glossario: Glossario, modello: str = MODELLO) -> dict:
    import anthropic

    client = anthropic.Anthropic()
    # Streaming: una predica di 2 ore produce molte correzioni, evita i timeout.
    with client.beta.messages.stream(
        model=modello,
        max_tokens=64000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        thinking={"type": "adaptive"},
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=istruzioni(lingua, glossario),
        messages=[{"role": "user", "content": prepara_testo(frasi)}],
    ) as stream:
        risposta = stream.get_final_message()
    if risposta.stop_reason == "refusal":
        raise RuntimeError("Claude non ha fatto la revisione (rifiuto). Rivedere a mano.")
    if risposta.stop_reason == "max_tokens":
        raise RuntimeError("Revisione troppo lunga: dividere il video in parti.")
    testo = next(b.text for b in risposta.content if b.type == "text")
    return json.loads(testo)


def rivedi(frasi: list[dict], lingua: str, glossario: Glossario, chiedi=None) -> tuple[list[dict], int, dict]:
    """Revisione completa. `chiedi` permette di passare una funzione finta nei test."""
    risposta = (chiedi or chiedi_a_claude)(frasi, lingua, glossario)
    nuove, n = applica_revisione(frasi, risposta)
    # Il glossario vince sempre: riapplico le sostituzioni anche al testo di Claude.
    for f in nuove:
        f["text"], modifiche = glossario.applica(f["text"])
        f["glossario"] += modifiche
    return nuove, n, risposta
