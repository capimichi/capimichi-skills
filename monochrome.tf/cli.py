#!/usr/bin/env python3
"""
Monochrome.tf CLI Entrypoint.
Automazione e download di album musicali da Monochrome.tf tramite CloakBrowser.
"""

import argparse
import json
import sys
from pathlib import Path

current_dir = Path(__file__).resolve().parent
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))


def cmd_search(args: argparse.Namespace) -> int:
    """Cerca album su Monochrome.tf."""
    from client import search_albums

    print(f"Ricerca in corso su Monochrome.tf per '{args.query}'...")
    results = search_albums(args.query, headless=not args.visible)

    if args.as_json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return 0

    print(f"\n--- Album trovati ({len(results)}) ---")
    for idx, result in enumerate(results, 1):
        print(f"[{idx:2d}] {result['title']} - {result['artist']} (ID: {result['id']})")
        if result["url"]:
            print(f"     Link: {result['url']}")
    return 0


def cmd_download(args: argparse.Namespace) -> int:
    """Scarica un album dato l'ID numerico o l'URL."""
    from client import download_album

    print(f"Avvio procedura di download per: {args.album_url_or_id}...")
    try:
        saved_file = download_album(
            args.album_url_or_id,
            output_dir=args.output_dir,
            headless=not args.visible,
            timeout_sec=args.timeout,
        )
    except Exception as exc:
        print(f"❌ Errore durante il download: {exc}", file=sys.stderr)
        return 1

    print(f"✅ Download completato con successo: {saved_file}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per la ricerca e il download di musica da Monochrome.tf.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    search = sub.add_parser("search", help="Cerca album su Monochrome.tf.")
    search.add_argument("query", help="Testo da cercare.")
    search.add_argument("--visible", action="store_true", help="Mostra il browser durante la ricerca.")
    search.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    search.set_defaults(func=cmd_search)

    download = sub.add_parser("download", help="Scarica un album dato l'ID numerico o l'URL.")
    download.add_argument("album_url_or_id", help="ID numerico o URL dell'album.")
    download.add_argument("-o", "--output-dir", default="~/Downloads", help="Directory locale di salvataggio (default: ~/Downloads).")
    download.add_argument("--visible", action="store_true", help="Mostra il browser durante il download.")
    download.add_argument("-t", "--timeout", type=int, default=180, metavar="SEC", help="Timeout massimo in secondi (default: 180).")
    download.set_defaults(func=cmd_download)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
