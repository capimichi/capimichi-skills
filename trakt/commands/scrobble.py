#!/usr/bin/env python3
"""Scrobbling Trakt: start, pause e stop di film ed episodi."""

import argparse

from commands._common import print_json
from models import parse_ids

SCROBBLE_KINDS = ("movie", "episode")


def cmd_scrobble(args: argparse.Namespace) -> int:
    """Invia un evento di scrobbling (start/pause/stop) a Trakt."""
    import client

    if not 0 <= args.progress <= 100:
        raise ValueError("Il progresso deve essere compreso tra 0 e 100.")
    body = {args.kind: {"ids": parse_ids(args.id)}, "progress": args.progress}
    result = client.api("POST", f"/scrobble/{args.action}", body=body)
    if args.as_json:
        print_json(result)
        return 0
    action = (result or {}).get("action", args.action)
    progress = (result or {}).get("progress", args.progress)
    print(f"✅ Scrobble {action}: {args.kind} {args.id} al {progress}%")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    scrobble = subparsers.add_parser(
        "scrobble",
        help="Scrobbling Trakt: start, pause o stop di un film o episodio.",
        description="Invia eventi di scrobbling a POST /scrobble/{start|pause|stop}. Per gli episodi l'ID è quello dell'episodio.",
    )
    scrobble.add_argument("action", choices=("start", "pause", "stop"), help="Evento di scrobbling.")
    scrobble.add_argument("kind", choices=SCROBBLE_KINDS, help="Tipo: movie o episode.")
    scrobble.add_argument("id", help="ID Trakt/slug/IMDb del film, oppure ID Trakt (o imdb:…/tvdb:…/tmdb:…) dell'episodio.")
    scrobble.add_argument("--progress", type=float, required=True, metavar="PCT", help="Progresso in percentuale (0-100).")
    scrobble.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    scrobble.set_defaults(func=cmd_scrobble)
