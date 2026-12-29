#!/usr/bin/env python3
"""Liste personali Trakt: elenco, elementi, creazione, eliminazione, aggiunta e rimozione."""

import argparse

from commands._common import media_id, print_json
from models import parse_ids

ITEM_TYPES = ("movies", "shows", "seasons", "episodes", "people")
PRIVACY = ("private", "link", "friends", "public")


def _render_list_summary(lst: dict) -> str:
    ids = lst.get("ids", {})
    return (f"• {lst.get('name', '-')} [{ids.get('trakt', '-')}] — {lst.get('item_count', 0)} elementi · "
            f"{lst.get('privacy', '-')} · /lists/{ids.get('slug', '')}")


def _item_line(item: dict) -> str:
    kind = item.get("type", "")
    media = item.get(kind, {})
    if kind == "movie":
        label = f"🎬 {media.get('title', '-')} ({media.get('year', '-')})"
    elif kind == "show":
        label = f"📺 {media.get('title', '-')} ({media.get('year', '-')})"
    elif kind == "season":
        show = item.get("show", {})
        label = f"📺 {show.get('title', '-')} Stagione {media.get('number', '?')}"
    elif kind == "episode":
        show = item.get("show", {})
        s, n = media.get("season"), media.get("number")
        code = f"S{s:02d}E{n:02d}" if s is not None and n is not None else "-"
        label = f"📺 {show.get('title', '-')} {code} {media.get('title', '')}"
    elif kind == "person":
        label = f"👤 {media.get('name', '-')}"
    else:
        label = str(media or item)
    mid = media_id(media) if media else "-"
    notes = f" — nota: {item['notes']}" if item.get("notes") else ""
    return f"{item.get('rank', '-')}. {label} [{mid}]{notes}"


def cmd_list(args: argparse.Namespace) -> int:
    """Elenca le liste personali dell'utente autenticato."""
    import client

    data = client.api("GET", "/users/me/lists")
    if args.as_json:
        print_json(data)
        return 0
    if not data:
        print("Nessuna lista personale.")
        return 0
    for lst in data:
        print(_render_list_summary(lst))
    return 0


def cmd_items(args: argparse.Namespace) -> int:
    """Elenca gli elementi di una lista."""
    import client

    path = f"/users/me/lists/{args.list_id}/items"
    if args.type:
        path += f"/{args.type}"
    data = client.api("GET", path, params={"extended": "full", "limit": args.limit, "page": args.page})
    if args.as_json:
        print_json(data)
        return 0
    if not data:
        print("Lista vuota.")
        return 0
    for item in data:
        print(_item_line(item))
    return 0


def cmd_create(args: argparse.Namespace) -> int:
    """Crea una nuova lista personale."""
    import client

    body = {"name": args.name, "privacy": args.privacy}
    if args.description:
        body["description"] = args.description
    result = client.api("POST", "/users/me/lists", body=body)
    if args.as_json:
        print_json(result)
        return 0
    print(f"✅ Lista creata: {result.get('name')} [{result.get('ids', {}).get('trakt', '-')}]")
    if result.get("share_link"):
        print(f"   Link: {result['share_link']}")
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    """Elimina una lista personale."""
    import client

    client.api("DELETE", f"/users/me/lists/{args.list_id}")
    if args.as_json:
        print_json({"deleted": args.list_id})
    else:
        print(f"✅ Lista {args.list_id} eliminata.")
    return 0


def _items_body(type_: str, ids: list[str]) -> dict:
    return {type_: [{"ids": parse_ids(raw)} for raw in ids]}


def cmd_add(args: argparse.Namespace) -> int:
    """Aggiunge elementi a una lista."""
    import client

    result = client.api("POST", f"/users/me/lists/{args.list_id}/items", body=_items_body(args.type, args.ids))
    if args.as_json:
        print_json(result)
        return 0
    print(f"✅ Elementi aggiunti alla lista {args.list_id}: {result}")
    return 0


def cmd_remove(args: argparse.Namespace) -> int:
    """Rimuove elementi da una lista."""
    import client

    result = client.api("POST", f"/users/me/lists/{args.list_id}/items/remove", body=_items_body(args.type, args.ids))
    if args.as_json:
        print_json(result)
        return 0
    print(f"✅ Elementi rimossi dalla lista {args.list_id}: {result}")
    return 0


def _add_json(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")


def register(subparsers: argparse._SubParsersAction) -> None:
    lists = subparsers.add_parser("lists", help="Liste personali Trakt: elenca, elementi, crea, elimina, aggiungi, rimuovi.",
                                  description="Gestione liste personali Trakt (/users/me/lists).")
    sub = lists.add_subparsers(dest="lists_command", required=True, metavar="<sottocomando>")

    p = sub.add_parser("list", help="Elenca le liste personali.")
    _add_json(p)
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("items", help="Elenca gli elementi di una lista.")
    p.add_argument("list_id", help="ID Trakt o slug della lista (es. 36256029 o slug da 'lists list').")
    p.add_argument("--type", choices=ITEM_TYPES, help="Filtra per tipo di elemento.")
    p.add_argument("--limit", type=int, default=50, metavar="N", help="Numero massimo di elementi (default: 50).")
    p.add_argument("--page", type=int, default=1, metavar="N", help="Numero di pagina (default: 1).")
    _add_json(p)
    p.set_defaults(func=cmd_items)

    p = sub.add_parser("create", help="Crea una nuova lista personale.")
    p.add_argument("name", help="Nome della lista.")
    p.add_argument("--description", help="Descrizione della lista.")
    p.add_argument("--privacy", choices=PRIVACY, default="private", help="Visibilità della lista (default: private).")
    _add_json(p)
    p.set_defaults(func=cmd_create)

    p = sub.add_parser("delete", help="Elimina una lista personale.")
    p.add_argument("list_id", help="ID Trakt o slug della lista.")
    _add_json(p)
    p.set_defaults(func=cmd_delete)

    for name, func, help_text in (
        ("add", cmd_add, "Aggiunge elementi a una lista."),
        ("remove", cmd_remove, "Rimuove elementi da una lista."),
    ):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("list_id", help="ID Trakt o slug della lista.")
        p.add_argument("type", choices=ITEM_TYPES, help="Tipo di elemento.")
        p.add_argument("ids", nargs="+", help="Uno o più ID: Trakt, slug, IMDb (tt…), tmdb:… o tvdb:…")
        _add_json(p)
        p.set_defaults(func=func)
