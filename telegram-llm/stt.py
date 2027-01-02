#!/usr/bin/env python3
"""Trascrizione vocale locale con mlx_whisper (Apple MLX) e ffmpeg."""

import shutil
import subprocess
import tempfile
from pathlib import Path

from config import DEFAULT_WHISPER_MODEL, DEFAULT_WHISPER_PROMPT


class SttError(RuntimeError):
    """Trascrizione non riuscita."""


def _find_binary(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise SttError(f"Comando '{name}' non trovato nel PATH.")
    return found


def transcribe(
    audio_path: Path,
    *,
    model: str = DEFAULT_WHISPER_MODEL,
    language: str = "it",
    prompt: str = DEFAULT_WHISPER_PROMPT,
    timeout: float = 180.0,
) -> str:
    """Trascrive un file audio in testo (stringa vuota se nessun parlato)."""
    binary = _find_binary("mlx_whisper")
    if not shutil.which("ffmpeg"):
        raise SttError("Comando 'ffmpeg' non trovato nel PATH (serve a mlx_whisper).")
    audio_path = Path(audio_path)
    if not audio_path.is_file():
        raise SttError(f"File audio non trovato: {audio_path.name}")
    with tempfile.TemporaryDirectory(prefix="tg-stt-") as tmp:
        cmd = [
            binary,
            "--model",
            model,
            "--output-dir",
            tmp,
            "--output-name",
            "transcript",
            "--output-format",
            "txt",
            "--verbose",
            "False",
        ]
        if language:
            cmd += ["--language", language]
        if prompt:
            cmd += ["--initial-prompt", prompt]
        cmd.append(str(audio_path))
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise SttError(
                f"mlx_whisper ha superato il timeout di {timeout:g} s."
            ) from None
        except OSError as exc:
            raise SttError(f"Avvio di mlx_whisper fallito: {exc}") from None
        transcript = Path(tmp) / "transcript.txt"
        if proc.returncode != 0 or not transcript.is_file():
            detail = (proc.stderr or proc.stdout or "").strip().splitlines()
            tail = detail[-1] if detail else f"codice {proc.returncode}"
            raise SttError(f"mlx_whisper non ha prodotto testo ({tail[:200]}).")
        text = transcript.read_text(encoding="utf-8").strip()
        return " ".join(text.split())
