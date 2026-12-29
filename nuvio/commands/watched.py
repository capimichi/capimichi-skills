#!/usr/bin/env python3
"""Elementi visti su Nuvio: elenco, aggiunta, rimozione e delta eventi."""

import argparse
import sys

from commands._common import add_profile, checked_profile, episode_label, print_dry_run, print_json
from models import build_watched_item, normalize_content_type, parse_watched_item, to_ms

TYPE_FILTERS = ("all", "movies", "series")
WRITE_TYPES = ("movie", "series")
PAGE_SIZE = 1000
MAX_PAGES = 50


def _type_matches(item_type: str, media_type: str) -> bool:
    if media_type == "all":
        return True
    if media_type == "movies":
        return item_type == "movie"
    return item_type == "series"


def _check_season_episode(season, episode) -> None:
    if episode is not None and season is None:
        raise ValueError("--episode richiede --season.")


def cmd_list(args: argparse.Namespace) -> int:
    """Elenca gli elementi visti (con filtro --since applicato lato client)."""
    import client

    profile = checked_profile(args.profile)
    since_ms = to_ms(args.since) if args.since else None
    items: list[dict] = []
    warning = None
    for page in range(1, MAX_PAGES + 1):
        rows = client.rpc("sync_pull_watched_items", {
            "p_profile_id": profile, "p_page": page, "p_page_size": PAGE_SIZE,
        }) or []
        if not rows:
            break
        for raw in rows:
            ctype = normalize_content_type(raw.get("content_type"))
            ts = raw.get("watched_at") or 0
            if since_ms is not None and ts < since_ms:
                continue
            if not _type_matches(ctype, args.media_type):
                continue
            items.append(parse_watched_item(raw))
            if args.limit is not None and len(items) >= args.limit:
                break
        if args.limit is not None and len(items) >= args.limit:
            break
        if since_ms is not None and min((raw.get("watched_at") or 0) for raw in rows) < since_ms:
            break
        if len(rows) < PAGE_SIZE:
            break
        if page == MAX_PAGES:
            warning = f"Tetto di {MAX_PAGES} pagine raggiunto: elenco parziale."
            break
    if args.as_json:
        print_json(items)
        if warning:
            print(warning, file=sys.stderr)
        return 0
    if not items:
        print("Nessun elemento visto trovato.")
        if warning:
            print(warning, file=sys.stderr)
        return 0
    for item in items:
        print(f"• {item['title']} [{item['id']}]{episode_label(item['season'], item['episode'])} · {item['watched_at']}")
    if warning:
        print(warning, file=sys.stderr)
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    """Segna come visto un film o un episodio."""
    import client

    profile = checked_profile(args.profile)
    _check_season_episode(args.season, args.episode)
    content_type = args.type or ("series" if args.season is not None else "movie")
    if content_type == "movie" and (args.season is not None or args.episode is not None):
        raise ValueError("--season/--episode sono validi solo con --type series.")
    watched_at = to_ms(args.watched_at) if args.watched_at else None
    title = args.title
    if not title and not args.dry_run and args.content_id.startswith("tt"):
        title = client.get_title(content_type, args.content_id)
    payload = build_watched_item(args.content_id, content_type, title or "", args.season, args.episode, watched_at)
    if args.dry_run:
        print_dry_run({"p_items": [payload]}, "sync_push_watched_items", profile, args.as_json)
        return 0
    client.rpc("sync_push_watched_items", {"p_items": [payload], "p_profile_id": profile})
    if args.as_json:
        print_json({"added": payload, "profile_id": profile})
        return 0
    print(f"✅ Segnato come visto: {args.content_id}{episode_label(args.season, args.episode)} (profilo {profile}).")
    return 0


def cmd_remove(args: argparse.Namespace) -> int:
    """Rimuove un elemento visto (film, serie intera o episodio)."""
    import client

    profile = checked_profile(args.profile)
    _check_season_episode(args.season, args.episode)
    key = {"content_id": args.content_id, "season": args.season, "episode": args.episode}
    if args.dry_run:
        print_dry_run({"p_keys": [key]}, "sync_delete_watched_items", profile, args.as_json)
        return 0
    client.rpc("sync_delete_watched_items", {"p_keys": [key], "p_profile_id": profile})
    if args.as_json:
        print_json({"deleted": key, "profile_id": profile})
        return 0
    print(f"✅ Rimosso dai visti: {args.content_id}{episode_label(args.season, args.episode)} (profilo {profile}).")
    return 0


