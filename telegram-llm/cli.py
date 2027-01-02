#!/usr/bin/env python3
"""Telegram LLM CLI: bridge Telegram ↔ Claude Code via tmux (bot, reply, hook, status, panes)."""

import argparse
import sys

from commands import bot, hook, panes, reply, status


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="Bridge Telegram ↔ Claude Code via tmux: messaggi e vocali dal telefono a una sessione attiva.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")
    for module in (bot, reply, hook, status, panes):
        module.register(sub)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as exc:  # messaggio pulito su stderr, exit ≠ 0
        print(f"❌ {exc}", file=sys.stderr)
        sys.exit(1)
