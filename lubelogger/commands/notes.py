#!/usr/bin/env python3
"""Gestione note e diario di bordo veicolo."""

import argparse
import json

from client import LubeLoggerClient


def cmd_list(args: argparse.Namespace) -> int:
    """Elenca le note salvate per il veicolo."""
    client = LubeLoggerClient()
    notes = client.get_notes(args.vehicle_id)
    if args.as_json:
        print(json.dumps(notes, indent=2, ensure_ascii=False))
        return 0

    if not notes:
        print(f"ℹ️ Nessuna nota per il veicolo {args.vehicle_id}.")
        return 0

    print(f"📝 Note veicolo {args.vehicle_id} ({len(notes)} note):")
    print("-" * 65)
    for note in notes:
        description = note.get("description") or note.get("Description", "Nota")
        body = note.get("noteText") or note.get("NoteText") or note.get("note") or note.get("Note", "")
        pinned_raw = note.get("pinned") if "pinned" in note else note.get("Pinned")
        pinned = "📌 " if str(pinned_raw).strip().lower() in ("true", "1", "yes") else ""
        print(f"\n{pinned}### {description}\n{body}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    """Aggiunge una nuova nota per il veicolo."""
    client = LubeLoggerClient()
    client.add_note(
        vehicle_id=args.vehicle_id,
        description=args.title,
        note_text=args.text,
        is_pinned=args.pin,
    )
    print(f"✅ Nota aggiunta con successo per il veicolo {args.vehicle_id}: '{args.title}'.")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("notes", help="Gestione note e diario di bordo veicolo.")
    sub = parser.add_subparsers(dest="notes_command", required=True, metavar="<comando>")

    list_parser = sub.add_parser("list", help="Elenca le note salvate per il veicolo.")
    list_parser.add_argument("--vehicle-id", type=int, required=True, help="ID del veicolo.")
    list_parser.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    list_parser.set_defaults(func=cmd_list)

    add = sub.add_parser("add", help="Aggiunge una nuova nota per il veicolo.")
    add.add_argument("--vehicle-id", type=int, required=True, help="ID del veicolo.")
    add.add_argument("--title", required=True, help="Titolo o descrizione breve.")
    add.add_argument("--text", required=True, help="Contenuto della nota (Markdown).")
    add.add_argument("--pin", action="store_true", help="Fissa la nota in cima.")
    add.set_defaults(func=cmd_add)
