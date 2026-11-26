#!/usr/bin/env python3
"""Gestione e consultazione campagne Worldfilia tramite API ufficiale."""

import argparse
import json


def cmd_list(args: argparse.Namespace) -> int:
    """Elenca le campagne disponibili con filtri opzionali."""
    from api_client import WorldfiliaAPI

    api = WorldfiliaAPI()

    where = {"name": {"contains": args.search}} if args.search else None
    order_by = {"ranking_value": "desc"} if args.top else {"id": "desc"}

    print("=" * 70)
    print("WORLDFILIA - CAMPAGNE DISPONIBILI (OFFICIAL API)")
    print("=" * 70)
    if args.search:
        print(f"Filtro ricerca: '{args.search}'")
    print(f"Ordinamento: {'Ranking decrescente' if args.top else 'ID decrescente'} | Limite: {args.limit}")
    print("-" * 70)

    campaigns = api.get_campaigns(take=args.limit, where=where, order_by=order_by)
    if args.as_json:
        print(json.dumps(campaigns, indent=2, ensure_ascii=False))
        return 0

    if not campaigns:
        print("Nessuna campagna trovata.")
        return 0

    for campaign in campaigns:
        campaign_id = campaign.get("id")
        name = campaign.get("name")
        status = campaign.get("status")
        ranking = campaign.get("ranking_value", 0.0)
        categories = campaign.get("categories", "")
        landings = campaign.get("Landing") or []

        print(f"📦 [#{campaign_id}] {name}")
        print(f"   Stato: {status} | Ranking: {ranking:.2f} | Categorie: {categories} | Landing: {len(landings)}")
        for landing in landings[:3]:
            print(f"     - Landing #{landing.get('id')}: {landing.get('name')} -> {landing.get('url')}")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "campaigns",
        help="Gestione e consultazione campagne Worldfilia tramite API ufficiale.",
    )
    sub = parser.add_subparsers(dest="campaigns_command", required=True, metavar="<comando>")

    list_parser = sub.add_parser("list", help="Elenca le campagne disponibili con filtri opzionali.")
    list_parser.add_argument(
        "-l",
        "--limit",
        type=int,
        default=15,
        metavar="N",
        help="Numero di campagne da mostrare (default: 15).",
    )
    list_parser.add_argument("-s", "--search", type=str, default=None, help="Filtra per nome campagna.")
    list_parser.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    list_parser.add_argument("--top", action="store_true", help="Ordina per ranking decrescente.")
    list_parser.set_defaults(func=cmd_list)
