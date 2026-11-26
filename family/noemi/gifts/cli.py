#!/usr/bin/env python3
"""
CLI per sincronizzare il foglio REGALI NOEMI con Google Drive via rclone.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

REMOTE_PATH_DEFAULT = os.environ.get("GIFTS_REMOTE_PATH", "")


def default_local_path() -> Path:
    """Percorso locale di staging secondo XDG_CACHE_HOME."""
    xdg_cache = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    base = Path(xdg_cache) / "family-noemi-gifts"
    base.mkdir(parents=True, exist_ok=True)
    return base / "REGALI_NOEMI.xlsx"


def _require_remote(value: str) -> str:
    """Restituisce il percorso remoto o esce indicando la variabile mancante."""
    if not value:
        print(
            "❌ Specifica --remote oppure imposta la variabile d'ambiente GIFTS_REMOTE_PATH.",
            file=sys.stderr,
        )
        sys.exit(1)
    return value


def cmd_pull(args: argparse.Namespace) -> int:
    """Scarica il foglio REGALI NOEMI da Google Drive su file locale."""
    remote = _require_remote(args.remote)
    out_path = Path(args.output).expanduser() if args.output else default_local_path()
    print(f"📥 Scaricamento in corso da {remote} a {out_path}...")
    result = subprocess.run(
        ["rclone", "copyto", remote, str(out_path)],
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
    remote = _require_remote(args.remote)
    in_path = Path(args.input_file).expanduser() if args.input_file else default_local_path()
    if not in_path.exists():
        print(f"❌ Errore: File {in_path} non trovato.", file=sys.stderr)
        return 1

    print(f"📤 Caricamento e sovrascrittura in-place su {remote}...")
    result = subprocess.run(
        [
            "rclone", "copyto", str(in_path), remote,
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
    pull.add_argument(
        "--remote",
        default=REMOTE_PATH_DEFAULT,
        help="Percorso remoto rclone (default: variabile GIFTS_REMOTE_PATH).",
    )
    pull.add_argument(
        "-o",
        "--output",
        default=None,
        help="Percorso di salvataggio locale (default: $XDG_CACHE_HOME/family-noemi-gifts/REGALI_NOEMI.xlsx).",
    )
    pull.set_defaults(func=cmd_pull)

    push = sub.add_parser("push", help="Carica e sovrascrive il file locale modificato su Google Drive.")
    push.add_argument(
        "--remote",
        default=REMOTE_PATH_DEFAULT,
        help="Percorso remoto rclone (default: variabile GIFTS_REMOTE_PATH).",
    )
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
