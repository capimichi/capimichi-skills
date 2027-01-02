#!/usr/bin/env python3
"""Lettura e validazione delle variabili d'ambiente del bridge Telegram."""

import os
from dataclasses import dataclass

DEFAULT_WHISPER_MODEL = "mlx-community/whisper-large-v3-turbo"
DEFAULT_WHISPER_LANGUAGE = "it"
# Elenco secco di termini tecnici (non frasi): limita le allucinazioni di Whisper.
DEFAULT_WHISPER_PROMPT = "Claude Code, tmux, Telegram, git, commit, push, deploy, skill, nuvio, trakt, SSH, API"


class ConfigError(ValueError):
    """Variabile d'ambiente mancante o non valida."""


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ConfigError(f"Variabile {name} non trovata nell'ambiente.")
    return value


def _int(name: str, default: str | None = None, minimum: int | None = None) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        if default is None:
            raise ConfigError(f"Variabile {name} non trovata nell'ambiente.")
        raw = default
    try:
        value = int(raw)
    except ValueError:
        raise ConfigError(
            f"Variabile {name} non è un intero valido: {raw!r}."
        ) from None
    if minimum is not None and value < minimum:
        raise ConfigError(
            f"Variabile {name} deve essere ≥ {minimum} (valore: {value})."
        )
    return value


def _float(
    name: str, default: str, minimum: float, strictly_positive: bool = False
) -> float:
    raw = os.environ.get(name, "").strip() or default
    try:
        value = float(raw)
    except ValueError:
        raise ConfigError(
            f"Variabile {name} non è un numero valido: {raw!r}."
        ) from None
    if strictly_positive and value <= 0:
        raise ConfigError(f"Variabile {name} deve essere > 0 (valore: {value}).")
    if value < minimum:
        raise ConfigError(
            f"Variabile {name} deve essere ≥ {minimum} (valore: {value})."
        )
    return value


@dataclass(frozen=True)
class Config:
    bot_token: str
    allowed_user_id: int
    chat_id: int
    target_pane: str | None
    debounce_sec: float
    max_debounce_sec: float
    task_timeout_sec: float
    watch_interval_sec: float
    poll_timeout_sec: int
    whisper_model: str
    whisper_language: str
    whisper_prompt: str
    stt_timeout_sec: float

    @property
    def debounce_ms(self) -> int:
        return int(self.debounce_sec * 1000)

    @property
    def max_debounce_ms(self) -> int:
        return int(self.max_debounce_sec * 1000)

    @property
    def task_timeout_ms(self) -> int:
        return int(self.task_timeout_sec * 1000)


def validate_pane(pane: str) -> str:
    """Valida un ID pannello tmux (%N)."""
    if not pane.startswith("%") or not pane[1:].isdigit():
        raise ConfigError(f"ID pannello tmux non valido: {pane!r} (atteso formato %N).")
    return pane


def load_config() -> Config:
    """Legge e valida le variabili d'ambiente TG_LLM_*."""
    bot_token = _required("TG_LLM_BOT_TOKEN")
    allowed = _int("TG_LLM_ALLOWED_USER_ID")
    raw_chat = os.environ.get("TG_LLM_CHAT_ID", "").strip()
    chat_id = _int("TG_LLM_CHAT_ID") if raw_chat else allowed

    pane = os.environ.get("TG_LLM_TARGET_PANE", "").strip() or None
    if pane is not None:
        try:
            validate_pane(pane)
        except ConfigError:
            raise ConfigError(
                f"TG_LLM_TARGET_PANE non valido: {pane!r} (atteso formato %N)."
            ) from None

    debounce = _float("TG_LLM_DEBOUNCE_SEC", "8", minimum=0)
    max_debounce = _float("TG_LLM_MAX_DEBOUNCE_SEC", "45", minimum=0)
    if debounce > max_debounce:
        raise ConfigError(
            f"TG_LLM_DEBOUNCE_SEC ({debounce:g}) non può superare TG_LLM_MAX_DEBOUNCE_SEC ({max_debounce:g})."
        )

    return Config(
        bot_token=bot_token,
        allowed_user_id=allowed,
        chat_id=chat_id,
        target_pane=pane,
        debounce_sec=debounce,
        max_debounce_sec=max_debounce,
        task_timeout_sec=_float(
            "TG_LLM_TASK_TIMEOUT_SEC", "300", minimum=0, strictly_positive=True
        ),
        watch_interval_sec=_float(
            "TG_LLM_WATCH_INTERVAL_SEC", "3", minimum=0, strictly_positive=True
        ),
        poll_timeout_sec=_int("TG_LLM_POLL_TIMEOUT_SEC", "30", minimum=0),
        whisper_model=os.environ.get("TG_LLM_WHISPER_MODEL", "").strip()
        or DEFAULT_WHISPER_MODEL,
        whisper_language=os.environ.get(
            "TG_LLM_WHISPER_LANGUAGE", DEFAULT_WHISPER_LANGUAGE
        ).strip(),
        whisper_prompt=os.environ.get("TG_LLM_WHISPER_PROMPT", "").strip()
        or DEFAULT_WHISPER_PROMPT,
        stt_timeout_sec=_float(
            "TG_LLM_STT_TIMEOUT_SEC", "180", minimum=0, strictly_positive=True
        ),
    )
