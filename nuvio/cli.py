#!/usr/bin/env python3
"""
Nuvio CLI - Consultazione cronologia e visioni.
"""

import argparse
import csv
import json
import sys

from client import (
    load_config,
    refresh_token_if_needed,
    fetch_watch_progress,
    parse_progress_item,
)


def cmd_report(args: argparse.Namespace) -> int:
    """Genera il report delle serie TV e film guardati su Nuvio."""
    config = load_config()
    base_url = config.get("base_url", "https://api.nuvio.tv").rstrip("/")
    api_key = config.get("api_key", "")
    access_token = refresh_token_if_needed(config)

    if args.as_json:
        args.out_format = "json"

    raw_items = fetch_watch_progress(base_url, access_token, api_key)
    parsed_items = [parse_progress_item(item) for item in raw_items]

    if args.media_type != "all":
        parsed_items = [item for item in parsed_items if item["type"] == args.media_type]

    parsed_items = parsed_items[: args.limit]

    if args.out_format == "json":
        print(json.dumps(parsed_items, indent=2, ensure_ascii=False))
        return 0

    if args.out_format == "csv":
        fieldnames = [
            "id", "title", "type", "season", "episode",
            "last_watched", "progress_percent", "is_completed",
        ]
        writer = csv.DictWriter(sys.stdout, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for item in parsed_items:
            writer.writerow(item)
        return 0

    series_list = [item for item in parsed_items if item["type"] == "series"]
    movies_list = [item for item in parsed_items if item["type"] == "movie"]

    print("=" * 70)
    print(f"📊 REPORT NUVIO - Totale elementi: {len(parsed_items)}")
    print("=" * 70)

    if args.media_type in ("all", "series"):
        print(f"\n📺 SERIE TV ({len(series_list)} elementi):")
        print("-" * 70)
        if not series_list:
            print("  Nessuna serie TV trovata.")
        for item in series_list:
            ep_str = (
                f"S{item['season']:02d}E{item['episode']:02d}"
                if item.get("season") and item.get("episode")
                else "N/A"
            )
            status = "Completato" if item["is_completed"] else f"In corso ({item['progress_percent']}%)"
            print(f"• {item['title']} [{item['id']}] - {ep_str}")
            print(f"  - Stato: {status}")
            print(f"  - Data ultima visione: {item['last_watched']}")
            print()

    if args.media_type in ("all", "movie"):
        print(f"\n🎬 FILM ({len(movies_list)} elementi):")
        print("-" * 70)
        if not movies_list:
            print("  Nessun film trovato.")
        for item in movies_list:
            status = "Completato" if item["is_completed"] else f"In corso ({item['progress_percent']}%)"
            print(f"• {item['title']} [{item['id']}]")
            print(f"  - Stato: {status}")
            print(f"  - Data ultima visione: {item['last_watched']}")
            print()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per la consultazione della cronologia di visione su Nuvio.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    report = sub.add_parser(
        "report",
        help="Genera il report delle serie TV e film guardati su Nuvio.",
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
        "--limit",
        type=int,
        default=50,
        metavar="N",
        help="Numero massimo di elementi da mostrare (default: 50).",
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
