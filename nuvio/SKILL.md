# Nuvio

Interazione completa con l'account **Nuvio** (backend Supabase-compatibile: Auth `/auth/v1/...` + PostgREST `/rest/v1/...`): profili, overview, progresso di visione, elementi visti, libreria, collezioni, backup account. Non è un catalogo: i metadati (titoli, poster) vengono dagli addon Stremio, e il client usa Cinemeta solo come arricchimento opzionale.

## Variabili d'ambiente

| Variabile | Descrizione | Default |
| :--- | :--- | :--- |
| `NUVIO_BASE_URL` | Base URL del backend (hosted o self-hosted) | `https://api.nuvio.tv` |
| `NUVIO_API_KEY` | Chiave `apikey` (JWT anon) del backend | obbligatoria |
| `NUVIO_ACCESS_TOKEN` | Access token di sessione | facoltativo |
| `NUVIO_REFRESH_TOKEN` | Refresh token (monouso: ruota a ogni refresh) | facoltativo |
| `NUVIO_EMAIL` | Email dell'account (solo visualizzata) | facoltativo |

## Cache token (XDG)

| Percorso | Contenuto |
| :--- | :--- |
| `$XDG_STATE_HOME/nuvio/tokens.json` (default `~/.local/state/nuvio/tokens.json`) | Access token, refresh token ruotato, scadenza (0600) |
| `$XDG_STATE_HOME/nuvio/tokens.lock` | Lock `fcntl.flock` che serializza i refresh tra processi |

Regole di risoluzione del token:
1. `NUVIO_ACCESS_TOKEN` dell'ambiente, se non scaduto (margine 60 s) → vince sempre.
2. Altrimenti l'access token in cache, se non scaduto.
3. Altrimenti refresh con `NUVIO_REFRESH_TOKEN` dell'ambiente (se diverso dall'ultimo usato) o con il refresh token ruotato in cache; il nuovo access/refresh token viene salvato in cache.
4. Su HTTP 401: un refresh + un retry (sotto lock, rileggendo la cache). Su 403 nessun refresh: è un permesso/RLS/`profile_id` non valido.
5. L'ambiente non viene mai modificato: se vuoi riallineare le variabili, `auth refresh --print` stampa i nuovi export.

## Comandi

Forma: `python3 $USER_SKILLS_DIR/nuvio/cli.py <comando> ...`; `--json` su ogni comando che restituisce dati.

### Auth
- `auth status [--json]` — fonte token (`env`/`cache`), email, scadenza, cache.
- `auth refresh [--print] [--json]` — forza la rotazione; `--print` stampa i nuovi export.
- `auth logout [--json]` — elimina la cache locale.

### Profili e overview
- `profiles [--json]` — profili dell'account (`profile_index` 1–6).
- `overview [--json]` — conteggi per profilo: addons, plugins, library_items, watch_progress, watched_items.
- `settings [--profile N] [--platform tv] [--json]` — blob impostazioni del profilo (sola lettura).
- `locks [--json]` — stato dei PIN dei profili (nessun segreto).

### Progresso e report
- `report [--profile N] [--type all|series|movie] [--limit 50] [--format text|json|csv] [--json]` — cronologia di visione raggruppata.
- `progress list [--profile N] [--type all|movies|series] [--limit N] [--json]` — voci di `watch_progress`.
- `progress update <content_id> --position SEC|NN% [--duration SEC] [--type movie|series] [--season N] [--episode N] [--video-id ID] [--last-watched ISO] [--profile N] [--dry-run] [--json]` — invia una voce (`sync_push_watch_progress`). `--position NN%` richiede `--duration`; `--episode` richiede `--season`; default tipo `series` se c'è `--season`, altrimenti `movie`.
- `progress remove <progress_key> [--profile N] [--dry-run] [--json]` — rimuove una voce; `progress_key` = `content_id` (film) o `content_id_s{season}e{episode}`.

