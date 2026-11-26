#!/usr/bin/env python3
"""Riepilogo, posizioni e saldi di cassa del conto IBKR."""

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


def format_currency(val, currency="EUR"):
    if val is None or val == "":
        return "-"
    try:
        val_f = float(val)
        curr_str = f" {currency}" if currency and str(currency).lower() != "none" else ""
        return f"{val_f:,.2f}{curr_str}"
    except (ValueError, TypeError):
        return str(val)


def _get_client(args: argparse.Namespace) -> IBKRClient:
    return IBKRClient(base_url=args.gateway_url, account_id=args.account)


def cmd_summary(args: argparse.Namespace) -> int:
    """Mostra il riepilogo finanziario (NAV, Cash, PnL)."""
    client = _get_client(args)
    acc_id = client.resolve_account_id(args.account)
    summary = client.get_summary(acc_id)

    if args.as_json:
        print(json.dumps(summary, indent=2))
        return 0

    if HAS_RICH:
        table = Table(title=f"Riepilogo Portafoglio Conto [{acc_id}]")
        table.add_column("Metrica", style="bold cyan")
        table.add_column("Valore", style="white")

        keys_map = [
            ("netliquidation", "Net Liquidation Value (NAV)"),
            ("totalcashvalue", "Liquidità Totale (Cash)"),
            ("settledcash", "Liquidità Regolata (Settled Cash)"),
            ("buyingpower", "Potere d'Acquisto (Buying Power)"),
            ("grosspositionvalue", "Valore Lordo Posizioni"),
            ("stockmarketvalue", "Valore Mercato Azioni/ETF"),
            ("unrealizedpnl", "PnL Non Realizzato"),
            ("realizedpnl", "PnL Realizzato"),
            ("cushion", "Margine di Sicurezza (Cushion)"),
        ]

        for key, label in keys_map:
            item = summary.get(key)
            if item and isinstance(item, dict):
                val = item.get("amount") or item.get("value")
                curr = item.get("currency", "")
                table.add_row(label, format_currency(val, curr))
            elif key in summary:
                val = summary[key]
                table.add_row(label, format_currency(val, "") if isinstance(val, (int, float)) else str(val))

        console.print(table)
    else:
        print(f"=== Riepilogo Conto {acc_id} ===")
        for k, v in summary.items():
            if isinstance(v, dict):
                print(f"{k}: {v.get('amount') or v.get('value')} {v.get('currency', '')}")
            else:
                print(f"{k}: {v}")
    return 0


def cmd_positions(args: argparse.Namespace) -> int:
    """Elenca le posizioni aperte in portafoglio."""
    client = _get_client(args)
    acc_id = client.resolve_account_id(args.account)
    positions = client.get_positions(acc_id)

    if args.as_json:
        print(json.dumps(positions, indent=2))
        return 0

    if not positions:
        print(f"Nessuna posizione aperta sul conto {acc_id}.")
        return 0

    if HAS_RICH:
        table = Table(title=f"Posizioni Aperte Conto [{acc_id}]")
        table.add_column("Ticker", style="bold green")
        table.add_column("Descrizione", style="white")
        table.add_column("Tipo", style="magenta")
        table.add_column("Q.tà", justify="right", style="cyan")
        table.add_column("Prezzo Medio", justify="right", style="white")
        table.add_column("Prezzo Attuale", justify="right", style="white")
        table.add_column("Valore Mercato", justify="right", style="bold")
        table.add_column("PnL Non Realizzato", justify="right")

        for pos in positions:
            ticker = (
                pos.get("ticker")
                or pos.get("contractDesc")
                or pos.get("description")
                or str(pos.get("conid", "-"))
            )
            desc = pos.get("companyName") or pos.get("description") or pos.get("contractDesc", "-")
            sec_type = pos.get("secType") or pos.get("assetClass", "-")
            qty = pos.get("position", 0)
            avg_cost = pos.get("avgCost") if pos.get("avgCost") is not None else pos.get("avgPrice", 0)
            mkt_price = pos.get("marketPrice") if pos.get("marketPrice") is not None else pos.get("mktPrice", 0)
            mkt_value = pos.get("marketValue") if pos.get("marketValue") is not None else pos.get("mktValue", 0)
            unrealized_pnl = pos.get("unrealizedPnl", 0)
            curr = pos.get("currency", "EUR")

            try:
                pnl_num = float(unrealized_pnl)
                pnl_style = "green" if pnl_num >= 0 else "red"
                pnl_str = f"[{pnl_style}]{format_currency(pnl_num, curr)}[/{pnl_style}]"
            except Exception:
                pnl_str = str(unrealized_pnl)

            try:
                qty_f = float(qty)
                qty_str = f"{qty_f:.4f}".rstrip("0").rstrip(".") if "." in f"{qty_f}" else f"{qty_f:,.0f}"
            except Exception:
                qty_str = str(qty)

            table.add_row(
                ticker,
                desc[:30] + "..." if len(desc) > 30 else desc,
                sec_type,
                qty_str,
                format_currency(avg_cost, curr),
                format_currency(mkt_price, curr),
                format_currency(mkt_value, curr),
                pnl_str,
            )
        console.print(table)
    else:
        for pos in positions:
            ticker = pos.get("ticker") or pos.get("description") or pos.get("conid")
            qty = pos.get("position")
            val = pos.get("marketValue") or pos.get("mktValue")
            pnl = pos.get("unrealizedPnl")
            curr = pos.get("currency", "EUR")
            print(f"- {ticker}: Qty={qty} | Valore={val} {curr} | PnL={pnl} {curr}")
    return 0


def cmd_ledger(args: argparse.Namespace) -> int:
    """Mostra i saldi di cassa per valuta."""
    client = _get_client(args)
    acc_id = client.resolve_account_id(args.account)
    ledger = client.get_ledger(acc_id)

    if args.as_json:
        print(json.dumps(ledger, indent=2))
        return 0

    if HAS_RICH:
        table = Table(title=f"Saldi di Cassa (Ledger) Conto [{acc_id}]")
        table.add_column("Valuta", style="bold cyan")
        table.add_column("Cash Saldo", justify="right", style="white")
        table.add_column("Cash Regolato", justify="right", style="white")
        table.add_column("Valore Azioni/Asset", justify="right", style="white")
        table.add_column("Net Liquidation", justify="right", style="bold green")

        for curr, data in ledger.items():
            if isinstance(data, dict):
                cash = format_currency(data.get("cashbalance"), curr)
                settled = format_currency(data.get("settledcash"), curr)
                stocks = format_currency(data.get("stockmarketvalue"), curr)
                net_liq = format_currency(data.get("netliquidationvalue"), curr)
                table.add_row(curr, cash, settled, stocks, net_liq)
        console.print(table)
    else:
        print(json.dumps(ledger, indent=2))
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    summary = subparsers.add_parser(
        "summary",
        help="Riepilogo finanziario (NAV, Cash, PnL).",
        description="Riepilogo finanziario (NAV, Cash, PnL).",
    )
    summary.set_defaults(func=cmd_summary)

    positions = subparsers.add_parser(
        "positions",
        help="Elenco posizioni aperte in portafoglio.",
        description="Elenco posizioni aperte in portafoglio.",
    )
    positions.set_defaults(func=cmd_positions)

    ledger = subparsers.add_parser(
        "ledger",
        help="Saldi di cassa per valuta.",
        description="Saldi di cassa per valuta.",
    )
    ledger.set_defaults(func=cmd_ledger)
