#!/usr/bin/env python3
"""Consultazione link affiliato tracciati via API."""

import argparse
import json


def cmd_list(args: argparse.Namespace) -> int:
    """Elenca i link affiliato tracciati dell'utente."""
    from api_client import WorldfiliaAPI

    api = WorldfiliaAPI()

    print("=" * 70)
    print("WORLDFILIA - LINK AFFILIATO UTENTE (OFFICIAL API)")
    print("=" * 70)

    links = api.get_links(take=args.limit, order_by={"id": "desc"})
    if args.as_json:
        print(json.dumps(links, indent=2, ensure_ascii=False))
        return 0

    if not links:
        print("Nessun link affiliato trovato.")
        return 0

    for link in links:
        link_id = link.get("id")
        campaign = link.get("Campaign") or {}
        landing = link.get("Landing") or {}
        sub1 = link.get("subid1") or ""
        sub2 = link.get("subid2") or ""
        domains = link.get("publisher_domains") or ""

        print(
            f"🔗 [Link #{link_id}] Campagna: {campaign.get('name', 'N/D')} "
            f"(Landing: {landing.get('name', 'N/D')})"
        )
        if sub1 or sub2:
            print(f"   SubID1: '{sub1}' | SubID2: '{sub2}'")
        if domains:
            print(f"   Domini: {domains}")
        print("-" * 70)
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("links", help="Consultazione link affiliato tracciati via API.")
    sub = parser.add_subparsers(dest="links_command", required=True, metavar="<comando>")

    list_parser = sub.add_parser("list", help="Elenca i link affiliato tracciati dell'utente.")
    list_parser.add_argument(
        "-l",
        "--limit",
        type=int,
        default=15,
        metavar="N",
        help="Numero di link da mostrare (default: 15).",
    )
    list_parser.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    list_parser.set_defaults(func=cmd_list)
