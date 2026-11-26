#!/usr/bin/env python3
"""
LubeLogger CLI - Suite di gestione veicoli e manutenzione.
"""

import argparse
import sys

from commands import gas, notes, odometer, reminders, services, vehicles


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per la gestione veicoli, tagliandi, chilometri e scadenze su LubeLogger.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    for module in (vehicles, odometer, services, gas, reminders, notes):
        module.register(sub)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (RuntimeError, ValueError) as exc:
        print(f"❌ Errore LubeLogger: {exc}", file=sys.stderr)
        sys.exit(1)
