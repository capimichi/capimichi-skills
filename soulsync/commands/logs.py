#!/usr/bin/env python3
"""Consultazione e monitoraggio dei log applicativi di SoulSync."""

import argparse
import subprocess

DEFAULT_SSH_HOST = "root@192.168.1.100"
DEFAULT_LOG_PATH = "/home/capimichi/docker/soulsync/logs/app.log"


def cmd_logs(args: argparse.Namespace) -> int:
    """Mostra o segue i log applicativi sul server."""
    log_path = DEFAULT_LOG_PATH
    if args.errors:
        remote_cmd = f"grep -E 'ERROR|WARNING' {log_path} | tail -n {args.lines}"
    elif args.follow:
        remote_cmd = f"tail -f {log_path}"
    else:
        remote_cmd = f"tail -n {args.lines} {log_path}"

    try:
        subprocess.run(["ssh", args.host, remote_cmd])
    except KeyboardInterrupt:
        print("\nInterrotto.")
        return 130
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "logs",
        help="Mostra o monitora i log applicativi di SoulSync sul server.",
    )
    parser.add_argument(
        "-n",
        "--lines",
        type=int,
        default=50,
        metavar="N",
        help="Numero di righe da mostrare (default: 50).",
    )
    parser.add_argument(
        "-f",
        "--follow",
        action="store_true",
        help="Segui i log in tempo reale.",
    )
    parser.add_argument(
        "--errors",
        action="store_true",
        help="Mostra solo le righe con ERROR o WARNING.",
    )
    parser.add_argument(
        "--host",
        default=DEFAULT_SSH_HOST,
        help="Host SSH del server.",
    )
    parser.set_defaults(func=cmd_logs)
