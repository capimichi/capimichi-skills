#!/usr/bin/env python3
"""Autenticazione OAuth con Trakt.tv: Device Code Flow e rinnovo token."""

import argparse

from commands._common import print_json


def cmd_auth(args: argparse.Namespace) -> int:
    """Avvia il Device Code Flow e stampa i nuovi token."""
    import client

    device = client.request_device_code()
    print("🔐 AUTENTICAZIONE TRAKT.TV", flush=True)
    print(f"1. Apri: {device['verification_url']}")
    print(f"2. Inserisci il codice: {device['user_code']}")
    print("3. Autorizza l'app per il tuo account Trakt.")
    print("In attesa dell'autorizzazione...", flush=True)
    tokens = client.poll_device_token(
        device["device_code"],
        interval=int(device.get("interval", 5)),
        expires_in=int(device.get("expires_in", 600)),
    )
    if args.as_json:
        print_json({
            "access_token": tokens.get("access_token"),
            "refresh_token": tokens.get("refresh_token"),
            "expires_in": tokens.get("expires_in"),
            "token_type": tokens.get("token_type"),
            "scope": tokens.get("scope"),
            "created_at": tokens.get("created_at"),
        })
        return 0
    print("\n✅ Autenticazione riuscita! Esporta le seguenti variabili d'ambiente:")
    print(f'export TRAKT_ACCESS_TOKEN="{tokens.get("access_token")}"')
    print(f'export TRAKT_REFRESH_TOKEN="{tokens.get("refresh_token")}"')
    if tokens.get("expires_in"):
        print(f"\nDurata: {tokens['expires_in']} secondi. Il refresh token è monouso.")
    return 0


def cmd_refresh(args: argparse.Namespace) -> int:
    """Rinnova access token e refresh token usando TRAKT_REFRESH_TOKEN."""
    import client

    tokens = client.refresh_trakt_tokens(client.get_refresh_token())
    if args.as_json:
        print_json({
            "access_token": tokens.get("access_token"),
            "refresh_token": tokens.get("refresh_token"),
            "expires_in": tokens.get("expires_in"),
            "token_type": tokens.get("token_type"),
            "scope": tokens.get("scope"),
            "created_at": tokens.get("created_at"),
        })
        return 0
    print("✅ Token rinnovati! Esporta i nuovi valori (il vecchio refresh token non è più valido):")
    print(f'export TRAKT_ACCESS_TOKEN="{tokens.get("access_token")}"')
    print(f'export TRAKT_REFRESH_TOKEN="{tokens.get("refresh_token")}"')
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    auth = subparsers.add_parser(
        "auth",
        help="Autenticazione OAuth con Trakt.tv tramite Device Code Flow.",
        description="Avvia il Device Code Flow OAuth di Trakt e stampa i token da esportare.",
    )
    auth.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    auth.set_defaults(func=cmd_auth)

    refresh = subparsers.add_parser(
        "refresh",
        help="Rinnova access token e refresh token Trakt.",
        description="Rinnova i token OAuth con TRAKT_REFRESH_TOKEN (il refresh token è monouso).",
    )
    refresh.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    refresh.set_defaults(func=cmd_refresh)
