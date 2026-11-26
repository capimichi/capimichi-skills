#!/usr/bin/env python3
"""Autorizzazione OAuth per Google Search Console."""

import argparse


def cmd_auth(args: argparse.Namespace) -> int:
    """Esegue l'autorizzazione OAuth via browser per generare il token."""
    import client

    client.get_credentials(force_auth=True)
    print("Authentication successful! Token saved.")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "auth",
        help="Esegue l'autorizzazione OAuth via browser per generare il token.",
    )
    parser.set_defaults(func=cmd_auth)
