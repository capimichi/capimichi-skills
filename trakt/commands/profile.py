#!/usr/bin/env python3
"""Profilo e statistiche dell'utente Trakt autenticato."""

import argparse

from commands._common import print_json


def _clean_settings(settings: dict) -> dict:
    """Rimuove i campi sensibili (token account) dalle impostazioni."""
    cleaned = dict(settings)
    account = dict(cleaned.get("account") or {})
    account.pop("token", None)
    cleaned["account"] = account
    return cleaned


def cmd_me(args: argparse.Namespace) -> int:
    """Mostra profilo e impostazioni dell'utente autenticato."""
    import client

    settings = _clean_settings(client.get_settings())
    if args.as_json:
        print_json(settings)
        return 0
    user = settings.get("user", {})
    account = settings.get("account", {})
    limits = settings.get("limits", {})
    lines = [
        f"👤 {user.get('name') or user.get('username')} (@{user.get('username')})",
        f"   VIP: {'sì' if user.get('vip') else 'no'} · Iscritto: {user.get('joined_at', '-')}",
    ]
    if user.get("location"):
        lines.append(f"   Località: {user['location']}")
    if account.get("timezone"):
        lines.append(f"   Fuso orario: {account['timezone']}")
    if limits:
        wl = limits.get("watchlist", {}).get("item_count")
        lst = limits.get("list", {})
        if wl:
            lines.append(f"   Limite watchlist: {wl} elementi")
        if lst:
            lines.append(f"   Limite liste: {lst.get('count', '-')} liste, {lst.get('item_count', '-')} elementi per lista")
    print("\n".join(lines))
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    """Mostra le statistiche di visione dell'utente autenticato."""
    import client

    stats = client.api("GET", "/users/me/stats", params={"extended": "true"})
    if args.as_json:
        print_json(stats)
        return 0
    movies = stats.get("movies", {})
    shows = stats.get("shows", {})
    episodes = stats.get("episodes", {})
    ratings = stats.get("ratings", {})
    network = stats.get("network", {})
    total_minutes = stats.get("total_minutes", 0) or 0
    lines = [
        "📊 STATISTICHE TRAKT",
        f"   Tempo totale: {total_minutes // 60} ore ({total_minutes} minuti) · Riproduzioni: {stats.get('total_plays', 0)}",
        f"   Film: {movies.get('watched', 0)} visti, {movies.get('plays', 0)} visioni, {movies.get('minutes', 0)} min",
        f"   Serie: {shows.get('watched', 0)} · Episodi: {episodes.get('watched', 0)} visti, {episodes.get('plays', 0)} visioni, {episodes.get('minutes', 0)} min",
        f"   Raccolta: {movies.get('collected', 0)} film, {episodes.get('collected', 0)} episodi",
        f"   Voti: {ratings.get('total', 0)} totali",
        f"   Rete: {network.get('followers', 0)} follower, {network.get('following', 0)} seguiti, {network.get('friends', 0)} amici",
        f"   Liste: {stats.get('lists', 0)}",
    ]
    dist = ratings.get("distribution") or {}
    if dist and any(dist.values()):
        top = ", ".join(f"{k}★={v}" for k, v in sorted(dist.items(), key=lambda kv: int(kv[0]), reverse=True) if v)
        lines.append(f"   Distribuzione voti: {top}")
    print("\n".join(lines))
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    me = subparsers.add_parser(
        "me",
        help="Profilo e impostazioni dell'utente Trakt autenticato.",
        description="Mostra profilo, account e limiti dell'utente autenticato (GET /users/settings).",
    )
    me.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    me.set_defaults(func=cmd_me)

    stats = subparsers.add_parser(
        "stats",
        help="Statistiche di visione dell'utente Trakt autenticato.",
        description="Mostra statistiche di film, serie, episodi, voti e rete dell'utente autenticato.",
    )
    stats.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    stats.set_defaults(func=cmd_stats)
