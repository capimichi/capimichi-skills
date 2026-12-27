---
name: amazon
description: Skill per navigare su Amazon (Amazon.it) con un browser virtuale stealth (CloakBrowser/Playwright). Gestisce il login manuale a video e salva in modo persistente la sessione, i cookie e i profili nelle directory conformi allo standard XDG. Comandi: ricerca, ispezione prodotto, recensioni, carrello (lettura e aggiunta), liste dei desideri (lettura, aggiunta e rimozione), ordini.
---

# Amazon Browser Automation Skill

Questa skill fornisce gli strumenti per automatizzare la navigazione, la ricerca di prodotti, l'ispezione dei dettagli, la consultazione del carrello, la gestione delle liste dei desideri e la visualizzazione degli ordini su **Amazon.it** tramite un browser virtuale stealth (**CloakBrowser** basato su Playwright).

Il flusso di autenticazione è progettato per la massima affidabilità:
1. L'utente effettua il **login iniziale a mano** in una finestra visibile del browser (gestendo OTP, 2FA, passkey o app confirmation).
2. La sessione, i token e i cookie vengono salvati in modo persistente nella **directory standard XDG** (`$XDG_DATA_HOME/amazon/browser_session`).
3. Tutte le successive esecuzioni (anche in background / headless) riutilizzano automaticamente l'identità autenticata senza dover rifare l'accesso.

---

## 📁 1. Specifiche XDG Base Directory

Tutti i dati persistenti, configurazioni e file temporanei risiedono nella home utente rispettando lo standard **XDG Base Directory**:

| Directory | Variabile d'Ambiente | Percorso Predefinito | Contenuto |
| :--- | :--- | :--- | :--- |
| **Data (Profilo Browser)** | `AMAZON_BROWSER_PROFILE` o `XDG_DATA_HOME` | `~/.local/share/amazon/browser_session/` | Profilo Chromium completo (cookie, IndexedDB, localStorage, cache di sessione) |
| **Data (Storage State)** | `XDG_DATA_HOME` | `~/.local/share/amazon/storage_state.json` | Snapshot JSON dello stato di autenticazione Playwright |
| **Config** | `AMAZON_CONFIG_DIR` o `XDG_CONFIG_HOME` | `~/.config/amazon/` | Eventuali file di configurazione e preferenze |
| **Cache & Debug** | `AMAZON_CACHE_DIR` o `XDG_CACHE_HOME` | `~/.cache/amazon/screenshots/` | Screenshot di debug e file temporanei |

> [!NOTE]
> Se desideri usare un percorso dati alternativo, puoi impostare le variabili d'ambiente `AMAZON_DATA_DIR` o `AMAZON_BROWSER_PROFILE`.

---

## 🔐 2. Primo Accesso: Login Manuale

Per effettuare il login manuale e salvare la sessione:

```bash
python3 $USER_SKILLS_DIR/amazon/cli.py login
```

### Come funziona il login:
1. Si apre una finestra Chromium non-headless con protezioni stealth attive.
2. La pagina naviga automaticamente sul portale di accesso di Amazon.it.
3. **Effettua l'accesso a mano:** inserisci email, password e autorizza l'eventuale notifica 2FA/App Amazon sul tuo telefono.
4. Lo script rileva in tempo reale l'avvenuto login (o puoi premere `INVIO` nella console).
5. Il browser salva lo stato su disco nella directory XDG e si chiude pulitamente.

Per verificare successivamente lo stato di autenticazione:
```bash
python3 $USER_SKILLS_DIR/amazon/cli.py status
```

---

## 🛠️ 3. Strumenti e Script CLI Inclusi (`cli.py`)

Tutte le operazioni sono unificate nell'entrypoint `cli.py`.

> [!IMPORTANT]
> **Esecuzione seriale obbligatoria (un comando alla volta):** ogni comando apre Chromium sullo **stesso profilo persistente** (`$XDG_DATA_HOME/amazon/browser_session`). Lanciare due comandi in parallelo (es. `search` + `inspect` contemporaneamente, o più chiamate in un `Promise.all`) fa fallire il secondo con:
> ```
> Failed to create a ProcessSingleton for your profile directory
> ... SingletonLock: File exists (17)
> ```
> Non è un problema di login o di rete: il profilo è già in uso. Eseguire quindi i comandi **in serie**, attendendo la fine di ciascuno prima di avviare il successivo. Se l'errore compare senza processi attivi, verificare con `pgrep -f amazon/browser_session` e lasciare che `cleanup_stale_locks()` rimuova i lock orfani al lancio seguente.

### A. Ricerca Prodotti (`search`)
Cerca articoli estraendo titolo, prezzo, valutazione in stelle, numero recensioni, badge Prime e ASIN.

