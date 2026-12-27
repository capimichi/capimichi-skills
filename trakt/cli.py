#!/usr/bin/env python3
"""
Trakt CLI - Sincronizzazione e autenticazione con Trakt.tv.
"""

import argparse
import json
import sys
from datetime import datetime, timezone

from client import (
    fetch_nuvio_history,
    load_trakt_config,
    poll_device_token,
    push_to_trakt,
    request_device_code,
)


def cmd_auth(args: argparse.Namespace) -> int:
    """Autenticazione OAuth con Trakt.tv tramite Device Code Flow."""
    device = request_device_code()
    print("=" * 60)
    print("🔐 AUTENTICAZIONE TRAKT.TV")
    print("=" * 60)
    print(f"\n1. Apri: {device['verification_url']}")
    print(f"2. Inserisci il codice: {device['user_code']}")
    print("3. Autorizza l'app per il tuo account Trakt.\n")
    print("In attesa dell'autorizzazione...", flush=True)
    tokens = poll_device_token(
        device["device_code"],
        interval=int(device.get("interval", 5)),
        expires_in=int(device.get("expires_in", 600)),
    )
    print("\n✅ Autenticazione riuscita! Imposta le seguenti variabili d'ambiente:")
    print(f'export TRAKT_ACCESS_TOKEN="{tokens.get("access_token")}"')
    print(f'export TRAKT_REFRESH_TOKEN="{tokens.get("refresh_token")}"')
    return 0


def cmd_sync(args: argparse.Namespace) -> int:
    """Sincronizza la cronologia di visione da Nuvio su Trakt.tv."""
    trakt_config = load_trakt_config()
    nuvio_items = fetch_nuvio_history(args.days)

    print(f"📊 Elementi totali estratti da Nuvio negli ultimi {args.days} giorni: {len(nuvio_items)}")

    shows_map: dict = {}
    movies_list: list = []
    skipped_count = 0

    for item in nuvio_items:
        content_id = item.get("content_id", "")
        content_type = item.get("content_type", "")
        position = item.get("position", 0)
        duration = item.get("duration", 0)
        timestamp = item.get("last_watched", 0)
        season = item.get("season")
        episode = item.get("episode")

        percent = (position / duration * 100) if duration > 0 else 0
        if 0 < percent < args.min_progress:
            skipped_count += 1
            continue

        watched_at = (
            datetime.fromtimestamp(timestamp / 1000, tz=timezone.utc).isoformat()
            if timestamp
            else datetime.now(timezone.utc).isoformat()
        )

        if content_type in ("series", "tv", "show") and content_id and season is not None and episode is not None:
            shows_map.setdefault(content_id, {})
            shows_map[content_id].setdefault(season, {})[episode] = watched_at
        elif content_type in ("movie", "film") and content_id:
            movies_list.append({"watched_at": watched_at, "ids": {"imdb": content_id}})

    trakt_shows = []
    total_episodes_count = 0
    for show_id, seasons in shows_map.items():
        seasons_payload = []
        for season_number, episodes in seasons.items():
            episodes_payload = []
            for episode_number, watched_at in episodes.items():
                episodes_payload.append({"number": episode_number, "watched_at": watched_at})
                total_episodes_count += 1
            seasons_payload.append({"number": season_number, "episodes": episodes_payload})
        trakt_shows.append({"ids": {"imdb": show_id}, "seasons": seasons_payload})

    trakt_payload = {"movies": movies_list, "shows": trakt_shows}

    print("\n📦 Elementi pronti per Trakt:")
    print(f"   • Film: {len(movies_list)}")
    print(f"   • Serie TV: {len(trakt_shows)} differenti ({total_episodes_count} episodi totali)")
    print(f"   • Elementi scartati (progresso < {args.min_progress}%): {skipped_count}")

    if args.dry_run:
        print("\n🔍 Modalità DRY-RUN attiva. Nessuna modifica inviata a Trakt.")
        print(json.dumps(trakt_payload, indent=2))
        return 0

    print("\n🚀 Invio dati a Trakt.tv in corso...")
    result = push_to_trakt(trakt_config, trakt_payload)
    if result:
        added = result.get("added", {})
        not_found = result.get("not_found", {})
        print("\n" + "=" * 60)
        print("✅ SINCRONIZZAZIONE COMPLETATA SU TRAKT!")
        print(f"   • Episodi aggiunti: {added.get('episodes', 0)}")
        print(f"   • Film aggiunti: {added.get('movies', 0)}")
        if not_found.get("shows") or not_found.get("movies"):
            print(f"   ⚠️ Elementi non trovati su Trakt: {not_found}")
        print("=" * 60)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per l'autenticazione e la sincronizzazione con Trakt.tv.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    auth = sub.add_parser("auth", help="Autenticazione OAuth con Trakt.tv tramite Device Code Flow.")
    auth.set_defaults(func=cmd_auth)

    sync = sub.add_parser("sync", help="Sincronizza la cronologia di visione da Nuvio su Trakt.tv.")
    sync.add_argument("--days", type=int, default=31, metavar="N", help="Giorni passati da sincronizzare (default: 31).")
    sync.add_argument("--dry-run", action="store_true", help="Simula l'invio senza inviare modifiche a Trakt.")
    sync.add_argument(
        "--min-progress",
        type=float,
        default=60.0,
        metavar="PCT",
        help="Progresso minimo % per considerare un contenuto visto (default: 60.0).",
    )
    sync.set_defaults(func=cmd_sync)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
