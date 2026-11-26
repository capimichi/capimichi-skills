#!/usr/bin/env python3
"""Estrazione report e metriche di conversione via API REST."""

import argparse
import json
from datetime import date, timedelta


def cmd_report(args: argparse.Namespace) -> int:
    """Mostra metriche di performance aggregate per un periodo."""
    from api_client import WorldfiliaAPI

    today_str = date.today().isoformat()
    yesterday_str = (date.today() - timedelta(days=1)).isoformat()

    date_from = args.from_date
    date_to = args.to_date

    if args.yesterday:
        date_from = yesterday_str
        date_to = yesterday_str
    elif args.today or (not date_from and not date_to):
        date_from = today_str
        date_to = today_str

    api = WorldfiliaAPI()
    res = api.get_performance(date_from=date_from, date_to=date_to, campaign_id=args.campaign_id)

    if args.as_json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    print("=" * 65)
    print("WORLDFILIA - PERFORMANCE & CONVERSIONI (OFFICIAL REST API)")
    print("=" * 65)
    print(f"Periodo: {date_from} -> {date_to}")
    if args.campaign_id:
        print(f"Filtro Campagna ID: #{args.campaign_id}")
    print("-" * 65)

    unique_clicks = res.get("uniqueClicks", 0)
    raw_clicks = res.get("rawClicks", 0)
    sales = res.get("sales", 0)
    leads = res.get("leads", 0)
    approved = res.get("approved", 0)
    rejected = res.get("rejected", 0)
    pending = res.get("pending", 0)
    commissions = res.get("commissions", 0.0)
    epc = res.get("epc", 0.0)
    cr = res.get("cr", 0.0)

    print(f"  • Click Unici:        {unique_clicks} (Totali: {raw_clicks})")
    print(f"  • Conversioni Totali: {sales + leads}")
    print(f"    - Approvate:        {approved}")
    print(f"    - In Attesa:        {pending}")
    print(f"    - Rifiutate:        {rejected}")
    print(f"  • Commissioni:        € {commissions:.2f}")
    print(f"  • Conversion Rate:    {cr:.2f} %")
    print(f"  • EPC:                € {epc:.3f}")
    print("=" * 65)
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "performance",
        help="Estrazione report e metriche di conversione via API REST.",
    )
    sub = parser.add_subparsers(dest="performance_command", required=True, metavar="<comando>")

    report = sub.add_parser("report", help="Mostra metriche di performance aggregate per un periodo.")
    report.add_argument("--today", action="store_true", help="Mostra le performance di oggi.")
    report.add_argument("--yesterday", action="store_true", help="Mostra le performance di ieri.")
    report.add_argument("--from-date", dest="from_date", type=str, default=None, help="Data di inizio (YYYY-MM-DD).")
    report.add_argument("--to-date", dest="to_date", type=str, default=None, help="Data di fine (YYYY-MM-DD).")
    report.add_argument("--campaign-id", dest="campaign_id", type=int, default=None, help="Filtra per ID campagna specifica.")
    report.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    report.set_defaults(func=cmd_report)
