#!/usr/bin/env python3
"""Autenticazione OAuth per Google Tasks."""

import argparse


def cmd_auth(args: argparse.Namespace) -> int:
    """Verifica o esegue l'autenticazione OAuth."""
    import client

    client.get_service()
    print("Authentication successful! Token is valid.")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("auth", help="Verifica o esegue l'autenticazione OAuth.")
    parser.set_defaults(func=cmd_auth)
