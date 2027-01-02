#!/usr/bin/env python3
"""Comando `bot`: avvia il bridge Telegram ↔ Claude Code."""

import argparse


def cmd_bot(args: argparse.Namespace) -> int:
    """Avvia il listener Telegram sul pannello bersaglio (--pane o TG_LLM_TARGET_PANE o wizard)."""
    import bridge

    bridge.run(pane=args.pane)
    return 0


def register(sub) -> None:
    parser = sub.add_parser(
        "bot", help="Avvia il bridge Telegram sul pannello tmux bersaglio."
    )
    parser.add_argument(
        "--pane",
        metavar="%N",
        default=None,
        help="ID del pannello tmux bersaglio (default: TG_LLM_TARGET_PANE o wizard interattivo).",
    )
    parser.set_defaults(func=cmd_bot)
