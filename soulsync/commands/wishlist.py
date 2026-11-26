#!/usr/bin/env python3
"""Operazioni sulla wishlist di SoulSync."""

import argparse
import json
import os


def cmd_list(args: argparse.Namespace) -> int:
    """Mostra i brani presenti nella wishlist interrogando l'API REST."""
    from client import fetch_wishlist_api

    tracks = fetch_wishlist_api()
    total = len(tracks)
    items = tracks[: args.limit] if args.limit > 0 else tracks

    if args.as_json:
        print(json.dumps({"total": total, "tracks": items}, indent=2, ensure_ascii=False))
        return 0

    print(f"Brani in wishlist trovati: {total}\n")

    for idx, track in enumerate(items, 1):
        name = track.get("track_name", "Sconosciuto")
        artist = track.get("artist_name", "Sconosciuto")
        album = track.get("album_name", "N/D")
        spotify_id = track.get("spotify_track_id", "N/D")
        reason = track.get("failure_reason", "Nessun motivo specificato")

        print(f"[{idx}] {artist} - {name}")
        print(f"    Album: {album}")
        print(f"    ID Spotify: {spotify_id}")
        print(f"    Motivo: {reason}")
        print("-" * 50)
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    """Esporta l'intera wishlist dal database SQLite remoto in CSV."""
    from client import export_wishlist_csv

    export_wishlist_csv(args.output, args.host, args.db_path)
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "wishlist",
        help="Operazioni sulla wishlist di SoulSync.",
    )
    sub = parser.add_subparsers(dest="wishlist_command", required=True, metavar="<comando>")

    list_parser = sub.add_parser(
        "list",
        help="Mostra i brani presenti nella wishlist interrogando l'API REST.",
    )
    list_parser.add_argument(
        "-l",
        "--limit",
        type=int,
        default=0,
        metavar="N",
        help="Numero massimo di brani da mostrare (0 per tutti).",
    )
    list_parser.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    list_parser.set_defaults(func=cmd_list)

    export = sub.add_parser(
        "export",
        help="Esporta l'intera wishlist direttamente dal database SQLite remoto in CSV.",
    )
    export.add_argument(
        "-o",
        "--output",
        default="~/Downloads/wishlist_tracks.csv",
        help="Percorso locale del file CSV (default: ~/Downloads/wishlist_tracks.csv).",
    )
    export.add_argument(
        "--host",
        default=os.environ.get("SOULSYNC_SSH_HOST", ""),
        help="Host SSH del server SoulSync (default: variabile SOULSYNC_SSH_HOST).",
    )
    export.add_argument(
        "--db-path",
        default=os.environ.get("SOULSYNC_DB_PATH", ""),
        help="Percorso del file SQLite sul server (default: variabile SOULSYNC_DB_PATH).",
    )
    export.set_defaults(func=cmd_export)
