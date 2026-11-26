#!/usr/bin/env python3
"""
TickTick CLI - Gestione Liste e Attività.
"""

import argparse
import sys

from commands import lists, projects, tasks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per la gestione di attività e liste su TickTick.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    for module in (lists, tasks, projects):
        module.register(sub)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
