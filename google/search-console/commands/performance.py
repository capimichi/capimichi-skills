#!/usr/bin/env python3
"""Dati di rendimento della Ricerca Google."""

import argparse
import datetime
import json
import sys


def cmd_performance(args: argparse.Namespace) -> int:
    """Interroga i dati di rendimento della Ricerca Google."""
    import client

    sc_service, webmasters = client.get_services()
    site_url = client.resolve_site_url(webmasters, site_arg=args.site, target_url=args.page)

    end_date = datetime.date.today() - datetime.timedelta(days=2)
    start_date = end_date - datetime.timedelta(days=args.days)
    dim_list = [d.strip() for d in args.dimensions.split(",") if d.strip()]

    body = {
        "startDate": start_date.strftime("%Y-%m-%d"),
        "endDate": end_date.strftime("%Y-%m-%d"),
        "dimensions": dim_list,
        "rowLimit": args.limit,
    }

    if args.page:
        body["dimensionFilterGroups"] = [{
            "filters": [{
                "dimension": "page",
                "operator": "equals",
                "expression": args.page,
            }]
        }]

    try:
        res = sc_service.searchanalytics().query(siteUrl=site_url, body=body).execute()
    except Exception as err:
        print(f"API Error: {err}", file=sys.stderr)
        return 1

    rows = res.get("rows", [])
    if args.as_json:
        print(json.dumps(rows, indent=2))
        return 0

    print(f"\nSearch Performance ({start_date} to {end_date}) for {site_url}:")
    print("=" * 80)
    print(f"{'Keys':<45} | {'Clicks':>6} | {'Impr':>7} | {'CTR':>7} | {'Pos':>5}")
    print("-" * 80)

    for r in rows:
        keys_str = " / ".join(r.get("keys", []))
        if len(keys_str) > 43:
            keys_str = keys_str[:40] + "..."
        clicks = r.get("clicks", 0)
        impressions = r.get("impressions", 0)
        ctr = f"{r.get('ctr', 0) * 100:.1f}%"
        position = f"{r.get('position', 0):.1f}"
        print(f"{keys_str:<45} | {clicks:>6} | {impressions:>7} | {ctr:>7} | {position:>5}")
    print("=" * 80)
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("performance", help="Interroga i dati di rendimento della Ricerca Google.")
    parser.add_argument("--site", help="Search Console siteUrl.")
    parser.add_argument("--days", type=int, default=28, help="Numero di giorni da analizzare (default: 28).")
    parser.add_argument(
        "--dimensions", default="query",
        help="Dimensioni separate da virgola (query, page, country, device).",
    )
    parser.add_argument("--page", help="Filtra per specifico URL di pagina.")
    parser.add_argument("--limit", type=int, default=25, help="Numero massimo di righe da restituire (default: 25).")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    parser.set_defaults(func=cmd_performance)