def cmd_delta(args: argparse.Namespace) -> int:
    """Elenca gli eventi delta dei visti a partire da un cursore."""
    import client

    profile = checked_profile(args.profile)
    cursor = args.since_event_id
    if cursor is None:
        cursor = client.rpc("sync_get_watched_items_delta_cursor", {"p_profile_id": profile})
    rows = client.rpc("sync_pull_watched_items_delta", {
        "p_profile_id": profile,
        "p_since_event_id": int(cursor or 0),
        "p_limit": args.limit,
    }) or []
    if args.as_json:
        print_json({"cursor": int(cursor or 0), "events": rows})
        return 0
    if not rows:
        print(f"Nessun evento delta dal cursore {cursor}.")
        return 0
    for row in rows:
        op = row.get("operation", "?")
        print(
            f"• #{row.get('event_id')} {op} {row.get('content_id')}"
            f"{episode_label(row.get('season'), row.get('episode'))} · {row.get('title') or ''}"
        )
    return 0


def _add_type_filter(parser) -> None:
    parser.add_argument("--type", dest="media_type", choices=TYPE_FILTERS, default="all",
                        metavar="{all,series,movie}", help="Filtra per tipo (default: all).")


def register(subparsers: argparse._SubParsersAction) -> None:
    watched = subparsers.add_parser(
        "watched", help="Elementi visti: elenca, aggiungi, rimuovi, delta eventi.",
        description="Gestione di watched_items su Nuvio (lettura e scrittura).",
    )
    sub = watched.add_subparsers(dest="watched_command", required=True, metavar="<sottocomando>")

    p = sub.add_parser("list", help="Elenca gli elementi visti.")
    add_profile(p)
    _add_type_filter(p)
    p.add_argument("--limit", type=int, default=None, metavar="N", help="Numero massimo di elementi.")
    p.add_argument("--since", default=None, metavar="ISO",
                   help="Solo elementi visti da questa data/ora in poi (filtro lato client).")
    p.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("add", help="Segna come visto un film o un episodio di una serie.")
    p.add_argument("content_id", help="ID del contenuto (es. tt0944947).")
    p.add_argument("--type", choices=WRITE_TYPES, default=None,
                   help="Tipo contenuto (default: series con --season, altrimenti movie).")
    p.add_argument("--title", default=None, metavar="T", help="Titolo da salvare (default: da Cinemeta).")
    p.add_argument("--season", type=int, default=None, metavar="N", help="Numero stagione (serie).")
    p.add_argument("--episode", type=int, default=None, metavar="N", help="Numero episodio (richiede --season).")
    p.add_argument("--watched-at", default=None, metavar="ISO",
                   help="Data/ora visione in ISO 8601 (default: adesso).")
    add_profile(p)
    p.add_argument("--dry-run", action="store_true", help="Stampa il payload RPC senza inviarlo.")
    p.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("remove", help="Rimuove un elemento visto (film, serie intera o episodio).")
    p.add_argument("content_id", help="ID del contenuto.")
    p.add_argument("--season", type=int, default=None, metavar="N", help="Stagione (omessa = film o serie intera).")
    p.add_argument("--episode", type=int, default=None, metavar="N", help="Episodio (richiede --season).")
    add_profile(p)
    p.add_argument("--dry-run", action="store_true", help="Stampa il payload RPC senza inviarlo.")
    p.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    p.set_defaults(func=cmd_remove)

    p = sub.add_parser("delta", help="Eventi delta dei visti (eventi, operation, cursore).")
    add_profile(p)
    p.add_argument("--since-event-id", type=int, default=None, metavar="N",
                   help="Cursore di partenza (default: cursore corrente del server).")
    p.add_argument("--limit", type=int, default=1000, metavar="N", help="Massimo eventi (default: 1000).")
    p.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    p.set_defaults(func=cmd_delta)
