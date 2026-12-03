# La mia Voce

Programma per **doppiare in spagnolo e inglese, con sottotitoli**, i video pubblici e gratuiti di **Walter Biancalana**, con la voce di Walter.

È l'alternativa "fatta in casa" a Rask ed ElevenLabs: usa solo strumenti con licenza che permette anche l'uso commerciale.

| Passo | Strumento | Cosa fa |
| --- | --- | --- |
| 1 | ffmpeg (+ Demucs, licenza MIT) | estrae l'audio; con `--separa-sfondo` separa la voce di Walter da musica e ambiente |
| 2 | Whisper large-v3 (faster-whisper) | trascrive l'italiano e riunisce i pezzi in frasi complete |
| 3 | DeepL + glossario biblico | traduce frase per frase e corregge i versetti noti |
| 3b | Claude (`--revisione-claude`) | rilegge la traduzione con tutta la predica come contesto: senso, versetti, "tu/ustedes", lunghezza |
| 4 | Chatterbox Multilingual (licenza MIT) o Qwen3-TTS (Apache 2.0, `--motore qwen`) | rifà ogni frase con la voce di Walter; Whisper la riascolta e tiene la versione giusta |
| 5 | Chatterbox VC | avvicina ancora il timbro a quello di Walter |
| 6 | ffmpeg | rimette le frasi a tempo (accelerazione massima 1,1x) |
| 7 | ffmpeg | crea il video finale con voce nuova, sfondo originale e sottotitoli (al massimo 2 righe da 42 caratteri) |

## Cosa serve

1. Un computer con **scheda video NVIDIA** (per esempio una RTX 4090 noleggiata su RunPod). Funziona anche senza, ma è lentissimo: un video di 2 ore richiederebbe circa 12 ore.
2. Python 3.11 o più recente e **ffmpeg**.
3. Una **chiave DeepL** (account DeepL API).
4. Per `--revisione-claude`: una **chiave API di Anthropic** (variabile `ANTHROPIC_API_KEY`). Costo stimato: circa 1-2 $ per lingua per una predica di 2 ore (va misurato).

## Installazione (una volta sola)

1. Scarica il programma:
   ```bash
   git clone https://github.com/asbrendola-cell/la-mia-voce-.git
   cd la-mia-voce-
   ```
2. Crea un ambiente Python separato e installa i pacchetti:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Prepara la chiave DeepL:
   ```bash
   cp .env.example .env
   nano .env        # scrivi la chiave al posto di "metti-qui-la-chiave-deepl"
   set -a; source .env; set +a
   ```
   **Chiave DeepL:** non va mai scritta nel codice né caricata su GitHub. Il file `.env` è già escluso.
4. Controlla che tutto funzioni (pochi secondi, non usa i modelli):
   ```bash
   python -m pytest -q
   ```

La prima volta il programma scarica i modelli (Whisper e Chatterbox, qualche GB).

## Uso

### 1. Prepara il riferimento voce (una volta sola)

Scegli 15-25 secondi in cui parla solo Walter, senza musica né rumori. Nelle prove sono serviti i tratti 0-9,3 s e 12,3-21,7 s del primo video:

```bash
python -m lamiavoce prepara-voce video_walter.mp4 --tratti 0-9.3 12.3-21.7 -o voce_walter.wav
```

### 2. Doppia un video

```bash
python -m lamiavoce doppia predica.mp4 --voce voce_walter.wav --lingua es
```

Per spagnolo e inglese insieme: `--lingua es --lingua en`.

### 3. Modo consigliato: con revisione della traduzione

La traduzione va sempre riletta, soprattutto i versetti.

1. Fermati dopo la traduzione:
   ```bash
   python -m lamiavoce doppia predica.mp4 --voce voce_walter.wav --lingua es --ferma-dopo-traduzione
   ```
2. Apri `lavoro_predica/da_rivedere_es.txt`: elenca solo le frasi segnalate (versetti, "vosotros", frasi troppo lunghe...).
3. Correggi quelle frasi in `lavoro_predica/traduzione_es.json` (campo `"text"`).
4. Rilancia lo stesso comando **senza** `--ferma-dopo-traduzione`: il programma usa la tua versione corretta.

Se il programma si interrompe, rilancia lo stesso comando: riparte da dove era arrivato.

### Opzioni

