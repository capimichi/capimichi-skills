#!/usr/bin/env python3
"""
Interactive Brokers CLI - Gestione e consultazione portafoglio (Sola lettura).
"""

import argparse
import sys

from client import IBKRAuthRequiredError, IBKRClientError, IBKRConnectionError
from commands import portfolio, system, trades


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI di consultazione portafoglio Interactive Brokers (Web API / Sola lettura).",
    )
    parser.add_argument("--gateway-url", help="URL base del Gateway CPGW (default: https://localhost:5001).")
    parser.add_argument("--account", "-a", help="ID del conto IBKR (default: primo conto o IBKR_ACCOUNT_ID).")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    for module in (system, portfolio, trades):
        module.register(sub)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (IBKRAuthRequiredError, IBKRConnectionError, IBKRClientError) as e:
        sys.exit(f"❌ {e}")
    except KeyboardInterrupt:
        sys.exit(130)
