#!/usr/bin/env python3
"""
Trakt API Client Helper.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

HEADERS = {
    "Content-Type": "application/json",
    "trakt-api-version": "2",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}

OAUTH_BASE_URL = "https://auth.trakt.tv"


def get_client_id() -> str:
    """Legge il Client ID dell'app Trakt dalle variabili d'ambiente."""
    client_id = os.environ.get("TRAKT_CLIENT_ID")
    if not client_id:
        sys.exit("❌ Variabile TRAKT_CLIENT_ID non impostata nell'ambiente.")
    return client_id


def load_trakt_config() -> dict:
    token = os.environ.get("TRAKT_ACCESS_TOKEN")
    if not token:
        sys.exit("❌ Variabile d'ambiente TRAKT_ACCESS_TOKEN non impostata.")
    return {
        "client_id": get_client_id(),
        "access_token": token,
        "refresh_token": os.environ.get("TRAKT_REFRESH_TOKEN", ""),
    }


def load_nuvio_config() -> dict:
    token = os.environ.get("NUVIO_ACCESS_TOKEN")
    if not token:
        sys.exit("❌ Variabile d'ambiente NUVIO_ACCESS_TOKEN non impostata.")
    return {
        "base_url": os.environ.get("NUVIO_BASE_URL", "https://api.nuvio.tv"),
        "access_token": token,
        "api_key": os.environ.get("NUVIO_API_KEY", ""),
    }


def _post_json(url: str, payload: dict) -> dict:
    headers = dict(HEADERS)
    headers["trakt-api-key"] = get_client_id()
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        raise RuntimeError(f"HTTP {e.code}: {body}") from e


def request_device_code() -> dict:
    """Avvia il Device Code Flow OAuth di Trakt e restituisce il codice utente."""
    return _post_json(
        f"{OAUTH_BASE_URL}/oauth/device/code",
        {"client_id": get_client_id()},
    )


def poll_device_token(device_code: str, interval: int = 5, expires_in: int = 600) -> dict:
    """Attende l'autorizzazione del Device Code Flow e restituisce i token."""
    deadline = time.monotonic() + expires_in
    while time.monotonic() < deadline:
        time.sleep(interval)
        try:
            return _post_json(
                f"{OAUTH_BASE_URL}/oauth/device/token",
                {"code": device_code, "client_id": get_client_id()},
            )
        except RuntimeError as e:
            message = str(e)
            # L'endpoint usa i codici HTTP come stato: 400 = in attesa
            if message.startswith("HTTP 400"):
                continue
            if message.startswith("HTTP 429"):
                continue
            if message.startswith("HTTP 418"):
                raise RuntimeError("Autorizzazione negata dall'utente.") from e
            if message.startswith("HTTP 410") or message.startswith("HTTP 404"):
                raise RuntimeError("Codice dispositivo scaduto: ripetere 'auth'.") from e
            raise
    raise RuntimeError("Timeout in attesa dell'autorizzazione del dispositivo.")


def refresh_trakt_tokens(refresh_token: str) -> dict:
    """Rinnova access e refresh token (il refresh token è monouso)."""
    return _post_json(
        f"{OAUTH_BASE_URL}/oauth/token",
        {
            "client_id": get_client_id(),
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
    )


def fetch_nuvio_history(since_days: int = 31) -> list:
    config = load_nuvio_config()
    base_url = config.get("base_url", "https://api.nuvio.tv").rstrip("/")
    access_token = config.get("access_token")
    api_key = config.get("api_key")

    headers = dict(HEADERS)
    headers["Authorization"] = f"Bearer {access_token}"
    if api_key:
        headers["apikey"] = api_key

    cutoff_ts = int((datetime.now().timestamp() - (since_days * 86400)) * 1000)
    url = f"{base_url}/rest/v1/watch_progress?select=*&last_watched=gte.{cutoff_ts}&order=last_watched.desc"

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        sys.stderr.write(f"❌ Errore lettura cronologia Nuvio: {e}\n")
        return []


def push_to_trakt(trakt_config: dict, payload: dict) -> dict:
    access_token = trakt_config.get("access_token")
    client_id = trakt_config.get("client_id")

    headers = {
        "Content-Type": "application/json",
        "trakt-api-version": "2",
        "trakt-api-key": client_id,
        "Authorization": f"Bearer {access_token}",
        "User-Agent": "Mozilla/5.0",
    }

    url = "https://api.trakt.tv/sync/history"
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        sys.stderr.write(f"❌ Errore Trakt HTTP {e.code}: {e.read().decode('utf-8')}\n")
        return {}
    except Exception as e:
        sys.stderr.write(f"❌ Errore Trakt: {e}\n")
        return {}
