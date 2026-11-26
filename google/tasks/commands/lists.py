#!/usr/bin/env python3
"""Gestione delle liste di attività Google Tasks."""

import argparse
import json


def cmd_lists(args: argparse.Namespace) -> int:
    """Elenca tutte le liste di attività."""
    import client

    service = client.get_service()
    res = service.tasklists().list().execute()
    items = res.get("items", [])
    if args.as_json:
        print(json.dumps(items, indent=2))
        return 0

    if not items:
        print("No task lists found.")
        return 0

    print(f"{'TITLE':<30} {'ID'}")
    print("-" * 75)
    for item in items:
        title = item.get("title", "Untitled")
        print(f"{title:<30} {item['id']}")
    return 0


def cmd_add_list(args: argparse.Namespace) -> int:
    """Crea una nuova lista di attività."""
    import client

    service = client.get_service()
    res = service.tasklists().insert(body={"title": args.title}).execute()
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Created task list: '{res.get('title')}' (ID: {res.get('id')})")
    return 0


def cmd_delete_list(args: argparse.Namespace) -> int:
    """Elimina una lista di attività."""
    import client

    service = client.get_service()
    lid = client.resolve_list_id(service, args.list_id)
    service.tasklists().delete(tasklist=lid).execute()
    print(f"Deleted task list: {lid}")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    list_parser = subparsers.add_parser("lists", help="Elenca tutte le liste di attività.")
    list_parser.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    list_parser.set_defaults(func=cmd_lists)

    add_list = subparsers.add_parser("add-list", help="Crea una nuova lista di attività.")
    add_list.add_argument("title", help="Titolo della lista da creare.")
    add_list.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    add_list.set_defaults(func=cmd_add_list)

    delete_list = subparsers.add_parser("delete-list", help="Elimina una lista di attività.")
    delete_list.add_argument("list_id", help="Titolo o ID della lista da eliminare.")
    delete_list.set_defaults(func=cmd_delete_list)
