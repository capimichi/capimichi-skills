#!/usr/bin/env python3
"""Gestione dei task nelle liste Google Tasks."""

import argparse
import datetime
import json


def cmd_list(args: argparse.Namespace) -> int:
    """Elenca i task in una lista."""
    import client

    service = client.get_service()
    list_id = client.resolve_list_id(service, args.list_name)
    show_completed = args.show_all or args.completed
    res = service.tasks().list(
        tasklist=list_id,
        showCompleted=show_completed,
        showHidden=show_completed,
    ).execute()
    items = res.get("items", [])

    if not args.show_all:
        if args.completed:
            items = [t for t in items if t.get("status") == "completed"]
        else:
            items = [t for t in items if t.get("status") != "completed"]

    if args.as_json:
        print(json.dumps(items, indent=2))
        return 0

    if not items:
        print("No tasks found.")
        return 0

    for t in items:
        status = "[x]" if t.get("status") == "completed" else "[ ]"
        title = t.get("title", "(No title)")
        task_id = t.get("id")
        due = t.get("due")
        due_str = f" [Due: {due[:10]}]" if due else ""
        print(f"{status} {title}{due_str} (ID: {task_id})")
        if t.get("notes"):
            for line in t["notes"].splitlines():
                print(f"      {line}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    """Aggiunge un nuovo task."""
    import client

    service = client.get_service()
    list_id = client.resolve_list_id(service, args.list_name)
    body = {"title": args.title}
    if args.notes:
        body["notes"] = args.notes
    if args.due:
        body["due"] = client.parse_date(args.due)

    res = service.tasks().insert(tasklist=list_id, body=body).execute()
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        due_info = f" (due: {args.due})" if args.due else ""
        print(f"Task added: '{res.get('title')}'{due_info} [ID: {res.get('id')}]")
    return 0


def cmd_done(args: argparse.Namespace) -> int:
    """Segna un task come completato."""
    import client

    service = client.get_service()
    list_id = client.resolve_list_id(service, args.list_name)
    body = {
        "status": "completed",
        "completed": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    res = service.tasks().patch(tasklist=list_id, task=args.task_id, body=body).execute()
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Marked as completed: '{res.get('title')}'")
    return 0


def cmd_undone(args: argparse.Namespace) -> int:
    """Segna un task come da fare (pending)."""
    import client

    service = client.get_service()
    list_id = client.resolve_list_id(service, args.list_name)
    body = {
        "status": "needsAction",
        "completed": None,
    }
    res = service.tasks().patch(tasklist=list_id, task=args.task_id, body=body).execute()
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Marked as pending: '{res.get('title')}'")
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    """Elimina un task."""
    import client

    service = client.get_service()
    list_id = client.resolve_list_id(service, args.list_name)
    service.tasks().delete(tasklist=list_id, task=args.task_id).execute()
    print(f"Deleted task: {args.task_id}")
    return 0


def cmd_clear(args: argparse.Namespace) -> int:
    """Rimuove tutti i task completati da una lista."""
    import client

    service = client.get_service()
    list_id = client.resolve_list_id(service, args.list_name)
    service.tasks().clear(tasklist=list_id).execute()
    print("Cleared all completed tasks.")
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    """Cerca task per testo attraverso tutte le liste."""
    import client

    service = client.get_service()
    q = args.query.lower()

    tasklists = service.tasklists().list().execute().get("items", [])
    matching_tasks = []

    for tl in tasklists:
        tl_id = tl["id"]
        tl_title = tl.get("title", "Untitled")
        try:
            tasks = service.tasks().list(
                tasklist=tl_id, showCompleted=True, showHidden=True
            ).execute().get("items", [])
            for t in tasks:
                title = t.get("title", "")
                notes = t.get("notes", "")
                if q in title.lower() or q in notes.lower():
                    matching_tasks.append((tl_title, t))
        except Exception:
            continue

    if args.as_json:
        print(json.dumps([t for _, t in matching_tasks], indent=2))
        return 0

    if not matching_tasks:
        print(f"No tasks matching '{args.query}' found.")
        return 0

    print(f"Found {len(matching_tasks)} matching task(s):")
    for tl_title, t in matching_tasks:
        status = "[x]" if t.get("status") == "completed" else "[ ]"
        title = t.get("title", "(No title)")
        due = t.get("due")
        due_str = f" [Due: {due[:10]}]" if due else ""
        print(f"{status} [{tl_title}] {title}{due_str} (ID: {t.get('id')})")
        if t.get("notes"):
            for line in t["notes"].splitlines():
                print(f"      {line}")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    list_parser = subparsers.add_parser("list", help="Elenca i task in una lista.")
    list_parser.add_argument(
        "--list", "-l", dest="list_name", default="@default",
        help="Titolo o ID della lista (default: @default).",
    )
    list_parser.add_argument(
        "--all", "-a", dest="show_all", action="store_true",
        help="Includi anche i task completati.",
    )
    list_parser.add_argument(
        "--completed", "-c", action="store_true",
        help="Mostra SOLO i task completati.",
    )
    list_parser.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    list_parser.set_defaults(func=cmd_list)

    add = subparsers.add_parser("add", help="Aggiunge un nuovo task.")
    add.add_argument("title", help="Titolo del task.")
    add.add_argument(
        "--list", "-l", dest="list_name", default="@default",
        help="Titolo o ID della lista (default: @default).",
    )
    add.add_argument("--notes", "-n", help="Note o descrizione per il task.")
    add.add_argument("--due", "-d", help="Scadenza (YYYY-MM-DD, 'today', 'tomorrow', '+Nd').")
    add.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    add.set_defaults(func=cmd_add)

    done = subparsers.add_parser("done", help="Segna un task come completato.")
    done.add_argument("task_id", help="ID del task da completare.")
    done.add_argument(
        "--list", "-l", dest="list_name", default="@default",
        help="Titolo o ID della lista (default: @default).",
    )
    done.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    done.set_defaults(func=cmd_done)

    undone = subparsers.add_parser("undone", help="Segna un task come da fare (pending).")
    undone.add_argument("task_id", help="ID del task da riaprire.")
    undone.add_argument(
        "--list", "-l", dest="list_name", default="@default",
        help="Titolo o ID della lista (default: @default).",
    )
    undone.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    undone.set_defaults(func=cmd_undone)

    delete = subparsers.add_parser("delete", help="Elimina un task.")
    delete.add_argument("task_id", help="ID del task da eliminare.")
    delete.add_argument(
        "--list", "-l", dest="list_name", default="@default",
        help="Titolo o ID della lista (default: @default).",
    )
    delete.set_defaults(func=cmd_delete)

    clear = subparsers.add_parser("clear", help="Rimuove tutti i task completati da una lista.")
    clear.add_argument(
        "--list", "-l", dest="list_name", default="@default",
        help="Titolo o ID della lista (default: @default).",
    )
    clear.set_defaults(func=cmd_clear)

    search = subparsers.add_parser("search", help="Cerca task per testo attraverso tutte le liste.")
    search.add_argument("query", help="Testo da cercare in titoli e note.")
    search.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    search.set_defaults(func=cmd_search)
