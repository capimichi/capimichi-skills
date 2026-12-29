#!/usr/bin/env python3
"""Profili, overview e impostazioni del profilo Nuvio."""

import argparse

from commands._common import add_json, checked_profile, print_json


def cmd_profiles(args: argparse.Namespace) -> int:
    """Elenca i profili dell'account."""
    import client

    rows = client.rpc("sync_pull_profiles") or []
    if args.as_json:
        print_json(rows)
        return 0
    if not rows:
        print("Nessun profilo trovato.")
        return 0
    for row in rows:
        pin = " · PIN attivo" if row.get("pin_enabled") else ""
        print(f"• [{row.get('profile_index')}] {row.get('name', '-')} · colore {row.get('avatar_color_hex', '-')}{pin}")
    return 0


def cmd_overview(args: argparse.Namespace) -> int:
    """Mostra i conteggi di sync dell'account (per profilo)."""
    import client

    data = client.rpc("get_sync_overview") or {}
    if args.as_json:
        print_json(data)
        return 0
    print("📊 OVERVIEW SYNC NUVIO")
    profiles = data.get("profiles") or {}
    for key in ("profiles", "library_items", "watch_progress", "watched_items", "addons", "plugins"):
        value = data.get(key) or {}
        if key == "profiles":
            parts = [f"[{idx}] {info.get('name', '-')}" for idx, info in sorted(value.items())]
            print(f"   Profili: {', '.join(parts) or '-'}")
        else:
            parts = [f"profilo {idx}={count}" for idx, count in sorted(value.items())]
            print(f"   {key}: {', '.join(parts) or '-'}")
    if not profiles and not any(data.get(k) for k in ("library_items", "watch_progress", "watched_items")):
        print("   Nessun dato di sync.")
    return 0


def cmd_settings(args: argparse.Namespace) -> int:
    """Mostra il blob di impostazioni del profilo (sola lettura)."""
    import client

    rows = client.rpc("sync_pull_profile_settings_blob", {
        "p_profile_id": checked_profile(args.profile),
        "p_platform": args.platform,
    }) or []
    if args.as_json:
        print_json(rows)
        return 0
    if not rows:
        print("Nessuna impostazione salvata per questo profilo/piattaforma.")
        return 0
    for row in rows:
        print(f"⚙️ Profilo {row.get('profile_id')} ({args.platform}) · aggiornato {row.get('updated_at')}")
        print(f"   Chiavi: {', '.join(sorted((row.get('settings_json') or {}).keys())) or 'nessuna'}")
    return 0


def cmd_locks(args: argparse.Namespace) -> int:
    """Mostra lo stato dei PIN dei profili (senza segreti)."""
    import client

    rows = client.rpc("sync_pull_profile_locks") or []
    if args.as_json:
        print_json(rows)
        return 0
    for row in rows:
        state = "attivo" if row.get("pin_enabled") else "assente"
        print(f"• Profilo {row.get('profile_index')}: PIN {state}")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser("profiles", help="Elenca i profili Nuvio dell'account.")
    add_json(p)
    p.set_defaults(func=cmd_profiles)

    p = subparsers.add_parser("overview", help="Conteggi di sync per profilo (libreria, progresso, visti, addons, plugin).")
    add_json(p)
    p.set_defaults(func=cmd_overview)

    p = subparsers.add_parser("settings", help="Impostazioni salvate del profilo (sola lettura).")
    p.add_argument("--profile", type=int, default=1, metavar="N", help="Profilo Nuvio 1-6 (default: 1).")
    p.add_argument("--platform", default="tv", metavar="P", help="Piattaforma del blob (default: tv).")
    add_json(p)
    p.set_defaults(func=cmd_settings)

    p = subparsers.add_parser("locks", help="Stato dei PIN dei profili (nessun segreto).")
    add_json(p)
    p.set_defaults(func=cmd_locks)
