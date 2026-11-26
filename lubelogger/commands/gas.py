#!/usr/bin/env python3
"""Gestione rifornimenti carburante."""

import argparse
import json
from datetime import date

from client import LubeLoggerClient


def cmd_list(args: argparse.Namespace) -> int:
    """Elenca lo storico rifornimenti carburante."""
    client = LubeLoggerClient()
    records = client.get_gas_records(args.vehicle_id)
    if args.as_json:
        print(json.dumps(records, indent=2, ensure_ascii=False))
        return 0

    if not records:
        print(f"ℹ️ Nessun rifornimento registrato per il veicolo {args.vehicle_id}.")
        return 0

    print(f"⛽ Storico rifornimenti veicolo {args.vehicle_id} ({len(records)} rifornimenti):")
    print("-" * 75)
    for record in records:
        record_date = record.get("date") or record.get("Date")
        km = (
            record.get("odometer")
            or record.get("Odometer")
            or record.get("mileage")
            or record.get("Mileage", "-")
        )
        liters = (
            record.get("fuelConsumed")
            or record.get("FuelConsumed")
            or record.get("gallons")
            or record.get("Gallons", "-")
        )
        cost = record.get("cost") or record.get("Cost", "-")
        notes = record.get("notes") or record.get("Notes", "")
        notes_str = f" - {notes}" if notes else ""
        print(f"• {record_date} | {km} km | {liters} L | € {cost}{notes_str}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    """Registra un rifornimento di carburante."""
    client = LubeLoggerClient()
    client.add_gas_record(
        vehicle_id=args.vehicle_id,
        date=args.entry_date,
        mileage=args.km,
        gallons_or_liters=args.liters,
        cost=args.cost,
        is_filled=not args.partial,
        notes=args.notes,
    )
    print(
        f"✅ Registrato rifornimento per veicolo {args.vehicle_id}: "
        f"{args.liters} L a {args.km:,.0f} km (€ {args.cost:.2f})."
    )
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("gas", help="Gestione rifornimenti carburante.")
    sub = parser.add_subparsers(dest="gas_command", required=True, metavar="<comando>")

    list_parser = sub.add_parser("list", help="Elenca lo storico rifornimenti carburante.")
    list_parser.add_argument("--vehicle-id", type=int, required=True, help="ID del veicolo.")
    list_parser.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    list_parser.set_defaults(func=cmd_list)

    add = sub.add_parser("add", help="Registra un rifornimento di carburante.")
    add.add_argument("--vehicle-id", type=int, required=True, help="ID del veicolo.")
    add.add_argument("--km", type=float, required=True, help="Chilometraggio attuale.")
    add.add_argument("--liters", type=float, required=True, help="Quantità di carburante in litri.")
    add.add_argument("--cost", type=float, required=True, help="Costo totale del rifornimento in Euro.")
    add.add_argument(
        "--date",
        dest="entry_date",
        default=date.today().isoformat(),
        help="Data rifornimento YYYY-MM-DD (default: oggi).",
    )
    add.add_argument("--partial", action="store_true", help="Indica che non è stato fatto il pieno completo.")
    add.add_argument("--notes", default="", help="Note (distributore, prezzo/litro).")
    add.set_defaults(func=cmd_add)
