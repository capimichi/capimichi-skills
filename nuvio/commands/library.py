#!/usr/bin/env python3
"""Libreria Nuvio: elenco, aggiunta e rimozione di film e serie salvati."""

import argparse

from commands._common import add_profile, checked_profile, print_dry_run, print_json
from models import build_library_item, normalize_content_type, parse_library_item, to_ms

WRITE_TYPES = ("movie", "series")
POSTER_SHAPES = ("POSTER", "LANDSCAPE")


def cmd_list(args: argparse.Namespace) -> int:
    """Elenca la libreria del profilo."""
    import client

    rows = client.rpc("sync_pull_library", {
        "p_profile_id": checked_profile(args.profile),
        "p_limit": args.limit,
        "p_offset": args.offset,
    }) or []
    items = [parse_library_item(row) for row in rows]
    if args.as_json:
        print_json(items)
        return 0
    if not items:
        print("Libreria vuota.")
        return 0
    for item in items:
        rating = f" · ⭐{item['imdb_rating']}" if item.get("imdb_rating") is not None else ""
        genres = f" · {', '.join(item['genres'])}" if item.get("genres") else ""
        print(f"• {item['title']} [{item['id']}] ({item['type']}){rating}{genres} · salvato {item['added_at']}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    """Aggiunge un contenuto alla libreria (metadati da Cinemeta se --name manca)."""
    import client

    profile = checked_profile(args.profile)
    name = args.name
    poster, background = args.poster, args.background
    description, release_info = args.description, args.release_info
    imdb_rating, genres = args.imdb_rating, args.genres
    if not name and not args.dry_run:
        meta = client.fetch_cinemeta_meta(args.type, args.content_id)
        name = meta.get("name") or ""
        poster = poster or meta.get("poster")
        background = background or meta.get("background")
        description = description or meta.get("description")
        release_info = release_info or meta.get("releaseInfo")
        if imdb_rating is None and meta.get("imdbRating") is not None:
            try:
                imdb_rating = float(meta["imdbRating"])
            except (TypeError, ValueError):
                imdb_rating = None
        genres = genres or meta.get("genres")
    item = build_library_item(
        args.content_id, args.type, name or "",
        poster=poster, poster_shape=args.poster_shape, background=background,
        description=description, release_info=release_info, imdb_rating=imdb_rating,
        genres=genres, addon_base_url=args.addon_base_url,
        added_at=to_ms(args.added_at) if args.added_at else None,
    )
    if args.dry_run:
        print_dry_run({"p_items": [item]}, "sync_push_library_items", profile, args.as_json)
        return 0
    client.rpc("sync_push_library_items", {"p_items": [item], "p_profile_id": profile})
    if args.as_json:
        print_json({"added": item, "profile_id": profile})
        return 0
    label = item["name"] or args.content_id
    print(f"✅ Aggiunto alla libreria: {label} [{args.content_id}] ({item['content_type']}, profilo {profile}).")
    return 0


def cmd_remove(args: argparse.Namespace) -> int:
    """Rimuove un contenuto dalla libreria (chiave content_id + content_type)."""
    import client

    profile = checked_profile(args.profile)
    key = {"content_id": args.content_id, "content_type": normalize_content_type(args.type)}
    if args.dry_run:
        print_dry_run({"p_keys": [key]}, "sync_delete_library_items", profile, args.as_json)
        return 0
    client.rpc("sync_delete_library_items", {"p_keys": [key], "p_profile_id": profile})
    if args.as_json:
        print_json({"deleted": key, "profile_id": profile})
        return 0
    print(f"✅ Rimosso dalla libreria: {args.content_id} ({key['content_type']}, profilo {profile}).")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    library = subparsers.add_parser(
        "library", help="Libreria Nuvio: elenca, aggiungi, rimuovi film e serie salvati.",
        description="Gestione di library_items su Nuvio (lettura e scrittura).",
    )
    sub = library.add_subparsers(dest="library_command", required=True, metavar="<sottocomando>")

    p = sub.add_parser("list", help="Elenca la libreria del profilo.")
    add_profile(p)
    p.add_argument("--limit", type=int, default=500, metavar="N", help="Massimo elementi (default: 500).")
    p.add_argument("--offset", type=int, default=0, metavar="N", help="Elementi da saltare (default: 0).")
    p.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("add", help="Aggiunge un film o una serie alla libreria.")
    p.add_argument("content_id", help="ID del contenuto (es. tt2861424).")
    p.add_argument("--type", required=True, choices=WRITE_TYPES, help="Tipo contenuto.")
    p.add_argument("--name", default=None, metavar="T", help="Titolo (default: da Cinemeta, salvo --dry-run).")
    p.add_argument("--poster", default=None, metavar="URL", help="URL della locandina.")
    p.add_argument("--poster-shape", default="POSTER", choices=POSTER_SHAPES,
                   help="Forma della locandina (default: POSTER).")
    p.add_argument("--background", default=None, metavar="URL", help="URL dello sfondo.")
    p.add_argument("--description", default=None, metavar="T", help="Descrizione.")
    p.add_argument("--release-info", default=None, metavar="T", help="Info uscita (es. 2020-2024).")
    p.add_argument("--imdb-rating", type=float, default=None, metavar="N", help="Voto IMDb.")
    p.add_argument("--genre", dest="genres", action="append", default=None, metavar="G",
                   help="Genere (ripetibile).")
    p.add_argument("--addon-base-url", default=None, metavar="URL", help="URL base dell'addon di origine.")
    p.add_argument("--added-at", default=None, metavar="ISO", help="Data aggiunta in ISO 8601 (default: adesso).")
    add_profile(p)
    p.add_argument("--dry-run", action="store_true",
                   help="Stampa il payload RPC senza inviarlo e senza chiamare Cinemeta.")
    p.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("remove", help="Rimuove un film o una serie dalla libreria.")
    p.add_argument("content_id", help="ID del contenuto.")
    p.add_argument("--type", required=True, choices=WRITE_TYPES, help="Tipo contenuto (chiave di rimozione).")
    add_profile(p)
    p.add_argument("--dry-run", action="store_true", help="Stampa il payload RPC senza inviarlo.")
    p.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    p.set_defaults(func=cmd_remove)
