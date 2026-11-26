#!/usr/bin/env python3
"""Consultazione promemoria e scadenze (revisione, bollo, tagliandi)."""

import argparse
import json

from client import LubeLoggerClient

METRIC_MAP = {"date": "Date", "odometer": "Odometer", "both": "Both"}
URGENCY_MAP = {"noturgent": "NotUrgent", "urgent": "Urgent", "veryurgent": "VeryUrgent"}


def cmd_list(args: argparse.Namespace) -> int:
    """Visualizza le scadenze e i promemoria per il veicolo."""
    client = LubeLoggerClient()
    reminders = client.get_reminders(args.vehicle_id)
    if args.as_json:
        print(json.dumps(reminders, indent=2, ensure_ascii=False))
        return 0

    if not reminders:
        print(f"ℹ️ Nessun promemoria/scadenza attivo per il veicolo {args.vehicle_id}.")
        return 0

    print(f"⏰ Promemoria e Scadenze veicolo {args.vehicle_id} ({len(reminders)}):")
    print("-" * 65)
    for reminder in reminders:
        description = reminder.get("description") or reminder.get("Description")
        urgency = reminder.get("urgency") or reminder.get("Urgency", "Normal")
        due_date = reminder.get("dueDate") or reminder.get("DueDate", "-")
        due_mileage = (
            reminder.get("dueOdometer")
            or reminder.get("DueOdometer")
            or reminder.get("dueMileage")
            or reminder.get("DueMileage", "-")
        )
        if str(due_mileage).strip() in ("", "0", "0.0"):
            due_mileage = "-"
        print(f"• [{urgency.upper()}] {description} | Scadenza: {due_date} | A km: {due_mileage}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    """Aggiunge un promemoria o una scadenza."""
    client = LubeLoggerClient()
    client.add_reminder(
        vehicle_id=args.vehicle_id,
        description=args.desc,
        metric=METRIC_MAP[args.metric],
        due_date=args.due_date,
        due_odometer=args.due_odometer,
        urgency=URGENCY_MAP[args.urgency],
        notes=args.notes,
        tags=list(args.tags) if args.tags else None,
    )
    deadline = args.due_date or (f"{args.due_odometer} km" if args.due_odometer else "-")
    print(f"✅ Promemoria aggiunto per veicolo {args.vehicle_id}: '{args.desc}' (scadenza: {deadline}).")
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    """Elimina un promemoria tramite ID."""
    client = LubeLoggerClient()
    client.delete_reminder(args.reminder_id)
    print(f"✅ Promemoria {args.reminder_id} eliminato.")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "reminders",
        help="Consultazione promemoria e scadenze (revisione, bollo, tagliandi).",
    )
    sub = parser.add_subparsers(dest="reminders_command", required=True, metavar="<comando>")

    list_parser = sub.add_parser("list", help="Visualizza le scadenze e i promemoria per il veicolo.")
    list_parser.add_argument("--vehicle-id", type=int, required=True, help="ID del veicolo.")
    list_parser.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    list_parser.set_defaults(func=cmd_list)

    add = sub.add_parser("add", help="Aggiunge un promemoria o una scadenza.")
    add.add_argument("--vehicle-id", type=int, required=True, help="ID del veicolo.")
    add.add_argument("--desc", required=True, help="Descrizione del promemoria.")
    add.add_argument(
        "--metric",
        type=str.lower,
        choices=["date", "odometer", "both"],
        default="date",
        metavar="{Date,Odometer,Both}",
        help="Tipo di scadenza (default: Date).",
    )
    add.add_argument("--due-date", default=None, help="Data di scadenza (YYYY-MM-DD o MM/DD/YYYY).")
    add.add_argument("--due-odometer", type=int, default=None, help="Chilometraggio di scadenza.")
    add.add_argument(
        "--urgency",
        type=str.lower,
        choices=["noturgent", "urgent", "veryurgent"],
        default="noturgent",
        metavar="{NotUrgent,Urgent,VeryUrgent}",
        help="Urgenza del promemoria (default: NotUrgent).",
    )
    add.add_argument("--notes", default="", help="Note aggiuntive.")
    add.add_argument("--tag", dest="tags", action="append", default=[], help="Tag (ripetibile).")
    add.set_defaults(func=cmd_add)

    delete = sub.add_parser("delete", help="Elimina un promemoria tramite ID.")
    delete.add_argument("--id", dest="reminder_id", type=int, required=True, help="ID del promemoria da eliminare.")
    delete.set_defaults(func=cmd_delete)
