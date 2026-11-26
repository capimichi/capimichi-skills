#!/usr/bin/env python3
"""
CLI per sincronizzare il foglio REGALI NOEMI con Google Drive via rclone.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

REMOTE_PATH_DEFAULT = "googledrive-capimichi:PERSONALE/REGALI NOEMI"


def default_local_path() -> Path:
    """Percorso locale di staging secondo XDG_CACHE_HOME."""
    xdg_cache = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    base = Path(xdg_cache) / "family-noemi-gifts"
    base.mkdir(parents=True, exist_ok=True)
    return base / "REGALI_NOEMI.xlsx"


def cmd_pull(args: argparse.Namespace) -> int:
    """Scarica il foglio REGALI NOEMI da Google Drive su file locale."""
    out_path = Path(args.output).expanduser() if args.output else default_local_path()
    print(f"📥 Scaricamento in corso da {args.remote} a {out_path}...")
    result = subprocess.run(
        ["rclone", "copyto", args.remote, str(out_path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(f"❌ Errore durante il download: {result.stderr}", file=sys.stderr)
        return 1
    print(f"✅ File salvato temporaneamente in {out_path}")
    return 0


def cmd_push(args: argparse.Namespace) -> int:
    """Carica e sovrascrive il file locale modificato su Google Drive."""
    in_path = Path(args.input_file).expanduser() if args.input_file else default_local_path()
    if not in_path.exists():
        print(f"❌ Errore: File {in_path} non trovato.", file=sys.stderr)
        return 1

    print(f"📤 Caricamento e sovrascrittura in-place su {args.remote}...")
    result = subprocess.run(
        [
            "rclone", "copyto", str(in_path), args.remote,
            "--drive-import-formats", "xlsx",
            "--drive-allow-import-name-change",
            "-v",
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(f"❌ Errore durante il caricamento: {result.stderr}", file=sys.stderr)
        return 1
    print("✅ Aggiornamento completato con successo (ID e link preservati)!")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="Gestione e sincronizzazione del foglio Regali Noemi su Google Drive.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    pull = sub.add_parser("pull", help="Scarica il foglio REGALI NOEMI da Google Drive in locale.")
    pull.add_argument("--remote", default=REMOTE_PATH_DEFAULT, help="Percorso remoto rclone.")
    pull.add_argument(
        "-o",
        "--output",
        default=None,
        help="Percorso di salvataggio locale (default: $XDG_CACHE_HOME/family-noemi-gifts/REGALI_NOEMI.xlsx).",
    )
    pull.set_defaults(func=cmd_pull)

    push = sub.add_parser("push", help="Carica e sovrascrive il file locale modificato su Google Drive.")
    push.add_argument("--remote", default=REMOTE_PATH_DEFAULT, help="Percorso remoto rclone.")
    push.add_argument(
        "-i",
        "--input",
        dest="input_file",
        default=None,
        help="Percorso del file locale da caricare (default: $XDG_CACHE_HOME/family-noemi-gifts/REGALI_NOEMI.xlsx).",
    )
    push.set_defaults(func=cmd_push)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
