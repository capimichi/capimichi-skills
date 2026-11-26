#!/usr/bin/env python3
"""
SoulSync CLI Entrypoint.
Gestione integrata per SoulSync: wishlist (API & export SQLite), importazione guidata MCP e consultazione log.
"""

import argparse
import sys

from commands import logs, mcp, wishlist


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per la gestione e automazione di SoulSync.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    for module in (wishlist, mcp, logs):
        module.register(sub)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
