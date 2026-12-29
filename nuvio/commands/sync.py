#!/usr/bin/env python3
"""Dati di sync Nuvio: export account, collezioni, home catalog, addons, plugins, cursori delta."""

import argparse
import json
import os
import sys
from pathlib import Path

from commands._common import add_profile, checked_profile, print_json
from models import sanitize_export


def cmd_export(args: argparse.Namespace) -> int:
    """Esporta il backup account (struttura sanificata dalle chiavi sensibili)."""
    import client

    raw = client.rpc("sync_export_account_backup") or {}
    data, removed = sanitize_export(raw)
    if removed:
        msg = f"⚠️ {len(removed)} chiavi sensibili rimosse dall'export: " + ", ".join(removed[:10])
        print(msg, file=sys.stderr)
    if args.out:
        out = Path(args.out).expanduser()
        fd = os.open(str(out), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        try:
            os.chmod(out, 0o600)
        except OSError:
            pass
    if args.as_json or not args.out:
        print_json(data)
        return 0
    counts = data.get("counts") or {}
    print(f"✅ Backup esportato in {out} (0600).")
    print(f"   Versione: {data.get('version')} · Formato: {data.get('format')} · Esportato: {data.get('exported_at')}")
    for key, value in counts.items():
        print(f"   {key}: {value}")
    return 0


def cmd_collections(args: argparse.Namespace) -> int:
    """Mostra le collezioni del profilo."""
    import client

    rows = client.rpc("sync_pull_collections", {"p_profile_id": checked_profile(args.profile)}) or []
    if args.as_json:
        print_json(rows)
        return 0
    if not rows:
        print("Nessuna collezione salvata.")
        return 0
    for row in rows:
        collections = row.get("collections_json") or []
        print(f"🎬 Profilo {row.get('profile_id')} · {len(collections)} collezioni · aggiornato {row.get('updated_at')}")
        for col in collections if isinstance(collections, list) else []:
            if isinstance(col, dict):
                print(f"   • {col.get('name') or col.get('id') or col}")
    return 0


def cmd_home_catalog(args: argparse.Namespace) -> int:
    """Mostra le impostazioni di home catalog del profilo."""
    import client

    rows = client.rpc("sync_pull_home_catalog_settings", {
        "p_profile_id": checked_profile(args.profile),
        "p_platform": args.platform,
    }) or []
    if args.as_json:
        print_json(rows)
        return 0
    if not rows:
        print("Nessuna impostazione home catalog salvata.")
        return 0
    for row in rows:
        print(f"🏠 Profilo {row.get('profile_id')} · piattaforma {row.get('platform')} · aggiornato {row.get('updated_at')}")
    return 0


def _addons_or_plugins(args: argparse.Namespace, table: str) -> int:
    import client

    profile = checked_profile(args.profile)
    rows = None
    try:
        rows = client.select(table, {
            "select": "*",
            "profile_id": f"eq.{profile}",
            "order": "sort_order.asc",
        })
    except client.NuvioError as e:
        print(f"⚠️ Lettura tabella {table} non riuscita ({e}); provo dall'export.", file=sys.stderr)
    if rows is None:
        export = client.rpc("sync_export_account_backup") or {}
        items = ((export.get("data") or {}).get(table)) or []
        rows = [row for row in items if row.get("profile_id") == profile]
    if args.as_json:
        print_json(rows)
        return 0
    if not rows:
        print(f"Nessun elemento in {table} per il profilo {profile}.")
        return 0
    for row in rows:
        state = "attivo" if row.get("enabled", True) else "disattivo"
        print(f"• {row.get('name') or row.get('url')} · {state} · ordine {row.get('sort_order')}")
    return 0


def cmd_addons(args: argparse.Namespace) -> int:
    """Elenca gli addons del profilo."""
    return _addons_or_plugins(args, "addons")


def cmd_plugins(args: argparse.Namespace) -> int:
    """Elenca i plugin del profilo."""
    return _addons_or_plugins(args, "plugins")


def cmd_cursors(args: argparse.Namespace) -> int:
    """Mostra i cursori delta del profilo (libreria, progresso, visti)."""
    import client

    profile = checked_profile(args.profile)
    names = (
        ("library", "sync_get_library_delta_cursor"),
        ("watch_progress", "sync_get_watch_progress_delta_cursor"),
        ("watched_items", "sync_get_watched_items_delta_cursor"),
    )
    result = {}
    for label, fn in names:
        try:
            result[label] = client.rpc(fn, {"p_profile_id": profile})
        except client.NuvioError as e:
            result[label] = {"error": str(e)}
    if args.as_json:
        print_json({"profile_id": profile, "cursors": result})
        return 0
    print(f"🧭 Cursori delta (profilo {profile}):")
    for label, value in result.items():
        print(f"   {label}: {value}")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    sync = subparsers.add_parser(
        "sync", help="Dati di sync: export account, collezioni, home catalog, addons, plugin, cursori.",
        description="Lettura dei dati di sync Nuvio (backup account e configurazioni).",
    )
    sub = sync.add_subparsers(dest="sync_command", required=True, metavar="<sottocomando>")

    p = sub.add_parser("export", help="Esporta il backup account (chiavi sensibili filtrate).")
    p.add_argument("--out", default=None, metavar="FILE",
                   help="Salva il JSON nel file (permessi 0600) invece di stamparlo.")
    p.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("collections", help="Collezioni salvate del profilo.")
    add_profile(p)
    p.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    p.set_defaults(func=cmd_collections)

    p = sub.add_parser("home-catalog", help="Impostazioni home catalog del profilo.")
    add_profile(p)
    p.add_argument("--platform", default="tv", metavar="P", help="Piattaforma (default: tv).")
    p.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    p.set_defaults(func=cmd_home_catalog)

    for name, func, help_text in (
        ("addons", cmd_addons, "Addons del profilo."),
        ("plugins", cmd_plugins, "Plugin del profilo."),
    ):
        p = sub.add_parser(name, help=help_text)
        add_profile(p)
        p.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
        p.set_defaults(func=func)

    p = sub.add_parser("cursors", help="Cursori delta del profilo (libreria, progresso, visti).")
    add_profile(p)
    p.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    p.set_defaults(func=cmd_cursors)
