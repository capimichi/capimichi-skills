# chrome-playwright — controllare il Chrome reale con Playwright Extension

Guida il **Chrome reale dell'utente** (profilo `Default`, con tutte le sessioni
loggate) tramite la **Playwright Extension** e `playwright-cli`. Serve quando la
pagina da vedere o su cui agire richiede i login già presenti nel browser (mail,
pannelli admin, siti con 2FA). Per la navigazione generica senza sessioni si usa
`google/browser`, che lavora su un profilo CloakBrowser dedicato e isolato.

## Perimetro di sicurezza

- L'estensione limita il **controllo DOM** alle tab concesse o aperte dalla
  sessione, più quelle trascinate dall'utente nel gruppo della sessione.
- Ma ogni `goto` in una tab della sessione usa il **profilo Chrome reale**:
  eredita tutti i cookie e le sessioni attive (mail, banca, pannelli admin). I
  client possono anche leggere informazioni valide per tutto il browser (cookie);
  le modifiche a cookie e permessi sono rifiutate.
- Collegarsi solo quando serve davvero, concedere solo le tab utili, non navigare
  verso siti che l'utente non ha chiesto.

## Guardrail operativi

- **Conferma esplicita dell'utente** prima di azioni con effetti collaterali
  irreversibili: invio form, acquisti o pagamenti, cancellazioni, invio messaggi,
  cambio di impostazioni account. Leggere prima lo stato con `snapshot`.
- A fine task eseguire **sempre** `detach` o `detach --close-tabs`; se un comando
  fallisce, ripetere il `detach` per non lasciare sessioni appese.
- Mai stampare `PLAYWRIGHT_MCP_EXTENSION_TOKEN` nei log o nell'output, né scriverlo
  in file del repository: si passa solo come variabile d'ambiente.
- Screenshot e snapshot YAML possono contenere dati privati: tenerli in
  `${XDG_CACHE_HOME:-$HOME/.cache}/chrome-playwright` e rimuoverli a fine task (non
  metterli nel repository).

## Prerequisiti

- Chrome aperto con la **Playwright Extension** installata nel profilo da usare
  (icona dell'estensione nella barra).
- `playwright-cli`, binario nativo installato con Node ≥ 20:
  ```bash
  npm install -g @playwright/cli@latest
  ```
  Versione testata: **0.1.27**. La serie è 0.x: flag come `--extension` o
  `--session-color` possono cambiare tra release; se un comando smette di
  funzionare, ricontrollare `playwright-cli <comando> --help`.

## Variabili d'ambiente

| Variabile | Effetto | Default |
| --- | --- | --- |
| `PLAYWRIGHT_MCP_EXTENSION_TOKEN` | opzionale: approva la connessione senza la pagina «Connect to Playwright»; si copia dall'estensione → *Manage clients*; vale solo per quel profilo Chrome | assente (approvazione manuale) |
| `PLAYWRIGHT_CLI_SESSION` | nome di sessione predefinito, sostituisce `-s=<nome>` | nessuno |
| `PLAYWRIGHT_MCP_OUTPUT_DIR` | dove finiscono snapshot e screenshot senza filename; va passata **all'attach** | `.playwright-cli` nella cartella di lavoro |
| `PLAYWRIGHT_MCP_PROFILE_DIR_NAME` | profilo Chrome, equivalente a `--profile-dir-name` | `Default` |
| `PLAYWRIGHT_MCP_BACKGROUND` | non attiva tab o finestra | `false` |
| `PLAYWRIGHT_MCP_CLOSE_TABS_ON_DISCONNECT` | chiude le tab della sessione al distacco | `false` |
| `PLAYWRIGHT_MCP_RESUME_SESSION` | con token, riprende il gruppo grigio libero con lo stesso nome | `false` |

## Collegamento (`attach`)

```bash
PLAYWRIGHT_MCP_OUTPUT_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/chrome-playwright" \
  playwright-cli attach --extension=chrome --session=<nome> --session-color=<colore>
```

- Senza token Chrome apre la pagina «Connect to Playwright»: scegliere un gruppo o
  delle tab da concedere (nessuna scelta = nuovo tab vuoto) e approvare.
- Con `PLAYWRIGHT_MCP_EXTENSION_TOKEN` la connessione è automatica e parte da un
  tab vuoto; `PLAYWRIGHT_MCP_RESUME_SESSION` riprende invece l'unico gruppo grigio
  libero con lo stesso nome.
- La sessione controlla solo le tab scelte e quelle che apre; le mette in un gruppo
  col nome della sessione. Colori: `blue`, `red`, `yellow`, `green`, `pink`,
  `purple`, `cyan`, `orange`. `--no-tab-group` lascia le tab dove sono;
  `--background` evita di dare il focus alla finestra.
- Altri profili: `playwright-cli list --all` elenca profili e comandi pronti;
  oppure `--profile-dir-name="Profile 1"` / `--cdp="extension://chrome/Profile 1"`.
- La `PLAYWRIGHT_MCP_OUTPUT_DIR` va passata all'`attach`: i comandi successivi
  scrivono nella stessa cartella senza ripeterla.

## Uso quotidiano

Ogni comando dopo l'attach nomina la sessione con `-s=<nome>` (o usa
`PLAYWRIGHT_CLI_SESSION`):

