#!/usr/bin/env python3
"""Proprietà verificate in Google Search Console."""

import argparse
import json


def cmd_sites(args: argparse.Namespace) -> int:
    """Elenca tutte le proprietà verificate in Search Console."""
    import client

    _, webmasters = client.get_services()
    sites = client.list_sites(webmasters)

    if args.as_json:
        print(json.dumps(sites, indent=2))
        return 0

    if not sites:
        print("No properties found.")
        return 0

    print(f"{'SITE URL':<45} | {'PERMISSION LEVEL'}")
    print("-" * 65)
    for s in sites:
        print(f"{s.get('siteUrl'):<45} | {s.get('permissionLevel', 'unknown')}")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("sites", help="Elenca tutte le proprietà verificate in Search Console.")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    parser.set_defaults(func=cmd_sites)
