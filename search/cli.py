#!/usr/bin/env python3
"""CLI della skill search: SearXNG per la ricerca, Crawl4AI per le pagine."""

import argparse
import json
import sys

from client import engines, read, search


def _print_results(data):
    if data.get("time_range_relaxed"):
        print("(nessun risultato con il filtro temporale: ripetuto senza filtro)\n")
    for index, item in enumerate(data["results"], 1):
        print(f"{index}. {item['title']}")
        print(f"   {item['url']}")
        if item["snippet"]:
            print(f"   {item['snippet']}")
        if item["engines"]:
            print(f"   [{', '.join(item['engines'])}]")
        print()
    for answer in data.get("answers", []):
        text = answer.get("answer") if isinstance(answer, dict) else answer
        print(f"Risposta diretta: {text}")
    if not data["results"]:
        print("Nessun risultato.")


def _search(args):
    data = search(
        args.query,
        limit=args.limit,
        categories=args.categories,
        language=args.language,
        time_range=args.time_range,
    )
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        _print_results(data)
    return 0


def _read(args):
    data = read(args.url)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print(data["markdown"])
    return 0


def _engines(args):
    data = engines()
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print("Categorie:", ", ".join(data["categories"]))
        print(f"Motori: {len(data['engines'])}")
        for engine in data["engines"]:
            print(f"- {engine['name']}: {', '.join(engine['categories'])}")
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="Ricerca web via SearXNG e lettura pagine via Crawl4AI."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    command = sub.add_parser("search", help="Cerca sul web con SearXNG")
    command.add_argument("query", help="Testo della ricerca")
    command.add_argument("--limit", type=int, default=10, help="Numero massimo di risultati")
    command.add_argument(
        "--categories", default="general", help="Categorie SearXNG, es. general,news,science"
    )
    command.add_argument("--language", default="all", help="Codice lingua, es. it, en")
    command.add_argument(
        "--time-range", choices=["day", "week", "month", "year"], help="Filtro temporale"
    )
    command.add_argument("--json", action="store_true", help="Output JSON")
    command.set_defaults(func=_search)

    command = sub.add_parser("read", help="Legge una pagina come markdown con Crawl4AI")
    command.add_argument("url", help="URL da leggere")
    command.add_argument("--json", action="store_true", help="Output JSON")
    command.set_defaults(func=_read)

    command = sub.add_parser("engines", help="Elenca motori e categorie di SearXNG")
    command.add_argument("--json", action="store_true", help="Output JSON")
    command.set_defaults(func=_engines)

    args = parser.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
