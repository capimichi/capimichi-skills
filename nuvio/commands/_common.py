#!/usr/bin/env python3
"""Helper condivisi dai moduli di comando Nuvio: output JSON, argomenti ricorrenti."""

import json


def print_json(data) -> None:
    """Stampa i dati in JSON grezzo (UTF-8, indentato)."""
    print(json.dumps(data, indent=2, ensure_ascii=False))


def add_json(parser) -> None:
    """Aggiunge l'opzione --json (output grezzo)."""
    parser.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")


def add_profile(parser) -> None:
    """Aggiunge l'opzione --profile (profilo Nuvio 1-6)."""
    parser.add_argument("--profile", type=int, default=1, metavar="N",
                        help="Profilo Nuvio 1-6 (default: 1).")


def checked_profile(value: int) -> int:
    """Valida l'ID profilo Nuvio (1-6) e lo restituisce."""
    if value is None or not 1 <= int(value) <= 6:
        raise ValueError(f"Profilo non valido: {value} (ammessi 1-6).")
    return int(value)


def print_dry_run(payload: dict, rpc_name: str, profile_id: int, as_json: bool) -> None:
    """Stampa il payload RPC che verrebbe inviato, senza chiamate di rete."""
    body = {"function": rpc_name, "args": {"p_profile_id": profile_id, **payload}}
    if as_json:
        print_json(body)
        return
    print(f"🧪 DRY RUN: nessuna chiamata inviata (RPC {rpc_name}, profilo {profile_id})")
    print(json.dumps(body["args"], indent=2, ensure_ascii=False))


def episode_label(season, episode) -> str:
    """Etichetta SxxEyy oppure stringa vuota."""
    if season is not None and episode is not None:
        return f" S{int(season):02d}E{int(episode):02d}"
    if season is not None:
        return f" S{int(season):02d}"
    return ""
