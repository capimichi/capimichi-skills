#!/usr/bin/env python3
"""Lettura dello stato della sessione Claude Code dal registro ~/.claude/sessions.

Schema interno di Claude Code, non garantito fra release: viene validato e in caso
di modifiche si solleva un errore esplicito.
"""

import json
import os
from pathlib import Path

SESSIONS_DIR = Path.home() / ".claude" / "sessions"
MIN_MS = 10**12  # un timestamp in millisecondi (non secondi, non ISO)
STATUSES = {"idle", "busy"}


class SessionSchemaError(RuntimeError):
    """Il formato di ~/.claude/sessions/<pid>.json non è quello atteso."""


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # processo di altro utente: vivo
    except OSError:
        return False
    return True


def validate_schema(data: dict, source: str = "sessions/<pid>.json") -> None:
    """Verifica i campi attesi; errore esplicito se lo schema è cambiato."""
    problems = []
    if not isinstance(data, dict):
        problems.append("oggetto JSON atteso")
    else:
        if data.get("status") not in STATUSES:
            problems.append(f"status mancante o non valido ({data.get('status')!r})")
        if not isinstance(data.get("tmux"), str) or "." not in str(data.get("tmux")):
            problems.append("tmux mancante o non valido")
        ts = data.get("statusUpdatedAt")
        if isinstance(ts, bool) or not isinstance(ts, int) or ts < MIN_MS:
            problems.append(f"statusUpdatedAt non è un intero in millisecondi ({ts!r})")
        pid = data.get("pid")
        if isinstance(pid, bool) or not isinstance(pid, int):
            problems.append("pid mancante o non valido")
    if problems:
        raise SessionSchemaError(
            f"Formato di ~/.claude/sessions non riconosciuto ({source}): "
            + "; ".join(problems)
            + ". Claude Code potrebbe aver cambiato schema: verifica la skill telegram-llm."
        )


def _pane_matches(tmux_field: str, pane: str) -> bool:
    return tmux_field.rsplit(".", 1)[-1] == pane


def find_for_pane(pane: str, sessions_dir: Path | None = None) -> dict | None:
    """Sessione Claude più recente associata al pannello tmux, oppure None."""
    directory = Path(sessions_dir) if sessions_dir is not None else SESSIONS_DIR
    candidates: list[tuple[int, float, dict]] = []
    try:
        files = sorted(directory.glob("*.json"))
    except OSError:
        return None
    for path in files:
        try:
            mtime = path.stat().st_mtime
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        tmux_field = data.get("tmux")
        if not isinstance(tmux_field, str) or not _pane_matches(tmux_field, pane):
            continue
        validate_schema(data, source=path.name)
        if not _pid_alive(data["pid"]):
            continue
        candidates.append(
            (data["statusUpdatedAt"], mtime, {**data, "_path": str(path)})
        )
    if not candidates:
        return None
    candidates.sort(key=lambda entry: (entry[0], entry[1]), reverse=True)
    return candidates[0][2]


def status_of(session: dict | None) -> str | None:
    return session.get("status") if session else None


def is_busy(session: dict | None) -> bool:
    return status_of(session) == "busy"


def is_idle(session: dict | None) -> bool:
    return status_of(session) == "idle"


def status_updated_at_ms(session: dict | None) -> int | None:
    if not session:
        return None
    ts = session.get("statusUpdatedAt")
    return ts if isinstance(ts, int) and not isinstance(ts, bool) else None
