#!/usr/bin/env python3
"""
CLI per la gestione delle playlist su ListenBrainz.
"""

import argparse
import json
import sys

import client


def _tracks_from_args(values: list[str]) -> list[dict]:
    return [client.parse_track(value) for value in values]


def cmd_create(args: argparse.Namespace) -> int:
    """Crea una nuova playlist."""
    mbid = client.create_playlist(
        title=args.title,
        description=args.description,
        tracks=_tracks_from_args(args.track),
        public=not args.private,
    )
    print(f"✅ Playlist creata: {mbid}")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    """Mostra una playlist e le sue tracce."""
    playlist = client.get_playlist(args.playlist_mbid)

    if args.as_json:
        print(json.dumps(playlist, indent=2, ensure_ascii=False))
        return 0

    tracks = playlist.get("track", [])
    print(f"Playlist: {playlist.get('title', 'Senza titolo')}")
    print(f"Descrizione: {playlist.get('annotation', '')}")
    print(f"Tracce ({len(tracks)}):")
    for index, track in enumerate(tracks, 1):
        title = track.get("title", "Sconosciuto")
        artist = track.get("creator", "Sconosciuto")
        mbid = (track.get("identifier", "") or "").split("/")[-1]
        print(f"  {index}. {artist} - {title} (MBID: {mbid})")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    """Aggiunge tracce in coda alla playlist."""
    client.add_tracks(args.playlist_mbid, _tracks_from_args(args.track))
    print("✅ Tracce aggiunte alla playlist.")
    return 0


def cmd_remove(args: argparse.Namespace) -> int:
    """Rimuove una o più tracce dalla playlist."""
    client.delete_tracks(args.playlist_mbid, args.index, args.count)
    print(f"✅ Rimosse {args.count} tracce a partire dall'indice {args.index}.")
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    """Elimina l'intera playlist."""
    client.delete_playlist(args.playlist_mbid)
    print("✅ Playlist eliminata.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per la gestione delle playlist su ListenBrainz.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    create = sub.add_parser("create", help="Crea una nuova playlist.")
    create.add_argument("--title", required=True, help="Titolo della playlist.")
    create.add_argument("--description", default="", help="Descrizione della playlist.")
    create.add_argument(
        "--track",
        action="append",
        default=[],
        metavar="MBID[|Titolo|Artista]",
        help="Traccia da inserire (ripetibile).",
    )
    create.add_argument("--private", action="store_true", help="Crea la playlist come privata.")
    create.set_defaults(func=cmd_create)

    show = sub.add_parser("show", help="Mostra una playlist e le sue tracce.")
    show.add_argument("playlist_mbid", help="MBID della playlist.")
    show.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    show.set_defaults(func=cmd_show)

    add = sub.add_parser("add", help="Aggiunge tracce in coda alla playlist.")
    add.add_argument("playlist_mbid", help="MBID della playlist.")
    add.add_argument(
        "--track",
        action="append",
        required=True,
        metavar="MBID[|Titolo|Artista]",
        help="Traccia da aggiungere (ripetibile).",
    )
    add.set_defaults(func=cmd_add)

    remove = sub.add_parser("remove", help="Rimuove una o più tracce dalla playlist.")
    remove.add_argument("playlist_mbid", help="MBID della playlist.")
    remove.add_argument("--index", type=int, required=True, help="Indice di partenza (0-based).")
    remove.add_argument("--count", type=int, default=1, help="Numero di tracce da rimuovere (default: 1).")
    remove.set_defaults(func=cmd_remove)

    delete = sub.add_parser("delete", help="Elimina l'intera playlist.")
    delete.add_argument("playlist_mbid", help="MBID della playlist.")
    delete.set_defaults(func=cmd_delete)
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
        print(f"❌ Errore ListenBrainz: {exc}", file=sys.stderr)
        sys.exit(1)