```bash
# Ricerca classica (default 10 risultati)
python3 $USER_SKILLS_DIR/amazon/cli.py search "cuffie bluetooth anc"

# Limita i risultati ed estrai in formato JSON
python3 $USER_SKILLS_DIR/amazon/cli.py search "logitech mx master 3s" --limit 5 --json

# Ordina per prezzo crescente
python3 $USER_SKILLS_DIR/amazon/cli.py search "cavo usb-c 2m" --sort price-asc-rank

# Modalità visibile (non headless) per debug
python3 $USER_SKILLS_DIR/amazon/cli.py search "kindle paperwhite" --visible
```

### B. Ispezione Dettaglio Prodotto (`inspect`)
Estrae la scheda tecnica completa di un prodotto indicando disponibilità, venditore (es. Venduto e Spedito da Amazon), prezzo e caratteristiche salienti tramite **ASIN** o **URL**.

```bash
# Tramite ASIN (10 caratteri)
python3 $USER_SKILLS_DIR/amazon/cli.py inspect B08N5WRWNW

# Tramite URL Amazon
python3 $USER_SKILLS_DIR/amazon/cli.py inspect "https://www.amazon.it/dp/B08N5WRWNW"

# Output in JSON
python3 $USER_SKILLS_DIR/amazon/cli.py inspect B08N5WRWNW --json
```

### C. Carrello della Spesa (`cart`)
Verifica il carrello attivo, il subtotale e i singoli articoli presenti.

```bash
# Ispezione del carrello corrente
python3 $USER_SKILLS_DIR/amazon/cli.py cart

# In formato JSON
python3 $USER_SKILLS_DIR/amazon/cli.py cart --json
```

### D. Aggiungere al Carrello (`add`)
Aggiunge un articolo al carrello usando la sessione persistente. Accetta ASIN o URL,
gestisce il select della quantità e chiude da solo l'interstitial con cui Amazon
propone la protezione acquisti. **Modifica lo stato dell'account**: usarlo solo su
richiesta esplicita dell'utente.

```bash
# Aggiunge un pezzo
python3 $USER_SKILLS_DIR/amazon/cli.py add B07RLZ4PWD

# Aggiunge due pezzi da un URL
python3 $USER_SKILLS_DIR/amazon/cli.py add "https://www.amazon.it/dp/B07RLZ4PWD" --quantity 2

# Output JSON (esito, titolo, numero articoli nel carrello)
python3 $USER_SKILLS_DIR/amazon/cli.py add B07RLZ4PWD --json
```

Se la pagina non conferma l'aggiunta (prodotto non acquistabile, layout cambiato),
il comando riporta esito "NON confermato": in quel caso verificare con `cart`.

### E. Recensioni (`reviews`)
Legge la pagina pubblica delle recensioni: voto medio, numero di valutazioni e le
recensioni testuali con titolo, stelle, data, autore, acquisto verificato e voti di
utilità. Utile per valutare un prodotto prima di consigliarlo, non solo la media.

```bash
# Prima pagina (10 recensioni)
python3 $USER_SKILLS_DIR/amazon/cli.py reviews B07RLZ4PWD

# Due pagine, mostrando solo le prime 5 recensioni
python3 $USER_SKILLS_DIR/amazon/cli.py reviews B07RLZ4PWD --pages 2 --max 5

# Output JSON completo, per analizzare i temi ricorrenti
python3 $USER_SKILLS_DIR/amazon/cli.py reviews B07RLZ4PWD --json
```

Se Amazon mostra la verifica anti-robot, il comando lo segnala: rilanciarlo con
`--visible` e completare a mano se necessario.

### F. Storico Ordini (`orders`)

Consulta lo storico ordini: elenco recente, **ricerca per parola chiave**, **filtro
per anno** e **dettaglio di un singolo ordine**. Per default apre la pagina di
dettaglio di ogni ordine per elencare **tutti** gli articoli (con quantità, prezzo
e totale), non solo quelli visibili nella lista.

```bash
# Ultimi 5 ordini con tutti gli articoli
python3 $USER_SKILLS_DIR/amazon/cli.py orders

# Ultimi 10 ordini in formato JSON
python3 $USER_SKILLS_DIR/amazon/cli.py orders --limit 10 --json

# Modalità veloce: non apre i dettagli, elenca solo gli articoli visibili in lista
python3 $USER_SKILLS_DIR/amazon/cli.py orders --limit 10 --no-details

# Cerca nello storico per parola chiave (tutti gli anni, paginato)
python3 $USER_SKILLS_DIR/amazon/cli.py orders --search "lavatrice"

# Solo un anno preciso
python3 $USER_SKILLS_DIR/amazon/cli.py orders --year 2020 --limit 50

# Ricerca + anno (Amazon ignora il filtro anno sulla pagina di ricerca:
# il filtro viene applicato client-side sulla data di ogni risultato)
python3 $USER_SKILLS_DIR/amazon/cli.py orders --search "candy" --year 2020

# Dettaglio completo di un ordine già noto (data, stato, totale, articoli, fattura)
python3 $USER_SKILLS_DIR/amazon/cli.py orders show 407-0887448-1865939

# Stesso dettaglio in JSON
python3 $USER_SKILLS_DIR/amazon/cli.py orders show 407-0887448-1865939 --json
```

Note di implementazione:

