---
name: searxng
description: "Ricerca web tramite l'istanza self-hosted SearXNG: query, risultati con snippet, categorie, lingua, filtro temporale ed elenco dei motori."
---

# SearXNG

Ricerca sul web tramite l'istanza SearXNG self-hosted, esposta localmente da
Traefik. Il container si avvia da solo alla prima richiesta (Sablier) e si ferma
dopo 15 minuti di inattività: la prima chiamata dopo una pausa può richiedere
qualche secondo.

## Variabili d'ambiente

| Variabile | Default | Uso |
| :--- | :--- | :--- |
| `SEARXNG_URL` | `http://searxng.localhost` | endpoint di ricerca |

## Comandi

```bash
# Cerca sul web
python3 $USER_SKILLS_DIR/searxng/cli.py search "docker scale to zero"

# Risultati in JSON (per agenti)
python3 $USER_SKILLS_DIR/searxng/cli.py search "query" --limit 5 --json

# Filtri: categorie, lingua, periodo
python3 $USER_SKILLS_DIR/searxng/cli.py search "elezioni" \
  --categories news --language it --time-range week --json

# Elenca motori e categorie
python3 $USER_SKILLS_DIR/searxng/cli.py engines --json
```

Opzioni di `search`:

| Opzione | Significato |
| :--- | :--- |
| `--limit N` | numero massimo di risultati (default 10) |
| `--categories` | categorie SearXNG, es. `general,news,science` |
| `--language` | codice lingua, es. `it`, `en` (default `all`) |
| `--time-range` | `day`, `week`, `month`, `year` |
| `--json` | output JSON strutturato |

Il JSON contiene `query`, `time_range_relaxed`, `results`
(`title`, `url`, `snippet`, `engines`, `published`), `answers`, `suggestions`.
Se il filtro temporale azzera i risultati, la ricerca viene ripetuta senza
filtro e `time_range_relaxed` vale `true`.

## Quando usarla

- servono informazioni aggiornate o non presenti nei dati del modello;
- bastano titolo, URL e snippet dei risultati;
- la ricerca deve restare locale e senza API a pagamento.

`searxng` restituisce solo snippet: per il testo integrale di una pagina usa la
skill `crawl4ai`. Per interazioni che richiedono un browser reale (login, click,
JS complesso) usa `[redacted]`.

## Note

- Se lo stack è fermo, avvia Traefik e Sablier:
  `docker compose -f ~/.config/traefik/docker-compose.yml up -d` e
  `docker compose -f ~/.config/sablier/docker-compose.yml up -d`.
- Se un container è stato rimosso con `down`, Sablier non può riavviarlo: esegui
  `docker compose up -d` una volta nella sua cartella.
- La skill è agnostica rispetto a come vengono esportate le variabili
  d'ambiente; non richiede file di configurazione propri.
