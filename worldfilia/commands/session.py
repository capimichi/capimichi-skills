#!/usr/bin/env python3
"""Gestione sessione persistente e login browser Worldfilia."""

import argparse
import time


def cmd_login(args: argparse.Namespace) -> int:
    """Avvia il browser per il login manuale."""
    from login import main as run_login

    run_login()
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    """Verifica se la sessione salvata nella directory XDG è autenticata."""
    from browser import launch_worldfilia_browser

    print("Verifica sessione Worldfilia...")
    context = launch_worldfilia_browser(headless=True)
    try:
        page = context.new_page()
        page.goto(
            "https://portal.worldfilia.net/publisher",
            wait_until="domcontentloaded",
            timeout=20000,
        )
        time.sleep(2)
        if "publisher" in page.url and "login" not in page.url:
            print("🟢 Sessione attiva e autenticata nella dashboard Worldfilia.")
        else:
            print("🟡 Sessione non autenticata o scaduta. Esegui 'cli.py session login'.")
    finally:
        context.close()
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "session",
        help="Gestione sessione persistente e login browser Worldfilia.",
    )
    sub = parser.add_subparsers(dest="session_command", required=True, metavar="<comando>")

    login = sub.add_parser(
        "login",
        help="Avvia il browser per il login (con compilazione automatica credenziali/TOTP se disponibili).",
    )
    login.add_argument("--visible", action="store_true", default=True, help="Mostra il browser (default: True).")
    login.set_defaults(func=cmd_login)

    status = sub.add_parser(
        "status",
        help="Verifica se la sessione salvata nella directory XDG è autenticata.",
    )
    status.set_defaults(func=cmd_status)
