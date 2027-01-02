#!/usr/bin/env python3
"""Wrapper minimale su tmux: pannelli, iniezione con bracketed paste, cattura."""

import os
import subprocess
import time
from typing import Callable


class TmuxError(RuntimeError):
    """Errore tmux (pannello inesistente, tmux non disponibile, ...)."""


def _run(args: list[str], input_text: str | None = None, timeout: float = 10) -> str:
    try:
        if input_text is None:
            proc = subprocess.run(
                ["tmux", *args], capture_output=True, text=True, timeout=timeout
            )
            stdout = proc.stdout
        else:
            proc = subprocess.run(
                ["tmux", *args],
                input=input_text,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            stdout = proc.stdout
    except FileNotFoundError:
        raise TmuxError("Comando 'tmux' non trovato nel PATH.") from None
    except subprocess.TimeoutExpired:
        raise TmuxError(f"tmux non ha risposto in {timeout:g} s.") from None
    if proc.returncode != 0:
        stderr = (proc.stderr or "").strip()
        raise TmuxError(
            stderr or f"tmux {args[0]} è uscito con codice {proc.returncode}."
        )
    return stdout


def list_panes() -> list[dict]:
    """Elenco dei pannelli tmux con id, sessione:finestra.pannello, comando e @claude_session."""
    fmt = "#{pane_id}\t#{session_name}:#{window_index}.#{pane_index}\t#{pane_current_command}\t#{@claude_session}"
    try:
        out = _run(["list-panes", "-a", "-F", fmt])
    except TmuxError as exc:
        if "no server" in str(exc).lower() or "no such file" in str(exc).lower():
            return []
        raise
    panes = []
    for line in out.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        parts += [""] * (4 - len(parts))
        panes.append(
            {
                "pane_id": parts[0],
                "target": parts[1],
                "command": parts[2],
                "claude_session": parts[3] or None,
            }
        )
    return panes


def pane_exists(pane: str) -> bool:
    """True se il pannello tmux esiste ancora."""
    try:
        _run(["display-message", "-p", "-t", pane, "#{pane_id}"])
        return True
    except TmuxError:
        return False


def pane_option(pane: str, option: str) -> str:
    """Valore di un'opzione di pannello (stringa vuota se non impostata)."""
    try:
        return _run(["display-message", "-p", "-t", pane, f"#{{{option}}}"]).strip()
    except TmuxError:
        return ""


def window_option(pane: str, option: str) -> str:
    """Valore di un'opzione di finestra vista dal pannello (stringa vuota se non impostata)."""
    try:
        return _run(["display-message", "-p", "-t", pane, f"#{{{option}}}"]).strip()
    except TmuxError:
        return ""


def claude_waiting(pane: str) -> bool:
    """True solo se @claude_waiting è esattamente '1' ('' o assente = False)."""
    return window_option(pane, "@claude_waiting") == "1"


def capture(pane: str, lines: int = 25) -> str:
    """Cattura le ultime righe del pannello con -J (niente wrapping alla larghezza)."""
    if not pane_exists(pane):
        raise TmuxError(f"Pannello {pane} non trovato.")
    return _run(["capture-pane", "-p", "-J", "-t", pane, "-S", f"-{int(lines)}"])


def pause_for(text: str) -> float:
    """Pausa prima di Enter, scalata sulla lunghezza del testo (0.5–2.0 s)."""
    return min(2.0, 0.5 + len(text) / 2000.0)


def inject(
    pane: str, text: str, before_enter: Callable[[], None] | None = None
) -> None:
    """Inietta testo con bracketed paste e invia Enter; before_enter è chiamata subito prima."""
    if not pane_exists(pane):
        raise TmuxError(f"Pannello {pane} non trovato.")
    buffer_name = f"tg-{os.getpid()}"
    try:
        _run(["load-buffer", "-b", buffer_name, "-"], input_text=text)
        _run(["paste-buffer", "-p", "-d", "-b", buffer_name, "-t", pane])
        time.sleep(pause_for(text))
        if before_enter is not None:
            before_enter()
        _run(["send-keys", "-t", pane, "Enter"])
    except TmuxError:
        # pulisce l'eventuale buffer rimasto
        try:
            _run(["delete-buffer", "-b", buffer_name])
        except TmuxError:
            pass
        raise
