#!/usr/bin/env python3
"""
Amazon Music CLI Entrypoint.
Automazione e navigazione su Amazon Music con CloakBrowser: login, ricerca e ispezione album/tracce.
"""

import argparse
import json
import sys
from pathlib import Path

current_dir = Path(__file__).resolve().parent
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))


def cmd_login(args: argparse.Namespace) -> int:
    """Avvia il browser per il login manuale."""
    from client import login_manual

    login_manual()
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    """Cerca brani, album o artisti su Amazon Music."""
    from client import search_music

    print(f"Ricerca in corso per '{args.query}'...")
    results = search_music(args.query, headless=not args.visible)

    if args.section:
        results = [r for r in results if args.section.lower() in r.get("section", "").lower()]

    if args.as_json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return 0

    print(f"\n--- Risultati trovati ({len(results)}) ---")
    for idx, result in enumerate(results, 1):
        print(f"[{idx:2d}] [{result['section']}] ({result['type']}) {result['title']} - {result['artist']}")
        if result["url"]:
            print(f"     Link: {result['url']}")
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    """Ispeziona le tracce di un album dato l'URL di Amazon Music."""
    from client import inspect_album_tracks

    print(f"Apertura e scansione tracce per: {args.album_url}")
    tracks = inspect_album_tracks(args.album_url, headless=not args.visible)

    if args.as_json:
        print(json.dumps(tracks, indent=2, ensure_ascii=False))
        return 0

    print(f"\nTracce estratte ({len(tracks)}):")
    for idx, track in enumerate(tracks, 1):
        print(f"[{idx:2d}] {track['title']} ({track['artist']}) -> {track['url']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per l'automazione e ricerca su Amazon Music.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    login = sub.add_parser("login", help="Avvia il browser visibile per il login manuale.")
    login.set_defaults(func=cmd_login)

    search = sub.add_parser("search", help="Cerca brani, album o artisti su Amazon Music.")
    search.add_argument("query", help="Testo da cercare.")
    search.add_argument(
        "-s",
        "--section",
        default=None,
        help="Filtra per nome sezione (es. 'Brani', 'Album', 'Risultati migliori').",
    )
    search.add_argument("--visible", action="store_true", help="Mostra il browser durante l'esecuzione.")
    search.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    search.set_defaults(func=cmd_search)

    inspect = sub.add_parser("inspect", help="Ispeziona le tracce di un album dato l'URL.")
    inspect.add_argument("album_url", help="URL dell'album su Amazon Music.")
    inspect.add_argument("--visible", action="store_true", help="Mostra il browser durante l'esecuzione.")
    inspect.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    inspect.set_defaults(func=cmd_inspect)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
