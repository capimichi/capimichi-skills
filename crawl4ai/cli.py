#!/usr/bin/env python3
"""CLI della skill crawl4ai: lettura di una pagina come markdown."""

import argparse
import json
import sys

from client import read


def _read(args):
    data = read(args.url)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print(data["markdown"])
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="Legge una pagina web come markdown tramite Crawl4AI."
    )
    command = parser.add_subparsers(dest="command", required=True)

    read_cmd = command.add_parser("read", help="Legge una pagina come markdown con Crawl4AI")
    read_cmd.add_argument("url", help="URL da leggere")
    read_cmd.add_argument("--json", action="store_true", help="Output JSON")
    read_cmd.set_defaults(func=_read)

    args = parser.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
