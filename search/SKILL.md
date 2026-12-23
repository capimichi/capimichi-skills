---
name: search
description: "Punto di ingresso per la ricerca web: smista alla skill searxng per cercare e alla skill crawl4ai per leggere il contenuto di una pagina."
---

# search — smistamento ricerca web

Questa skill non esegue comandi propri: indica quale skill usare.

| Obiettivo | Skill | Comando |
| :--- | :--- | :--- |
| Cercare sul web | `searxng` | `python3 $USER_SKILLS_DIR/searxng/cli.py search "query" --json` |
| Elencare motori e categorie | `searxng` | `python3 $USER_SKILLS_DIR/searxng/cli.py engines --json` |
| Leggere una pagina come markdown | `crawl4ai` | `python3 $USER_SKILLS_DIR/crawl4ai/cli.py read "URL" --json` |

## Flusso tipico

1. Cerca con `searxng` e scegli gli URL dai risultati (`title`, `url`, `snippet`).
2. Leggi gli URL scelti con `crawl4ai` per ottenere il testo completo.

## Quando usarle

- `searxng`: informazioni aggiornate o non presenti nei dati del modello,
  basta lo snippet.
- `crawl4ai`: serve il contenuto integrale di una pagina o una conversione in
  markdown.
- Per interazioni che richiedono un browser reale (login, click, JS complesso)
  usa `[redacted]`.

## Note

- Entrambe le skill usano lo stack locale dietro Traefik/Sablier: la prima
  chiamata dopo una pausa può richiedere qualche secondo.
- Le variabili d'ambiente e i dettagli operativi sono nelle rispettive
  `SKILL.md` (`searxng`, `crawl4ai`).
