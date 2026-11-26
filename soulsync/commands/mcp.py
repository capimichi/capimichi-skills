#!/usr/bin/env python3
"""Strumentazione MCP per importazione e catalogazione brani."""

import argparse
import os

DEFAULT_SSH_HOST = os.environ.get("SOULSYNC_SSH_HOST", "")


def _run(arguments: list[str], host: str) -> int:
    from client import DEFAULT_SSH_HOST as ENV_SSH_HOST, require, run_mcp_command

    host = require(host or ENV_SSH_HOST, "SOULSYNC_SSH_HOST")
    print(run_mcp_command(arguments, ssh_host=host))
    return 0


def cmd_scan(args: argparse.Namespace) -> int:
    return _run(["scan", args.directory_path, str(args.limit), str(args.offset)], args.host)


def cmd_identify(args: argparse.Namespace) -> int:
    return _run(["identify", args.file_path], args.host)


def cmd_search(args: argparse.Namespace) -> int:
    return _run(["search", args.query, args.source], args.host)


def cmd_tracklist(args: argparse.Namespace) -> int:
    return _run(["tracklist", args.album_id, args.source], args.host)


def cmd_fuzzy_match(args: argparse.Namespace) -> int:
    return _run(["fuzzy_match", args.file_path, args.album_id, args.source], args.host)


def cmd_import_track(args: argparse.Namespace) -> int:
    return _run(
        ["import", args.file_path, args.album_id, args.source, str(args.track_index)],
        args.host,
    )


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "mcp",
        help="Strumentazione MCP per importazione e catalogazione brani.",
    )
    sub = parser.add_subparsers(dest="mcp_command", required=True, metavar="<comando>")

    scan = sub.add_parser("scan", help="Esegue la scansione paginata di una cartella di staging.")
    scan.add_argument("directory_path", help="Cartella di staging sul server.")
    scan.add_argument("--limit", type=int, default=20, metavar="N", help="Numero massimo di file da scansionare.")
    scan.add_argument("--offset", type=int, default=0, metavar="N", help="Offset di partenza.")
    scan.add_argument("--host", default=DEFAULT_SSH_HOST, help="Host SSH del server (default: variabile SOULSYNC_SSH_HOST).")
    scan.set_defaults(func=cmd_scan)

    identify = sub.add_parser(
        "identify",
        help="Tenta l'identificazione automatica di un singolo file musicale.",
    )
    identify.add_argument("file_path", help="Percorso del file musicale sul server.")
    identify.add_argument("--host", default=DEFAULT_SSH_HOST, help="Host SSH del server (default: variabile SOULSYNC_SSH_HOST).")
    identify.set_defaults(func=cmd_identify)

    search = sub.add_parser(
        "search",
        help="Ricerca manuale di album sulle API di metadati.",
    )
    search.add_argument("query", help="Testo da cercare.")
    search.add_argument(
        "--source",
        default="deezer",
        help="Sorgente metadati (es. deezer, spotify, musicbrainz).",
    )
    search.add_argument("--host", default=DEFAULT_SSH_HOST, help="Host SSH del server (default: variabile SOULSYNC_SSH_HOST).")
    search.set_defaults(func=cmd_search)

    tracklist = sub.add_parser("tracklist", help="Restituisce la tracklist di un album.")
    tracklist.add_argument("album_id", help="Identificativo dell'album.")
    tracklist.add_argument(
        "--source",
        default="deezer",
        help="Sorgente metadati (es. deezer, spotify).",
    )
    tracklist.add_argument("--host", default=DEFAULT_SSH_HOST, help="Host SSH del server (default: variabile SOULSYNC_SSH_HOST).")
    tracklist.set_defaults(func=cmd_tracklist)

    fuzzy = sub.add_parser(
        "fuzzy-match",
        help="Calcola l'associazione ottimale tra un file e le tracce dell'album.",
    )
    fuzzy.add_argument("file_path", help="Percorso del file musicale sul server.")
    fuzzy.add_argument("album_id", help="Identificativo dell'album.")
    fuzzy.add_argument("--source", default="deezer", help="Sorgente metadati.")
    fuzzy.add_argument("--host", default=DEFAULT_SSH_HOST, help="Host SSH del server (default: variabile SOULSYNC_SSH_HOST).")
    fuzzy.set_defaults(func=cmd_fuzzy_match)

    import_track = sub.add_parser(
        "import-track",
        help="Esegue l'importazione definitiva del file associato alla traccia specificata.",
    )
    import_track.add_argument("file_path", help="Percorso del file musicale sul server.")
    import_track.add_argument("album_id", help="Identificativo dell'album.")
    import_track.add_argument("source", help="Sorgente metadati (es. deezer).")
    import_track.add_argument("track_index", type=int, help="Indice della traccia nell'album.")
    import_track.add_argument("--host", default=DEFAULT_SSH_HOST, help="Host SSH del server (default: variabile SOULSYNC_SSH_HOST).")
    import_track.set_defaults(func=cmd_import_track)
