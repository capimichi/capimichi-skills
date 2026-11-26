#!/usr/bin/env python3
"""Stato del Gateway, conti disponibili e keep-alive della sessione IBKR."""

import argparse
import json
import sys

from client import IBKRClient, IBKRConnectionError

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


def cmd_status(args: argparse.Namespace) -> int:
    """Verifica stato Gateway e autenticazione."""
    client = _get_client(args)
    try:
        status = client.check_status()
    except IBKRConnectionError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 1

    if args.as_json:
        print(json.dumps(status, indent=2))
        return 0

    authenticated = status.get("authenticated", False)
    connected = status.get("connected", False)
    server_name = status.get("serverName", "N/A")
    competing = status.get("competing", False)

    if HAS_RICH:
        table = Table(title="Stato Gateway Interactive Brokers (CPGW)")
        table.add_column("Parametro", style="bold cyan")
        table.add_column("Valore", style="white")

        table.add_row("URL Gateway", client.base_url)
        table.add_row("Connesso a IBKR", "✅ Sì" if connected else "❌ No")
        table.add_row("Autenticato", "✅ Sì" if authenticated else "⚠️ No (Login richiesto)")
        table.add_row("Server", str(server_name))
        table.add_row("Sessione Concorrente", "Sì" if competing else "No")
        console.print(table)
    else:
        print(f"Gateway URL: {client.base_url}")
        print(f"Connesso: {'Sì' if connected else 'No'}")
        print(f"Autenticato: {'Sì' if authenticated else 'No'}")
        print(f"Server: {server_name}")

    if not authenticated:
        print(f"\n👉 Per autenticarti, apri nel browser: {client.base_url}")
        print("   Accedi con username, password e conferma il push 2FA (IB Key).")
    return 0


def cmd_accounts(args: argparse.Namespace) -> int:
    """Elenca i conti IBKR."""
    client = _get_client(args)
    accounts = client.get_accounts()

    if args.as_json:
        print(json.dumps(accounts, indent=2))
        return 0

    if not accounts:
        print("Nessun conto trovato.")
        return 0

    if HAS_RICH:
        table = Table(title="Conti Interactive Brokers")
        table.add_column("Account ID", style="bold green")
        table.add_column("Tipo", style="white")
        table.add_column("Valuta Base", style="cyan")
        table.add_column("Descrizione / Alias", style="white")

        for acc in accounts:
            table.add_row(
                str(acc.get("id") or acc.get("accountId", "-")),
                str(acc.get("type", "-")),
                str(acc.get("currency", "-")),
                str(acc.get("accountVan") or acc.get("accountTitle", "-")),
            )
        console.print(table)
    else:
        for acc in accounts:
            print(f"- ID: {acc.get('id') or acc.get('accountId')} | Valuta: {acc.get('currency')} | Tipo: {acc.get('type')}")
    return 0


def cmd_tickle(args: argparse.Namespace) -> int:
    """Invia un ping keep-alive alla sessione."""
    client = _get_client(args)
    res = client.tickle()
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Ping keep-alive inviato con successo. Dettagli: {res}")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    status = subparsers.add_parser(
        "status",
        help="Verifica stato Gateway e autenticazione.",
        description="Verifica stato Gateway e autenticazione.",
    )
    status.set_defaults(func=cmd_status)

    accounts = subparsers.add_parser(
        "accounts",
        help="Elenco conti IBKR.",
        description="Elenco conti IBKR.",
    )
    accounts.set_defaults(func=cmd_accounts)

    tickle = subparsers.add_parser(
        "tickle",
        help="Keep-alive ping per mantenere viva la sessione.",
        description="Keep-alive ping per mantenere viva la sessione.",
    )
    tickle.set_defaults(func=cmd_tickle)
