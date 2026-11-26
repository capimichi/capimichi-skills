#!/usr/bin/env python3
"""Creazione ed eliminazione di liste/progetti TickTick."""

import argparse
import json
import sys

from client import find_project, get_projects, request


def cmd_add_list(args: argparse.Namespace) -> int:
    """Crea una nuova lista/progetto."""
    payload = {
        "name": args.name,
        "viewMode": args.view_mode,
    }
    if args.color:
        payload["color"] = args.color
    res = request("POST", "/project", json_data=payload)
    if args.as_json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"✓ Lista/progetto creata con successo! (ID: {res.get('id')}, Nome: {res.get('name')})")
    return 0


def cmd_delete_list(args: argparse.Namespace) -> int:
    """Elimina una lista/progetto."""
    project = find_project(args.name_or_id, projects=get_projects(include_inbox=False), exact=True)
    if not project:
        print(f"[ERRORE] Progetto/lista '{args.name_or_id}' non trovato (serve nome esatto o ID).", file=sys.stderr)
        return 1

    request("DELETE", f"/project/{project['id']}")
    print(f"✓ Lista/progetto '{project['name']}' (ID: {project['id']}) eliminata con successo!")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    add_list = subparsers.add_parser(
        "add-list",
        help="Crea una nuova lista/progetto.",
        description="Crea una nuova lista/progetto.",
    )
    add_list.add_argument("name", help="Nome della lista/progetto.")
    add_list.add_argument("--color", help="Colore esadecimale (es. '#F18181').")
    add_list.add_argument(
        "--view-mode",
        choices=["list", "kanban", "timeline"],
        default="list",
        help="Modalità di visualizzazione.",
    )
    add_list.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    add_list.set_defaults(func=cmd_add_list)

    delete_list = subparsers.add_parser(
        "delete-list",
        help="Elimina una lista/progetto.",
        description="Elimina una lista/progetto.",
    )
    delete_list.add_argument("name_or_id", help="Nome esatto o ID della lista/progetto da eliminare.")
    delete_list.set_defaults(func=cmd_delete_list)
