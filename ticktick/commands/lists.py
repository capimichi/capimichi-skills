#!/usr/bin/env python3
"""Elenco delle liste e dei progetti TickTick."""

import argparse
import json

from client import get_projects


def cmd_lists(args: argparse.Namespace) -> int:
    """Elenca tutte le liste e i progetti."""
    projects = get_projects()
    if args.as_json:
        print(json.dumps(projects, indent=2, ensure_ascii=False))
        return 0

    if not projects:
        print("Nessuna lista trovata su TickTick.")
        return 0

    print(f"Trovate {len(projects)} liste/progetti:")
    for p in projects:
        kind = f" [{p.get('kind', 'TASK')}]" if p.get("kind") != "TASK" else ""
        print(f"  • {p['name']} (ID: {p['id']}){kind}")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "lists",
        help="Elenca tutte le liste e i progetti.",
        description="Elenca tutte le liste e i progetti.",
    )
    parser.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    parser.set_defaults(func=cmd_lists)
