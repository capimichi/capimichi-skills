#!/usr/bin/env python3
"""Comando `hook`: registra eventi Claude Code (Stop, Notification) in state.json senza rete."""

import argparse
import json
import os
import sys


def cmd_hook(_args: argparse.Namespace) -> int:
    """Legge l'evento JSON da stdin e aggiorna i campi hook_* di state.json; esce sempre 0."""
    import paths

    try:
        raw = sys.stdin.read()
        try:
            event = json.loads(raw) if raw.strip() else {}
        except ValueError:
            event = {}
        if not isinstance(event, dict):
            event = {}
        name = event.get("hook_event_name")
        ts = paths.now_ms()
        pane = os.environ.get("TMUX_PANE") or None

        def mutate(state: dict) -> None:
            if name == "Stop":
                state["hook_stop_at_ms"] = ts
                if pane:
                    state["hook_pane"] = pane
            elif name == "Notification":
                state["hook_notify_at_ms"] = ts
                state["hook_notify_type"] = event.get("notification_type") or ""
                if pane:
                    state["hook_pane"] = pane

        if name in ("Stop", "Notification"):
            paths.update_state(mutate)
    except Exception as exc:  # l'hook non deve mai far fallire Claude Code
        print(f"⚠️ hook telegram-llm ignorato: {exc}", file=sys.stderr)
    return 0


def register(sub) -> None:
    parser = sub.add_parser(
        "hook",
        help="Hook Claude Code (Stop, Notification): aggiorna lo stato locale, senza rete.",
    )
    parser.set_defaults(func=cmd_hook)
