#!/usr/bin/env python3
"""Client minimale per la Telegram Bot API (solo standard library, urllib)."""

import json
import os
import socket
import urllib.error
import urllib.request
from pathlib import Path

API_BASE = "https://api.telegram.org"
MAX_MESSAGE_UNITS = 3800  # sotto il limite Telegram di 4096 unità UTF-16
MAX_DOWNLOAD_BYTES = 20 * 1024 * 1024


class TelegramError(Exception):
    """Errore della Bot API con messaggio sanificato (mai token o URL)."""

    def __init__(self, message: str, transient: bool = False):
        super().__init__(message)
        self.transient = transient


def _token() -> str:
    token = os.environ.get("TG_LLM_BOT_TOKEN", "").strip()
    if not token:
        raise TelegramError("Variabile TG_LLM_BOT_TOKEN non trovata nell'ambiente.")
    return token


def _sanitize(text: str, token: str) -> str:
    """Rimuove qualunque occorrenza del token (e della sua parte segreta) dal testo."""
    if token:
        text = text.replace(token, "<TOKEN>")
        secret = token.split(":", 1)[1] if ":" in token else ""
        if secret:
            text = text.replace(secret, "<TOKEN>")
    return text


def _describe_http_error(exc: urllib.error.HTTPError, token: str) -> tuple[str, bool]:
    """Classifica un HTTPError in (messaggio, transient) senza URL né token."""
    status = exc.code
    description = ""
    try:
        body = exc.read().decode("utf-8", errors="replace")
        data = json.loads(body)
        if isinstance(data, dict):
            description = str(data.get("description") or "")
            parameters = data.get("parameters") or {}
            retry_after = (
                parameters.get("retry_after") if isinstance(parameters, dict) else None
            )
        else:
            retry_after = None
    except Exception:
        description = ""
        retry_after = None
    description = _sanitize(description, token).strip()
    detail = f": {description}" if description else ""
    if status in (401, 404):
        return f"token del bot non valido (HTTP {status}){detail}", False
    if status == 409:
        return (
            f"webhook attivo o altra istanza del bot in conflitto (HTTP 409){detail}",
            False,
        )
    if status == 429:
        wait = f" (riprova tra {retry_after} s)" if retry_after else ""
        return f"rate limit Telegram (HTTP 429){wait}{detail}", True
    if status >= 500:
        return f"Telegram non disponibile (HTTP {status}){detail}", True
    return f"richiesta Telegram rifiutata (HTTP {status}){detail}", False


def _call(method: str, payload: dict, *, timeout: float, token: str | None = None):
    """POST JSON verso <API_BASE>/bot<TOKEN>/<method>; ritorna il campo result."""
    token = token or _token()
    url = f"{API_BASE}/bot{token}/{method}"
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        message, transient = _describe_http_error(exc, token)
        raise TelegramError(message, transient=transient) from None
    except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        reason = _sanitize(str(reason), token)
        raise TelegramError(
            f"rete Telegram non raggiungibile: {reason}", transient=True
        ) from None
    try:
        data = json.loads(raw)
    except ValueError:
        raise TelegramError(
            "risposta Telegram non valida (JSON atteso).", transient=True
        ) from None
    if not isinstance(data, dict) or not data.get("ok"):
        description = (
            _sanitize(str((data or {}).get("description", "")), token)
            if isinstance(data, dict)
            else ""
        )
        raise TelegramError(
            f"Telegram ha risposto con errore: {description or 'sconosciuto'}.",
            transient=False,
        )
    return data.get("result")


def get_updates(
    offset: int, timeout: int, allowed_updates: tuple[str, ...] = ("message",)
) -> list:
    """Long polling: ritorna la lista degli update a partire da offset."""
    payload = {
        "offset": offset,
        "timeout": timeout,
        "allowed_updates": list(allowed_updates),
    }
    result = _call("getUpdates", payload, timeout=timeout + 10)
    return result if isinstance(result, list) else []


def send_message(chat_id: int, text: str) -> dict:
    """Invia un singolo messaggio di testo (testo semplice, nessuna anteprima)."""
    return _call(
        "sendMessage",
        {"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
        timeout=20,
    )


def utf16_units(text: str) -> int:
    """Lunghezza in unità UTF-16 (come la misura Telegram)."""
    return sum(2 if ord(ch) > 0xFFFF else 1 for ch in text)


def split_utf16(text: str, limit: int = MAX_MESSAGE_UNITS) -> list[str]:
    """Spezza il testo in blocchi ≤ limit unità UTF-16, preferendo newline o spazi."""
    chunks: list[str] = []
    start = 0
    total = len(text)
    while start < total:
        units = 0
        i = start
        last_break = -1
        while i < total:
            unit = 2 if ord(text[i]) > 0xFFFF else 1
            if units + unit > limit:
                break
            units += unit
            i += 1
            if text[i - 1] in ("\n", " "):
                last_break = i
        if i >= total:
            chunks.append(text[start:])
            break
        if last_break > start + (i - start) // 2:
            cut = last_break
        else:
            cut = i
        chunks.append(text[start:cut])
        start = cut
    return chunks


def send_chunked(chat_id: int, text: str) -> int:
    """Invia un testo lungo in più messaggi; ritorna il numero di blocchi inviati."""
    chunks = split_utf16(text)
    for chunk in chunks:
        send_message(chat_id, chunk)
    return len(chunks)


def get_file(file_id: str) -> str:
    """Risolve un file_id nel percorso relativo lato server."""
    result = _call("getFile", {"file_id": file_id}, timeout=20)
    file_path = (result or {}).get("file_path") if isinstance(result, dict) else None
    if not file_path:
        raise TelegramError("Telegram non ha restituito il percorso del file.")
    return str(file_path)


def download_file(
    file_path: str, destination: Path, max_bytes: int = MAX_DOWNLOAD_BYTES
) -> Path:
    """Scarica un file Telegram (file_path da getFile) in destination con permessi 0600."""
    token = _token()
    safe_name = Path(file_path).name
    if not safe_name or safe_name in (".", ".."):
        raise TelegramError("Percorso file Telegram non valido.")
    url = f"{API_BASE}/file/bot{token}/{file_path}"
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(destination.parent, 0o700)
    except OSError:
        pass
    try:
        with (
            urllib.request.urlopen(url, timeout=60) as response,
            open(destination, "wb") as out,
        ):
            os.chmod(destination, 0o600)
            total = 0
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise TelegramError(
                        f"File Telegram troppo grande (> {max_bytes // (1024 * 1024)} MB).",
                        transient=False,
                    )
                out.write(chunk)
    except TelegramError:
        destination.unlink(missing_ok=True)
        raise
    except urllib.error.HTTPError as exc:
        destination.unlink(missing_ok=True)
        message, transient = _describe_http_error(exc, token)
        raise TelegramError(message, transient=transient) from None
    except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as exc:
        destination.unlink(missing_ok=True)
        reason = _sanitize(str(getattr(exc, "reason", exc)), token)
        raise TelegramError(
            f"download Telegram fallito: {reason}", transient=True
        ) from None
    return destination
