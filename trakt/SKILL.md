---
name: trakt
description: Interazione completa con Trakt.tv: profilo e statistiche, ricerca e scoperta film/serie, dettagli, progresso di visione, watchlist, raccolta, voti, cronologia, playback, calendario, liste, scrobbling e import cronologia da file JSON.
---

# Trakt.tv Skill

Questa skill espone una CLI unificata per interagire con le API v2 di **Trakt.tv** (standard library Python, nessuna dipendenza esterna): autenticazione OAuth, profilo e statistiche, ricerca e scoperta, dettagli di film/serie/episodi, libreria personale (watchlist, raccolta, voti, cronologia, playback), calendario, liste personali, scrobbling e import della cronologia di visione da file JSON esterni (es. l'output JSON della skill `nuvio`).

Tutti i comandi si lanciano con:

```bash
python3 $USER_SKILLS_DIR/trakt/cli.py <comando> [opzioni]
```

Ogni comando di lettura supporta `--json` (`dest="as_json"`) per output grezzo; `python3 $USER_SKILLS_DIR/trakt/cli.py <comando> --help` documenta tutte le opzioni.

---

## 1. Credenziali e variabili d'ambiente

| Variabile | Obbligatoria | Descrizione |
| :--- | :--- | :--- |
| `TRAKT_CLIENT_ID` | Sì | Client ID dell'app OAuth Trakt (PKCE/Device, senza Client Secret) |
| `TRAKT_ACCESS_TOKEN` | Sì (tranne `auth`, `refresh`, `search`, `trending`, `popular`, `related`, `show`, `movie`, `episodes`) | Access token OAuth ottenuto con `auth` |
| `TRAKT_REFRESH_TOKEN` | Consigliata (richiesta da `refresh`) | Refresh token OAuth, monouso |

I token Trakt scadono dopo 7 giorni; il refresh token è monouso.

---

## 2. Autenticazione (`auth`, `refresh`)

```bash
# Device Code Flow: stampa URL e codice, attende l'autorizzazione e stampa i token da esportare
python3 $USER_SKILLS_DIR/trakt/cli.py auth

# Rinnova i token usando TRAKT_REFRESH_TOKEN (stampa i nuovi valori da esportare)
python3 $USER_SKILLS_DIR/trakt/cli.py refresh
```

`auth` e `refresh` stampano le righe `export TRAKT_ACCESS_TOKEN=...` e `export TRAKT_REFRESH_TOKEN=...` (oppure JSON con `--json`): vanno aggiornate le variabili d'ambiente dell'utente, non file nella skill. In caso di 401/403 gli altri comandi suggeriscono di eseguire `refresh`.

---

## 3. Profilo e statistiche

```bash
python3 $USER_SKILLS_DIR/trakt/cli.py me                # profilo, VIP, fuso orario, limiti account
python3 $USER_SKILLS_DIR/trakt/cli.py stats             # film/serie/episodi visti, raccolta, voti, rete, liste
python3 $USER_SKILLS_DIR/trakt/cli.py stats --json
```

---

## 4. Ricerca e scoperta

```bash
# Ricerca testuale: movie, show, episode, person, list
python3 $USER_SKILLS_DIR/trakt/cli.py search show "matrix" --limit 5
python3 $USER_SKILLS_DIR/trakt/cli.py search movie "dune" --fields title --limit 5 --json

# Tendenze e popolarità
python3 $USER_SKILLS_DIR/trakt/cli.py trending shows --limit 10
python3 $USER_SKILLS_DIR/trakt/cli.py popular movies --limit 10

# Titoli correlati
python3 $USER_SKILLS_DIR/trakt/cli.py related show 1390 --limit 10
python3 $USER_SKILLS_DIR/trakt/cli.py related movie tt0133093

# Consigli personalizzati (richiede OAuth)
python3 $USER_SKILLS_DIR/trakt/cli.py recommendations movies --ignore-collected --ignore-watched

# Calendario: uscite delle serie (default) o dei film
python3 $USER_SKILLS_DIR/trakt/cli.py calendar --days 7
python3 $USER_SKILLS_DIR/trakt/cli.py calendar --type movies --start-date 2026-01-01 --days 14
python3 $USER_SKILLS_DIR/trakt/cli.py calendar --filter premieres --days 30
python3 $USER_SKILLS_DIR/trakt/cli.py calendar --all --type shows --days 2   # calendario globale
```

`--filter` (`new`, `premieres`, `finales`) vale solo per `--type shows`. `trending`, `popular`, `related`, `search`, `show`, `movie`, `episodes` e `calendar --all` non richiedono l'access token.

---

## 5. Dettagli e progresso

```bash
python3 $USER_SKILLS_DIR/trakt/cli.py show tt0944947                 # dettagli serie
python3 $USER_SKILLS_DIR/trakt/cli.py movie tmdb:603                 # dettagli film
python3 $USER_SKILLS_DIR/trakt/cli.py episodes tt0944947             # elenco stagioni
python3 $USER_SKILLS_DIR/trakt/cli.py episodes tt0944947 --season 1  # episodi della stagione 1
python3 $USER_SKILLS_DIR/trakt/cli.py episodes tt0944947 --season 1 --full
python3 $USER_SKILLS_DIR/trakt/cli.py progress tt0944947             # episodi visti/mancanti per la serie (OAuth)
python3 $USER_SKILLS_DIR/trakt/cli.py progress tt0944947 --specials --json
```

### Sintassi degli ID

- `tt0944947` o `imdb:tt0944947` / `imdb-tt0944947`: ID IMDb
- `tmdb:1396` / `tmdb-1396`: ID TMDB (risolto via `/search/tmdb/{id}`)
- `tvdb:81189` / `tvdb-81189`: ID TVDB (risolto via `/search/tvdb/{id}`)
- `1390` o `trakt:1390`: ID numerico Trakt
- `game-of-thrones`: slug Trakt

Per `scrobble` e per i corpi JSON (`add`/`remove`) gli `ids` vengono costruiti nel formato richiesto dall'API (`{"imdb": ...}`, `{"trakt": ...}`, ecc.).

---

## 6. Libreria personale (OAuth)

Sottocomandi annidati `list | add | remove` per `watchlist`, `collection`, `ratings`, `history`; `list | remove` per `playback`. Tipi ammessi per gli elementi: `movies`, `shows`, `seasons`, `episodes`.

```bash
# Watchlist
python3 $USER_SKILLS_DIR/trakt/cli.py watchlist list
python3 $USER_SKILLS_DIR/trakt/cli.py watchlist list --type shows --sort added --limit 50
python3 $USER_SKILLS_DIR/trakt/cli.py watchlist add shows tt0944947 1390
python3 $USER_SKILLS_DIR/trakt/cli.py watchlist remove shows tt0944947

# Raccolta
python3 $USER_SKILLS_DIR/trakt/cli.py collection list --type movies
python3 $USER_SKILLS_DIR/trakt/cli.py collection list --type shows
python3 $USER_SKILLS_DIR/trakt/cli.py collection add movies tt0133093 --collected-at 2026-01-31T20:00:00.000Z
python3 $USER_SKILLS_DIR/trakt/cli.py collection remove movies tt0133093

# Voti (1-10)
python3 $USER_SKILLS_DIR/trakt/cli.py ratings list --type movies --rating 8
python3 $USER_SKILLS_DIR/trakt/cli.py ratings list --type all
python3 $USER_SKILLS_DIR/trakt/cli.py ratings add movie tt0133093 --rating 9
python3 $USER_SKILLS_DIR/trakt/cli.py ratings remove movie tt0133093

# Cronologia di visione
python3 $USER_SKILLS_DIR/trakt/cli.py history list --limit 20
python3 $USER_SKILLS_DIR/trakt/cli.py history list --type movies --start-at 2026-01-01T00:00:00.000Z
python3 $USER_SKILLS_DIR/trakt/cli.py history list --type shows --item-id 1390
python3 $USER_SKILLS_DIR/trakt/cli.py history add episodes 12345 --watched-at 2026-01-31T20:00:00.000Z
python3 $USER_SKILLS_DIR/trakt/cli.py history remove --history-ids 123456789 987654321
python3 $USER_SKILLS_DIR/trakt/cli.py history remove movies tt0133093
python3 $USER_SKILLS_DIR/trakt/cli.py history remove --all        # svuota l'intera cronologia (irreversibile)
python3 $USER_SKILLS_DIR/trakt/cli.py history import watched.json progress.json --skip-existing --dry-run

# Playback progress
python3 $USER_SKILLS_DIR/trakt/cli.py playback list
python3 $USER_SKILLS_DIR/trakt/cli.py playback list --type episodes
python3 $USER_SKILLS_DIR/trakt/cli.py playback remove 1868229428
```

I comandi di scrittura accettano il tipo al plurale: `movies`, `shows`, `seasons`, `episodes`. `history remove` accetta: `<tipo> <id…>`, `--history-ids <id…>` (campo `id` della cronologia) oppure `--all`. `history import <file…>` importa voci da file JSON (vedi §9).

---

## 7. Liste personali (`lists`)

```bash
python3 $USER_SKILLS_DIR/trakt/cli.py lists list
python3 $USER_SKILLS_DIR/trakt/cli.py lists items 36256029
python3 $USER_SKILLS_DIR/trakt/cli.py lists items da-vedere --type shows
python3 $USER_SKILLS_DIR/trakt/cli.py lists create "Da vedere" --description "Film in attesa" --privacy private
python3 $USER_SKILLS_DIR/trakt/cli.py lists add 36256029 movies tt0133093
python3 $USER_SKILLS_DIR/trakt/cli.py lists remove 36256029 movies tt0133093
python3 $USER_SKILLS_DIR/trakt/cli.py lists delete 36256029
```

`create` accetta `--privacy private|link|friends|public` (default `private`). `list_id` può essere l'ID Trakt o lo slug della lista.

---

## 8. Scrobbling (`scrobble`)

```bash
python3 $USER_SKILLS_DIR/trakt/cli.py scrobble start movie tt0133093 --progress 5
python3 $USER_SKILLS_DIR/trakt/cli.py scrobble pause movie tt0133093 --progress 40
python3 $USER_SKILLS_DIR/trakt/cli.py scrobble stop movie tt0133093 --progress 95
python3 $USER_SKILLS_DIR/trakt/cli.py scrobble stop episode 73482 --progress 90
```

`--progress` è obbligatorio (0-100). Per gli episodi l'ID è quello dell'episodio (non della serie). Con `stop` sopra l'80% Trakt registra la visione; sotto l'80% salva il playback progress.

---

## 9. Import cronologia da file JSON (`history import`)

La skill `trakt` non accede ad altri servizi: legge uno o più file JSON locali (o stdin con `-`) contenenti un array di voci e le invia a `POST /sync/history`.

**Formato di input**: array JSON di voci, riconosciute automaticamente da sé:
- voci **watched** (es. `watched list --json` della skill `nuvio`): `{id, title, type, season, episode, watched_at, timestamp_ms}` → sempre incluse;
- voci **progress** (es. `progress list --json` della skill `nuvio`): `{id, title, type, season, episode, last_watched, timestamp_ms, progress_percent, is_completed}` → incluse solo con `progress_percent >= --min-progress`.
- `type` è `movie` o `series` (anche `film`/`tv`/`show`); l'`id` è IMDb (`tt…`) oppure un prefisso accettato da `parse_ids` (`tmdb:…`, `tvdb:…`, numero Trakt, slug).
- Le voci con data mancante non vengono inviate (contate in `no_date`); le serie senza stagione o episodio, gli id non validi e i tipi sconosciuti finiscono in `not_importable` con il motivo.

**Flusso a due passi** (esempio con la skill `nuvio`, che gestisce i token e l'API Nuvio):

```bash
python3 "$USER_SKILLS_DIR/nuvio/cli.py" watched list --json > /tmp/nuvio-watched.json &&
python3 "$USER_SKILLS_DIR/nuvio/cli.py" progress list --json > /tmp/nuvio-progress.json &&
python3 "$USER_SKILLS_DIR/trakt/cli.py" history import /tmp/nuvio-watched.json /tmp/nuvio-progress.json --skip-existing --dry-run
```

La cronologia di visione è personale: salva i file in una directory privata o usa `-` per lo stdin.

**Payload**: film `{"watched_at": ISO, "ids": {…}}`; serie raggruppate per show `{"ids": {…}, "seasons": [{"number": N, "episodes": [{"number": E, "watched_at": ISO}]}]}`; date UTC `YYYY-MM-DDTHH:MM:SS.000Z` (le date ISO senza fuso sono interpretate come ora locale).

**Opzioni**:

```bash
python3 $USER_SKILLS_DIR/trakt/cli.py history import watched.json progress.json                 # invia tutto (rischio duplicati!)
python3 $USER_SKILLS_DIR/trakt/cli.py history import watched.json progress.json --skip-existing # salta ciò che è già in cronologia
python3 $USER_SKILLS_DIR/trakt/cli.py history import watched.json --min-progress 75 --dry-run   # solo film/serie viste (watched) + progress >= 75%
cat watched.json | python3 $USER_SKILLS_DIR/trakt/cli.py history import - --dry-run --json
```

- `--min-progress PCT` (default 60): soglia applicata **solo** alle voci progress; le voci watched sono sempre incluse.
- `--skip-existing`: legge la cronologia Trakt (`GET /sync/history` paginata) e salta film/episodi già presenti (confronto per ID IMDb/altri ID dello show + stagione + episodio per gli episodi, IMDb/altri ID per i film); non aggiorna le date di quelli esistenti.
- `--dry-run`: nessuna chiamata di scrittura (con `--skip-existing` fa solo la lettura Trakt; senza, è offline e non richiede variabili Trakt).
- `--json`: `{stats, payload}` in dry-run, `{stats, result}` nell'invio (`result` è `null` se il payload è vuoto e non si invia nulla). Il payload è inviato a blocchi da 250 elementi per POST; `result` aggrega `added` e `not_found` (anche con HTTP 200 Trakt può segnalare ID non trovati).

Riassunto testuale: voci lette, film, episodi, serie, scartati sotto soglia, già presenti saltati, senza data, non importabili con motivo; nell'invio l'esito Trakt.

⚠️ `POST /sync/history` è un registro di eventi, non uno stato univoco: rilanciare `history import` **senza** `--skip-existing` crea play duplicati.

---

## 10. Sicurezza e comportamento

- **Comandi di scrittura** (`watchlist/collection/ratings/history add|remove`, `playback remove`, `lists create|add|remove|delete`, `scrobble`, `history remove --all`, `refresh`, `history import` senza `--dry-run`, `auth`): modificano l'account Trakt dell'utente. Eseguirli **solo su richiesta esplicita dell'utente**, senza assumere intenzioni; non chiedono conferma interattiva perché la CLI è pensata per essere scriptabile.
- `history remove --all` svuota l'intera cronologia: richiederlo solo se l'utente lo chiede chiaramente.
- I token non vengono mai scritti su file: restano nelle variabili d'ambiente.
- Output testuale in italiano; `--json` restituisce la risposta grezza di Trakt.
- Le GET paginate accettano `--limit` e `--page` (limite massimo Trakt 250 per la cronologia); la risposta JSON non include gli header di paginazione.
- Errori: `❌ ...` su stderr/exit code 1 (es. 401 → "Access token non valido o scaduto: esegui 'cli.py refresh'"), 404 → risorsa non trovata, 420 → limite account raggiunto.
