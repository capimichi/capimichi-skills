#!/usr/bin/env python3
"""
CLI per la gestione delle playlist su Last.fm tramite browser stealth.
"""

import argparse
import json
import sys

import lastfm


def _print_json(data) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def cmd_login(args: argparse.Namespace) -> int:
    """Apre il browser per il login manuale e salva la sessione persistente."""
    context = lastfm.launch(headless=False)
    try:
        page = context.new_page()
        page.goto("https://www.last.fm/login")
        input("Completa il login nel browser, poi premi Invio qui per chiudere...")
    finally:
        context.close()
    return 0


def cmd_playlists(args: argparse.Namespace) -> int:
    """Elenca le playlist dell'utente loggato."""
    context = lastfm.launch(headless=not args.headful)
    try:
        page = context.new_page()
        playlists = lastfm.list_playlists(page)
    finally:
        context.close()

    if args.as_json:
        _print_json(playlists)
        return 0

    if not playlists:
        print("Nessuna playlist trovata.")
        return 0

    for playlist in playlists:
        print(f"• {playlist['title']} -> {playlist['url']}")
    return 0


def cmd_tracks(args: argparse.Namespace) -> int:
    """Elenca i brani di una playlist."""
    context = lastfm.launch(headless=not args.headful)
    try:
        page = context.new_page()
        tracks = lastfm.list_tracks(page, args.playlist)
    finally:
        context.close()

    if args.as_json:
        _print_json(tracks)
        return 0

    if not tracks:
        print("Nessun brano trovato nella playlist.")
        return 0

    for track in tracks:
        print(f"{track['index']}. {track['artist']} - {track['title']}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    """Aggiunge un brano alla playlist."""
    context = lastfm.launch(headless=not args.headful)
    try:
        page = context.new_page()
        added = lastfm.add_track(page, args.playlist, args.track, args.artist)
    finally:
        context.close()

    if not added:
        print("Brano non aggiunto: nessun risultato con l'artista atteso.", file=sys.stderr)
        return 1
    print(f"✅ Aggiunto '{args.track}' di {args.artist} alla playlist.")
    return 0


def cmd_remove(args: argparse.Namespace) -> int:
    """Rimuove un brano dalla playlist tramite indice."""
    context = lastfm.launch(headless=not args.headful)
    try:
        page = context.new_page()
        removed = lastfm.remove_track(page, args.playlist, args.index)
    finally:
        context.close()

    if not removed:
        print("Brano non rimosso: menu o pulsante di eliminazione non trovati.", file=sys.stderr)
        return 1
    print(f"✅ Rimosso il brano in posizione {args.index}.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per la gestione delle playlist su Last.fm tramite browser stealth.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    login = sub.add_parser("login", help="Apre il browser per il login manuale e salva la sessione.")
    login.set_defaults(func=cmd_login)

    playlists = sub.add_parser("playlists", help="Elenca le playlist dell'utente loggato.")
    playlists.add_argument("--headful", action="store_true", help="Mostra il browser durante l'operazione.")
    playlists.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    playlists.set_defaults(func=cmd_playlists)

    tracks = sub.add_parser("tracks", help="Elenca i brani di una playlist.")
    tracks.add_argument("playlist", help="URL della playlist oppure ID (richiede LASTFM_USERNAME).")
    tracks.add_argument("--headful", action="store_true", help="Mostra il browser durante l'operazione.")
    tracks.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    tracks.set_defaults(func=cmd_tracks)

    add = sub.add_parser("add", help="Aggiunge un brano alla playlist.")
    add.add_argument("playlist", help="URL della playlist oppure ID (richiede LASTFM_USERNAME).")
    add.add_argument("--track", required=True, help="Titolo del brano.")
    add.add_argument("--artist", required=True, help="Artista del brano.")
    add.add_argument("--headful", action="store_true", help="Mostra il browser durante l'operazione.")
    add.set_defaults(func=cmd_add)

    remove = sub.add_parser("remove", help="Rimuove un brano dalla playlist tramite indice.")
    remove.add_argument("playlist", help="URL della playlist oppure ID (richiede LASTFM_USERNAME).")
    remove.add_argument("--index", type=int, required=True, help="Posizione del brano (1-based).")
    remove.add_argument("--headful", action="store_true", help="Mostra il browser durante l'operazione.")
    remove.set_defaults(func=cmd_remove)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except RuntimeError as exc:
        print(f"❌ Errore Last.fm: {exc}", file=sys.stderr)
        sys.exit(1)
