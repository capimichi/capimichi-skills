# Regole per aggiungere o modificare una skill

Regole obbligatorie per chiunque (persone e agenti) tocchi questo repository.

## 1. Percorsi: niente path assoluti

Nessun file (script, markdown) contiene percorsi legati a un utente o a una
macchina (`/Users/...`, `/home/<utente>/...` locale).

- **Root delle skill**: solo la variabile d'ambiente `$USER_SKILLS_DIR`.
  - Shell: `python3 $USER_SKILLS_DIR/<skill>/cli.py <comando>`
  - Python: `os.path.expandvars("$USER_SKILLS_DIR/<skill>")`
- **Dentro una skill**: path relativi alla cartella della skill
  (`Path(__file__).resolve().parent`).
- **Home utente**: `~` o `$HOME` in shell e markdown; `os.path.expanduser("~/...")`
  o `Path.home()` in Python.
- **Dati generati** secondo XDG, mai nella cartella della skill:
  - dati e profili browser persistenti: `$XDG_DATA_HOME/<skill>` (default `~/.local/share/<skill>`)
  - configurazione: `$XDG_CONFIG_HOME/<skill>` (default `~/.config/<skill>`)
  - stato: `$XDG_STATE_HOME/<skill>` (default `~/.local/state/<skill>`)
  - cache, log, file temporanei: `$XDG_CACHE_HOME/<skill>` (default `~/.cache/<skill>`)

I path di server remoti citati come documentazione (es. `/home/<account>/public_html`
su un hosting) non rientrano nel divieto.

## 2. Credenziali e configurazione

Le skill non sanno come l'ambiente viene preparato.

- Nessun riferimento a chezmoi o altri tool di dotfile: niente `chezmoi apply`,
  file `.tmpl`, percorsi dentro `~/.local/share/chezmoi`, né file di shell
  specifici da cui fare `source`. Esportare le variabili è compito dell'ambiente.
- **Le credenziali si leggono dalle variabili d'ambiente** (es.
  `os.environ.get("SERVICE_API_KEY")`).
- Un file in `$XDG_CONFIG_HOME/<skill>` (o `$XDG_DATA_HOME/<skill>` per token e
  sessioni che cambiano) si usa **solo se il servizio lo richiede per forza**:
  token OAuth che si rinnovano, sessioni browser, file client forniti dal
  servizio. Se esiste anche una variabile d'ambiente, la variabile vince.
- Se una credenziale manca, l'errore nomina la variabile attesa
  (es. *"Variabile SERVICE_API_KEY non trovata nell'ambiente"*).
- Si può indicare dove sta il valore di riferimento (es. nome dell'item nel
  password manager), non il meccanismo che lo porta nell'ambiente.
- Mai credenziali in chiaro nel repository, né dati di un cliente o sito
  specifico scritti nel codice.

## 3. Root del repository pulita

Nella root stanno solo `README.md`, `ADD_SKILL_RULES.md` e `.gitignore`.
Script, note, piani, export e screenshot vanno nella cartella della skill a cui
appartengono.

## 4. Python

- **Linguaggio**: la CLI e la logica sono in Python. Eccezione: il codice che
  deve girare in un altro runtime (es. JavaScript iniettato nel browser) può
  stare in un file a parte nella cartella della skill, purché sia caricato e
  gestito dal Python.
- **Interprete**: `python3` del `PATH` dell'utente. Nessun percorso a un
  virtualenv o interprete specifico nel codice o nella documentazione.
- **Niente virtualenv nel repository**: vietato creare `.venv`, `venv` o simili
  in `$USER_SKILLS_DIR` o nelle cartelle delle skill.
- **Dipendenze**: elencate in `<skill>/requirements.txt`, installate
  dall'utente con `pip install -r`. Se un modulo manca, lo script esce con il
  comando da lanciare:
  ```python
  try:
      import httpx
  except ImportError:
      sys.exit("Errore: modulo 'httpx' non trovato. Installa le dipendenze: "
               "pip install -r $USER_SKILLS_DIR/<skill>/requirements.txt")
  ```

## 5. Struttura di una skill

Ogni skill vive in una sottocartella dedicata con:

1. **`SKILL.md`** (obbligatorio): scopo del servizio, tabella delle variabili
   d'ambiente (con default se esistono), comandi pronti. Se la skill espone una CLI,
   i comandi hanno la forma `python3 $USER_SKILLS_DIR/<skill>/cli.py <comando>`.
2. **`cli.py`**: obbligatorio quando la skill aggiunge logica propria (chiamate API,
   automazione, trasformazione dati). Una skill che si limita a documentare l'uso di
   eseguibili nativi già disponibili (es. `notmuch`, `himalaya`, `mbsync`) può essere
   **solo documentazione**: nessun `cli.py`, e `SKILL.md` contiene i comandi esatti da
   eseguire e le procedure da seguire.
   Un `cli.py`, quando c'è:
   - ha un parser principale con sottocomandi (`add_subparsers`);
   - `help=` su ogni sottocomando e opzione, così `--help` documenta tutto;
   - `--json` sui comandi che restituiscono dati, per gli agenti.
3. **Moduli di supporto**: `cli.py` fa solo parsing, validazione di base,
   stampa dell'output (testo o JSON) e messaggi d'errore. La logica sta accanto:
   - `client.py` / `browser.py`: chiamate API o automazione browser;
   - `paths.py`: percorsi XDG;
   - `models.py` / `utils.py`: trasformazione dei dati.
4. **`commands/`** per le skill con più di 5–6 comandi o più aree distinte:
   un modulo per area (es. `commands/dns.py`), ciascuno con una funzione
   `register(subparsers)` che aggiunge i suoi sottocomandi e imposta
   `set_defaults(func=...)`. `cli.py` resta sotto le 50 righe:
   ```python
   from commands import dns, ssl

   def main():
       parser = argparse.ArgumentParser(description="...")
       sub = parser.add_subparsers(dest="command", required=True)
       for mod in (dns, ssl):
           mod.register(sub)
       args = parser.parse_args()
       sys.exit(args.func(args))
   ```
   Le skill con 1–5 comandi tengono tutto in `cli.py`.

## 6. Registrazione nel `README.md`

Il `README.md` di root è un indice compatto, caricato a ogni sessione: una riga
per skill, i dettagli stanno nel suo `SKILL.md`.

- Tabella a due colonne: cartella della skill e trigger, cioè quando,
  esattamente, l'agente deve usarla.
- Niente categorie, emoji o note descrittive.
- Se due skill coprono lo stesso ambito, nella cella del trigger si indica
  quale è la predefinita e quando usare l'altra.
