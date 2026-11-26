#!/usr/bin/env python3
"""
CLI per il backup e l'archiviazione incrementale delle chat WhatsApp su Cloud Storage via rclone.
"""

import argparse
import sys
from pathlib import Path

from backup_engine import DEFAULT_REMOTE_BASE, organize_and_upload


def cmd_archive(args: argparse.Namespace) -> int:
    """Elabora una chat e la carica sul remoto rclone."""
    if not Path(args.source).exists():
        print(f"Errore: percorso non trovato: {args.source}", file=sys.stderr)
        return 2
    return organize_and_upload(
        source=args.source,
        chat_name=args.chat_name,
        remote_base=args.remote,
        dry_run=args.dry_run,
        keep_staging=args.keep_staging,
        separate_media_subfolders=not args.no_media_subfolders,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="Backup e archiviazione incrementale di chat WhatsApp su Cloud (rclone).",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    archive = sub.add_parser(
        "archive",
        help="Elabora, categorizza e carica una chat WhatsApp (.zip o cartella).",
    )
    archive.add_argument("source", help="File .zip o cartella della chat da archiviare.")
    archive.add_argument(
        "-n",
        "--name",
        dest="chat_name",
        default=None,
        help="Nome personalizzato per la cartella della chat (default: rilevato dal file).",
    )
    archive.add_argument(
        "-r",
        "--remote",
        default=DEFAULT_REMOTE_BASE,
        help="Destinazione remota rclone base (default: variabile WHATSAPP_REMOTE_BASE).",
    )
    archive.add_argument(
        "--dry-run",
        action="store_true",
        help="Simula l'operazione senza trasferire file.",
    )
    archive.add_argument(
        "--keep-staging",
        action="store_true",
        help="Mantieni i file temporanei locali per verifica.",
    )
    archive.add_argument(
        "--no-media-subfolders",
        action="store_true",
        help="Non suddividere Media in Foto/Video/Audio, inserisci tutto in Media/.",
    )
    archive.set_defaults(func=cmd_archive)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
