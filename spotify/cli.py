#!/usr/bin/env python3
"""
CLI per la ricerca pubblica di musica, album e artisti su Spotify.
"""

import argparse
import json
import sys


def cmd_search(args: argparse.Namespace) -> int:
    """Cerca brani, album e artisti su Spotify via interfaccia pubblica."""
    query = " ".join(args.query)

    try:
        from browser import search_spotify
    except ImportError as exc:
        print(f"Errore caricamento modulo browser: {exc}", file=sys.stderr)
        return 1

    results = search_spotify(query, headless=not args.headful)

    if args.as_json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return 0

    print("\n=== RISULTATO PIÙ RILEVANTE ===")
    if results.get("top_result"):
        top = results["top_result"]
        print(f"  Testo: {top['text']}")
        print(f"  Link:  {top['url']}")
    else:
        print("  Nessun risultato rilevante in evidenza.")
    print("-" * 50)

    print("\n=== BRANI TROVATI ===")
    tracks = results.get("tracks", [])
    if tracks:
        for idx, track in enumerate(tracks, 1):
            print(f"[{idx}] {track['title']}")
            print(f"    Artisti: {', '.join(track['artists'])}")
            print(f"    Durata:  {track['duration']}")
            print(f"    Link:    {track['url']}")
            print("    " + "." * 30)
    else:
        print("  Nessun brano trovato.")
    print("-" * 50)

    print("\n=== ALBUM TROVATI ===")
    albums = results.get("albums", [])
    if albums:
        for idx, album in enumerate(albums, 1):
            print(f"[{idx}] {album['name']} -> {album['url']}")
    else:
        print("  Nessun album trovato.")
    print("-" * 50)

    print("\n=== ARTISTI TROVATI ===")
    artists = results.get("artists", [])
    if artists:
        for idx, artist in enumerate(artists, 1):
            print(f"[{idx}] {artist['name']} -> {artist['url']}")
    else:
        print("  Nessun artista trovato.")
    print("-" * 50)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per ricerca pubblica di musica, album e artisti su Spotify.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    search = sub.add_parser(
        "search",
        help="Cerca brani, album e artisti su Spotify via interfaccia pubblica.",
    )
    search.add_argument("query", nargs="+", help="Testo da cercare (brano, album o artista).")
    search.add_argument(
        "--headful",
        action="store_true",
        help="Esegui il browser con interfaccia grafica (non headless).",
    )
    search.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="Output in formato JSON.",
    )
    search.set_defaults(func=cmd_search)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
