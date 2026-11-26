#!/usr/bin/env python3
"""
Worldfilia CLI Entrypoint.
Suite integrata per l'automazione Worldfilia: API ufficiali (campagne, performance, link) e automazione browser (login, pixel).
"""

import argparse
import sys

from commands import campaigns, links, performance, pixel, session


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per l'automazione, consultazione API e gestione campagne di Worldfilia.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    for module in (campaigns, performance, links, pixel, session):
        module.register(sub)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
