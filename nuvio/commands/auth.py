#!/usr/bin/env python3
"""Autenticazione Nuvio: stato token, refresh e logout della cache XDG."""

import argparse

import paths
from commands._common import add_json, print_json


def cmd_status(args: argparse.Namespace) -> int:
    """Mostra lo stato non segreto della sessione (fonte token, scadenza, email)."""
    import client

    state = client.token_state()
    if args.as_json:
        print_json(state)
        return 0
    lines = [
        "🔑 STATO AUTENTICAZIONE NUVIO",
        f"   Base URL: {state['base_url']}",
        f"   Email: {state['email'] or '-'}",
        f"   Fonte token: {state['source']}",
        f"   Scadenza: {state['expires_at'] or 'sconosciuta'}"
        + (" (scaduto: il prossimo comando eseguirà il refresh)" if state["expired"] else ""),
        f"   Refresh token disponibile: {'sì' if state['refresh_token_available'] else 'no'}",
        f"   Cache token: {state['cache_file'] or 'nessuna'}",
    ]
    print("\n".join(lines))
    return 0


def cmd_refresh(args: argparse.Namespace) -> int:
    """Forza il refresh dei token (ruota il refresh token) e salva la cache XDG."""
    import client

    cache = client.auth_refresh()
    if args.as_json:
        data = {
            "access_token": cache.get("access_token"),
            "refresh_token": cache.get("refresh_token"),
            "expires_at": cache.get("expires_at"),
            "cache_file": str(paths.tokens_file()),
        }
        print_json(data)
        return 0
    print(f"✅ Token rinnovati e salvati in {paths.tokens_file()} (permessi 0600).")
    print("   Il vecchio refresh token non è più valido: i prossimi comandi usano la cache.")
    if args.print_tokens:
        print("   Per riallineare le variabili d'ambiente:")
        print(f'   export NUVIO_ACCESS_TOKEN="{cache.get("access_token")}"')
        print(f'   export NUVIO_REFRESH_TOKEN="{cache.get("refresh_token")}"')
    return 0


def cmd_logout(args: argparse.Namespace) -> int:
    """Elimina la cache locale dei token."""
    removed = paths.clear_tokens()
    if args.as_json:
        print_json({"cache_file": str(paths.tokens_file()), "removed": removed})
        return 0
    print("✅ Cache token rimossa." if removed else "Nessuna cache token da rimuovere.")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    auth = subparsers.add_parser(
        "auth", help="Sessione Nuvio: stato, refresh dei token, logout della cache.",
        description="Gestione dei token Nuvio (variabili d'ambiente + cache XDG).",
    )
    sub = auth.add_subparsers(dest="auth_command", required=True, metavar="<sottocomando>")

    p = sub.add_parser("status", help="Mostra fonte, scadenza ed email del token in uso.")
    add_json(p)
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("refresh", help="Forza il refresh dei token e aggiorna la cache XDG.")
    p.add_argument("--print", dest="print_tokens", action="store_true",
                   help="Stampa i nuovi token da esportare nelle variabili d'ambiente.")
    add_json(p)
    p.set_defaults(func=cmd_refresh)

    p = sub.add_parser("logout", help="Elimina la cache locale dei token.")
    add_json(p)
    p.set_defaults(func=cmd_logout)