| Comando | Uso |
| --- | --- |
| `-s=<nome> tab-list` | elenca le tab della sessione (indice e URL) |
| `-s=<nome> tab-new [url]` / `tab-select <n>` / `tab-close <n>` | gestisce le tab |
| `-s=<nome> goto <url>` | naviga la tab corrente |
| `-s=<nome> snapshot` | YAML con albero della pagina e ref `eN` da usare nei comandi |
| `-s=<nome> find <testo>` | cerca nello snapshot e restituisce solo i nodi con contesto |
| `-s=<nome> click <ref>` / `fill <ref> <testo>` / `press <tasto>` / `select <ref> <val>` | interazione (accetta anche selettori CSS o locator) |
| `-s=<nome> eval <js>` / `console` / `requests` | ispezione: esecuzione JS, log console, richieste di rete |
| `-s=<nome> screenshot --filename=<file>` | salva uno screenshot (`--full-page` per tutta la pagina) |
| `-s=<nome> pdf --filename=<file>` | salva la pagina in PDF |

Opzioni globali: `--json` (risposta in JSON), `--raw` (solo il valore, senza stato
e codice generato). Comandi come `click` e `goto` includono già uno snapshot e,
dopo, il diff rispetto alla revisione precedente (`r1`, `r2`, …).

## Chiusura e pulizia

```bash
playwright-cli -s=<nome> detach              # lascia le tab aperte; il gruppo diventa grigio
playwright-cli -s=<nome> detach --close-tabs # chiude le tab della sessione
```

Il browser dell'utente resta comunque aperto. Dall'icona dell'estensione → *Manage
clients* si vedono i client collegati, le tab controllate, il token e il pulsante
per disconnettere o ruotare il token.

## Problemi frequenti

- **Pagina di approvazione non comparsa**: aprire il menu dell'estensione → *Manage
  clients*; lì si vede la richiesta di connessione e si approva o disconnette.
- **URL ristretti** (`chrome://`, `chrome-extension://`, schemi custom): staccano il
  debugger; la tab non è più disponibile alla sessione. Navigare altrove o
  disattivare l'estensione che gestisce quell'URL.
- **`Playwright Extension not found in "<profilo>"`**: il profilo scelto non ha
  l'estensione installata; usare `playwright-cli list --all` e l'attach del profilo
  giusto.
- **Sessione persa**: se Chrome viene chiuso la sessione attaccata cade; rifare
  l'attach.
- **File in `.playwright-cli` nella cartella di lavoro**: `PLAYWRIGHT_MCP_OUTPUT_DIR`
  non era impostata all'attach (vale solo a partire dall'attach, non per un demone
  già avviato).
