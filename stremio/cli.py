#!/usr/bin/env python3
"""
Stremio CLI - Consultazione libreria e cronologia.
"""

import argparse
import csv
import json
import sys

from client import load_auth_key, fetch_library, parse_item


def cmd_report(args: argparse.Namespace) -> int:
    """Genera il report dei contenuti guardati o salvati in libreria."""
    if args.as_json:
        args.out_format = "json"

    auth_key = load_auth_key()
    raw_items = fetch_library(auth_key)
    parsed_items = [parse_item(item) for item in raw_items]

    if args.media_type != "all":
        parsed_items = [item for item in parsed_items if item["type"] == args.media_type]

    if not args.all_library:
        parsed_items = [item for item in parsed_items if item["is_watched"]]

    def sort_key(item):
        last_watched = item["last_watched"]
        return last_watched if last_watched != "N/A" else ""

    parsed_items.sort(key=sort_key, reverse=True)

    if args.out_format == "json":
        print(json.dumps(parsed_items, indent=2, ensure_ascii=False))
        return 0

    if args.out_format == "csv":
        fieldnames = [
            "id", "title", "type", "season", "episode", "last_watched",
            "progress_percent", "times_watched", "is_completed",
        ]
        writer = csv.DictWriter(sys.stdout, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for item in parsed_items:
            writer.writerow(item)
        return 0

    series_list = [item for item in parsed_items if item["type"] == "series"]
    movies_list = [item for item in parsed_items if item["type"] == "movie"]

    print("=" * 70)
    print(f"📊 REPORT STREMIO - Totale elementi: {len(parsed_items)}")
    print("=" * 70)

    if args.media_type in ("all", "series"):
        print(f"\n📺 SERIE TV ({len(series_list)} trovate):")
        print("-" * 70)
        if not series_list:
            print("  Nessuna serie TV trovata.")
        for item in series_list:
            ep_info = (
                f"S{item['season']:02d}E{item['episode']:02d}"
                if item["season"] and item["episode"]
                else "Episodio sconosciuto"
            )
            print(f"• {item['title']} [{item['id']}]")
            print(f"  - Ultimo episodio visto: {ep_info}")
            print(f"  - Data ultima visione: {item['last_watched']}")
            if item["progress_percent"] > 0:
                print(f"  - Progresso episodio: {item['progress_percent']}%")
            if item["times_watched"] > 0:
                print(f"  - Completata: {item['times_watched']} volta/e")
            print()

    if args.media_type in ("all", "movie"):
        print(f"\n🎬 FILM ({len(movies_list)} trovati):")
        print("-" * 70)
        if not movies_list:
            print("  Nessun film trovato.")
        for item in movies_list:
            status = "Completato" if item["is_completed"] else f"In corso ({item['progress_percent']}%)"
            print(f"• {item['title']} [{item['id']}]")
            print(f"  - Stato: {status}")
            print(f"  - Data ultima visione: {item['last_watched']}")
            if item["times_watched"] > 0:
                print(f"  - Volte visto: {item['times_watched']}")
            print()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per la consultazione della libreria e cronologia visioni su Stremio.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    report = sub.add_parser(
        "report",
        help="Genera il report dei contenuti guardati o salvati in libreria.",
    )
    report.add_argument(
        "--type",
        dest="media_type",
        choices=["all", "series", "movie"],
        default="all",
        metavar="{all,series,movie}",
        help="Filtra per tipo (default: all).",
    )
    report.add_argument(
        "--format",
        dest="out_format",
        choices=["text", "json", "csv"],
        default="text",
        metavar="{text,json,csv}",
        help="Formato di output (default: text).",
    )
    report.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="Scorciatoia per --format json.",
    )
    report.add_argument(
        "--all-library",
        action="store_true",
        help="Includi anche contenuti salvati in libreria ma mai avviati.",
    )
    report.set_defaults(func=cmd_report)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
