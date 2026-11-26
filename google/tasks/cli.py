#!/usr/bin/env python3
"""
Google Tasks CLI - Gestione attività tramite l'API ufficiale Google Tasks.
"""

import argparse
import sys

from commands import auth, lists, tasks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per la gestione delle attività su Google Tasks.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    for module in (auth, lists, tasks):
        module.register(sub)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
