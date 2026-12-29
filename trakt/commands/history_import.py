#!/usr/bin/env python3
"""Import della cronologia da file JSON esterni (voci watched/progress) verso Trakt."""

import argparse
import json
import os
import sys

from commands._common import print_json


def _load_items(path: str, stdin_used: list) -> list:
    """Legge un file JSON (o stdin con '-') e ne restituisce l'array di voci."""
    if path == "-":
        if stdin_used:
            raise ValueError("'-' (stdin) può essere specificato una sola volta.")
        stdin_used.append(True)
        label = "stdin"
        try:
            raw = sys.stdin.read()
        except OSError as e:
            raise ValueError(f"Lettura da stdin non riuscita: {e}") from e
    else:
        label = path
        if not os.path.exists(path):
            raise ValueError(f"File non trovato: {path}")
        try:
            with open(path, encoding="utf-8-sig") as handle:
                raw = handle.read()
        except UnicodeDecodeError as e:
            raise ValueError(f"File {path} non è UTF-8 valido: {e}") from e
        except OSError as e:
            raise ValueError(f"Lettura di {path} non riuscita: {e}") from e
    try:
        data = json.loads(raw)
    except ValueError as e:
        raise ValueError(f"{label}: JSON non valido ({e}).") from e
    if not isinstance(data, list):
        raise ValueError(f"{label}: atteso un array JSON di voci, trovato {type(data).__name__}.")
    return data


def _print_summary(stats: dict, args: argparse.Namespace, result) -> None:
    print(f"📥 Voci lette: {stats['input_items']}")
    print("📦 Payload per Trakt:")
    print(f"   • Film: {stats['movies']}")
    print(f"   • Serie: {stats['shows']} ({stats['episodes']} episodi)")
    print(f"   • Sotto soglia (< {args.min_progress:g}%): {stats['skipped_below_threshold']}")
    existing = stats["skipped_existing"]
    print(f"   • Già presenti su Trakt (saltati): {existing['movies']} film, {existing['episodes']} episodi")
    print(f"   • Senza data (scartati): {stats['no_date']}")
    bad = stats["not_importable"]
    print(f"   • Non importabili: {len(bad)}")
    for entry in bad[:20]:
        print(f"       - {entry.get('id') or '?'} ({entry.get('title') or '-'}): {entry.get('reason')}")
    if len(bad) > 20:
        print(f"       … e altri {len(bad) - 20}")
    if args.dry_run:
        print("\n🔍 DRY-RUN: nessuna modifica inviata a Trakt.")
        return
    if result is None:
        print("\nℹ️  Payload vuoto: nessuna chiamata di scrittura a Trakt.")
        return
    added = result.get("added", {})
    not_found = result.get("not_found", {})
    print("\n✅ IMPORT COMPLETATO SU TRAKT:")
    print(f"   • Film aggiunti: {added.get('movies', 0)}")
    print(f"   • Episodi aggiunti: {added.get('episodes', 0)}")
    if not_found:
        print(f"   ⚠️ Non trovati su Trakt: {json.dumps(not_found, ensure_ascii=False)}")


def cmd_import(args: argparse.Namespace) -> int:
    """Importa in Trakt la cronologia presente in uno o più file JSON (o stdin '-')."""
    if not 0 <= args.min_progress <= 100:
        raise ValueError("--min-progress deve essere tra 0 e 100.")
    import models

    items: list = []
    stdin_used: list = []
    for path in args.files:
        items.extend(_load_items(path, stdin_used))

    payload, stats = models.build_history_payload(items, args.min_progress)

    def payload_counts(current: dict) -> dict:
        return {
            "movies": len(current["movies"]),
            "shows": len(current["shows"]),
            "episodes": sum(len(s["episodes"]) for show in current["shows"] for s in show["seasons"]),
        }

    if args.skip_existing:
        import client

        keys = models.history_keys(client.fetch_history_entries())
        payload, skipped = models.filter_existing(payload, keys)
        stats["skipped_existing"] = skipped
        stats.update(payload_counts(payload))

    if args.dry_run:
        if args.as_json:
            print_json({"stats": stats, "payload": payload})
        else:
            _print_summary(stats, args, None)
            print_json(payload)
        return 0

    import client

    result = client.push_history_in_chunks(payload)
    stats.update(payload_counts(payload))
    if args.as_json:
        print_json({"stats": stats, "result": result})
    else:
        _print_summary(stats, args, result)
    return 0


def register_history(hist_sub: argparse._SubParsersAction) -> None:
    """Registra `history import` sul sotto-parser history di library.py."""
    p = hist_sub.add_parser(
        "import",
        help="Importa la cronologia da file JSON (voci watched/progress, es. output della skill nuvio).",
        description="Legge uno o più file JSON (o stdin '-') con voci watched/progress e le invia a POST /sync/history.",
    )
    p.add_argument("files", nargs="+", metavar="FILE",
                   help="File JSON contenenti un array di voci; '-' per stdin.")
    p.add_argument("--min-progress", type=float, default=60.0, metavar="PCT",
                   help="Progresso minimo %% per accettare una voce progress (default: 60; le voci watched passano sempre).")
    p.add_argument("--skip-existing", action="store_true",
                   help="Salta film/episodi già presenti nella cronologia Trakt (non aggiorna le date esistenti).")
    p.add_argument("--dry-run", action="store_true",
                   help="Mostra riassunto e payload senza inviare modifiche a Trakt.")
    p.add_argument("--json", dest="as_json", action="store_true",
                   help="Output JSON: {stats, payload} in dry-run, {stats, result} nell'invio.")
    p.set_defaults(func=cmd_import)