| Opzione | A cosa serve |
| --- | --- |
| `--lingua es` / `--lingua en` | lingua di arrivo (ripetibile) |
| `--ferma-dopo-traduzione` | si ferma per la revisione del testo |
| `--senza-convertitore` | salta il passo 5 (più veloce, voce un po' meno simile) |
| `--sottotitoli-separati` | non imprime i sottotitoli nel video: restano nel file `.srt` |
| `--cartella` | sceglie la cartella di lavoro |
| `--revisione-claude` | Claude rivede la traduzione leggendo tutta la predica (consigliato) |
| `--separa-sfondo` | tiene musica, canti e ambiente originali sotto la voce nuova (consigliato) |
| `--motore qwen` | usa Qwen3-TTS al posto di Chatterbox, per confrontarli a orecchio |
| `--motore elevenlabs` | usa la voce di Walter clonata su ElevenLabs (a pagamento, circa 0,08 $ al minuto di parlato); il resto della pipeline resta nostro |
| `--minuti 3` | prova veloce: doppia solo i primi 3 minuti |

### Prova consigliata per il primo video "perfetto"

1. Prova di 3 minuti con tutti i miglioramenti, con le due voci:
   ```bash
   python -m lamiavoce doppia predica.mp4 --voce voce_walter.wav --lingua es --minuti 3 --separa-sfondo --revisione-claude --ferma-dopo-traduzione
   ```
2. Leggi `da_rivedere_es.txt` (correzioni e dubbi di Claude), correggi `traduzione_es.json` se serve.
3. Genera la voce con Chatterbox, poi con Qwen (stessa cartella, file separati `_qwen`):
   ```bash
   python -m lamiavoce doppia predica.mp4 --voce voce_walter.wav --lingua es --minuti 3 --separa-sfondo
   python -m lamiavoce doppia predica.mp4 --voce voce_walter.wav --lingua es --minuti 3 --separa-sfondo --motore qwen
   ```
   Terza voce, a pagamento (serve la chiave ElevenLabs, vedi sotto):
   ```bash
   python -m lamiavoce doppia predica.mp4 --voce voce_walter.wav --lingua es --minuti 3 --separa-sfondo --motore elevenlabs
   ```
4. Ascolta i tre video accanto alla versione di Rask e scegli il motore.
5. Lancia il video intero con il motore scelto (senza `--minuti`).

Qwen3-TTS va installato in un ambiente Python separato (`pip install -U qwen-tts`), perché chiede versioni di librerie diverse da Chatterbox.

Nota: dall'agosto 2026 Chatterbox è "retired research" (il codice resta pubblico, licenza MIT, ma senza aggiornamenti). Per questo vale la pena confrontarlo con Qwen3-TTS ed ElevenLabs.

### Voce ElevenLabs (`--motore elevenlabs`)

1. Crea un account su elevenlabs.io (piano Creator o superiore per la clonazione professionale).
2. Clona la voce di Walter: Voices > Add voice. La clonazione professionale chiede che Walter verifichi la sua voce: serve il suo consenso.
3. Copia l'id della voce e una chiave API nel file `.env` (`ELEVENLABS_VOICE_ID`, `ELEVENLABS_API_KEY`).
4. Se lavori nel cloud di Claude, aggiungi `api.elevenlabs.io` ai siti permessi dell'ambiente.

Con questo motore il convertitore di voce (passo 5) viene saltato da solo.

## Cosa trovi nella cartella di lavoro

| File | Contenuto |
| --- | --- |
| `predica_es.mp4` | **video finale** doppiato con sottotitoli |
| `sottotitoli_es.srt` | sottotitoli sui tempi della voce doppiata |
| `trascrizione_it.json` | testo italiano con i tempi |
| `traduzione_es.json` | traduzione (si può correggere a mano) |
| `da_rivedere_es.txt` | frasi da rileggere e correzioni fatte dal glossario |
| `rapporto_es.txt` | frasi con voce incerta, accelerate o troppo lunghe |
| `voce_es.wav` | solo la voce doppiata |

## Il glossario biblico

Nella cartella `glossario/` c'è un file per lingua:

- `es.json`: versetti nella **Reina-Valera 1960** (per esempio Romani 3,23 → "están destituidos de la gloria de Dios"), spagnolo latinoamericano con "ustedes".
- `en.json`: la Bibbia inglese di riferimento **non è ancora scelta** (KJV o NIV), quindi per ora segnala soltanto le citazioni da controllare.

Ogni errore trovato in revisione va aggiunto al glossario, così non si ripete:
- `"sostituzioni"`: correzioni automatiche (`"da"` → `"a"`, con la fonte);
- `"segnala"`: parole che fanno finire la frase in `da_rivedere`.

## Regole imparate nelle prove

1. DeepL traduce **una frase alla volta** e **senza contesto lungo**: con il contesto "predicazione, versetti" aveva inventato versetti mai detti.
2. Ogni frase viene generata con i seed 5, 11 e 23; si tiene la prima che Whisper riconosce per almeno il 97%.
3. Accelerazione massima 1,1x; una frase può partire fino a 2 secondi prima, mai sopra la precedente.
4. Ambiente: `HF_HUB_DISABLE_XET=1` per scaricare i modelli; `setuptools<81` per il watermark di Chatterbox.

## Limiti noti

1. La voce è ancora meno naturale di Rask (prossimo passo: addestrare Chatterbox sulle ore di video di Walter).
2. Il labiale non è sincronizzato.
3. I tempi e i costi su scheda video vanno ancora misurati su video veri.

## Consenso

Walter ha dato l'ok a voce; il consenso scritto è da firmare come tutela. Il programma va usato solo con la voce di Walter e solo per i suoi video.
