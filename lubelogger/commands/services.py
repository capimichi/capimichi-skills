#!/usr/bin/env python3
"""Gestione tagliandi e interventi di manutenzione."""

import argparse
import json
from datetime import date

from client import LubeLoggerClient


def cmd_list(args: argparse.Namespace) -> int:
    """Elenca lo storico tagliandi e interventi."""
    client = LubeLoggerClient()
    records = client.get_service_records(args.vehicle_id)
    if args.as_json:
        print(json.dumps(records, indent=2, ensure_ascii=False))
        return 0

    if not records:
        print(f"ℹ️ Nessun intervento registrato per il veicolo {args.vehicle_id}.")
        return 0

    print(f"🔧 Storico interventi veicolo {args.vehicle_id} ({len(records)} interventi):")
    print("-" * 75)
    for record in records:
        record_date = record.get("date") or record.get("Date")
        description = record.get("description") or record.get("Description")
        cost = record.get("cost") or record.get("Cost", "0")
        try:
            cost = f"{float(cost):.2f}"
        except (TypeError, ValueError):
            pass
        km = (
            record.get("odometer")
            or record.get("Odometer")
            or record.get("mileage")
            or record.get("Mileage")
            or "-"
        )
        notes = record.get("notes") or record.get("Notes", "")
        tags = record.get("tags") or record.get("Tags") or ""
        if isinstance(tags, str):
            tags_list = tags.replace(",", " ").split()
        else:
            tags_list = list(tags)
        tags_str = f" [Tag: {', '.join(tags_list)}]" if tags_list else ""
        print(f"• {record_date} | {km} km | {description} | € {cost}{tags_str}")
        if notes:
            print(f"   Note: {notes}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    """Registra un nuovo tagliando o intervento."""
    client = LubeLoggerClient()
    client.add_service_record(
        vehicle_id=args.vehicle_id,
        date=args.entry_date,
        mileage=args.km,
        description=args.desc,
        cost=args.cost,
        notes=args.notes,
        tags=list(args.tags) if args.tags else [],
    )
    print(
        f"✅ Registrato intervento per veicolo {args.vehicle_id}: "
        f"'{args.desc}' a {args.km:,.0f} km (€ {args.cost:.2f})."
    )
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("services", help="Gestione tagliandi e interventi di manutenzione.")
    sub = parser.add_subparsers(dest="services_command", required=True, metavar="<comando>")

    list_parser = sub.add_parser("list", help="Elenca lo storico tagliandi e interventi.")
    list_parser.add_argument("--vehicle-id", type=int, required=True, help="ID del veicolo.")
    list_parser.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    list_parser.set_defaults(func=cmd_list)

    add = sub.add_parser("add", help="Registra un nuovo tagliando o intervento.")
    add.add_argument("--vehicle-id", type=int, required=True, help="ID del veicolo.")
    add.add_argument("--km", type=float, required=True, help="Chilometraggio.")
    add.add_argument("--desc", required=True, help="Descrizione intervento (es. 'Tagliando completo').")
    add.add_argument("--cost", type=float, required=True, help="Costo totale in Euro.")
    add.add_argument(
        "--date",
        dest="entry_date",
        default=date.today().isoformat(),
        help="Data intervento YYYY-MM-DD (default: oggi).",
    )
    add.add_argument("--notes", default="", help="Note aggiuntive, codici ricambi, officina.")
    add.add_argument(
        "--tag",
        dest="tags",
        action="append",
        default=[],
        help="Tag (es. --tag tagliando --tag olio).",
    )
    add.set_defaults(func=cmd_add)
