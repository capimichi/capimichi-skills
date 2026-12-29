#!/usr/bin/env python3
"""Nuvio CLI - Account Nuvio: profili, progresso, visti, libreria e sync."""

import argparse
import sys

from commands import auth, library, profile, progress, sync, watched
from client import NuvioError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per l'account Nuvio (sync Supabase): profili, progresso, visti, libreria, export.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")
    for module in (auth, profile, progress, watched, library, sync):
        module.register(sub)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (NuvioError, ValueError) as e:
        sys.exit(f"❌ {e}")
    except KeyboardInterrupt:
        sys.exit(130)
