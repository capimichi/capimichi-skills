#!/usr/bin/env python3
"""Consultazione e monitoraggio dei log applicativi di SoulSync."""

import argparse
import os
import subprocess


def cmd_logs(args: argparse.Namespace) -> int:
    """Mostra o segue i log applicativi sul server."""
    from client import DEFAULT_SSH_HOST, require

    host = require(args.host or DEFAULT_SSH_HOST, "SOULSYNC_SSH_HOST")
    log_path = require(os.environ.get("SOULSYNC_LOG_PATH", ""), "SOULSYNC_LOG_PATH")
    if args.errors:
        remote_cmd = f"grep -E 'ERROR|WARNING' {log_path} | tail -n {args.lines}"
    elif args.follow:
        remote_cmd = f"tail -f {log_path}"
    else:
        remote_cmd = f"tail -n {args.lines} {log_path}"

    try:
        subprocess.run(["ssh", host, remote_cmd])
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
        default=os.environ.get("SOULSYNC_SSH_HOST", ""),
        help="Host SSH del server (default: variabile SOULSYNC_SSH_HOST).",
    )
    parser.set_defaults(func=cmd_logs)
