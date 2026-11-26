#!/usr/bin/env python3
"""Gestione veicoli nel garage."""

import argparse
import json

from client import LubeLoggerClient


def cmd_list(args: argparse.Namespace) -> int:
    """Elenca tutti i veicoli presenti nel garage."""
    client = LubeLoggerClient()
    vehicles = client.get_vehicles()
    if args.as_json:
        print(json.dumps(vehicles, indent=2, ensure_ascii=False))
        return 0

    if not vehicles:
        print("ℹ️ Nessun veicolo presente nel garage.")
        return 0

    print(f"🚗 Veicoli registrati ({len(vehicles)}):")
    print("-" * 65)
    for vehicle in vehicles:
        vehicle_id = vehicle.get("id") or vehicle.get("Id")
        year = vehicle.get("year") or vehicle.get("Year")
        make = vehicle.get("make") or vehicle.get("Make")
        model = vehicle.get("model") or vehicle.get("Model")
        plate = vehicle.get("licensePlate") or vehicle.get("LicensePlate", "")
        print(f"[{vehicle_id}] {year} {make} {model} (Targa: {plate})")
    return 0


def cmd_info(args: argparse.Namespace) -> int:
    """Mostra informazioni dettagliate di un veicolo."""
    client = LubeLoggerClient()
    info = client.get_vehicle_info(args.vehicle_id)
    print(json.dumps(info, indent=2, ensure_ascii=False))
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    """Aggiunge un nuovo veicolo al garage."""
    client = LubeLoggerClient()
    client.add_vehicle(
        year=args.year,
        make=args.make,
        model=args.model,
        license_plate=args.plate,
        fuel_type=args.fuel,
    )
    print(f"✅ Veicolo aggiunto con successo: {args.year} {args.make} {args.model} ({args.plate})")
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    """Elimina un veicolo tramite ID."""
    client = LubeLoggerClient()
    client.delete_vehicle(args.vehicle_id)
    print(f"✅ Veicolo {args.vehicle_id} eliminato con successo.")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("vehicles", help="Gestione veicoli nel garage.")
    sub = parser.add_subparsers(dest="vehicles_command", required=True, metavar="<comando>")

    list_parser = sub.add_parser("list", help="Elenca tutti i veicoli presenti nel garage.")
    list_parser.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    list_parser.set_defaults(func=cmd_list)

    info = sub.add_parser("info", help="Mostra informazioni dettagliate di un veicolo.")
    info.add_argument("--id", dest="vehicle_id", type=int, required=True, help="ID del veicolo.")
    info.set_defaults(func=cmd_info)

    add = sub.add_parser("add", help="Aggiunge un nuovo veicolo al garage.")
    add.add_argument("--year", required=True, help="Anno di immatricolazione (es. 2021).")
    add.add_argument("--make", required=True, help="Marca (es. Audi, Fiat, BMW).")
    add.add_argument("--model", required=True, help="Modello (es. A4, Panda, Golf).")
    add.add_argument("--plate", required=True, help="Targa del veicolo.")
    add.add_argument("--fuel", default="Gasoline", help="Tipo carburante: Gasoline, Diesel, Hybrid, Electric.")
    add.set_defaults(func=cmd_add)

    delete = sub.add_parser("delete", help="Elimina un veicolo tramite ID.")
    delete.add_argument("--id", dest="vehicle_id", type=int, required=True, help="ID del veicolo da eliminare.")
    delete.set_defaults(func=cmd_delete)
