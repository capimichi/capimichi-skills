#!/usr/bin/env python3
"""Comando `reply`: invia una risposta sintetica su Telegram e segna il turno come risposto."""

import argparse
import sys

from commands._common import print_json


def cmd_reply(args: argparse.Namespace) -> int:
    """Invia testo (o stdin con `-`) alla chat autorizzata e imposta replied=true."""
    import client
    import config
    import paths

    if len(args.text) == 1 and args.text[0] == "-":
        text = sys.stdin.read()
    else:
        text = " ".join(args.text)
    text = text.strip("\n").rstrip()
    if not text.strip():
        raise ValueError("Testo della risposta vuoto.")
    cfg = config.load_config()
    chunks = client.send_chunked(cfg.chat_id, text)
    ts = paths.now_ms()
    paths.update_state(
        lambda s: s.update(
            {"replied": True, "last_reply_at_ms": ts, "updated_at_ms": ts}
        )
    )
    if args.as_json:
        print_json(
            {"sent": True, "chat_id": cfg.chat_id, "chunks": chunks, "chars": len(text)}
        )
    else:
        print(f"✅ Inviato su Telegram ({chunks} messaggio/i, {len(text)} caratteri).")
    return 0


def register(sub) -> None:
    parser = sub.add_parser("reply", help="Invia una risposta sintetica su Telegram.")
    parser.add_argument(
        "text",
        nargs="+",
        metavar="TESTO",
        help="Testo da inviare; con `-` legge da stdin (heredoc consigliato).",
    )
    parser.add_argument(
        "--json", dest="as_json", action="store_true", help="Output in JSON."
    )
    parser.set_defaults(func=cmd_reply)
