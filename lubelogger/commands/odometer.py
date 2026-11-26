#!/usr/bin/env python3
"""Gestione chilometri / contachilometri."""

import argparse
import json
from datetime import date

from client import LubeLoggerClient


def cmd_list(args: argparse.Namespace) -> int:
    """Mostra lo storico delle letture contachilometri."""
    client = LubeLoggerClient()
    records = client.get_odometer_records(args.vehicle_id)
    if args.as_json:
        print(json.dumps(records, indent=2, ensure_ascii=False))
        return 0

    if not records:
        print(f"ℹ️ Nessun record chilometrico per il veicolo ID {args.vehicle_id}.")
        return 0

    print(f"📊 Storico chilometri veicolo {args.vehicle_id} ({len(records)} letture):")
    print("-" * 65)
    for record in records:
        record_date = record.get("date") or record.get("Date")
        km = record.get("odometer") or record.get("Odometer")
        notes = record.get("notes") or record.get("Notes", "")
        notes_str = f" - {notes}" if notes else ""
        try:
            km_val = float(km)
            print(f"• {record_date}: {km_val:,.0f} km{notes_str}")
        except (ValueError, TypeError):
            print(f"• {record_date}: {km} km{notes_str}")
    return 0


def cmd_latest(args: argparse.Namespace) -> int:
    """Recupera l'ultima lettura contachilometri registrata."""
    client = LubeLoggerClient()
    record = client.get_latest_odometer(args.vehicle_id)
    if record is None or record == "":
        print(f"ℹ️ Nessuna lettura disponibile per il veicolo {args.vehicle_id}.")
        return 0

    if isinstance(record, dict):
        record_date = record.get("date") or record.get("Date", "")
        km = record.get("odometer") or record.get("Odometer", 0)
        date_str = f" ({record_date})" if record_date else ""
    else:
        km = record
        date_str = ""

    try:
        km_val = float(km)
        print(f"📍 Ultimo chilometraggio registrato per veicolo {args.vehicle_id}: {km_val:,.0f} km{date_str}")
    except (ValueError, TypeError):
        print(f"📍 Ultimo chilometraggio registrato per veicolo {args.vehicle_id}: {km} km{date_str}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    """Registra una nuova lettura contachilometri."""
    client = LubeLoggerClient()
    client.add_odometer_record(
        vehicle_id=args.vehicle_id,
        date=args.entry_date,
        odometer=args.km,
        notes=args.notes,
    )
    print(f"✅ Registrata lettura contachilometri per veicolo {args.vehicle_id}: {args.km:,.0f} km in data {args.entry_date}.")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("odometer", help="Gestione chilometri / contachilometri.")
    sub = parser.add_subparsers(dest="odometer_command", required=True, metavar="<comando>")

    list_parser = sub.add_parser("list", help="Mostra lo storico delle letture contachilometri.")
    list_parser.add_argument("--vehicle-id", type=int, required=True, help="ID del veicolo.")
    list_parser.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    list_parser.set_defaults(func=cmd_list)

    latest = sub.add_parser("latest", help="Recupera l'ultima lettura contachilometri registrata.")
    latest.add_argument("--vehicle-id", type=int, required=True, help="ID del veicolo.")
    latest.set_defaults(func=cmd_latest)

    add = sub.add_parser("add", help="Registra una nuova lettura contachilometri.")
    add.add_argument("--vehicle-id", type=int, required=True, help="ID del veicolo.")
    add.add_argument("--km", type=float, required=True, help="Chilometri attuali.")
    add.add_argument(
        "--date",
        dest="entry_date",
        default=date.today().isoformat(),
        help="Data lettura YYYY-MM-DD (default: oggi).",
    )
    add.add_argument("--notes", default="", help="Note aggiuntive opzionali.")
    add.set_defaults(func=cmd_add)
