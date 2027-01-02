#!/usr/bin/env python3
"""Percorsi XDG, stato e lock del bridge Telegram ↔ Claude Code."""

import fcntl
import json
import os
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path


def now_ms() -> int:
    """Ora corrente in millisecondi interi (unica unità temporale interna)."""
    return time.time_ns() // 1_000_000


def _xdg(var: str, fallback: Path) -> Path:
    value = os.environ.get(var)
    return Path(value).expanduser() if value else Path.home() / fallback


def state_dir() -> Path:
    """Directory di stato: TG_LLM_STATE_DIR, altrimenti $XDG_STATE_HOME/telegram-llm."""
    custom = os.environ.get("TG_LLM_STATE_DIR")
    if custom:
        return Path(custom).expanduser()
    return _xdg("XDG_STATE_HOME", Path(".local") / "state") / "telegram-llm"


def cache_dir() -> Path:
    """Directory di cache: $XDG_CACHE_HOME/telegram-llm."""
    return _xdg("XDG_CACHE_HOME", Path(".cache")) / "telegram-llm"


def state_file() -> Path:
    return state_dir() / "state.json"


def offset_file() -> Path:
    return state_dir() / "offset.txt"


def pending_file() -> Path:
    return state_dir() / "pending.json"


def audio_dir() -> Path:
    return cache_dir() / "pending-audio"


def _ensure_dir(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(directory, 0o700)
    except OSError:
        pass


def write_private(path: Path, data: str) -> None:
    """Scrittura atomica 0600 (mkstemp + fchmod + fsync + os.replace)."""
    _ensure_dir(path.parent)
    fd, tmp = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}-", suffix=".tmp"
    )
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return None


def read_offset() -> int | None:
    raw = read_text(offset_file())
    if raw is None:
        return None
    try:
        return int(raw.strip())
    except ValueError:
        return None


def write_offset(value: int) -> None:
    write_private(offset_file(), f"{int(value)}\n")


def load_pending() -> dict | None:
    """Batch in attesa (dict con items) oppure None se assente/non valido."""
    raw = read_text(pending_file())
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        return None
    return data


def save_pending(data: dict) -> None:
    write_private(pending_file(), json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def clear_pending() -> dict | None:
    """Rimuove pending.json e gli audio scaricati; ritorna il batch rimosso."""
    data = load_pending()
    try:
        pending_file().unlink()
    except FileNotFoundError:
        pass
    if data:
        for item in data.get("items", []):
            audio = item.get("audio_path")
            if audio:
                try:
                    Path(audio).unlink()
                except OSError:
                    pass
    try:
        audio_dir().rmdir()  # rimuove solo se vuota
    except OSError:
        pass
    return data


def load_state() -> dict:
    raw = read_text(state_file())
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def save_state(state: dict) -> None:
    write_private(state_file(), json.dumps(state, ensure_ascii=False, indent=2) + "\n")


@contextmanager
def state_lock():
    """Lock esclusivo tra processi (fcntl.flock) sul file di stato."""
    directory = state_dir()
    _ensure_dir(directory)
    fd = os.open(str(directory / "state.lock"), os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def update_state(mutator) -> dict:
    """Lettura-modifica-scrittura atomica di state.json sotto lock."""
    with state_lock():
        state = load_state()
        result = mutator(state)
        save_state(state)
        return result if result is not None else state


class BotLock:
    """Lock non bloccante di istanza unica del bot."""

    def __init__(self) -> None:
        self._fd: int | None = None

    def acquire(self) -> bool:
        directory = state_dir()
        _ensure_dir(directory)
        fd = os.open(str(directory / "bot.lock"), os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return False
        self._fd = fd
        return True

    def release(self) -> None:
        if self._fd is not None:
            try:
                fcntl.flock(self._fd, fcntl.LOCK_UN)
            finally:
                os.close(self._fd)
                self._fd = None


def acquire_bot_lock() -> BotLock | None:
    """Restituisce il BotLock acquisito, oppure None se un'altra istanza lo tiene."""
    lock = BotLock()
    return lock if lock.acquire() else None
