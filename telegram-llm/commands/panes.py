#!/usr/bin/env python3
"""Comando `panes`: elenco dei pannelli tmux con eventuale sessione Claude."""

import argparse
import os

from commands._common import print_json


def cmd_panes(args: argparse.Namespace) -> int:
    """Elenca i pannelli tmux (esclude il proprio TMUX_PANE); evidenzia quelli con Claude."""
    import tmux

    own = os.environ.get("TMUX_PANE")
    panes = [p for p in tmux.list_panes() if p["pane_id"] != own]
    for pane in panes:
        pane["is_self"] = pane["pane_id"] == own
    if args.as_json:
        print_json(panes)
        return 0
    if not panes:
        print("Nessun pannello tmux disponibile.")
        return 0
    for pane in panes:
        marker = "★ Claude" if pane.get("claude_session") else "        "
        print(
            f"  {pane['pane_id']:<6} {marker}  {pane['target']:<14} {pane['command']}"
        )
    return 0


def register(sub) -> None:
    parser = sub.add_parser(
        "panes", help="Elenca i pannelli tmux disponibili come bersaglio."
    )
    parser.add_argument(
        "--json", dest="as_json", action="store_true", help="Output in JSON."
    )
    parser.set_defaults(func=cmd_panes)