- La ricerca usa `/your-orders/search?search=…&page=N`; il filtro anno usa
  `?timeFilter=year-YYYY` con paginazione `startIndex`.
- L'ID ordine accettato da `orders show` ha forma `123-1234567-1234567`
  (oppure `D01-…` per gli ordini digitali).
- Se una pagina non contiene più il layout atteso, il comando non restituisce
  un elenco vuoto silenzioso: salva uno screenshot in
  `$XDG_CACHE_HOME/amazon/screenshots/` e riporta un `warning` nel JSON.
- `--json` emette solo dati su stdout, ma la libreria `cloakbrowser` può
  stampare un avviso di aggiornamento prima del JSON: per il parsing filtrare
  dalla prima riga che inizia con `{`.

### G. Liste dei desideri (`lists`, `list`, `list-add`, `list-remove`)
Gestisce le **Liste** (liste dei desideri) dell'account: elenco delle liste,
contenuto di una lista, aggiunta e rimozione di articoli. Una lista si indica per
**ID** (es. `2GP4WB48K3TE6`) oppure per **nome esatto** (case-insensitive).

> [!WARNING]
> `list-add` e `list-remove` **modificano l'account**: eseguirli solo su richiesta
> esplicita dell'utente. Entrambi verificano sempre l'esito rileggendo la lista:
> `count` nel JSON è il numero di articoli letto dopo la scrittura, non stimato.
> Un ASIN già presente è un no-op idempotente (`already_present: true`,
> `added: false`). `list-remove` ritenta con i filtri `all`/`purchased` se l'articolo
> non compare con il filtro predefinito (acquistati nascosti).

```bash
# Elenco delle liste (ID, nome, privacy)
python3 $USER_SKILLS_DIR/amazon/cli.py lists
python3 $USER_SKILLS_DIR/amazon/cli.py lists --json

# Contenuto di una lista (tutte le righe, con scroll progressivo)
python3 $USER_SKILLS_DIR/amazon/cli.py list "Michele"
python3 $USER_SKILLS_DIR/amazon/cli.py list 2GP4WB48K3TE6 --json

# Aggiunge un articolo a una lista (ASIN o URL)
python3 $USER_SKILLS_DIR/amazon/cli.py list-add "Michele" B07RLZ4PWD --json

# Toglie un articolo da una lista (ASIN o URL)
python3 $USER_SKILLS_DIR/amazon/cli.py list-remove "Michele" B07RLZ4PWD --json
```

Note:

- La voce `lists` include anche tipi non standard (Baby Registry, lista della spesa
  Alexa): `list`/`list-add`/`list-remove` su quelle rispondono con errore esplicito,
  perché gestiscono solo le liste dei desideri.
- `--json` emette tutti i campi (`logged_in`, `list`, `items`, `count`, `error`,
  `warning`); un errore (lista inesistente, ASIN non valido, tipo non supportato)
  esce con codice 2.
- Se il layout non è quello atteso, viene salvato uno screenshot in
  `$XDG_CACHE_HOME/amazon/screenshots/` e il campo `warning` lo segnala.
- Il menu a tendina della pagina prodotto aggiunge direttamente alla lista scelta
  (nessuna conferma intermedia); per questo la presenza dell'articolo viene
  controllata prima della scrittura.

---

## 🐍 4. Utilizzo come Libreria Python

Puoi importare i moduli per creare workflow personalizzati:

```python
from amazon.browser import launch_amazon_browser, check_amazon_login, accept_cookies_if_present
from amazon.paths import get_browser_session_dir

# Avvia il browser riutilizzando la sessione XDG
context = launch_amazon_browser(headless=True)
page = context.new_page()

# Navigazione
page.goto("https://www.amazon.it")
accept_cookies_if_present(page)

# Controllo autenticazione
status = check_amazon_login(page)
print(f"Utente: {status['user_greeting']} (Autenticato: {status['is_logged_in']})")

context.close()
```

---

## 🛡️ 5. Stealth & Best Practices Anti-Bot

- **CloakBrowser:** Viene utilizzato per aggirare il fingerprinting di automazione (`navigator.webdriver`, canvas spoofing, WebGL vendor, cdc flags).
- **Viewport su Mac:** Il parametro `viewport=None` evita problemi di rendering e scaling su macOS, garantendo che le dimensioni della finestra non vengano tagliate.
- **Cookie Banner GDPR:** La funzione `accept_cookies_if_present` gestisce automaticamente il pop-up del consenso europeo (`#sp-cc-accept`).
- **Persistenza coerente:** La chiusura del contesto tramite `context.close()` garantisce che i database SQLite e i cookie di Chromium vengano correttamente salvati su filesystem.
- **Un solo processo per profilo (no parallelismo):** il profilo Chromium persistente ammette un'unica istanza alla volta. Non eseguire mai due comandi della skill in contemporanea (né da shell, né da script, né tramite chiamate parallele di un agente): il secondo processo termina con `Failed to create a ProcessSingleton for your profile directory`. I comandi vanno eseguiti in sequenza, uno dopo la chiusura del precedente.
