#!/usr/bin/env python3
"""
Trakt CLI - Interazione completa con Trakt.tv: profilo, ricerca, libreria, liste, scrobbling e import cronologia.
"""

import argparse
import sys

from commands import auth, discover, library, lists, media, profile, scrobble
from client import TraktError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per interagire con Trakt.tv: profilo, ricerca, film/serie, libreria, liste, scrobbling e import cronologia.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    for module in (auth, profile, discover, media, library, lists, scrobble):
        module.register(sub)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (TraktError, ValueError) as e:
        sys.exit(f"❌ {e}")
    except KeyboardInterrupt:
        sys.exit(130)