### Visti
- `watched list [--profile N] [--type all|movies|series] [--limit N] [--since ISO] [--json]` — elementi visti. L'RPC pagina per `watched_at desc`: `--since` è un filtro **lato client** (scorre le pagine finché non scende sotto la data, max 50 pagine × 1000 righe; avvisa se il tetto viene raggiunto) e `--limit` si applica al risultato filtrato.
- `watched add <content_id> [--type movie|series] [--title T] [--season N] [--episode N] [--watched-at ISO] [--profile N] [--dry-run] [--json]` — segna come visto (`watched_at` default adesso; titolo da Cinemeta se IMDb e assente).
- `watched remove <content_id> [--season N] [--episode N] [--profile N] [--dry-run] [--json]` — rimuove; senza stagione/episodio rimuove il film o l'intera serie; `--episode` richiede `--season`.
- `watched delta [--since-event-id N] [--limit N] [--profile N] [--json]` — eventi delta dal cursore (default: cursore corrente del server).

### Libreria
- `library list [--profile N] [--limit 500] [--offset 0] [--json]` — elementi salvati.
- `library add <content_id> --type movie|series [--name T] [--poster URL] [--poster-shape POSTER|LANDSCAPE] [--background URL] [--description T] [--release-info T] [--imdb-rating N] [--genre G ...] [--addon-base-url URL] [--added-at ISO] [--profile N] [--dry-run] [--json]` — aggiunge/aggiorna; se `--name` manca (e non è `--dry-run`) i metadati arrivano da Cinemeta.
- `library remove <content_id> --type movie|series [--profile N] [--dry-run] [--json]` — rimuove (chiave `content_id` + `content_type`).

### Sync e backup
- `sync export [--out FILE] [--json]` — `sync_export_account_backup()`: profili, addons, plugin, libreria, progresso, visti, impostazioni. L'output passa sempre da un filtro che rimuove le chiavi sensibili (`token`, `credential`, `secret`, `password`, `pin_hash`, `session`, `refresh`) e lo segnala su stderr. Senza `--out` stampa su stdout; con `--out` scrive un file 0600. Il backup può essere grande (centinaia di KB): usa `--out` se non ti serve tutto in contesto.
- `sync collections [--profile N] [--json]` — collezioni del profilo.
- `sync home-catalog [--profile N] [--platform tv] [--json]` — impostazioni home catalog.
- `sync addons [--profile N] [--json]` / `sync plugins [--profile N] [--json]` — tabella REST (fallback dall'export se la tabella non è leggibile).
- `sync cursors [--profile N] [--json]` — cursori delta (libreria, progresso, visti).

## Regole e guardrail

- **Scritture solo su richiesta esplicita dell'utente**: `watched add/remove`, `progress update/remove`, `library add/remove` e `auth refresh` (ruota il refresh token) modificano l'account o la sessione. Eseguire prima `--dry-run`, che è 100 % offline (stampa il payload RPC, nessuna chiamata di rete: con `library add --dry-run` e senza `--name` il campo `name` resta vuoto).
- **Delta minimi su `progress update`**: il server ignora aggiornamenti con posizione a meno di 15 s o più frequenti di 30 s, senza errore; se il contenuto risulta completato può creare una riga in `watched`. Un update "riuscito" può quindi essere un no-op.
- **Tipi e ID**: `content_type` è `movie` o `series`; `content_id` è quello usato dall'account (di norma IMDb `tt…`); `progress_key` = `content_id` o `content_id_s{season}e{episode}`.
- **Profili**: `profile_id` 1–6 (default 1).
- **Esclusi di proposito**: credenziali/provider e token tracker (campi sensibili), PIN dei profili, push bulk di addons/plugin/collezioni/profili/impostazioni, ripristino backup (`replace`) e cancellazione dati profilo.
- **Il catalogo non è qui**: per ricerca, dettagli e metadati usa gli addon Stremio (Cinemeta) o la skill `trakt`.
