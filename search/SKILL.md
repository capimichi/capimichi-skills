# search — ricerca web locale (SearXNG + Crawl4AI)

Ricerca sul web e lettura di pagine tramite uno stack self-hosted esposto da Traefik.
I container si avviano da soli alla prima richiesta (Sablier) e si fermano dopo 15
minuti di inattività: la prima chiamata dopo una pausa può richiedere qualche secondo.

## Variabili d'ambiente

| Variabile | Default | Uso |
| --- | --- | --- |
| `SEARXNG_URL` | `http://searxng.localhost` | endpoint di ricerca |
| `CRAWL4AI_URL` | `http://crawl4ai.localhost` | endpoint di lettura pagine |
| `CRAWL4AI_API_TOKEN` | — | obbligatoria per `read` |

## Comandi

```bash
# Cerca sul web
python3 $USER_SKILLS_DIR/search/cli.py search "docker scale to zero"

# Risultati in JSON (per agenti)
python3 $USER_SKILLS_DIR/search/cli.py search "query" --limit 5 --json

# Leggi una pagina come markdown
python3 $USER_SKILLS_DIR/search/cli.py read "https://example.com"

# Elenca motori e categorie
python3 $USER_SKILLS_DIR/search/cli.py engines
```

## Quando usarla

- servono informazioni aggiornate o non presenti nei dati del modello;
- serve il contenuto completo di una pagina, non solo lo snippet;
- la ricerca deve restare locale e senza API a pagamento.

Per interazioni che richiedono un browser reale (login, click, JS complesso) usa
`[redacted]`.

## Note

- `search` restituisce snippet: per il testo integrale usa `read` sull'URL.
- Se lo stack è fermo, avvia Traefik e Sablier:
  `docker compose -f ~/.config/traefik/docker-compose.yml up -d` e
  `docker compose -f ~/.config/sablier/docker-compose.yml up -d`.
- Se un container è stato rimosso con `down`, Sablier non può riavviarlo: esegui
  `docker compose up -d` una volta nella sua cartella.
