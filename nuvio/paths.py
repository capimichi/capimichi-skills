#!/usr/bin/env python3
"""Percorsi XDG e cache token di Nuvio."""

import fcntl
import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path


def state_dir() -> Path:
    """Directory di stato XDG della skill (default: ~/.local/state/nuvio)."""
    xdg = os.environ.get("XDG_STATE_HOME")
    base = Path(xdg).expanduser() if xdg else Path.home() / ".local" / "state"
    return base / "nuvio"


def tokens_file() -> Path:
    """File della cache dei token."""
    return state_dir() / "tokens.json"


def lock_file() -> Path:
    """File di lock per serializzare i refresh tra processi."""
    return state_dir() / "tokens.lock"


def load_tokens() -> dict:
    """Legge la cache dei token (dict vuoto se assente o non valida)."""
    try:
        data = json.loads(tokens_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_tokens(data: dict) -> Path:
    """Scrive la cache in modo atomico: file temporaneo 0600 nella stessa dir + os.replace."""
    directory = state_dir()
    directory.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(directory, 0o700)
    except OSError:
        pass
    path = tokens_file()
    fd, tmp = tempfile.mkstemp(dir=str(directory), prefix=".tokens-", suffix=".tmp")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return path


def clear_tokens() -> bool:
    """Rimuove la cache dei token; True se esisteva."""
    try:
        tokens_file().unlink()
        return True
    except FileNotFoundError:
        return False


@contextmanager
def tokens_lock():
    """Lock esclusivo tra processi (fcntl.flock) sulla cache token."""
    directory = state_dir()
    directory.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(lock_file()), os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)
