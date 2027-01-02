#!/usr/bin/env python3
"""Helper condivisi dai moduli di comando telegram-llm."""

import json


def print_json(data) -> None:
    """Stampa i dati in JSON grezzo (UTF-8, indentato)."""
    print(json.dumps(data, indent=2, ensure_ascii=False))
