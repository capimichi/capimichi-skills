---
name: crawl4ai
description: "Legge una pagina web e ne restituisce il contenuto completo in markdown tramite l'istanza self-hosted Crawl4AI."
---

# Crawl4AI

Lettura di una pagina web tramite l'istanza Crawl4AI self-hosted, esposta
localmente da Traefik. Il container si avvia da solo alla prima richiesta
(Sablier) e si ferma dopo 15 minuti di inattività: la prima chiamata dopo una
pausa può richiedere qualche secondo.

## Variabili d'ambiente

| Variabile | Default | Uso |
| :--- | :--- | :--- |
| `CRAWL4AI_URL` | `http://crawl4ai.localhost` | endpoint di lettura pagine |
| `CRAWL4AI_API_TOKEN` | — | **obbligatoria**: token Bearer dell'istanza |

## Comandi

```bash
# Leggi una pagina come markdown
python3 $USER_SKILLS_DIR/crawl4ai/cli.py read "https://example.com"

# Output JSON (per agenti)
python3 $USER_SKILLS_DIR/crawl4ai/cli.py read "https://example.com" --json
```

Il JSON contiene `url` e `markdown`. In caso di token mancante l'errore nomina
`CRAWL4AI_API_TOKEN`.

## Quando usarla

- serve il contenuto completo di una pagina, non solo lo snippet;
- un URL va convertito in markdown pulito per essere letto o citato;
- si parte dai risultati della skill `searxng` e si approfondiscono gli URL
  scelti.

Per interazioni che richiedono un browser reale (login, click, JS complesso) usa
`[redacted]`.

## Note

- Se lo stack è fermo, avvia Traefik e Sablier:
  `docker compose -f ~/.config/traefik/docker-compose.yml up -d` e
  `docker compose -f ~/.config/sablier/docker-compose.yml up -d`.
- Se un container è stato rimosso con `down`, Sablier non può riavviarlo: esegui
  `docker compose up -d` una volta nella sua cartella.
- La skill è agnostica rispetto a come vengono esportate le variabili
  d'ambiente; non richiede file di configurazione propri.
