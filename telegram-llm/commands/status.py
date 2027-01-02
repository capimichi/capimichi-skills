#!/usr/bin/env python3
"""Comando `status`: stato locale del bridge (state.json, offset, batch in sospeso, sessione)."""

import argparse

from commands._common import print_json


def cmd_status(args: argparse.Namespace) -> int:
    """Mostra stato del bridge, offset, batch in attesa e stato sessione Claude del pannello."""
    import paths
    import session
    import tmux

    state = paths.load_state()
    offset = paths.read_offset()
    pending = paths.load_pending()
    pane = args.pane or state.get("pane") or None
    pane_alive = tmux.pane_exists(pane) if pane else False
    sess = None
    if pane and pane_alive:
        try:
            sess = session.find_for_pane(pane)
        except session.SessionSchemaError as exc:
            sess = {"error": str(exc)}
    info = {
        "state": state,
        "offset": offset,
        "pending": {
            "items": len(pending.get("items", [])) if pending else 0,
            "cursor": pending.get("cursor") if pending else None,
        }
        if pending
        else None,
        "pane": pane,
        "pane_alive": pane_alive,
        "session_status": sess.get("status") if sess and "status" in sess else None,
        "session_status_updated_at": sess.get("statusUpdatedAt")
        if sess and "status" in sess
        else None,
        "session_name": sess.get("name") if sess and "status" in sess else None,
        "session_error": sess.get("error") if sess else None,
        "state_file": str(paths.state_file()),
        "offset_file": str(paths.offset_file()),
        "pending_file": str(paths.pending_file()),
    }
    if args.as_json:
        print_json(info)
        return 0
    print("🤖 STATO BRIDGE TELEGRAM")
    print(
        f"   Stato: {state.get('status', '-')}  pannello: {pane or '-'} (vivo: {'sì' if pane_alive else 'no'})"
    )
    print(
        f"   Risposto (replied): {state.get('replied', '-')}  input richiesto: {state.get('needs_input', '-')}"
    )
    print(
        f"   Offset Telegram: {offset if offset is not None else 'assente (primo avvio)'}"
    )
    if pending:
        print(
            f"   Batch in sospeso: {len(pending.get('items', []))} elementi (cursor {pending.get('cursor')})"
        )
    else:
        print("   Batch in sospeso: nessuno")
    if pane and pane_alive:
        if info["session_error"]:
            print(f"   Sessione Claude: errore — {info['session_error']}")
        elif sess:
            print(
                f"   Sessione Claude: {info['session_status']} ({info['session_name'] or 'senza nome'})"
            )
        else:
            print("   Sessione Claude: non trovata per questo pannello")
    print(f"   File: {info['state_file']}")
    return 0


def register(sub) -> None:
    parser = sub.add_parser(
        "status", help="Mostra stato locale del bridge e sessione Claude del pannello."
    )
    parser.add_argument(
        "--pane",
        metavar="%N",
        default=None,
        help="Pannello da ispezionare (default: quello salvato).",
    )
    parser.add_argument(
        "--json", dest="as_json", action="store_true", help="Output in JSON."
    )
    parser.set_defaults(func=cmd_status)
