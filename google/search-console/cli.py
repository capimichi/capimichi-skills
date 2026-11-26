#!/usr/bin/env python3
"""
Google Search Console CLI - Ispezione URL, sitemap e performance.
"""

import argparse
import sys

from commands import auth, inspect, performance, sites, sitemaps


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per ispezione URL, sitemap e performance su Google Search Console.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    for module in (auth, sites, inspect, sitemaps, performance):
        module.register(sub)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
