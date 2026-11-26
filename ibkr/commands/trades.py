#!/usr/bin/env python3
"""Ordini eseguiti e transazioni recenti IBKR."""

import argparse
import json

from client import IBKRClient

try:
    from rich.console import Console
    from rich.table import Table
    console = Console()
    HAS_RICH = True
except ImportError:
    console = None
    HAS_RICH = False


def _get_client(args: argparse.Namespace) -> IBKRClient:
    return IBKRClient(base_url=args.gateway_url, account_id=args.account)


def cmd_trades(args: argparse.Namespace) -> int:
    """Elenca gli eseguiti e le transazioni recenti."""
    client = _get_client(args)
    trades = client.get_trades()

    if args.as_json:
        print(json.dumps(trades, indent=2))
        return 0

    if not trades:
        print("Nessun eseguito recente trovato.")
        return 0

    if HAS_RICH:
        table = Table(title="Ordini Eseguiti Recenti (Trades)")
        table.add_column("ID / Simbolo", style="bold green")
        table.add_column("Operazione", style="magenta")
        table.add_column("Quantità", justify="right", style="white")
        table.add_column("Prezzo", justify="right", style="white")
        table.add_column("Data / Ora", style="cyan")

        for tr in trades:
            sym = tr.get("symbol") or tr.get("conid", "-")
            side = tr.get("side", "-")
            qty = tr.get("size", tr.get("execution_size", "-"))
            price = tr.get("price", "-")
            time_str = tr.get("trade_time_r") or tr.get("trade_time", "-")
            table.add_row(str(sym), str(side), str(qty), str(price), str(time_str))
        console.print(table)
    else:
        for tr in trades:
            print(f"- {tr.get('symbol')} {tr.get('side')} Qty={tr.get('size')} @ {tr.get('price')} ({tr.get('trade_time')})")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    trades = subparsers.add_parser(
        "trades",
        help="Eseguiti e transazioni recenti.",
        description="Eseguiti e transazioni recenti.",
    )
    trades.set_defaults(func=cmd_trades)
