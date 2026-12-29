#!/usr/bin/env python3
"""Client per le API di Trakt.tv (v2, OAuth Device Code Flow)."""

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

API_BASE_URL = "https://api.trakt.tv"
OAUTH_BASE_URL = "https://auth.trakt.tv"
USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"


class TraktError(Exception):
    """Errore generico restituito dalle API Trakt o dalla configurazione."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class TraktAuthError(TraktError):
    """Access token mancante, non valido o scaduto."""


def get_client_id() -> str:
    """Legge il Client ID dell'app Trakt da TRAKT_CLIENT_ID."""
    client_id = os.environ.get("TRAKT_CLIENT_ID")
    if not client_id:
        raise TraktError("Variabile TRAKT_CLIENT_ID non impostata nell'ambiente.")
    return client_id


def get_access_token() -> str:
    """Legge l'access token OAuth da TRAKT_ACCESS_TOKEN."""
    token = os.environ.get("TRAKT_ACCESS_TOKEN")
    if not token:
        raise TraktError("Variabile TRAKT_ACCESS_TOKEN non impostata nell'ambiente.")
    return token


def get_refresh_token() -> str:
    """Legge il refresh token OAuth da TRAKT_REFRESH_TOKEN."""
    token = os.environ.get("TRAKT_REFRESH_TOKEN")
    if not token:
        raise TraktError("Variabile TRAKT_REFRESH_TOKEN non impostata nell'ambiente.")
    return token


def _error_message(status: int, raw_body: str) -> str:
    """Estrae un messaggio leggibile dal corpo di errore (JSON o testo)."""
    try:
        data = json.loads(raw_body)
    except (ValueError, TypeError):
        data = None
    if isinstance(data, dict):
        parts = [str(data[k]) for k in ("error", "error_description", "message") if data.get(k)]
        if parts:
            return " - ".join(parts)
    generic = {404: "risorsa non trovata (verifica l'ID)", 409: "conflitto", 420: "limite account raggiunto",
               429: "troppe richieste", 500: "errore interno Trakt"}
    return raw_body.strip()[:300] or generic.get(status, "nessun dettaglio")


def _request(method: str, url: str, headers: dict, body: dict | None = None):
    """Esegue una richiesta HTTP e restituisce (dati JSON, header risposta)."""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            raw = response.read().decode("utf-8")
            return (json.loads(raw) if raw.strip() else None), response.headers
    except urllib.error.HTTPError as e:
        raw_body = e.read().decode("utf-8", "replace")
        message = f"HTTP {e.code}: {_error_message(e.code, raw_body)}"
        if e.code in (401, 403):
            raise TraktAuthError(
                f"{message}. Access token non valido o scaduto: esegui 'cli.py refresh'.",
                status=e.code,
            ) from e
        raise TraktError(message, status=e.code) from e
    except urllib.error.URLError as e:
        raise TraktError(f"Errore di rete Trakt: {e.reason}") from e


def api(method: str, path: str, params: dict | None = None, body: dict | None = None,
        auth: bool = True, return_headers: bool = False):
    """Chiama l'API Trakt. Restituisce il JSON (e gli header se richiesto)."""
    url = API_BASE_URL + path
    if params:
        query = {k: v for k, v in params.items() if v is not None and v is not False}
        if query:
            url += "?" + urllib.parse.urlencode(query)
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "trakt-api-version": "2",
        "trakt-api-key": get_client_id(),
        "User-Agent": USER_AGENT,
    }
    if auth:
        headers["Authorization"] = f"Bearer {get_access_token()}"
    data, resp_headers = _request(method, url, headers, body)
    return (data, resp_headers) if return_headers else data


def _post_oauth(path: str, payload: dict) -> dict:
    """POST sugli endpoint OAuth (client_id nel corpo, nessun Bearer)."""
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "trakt-api-version": "2",
        "trakt-api-key": get_client_id(),
        "User-Agent": USER_AGENT,
    }
    data, _ = _request("POST", OAUTH_BASE_URL + path, headers, payload)
    return data


def request_device_code() -> dict:
    """Avvia il Device Code Flow OAuth di Trakt e restituisce il codice utente."""
    return _post_oauth("/oauth/device/code", {"client_id": get_client_id()})


def poll_device_token(device_code: str, interval: int = 5, expires_in: int = 600) -> dict:
    """Attende l'autorizzazione del Device Code Flow e restituisce i token."""
    deadline = time.monotonic() + expires_in
    while time.monotonic() < deadline:
        time.sleep(interval)
        try:
            return _post_oauth("/oauth/device/token", {"code": device_code, "client_id": get_client_id()})
        except TraktError as e:
            # L'endpoint usa i codici HTTP come stato: 400/429 = in attesa
            if e.status in (400, 429):
                continue
            if e.status == 418:
                raise TraktError("Autorizzazione negata dall'utente.") from e
            if e.status in (404, 410):
                raise TraktError("Codice dispositivo scaduto: ripetere 'auth'.") from e
            raise
    raise TraktError("Timeout in attesa dell'autorizzazione del dispositivo.")


def refresh_trakt_tokens(refresh_token: str) -> dict:
    """Rinnova access e refresh token (il refresh token è monouso)."""
    return _post_oauth("/oauth/token", {
        "client_id": get_client_id(),
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    })


def get_settings() -> dict:
    """Impostazioni dell'utente autenticato (profilo, account, limiti)."""
    return api("GET", "/users/settings")


def resolve_path_id(value: str, kind: str) -> str:
    """Converte un ID (tt…, numero, slug, tmdb:…, tvdb:…) in un ID valido nei path Trakt.

    I path Trakt accettano ID numerici Trakt, slug e IMDb grezzi (tt…), non i prefissi
    tmdb-/tvdb-: questi ultimi vengono risolti tramite /search/{id_type}/{id}.
    """
    lowered = value.strip().lower()
    for prefix in ("tmdb", "tvdb", "imdb", "trakt"):
        sep = ":" if ":" in lowered else "-"
        if lowered.startswith(prefix + sep):
            raw = value.strip().split(sep, 1)[1]
            found = api("GET", f"/search/{prefix}/{raw}", params={"type": kind}, auth=False)
            if not found:
                raise TraktError(f"ID {value} non trovato su Trakt.", status=404)
            media = found[0].get(kind) or {}
            ids = media.get("ids", {})
            resolved = ids.get("trakt") or ids.get("slug")
            if not resolved:
                raise TraktError(f"ID {value} non risolto per il tipo {kind}.", status=404)
            return str(resolved)
    return value.strip()


HISTORY_PAGE_LIMIT = 250
HISTORY_MAX_PAGES = 400


def fetch_history_entries() -> list:
    """Legge l'intera cronologia Trakt (GET /sync/history paginata con X-Pagination-Page-Count)."""
    entries: list = []
    page = 1
    page_count = None
    while page <= HISTORY_MAX_PAGES:
        chunk, headers = api("GET", "/sync/history", params={"limit": HISTORY_PAGE_LIMIT, "page": page},
                             return_headers=True)
        if page_count is None:
            raw_count = headers.get("X-Pagination-Page-Count")
            try:
                page_count = int(raw_count) if raw_count is not None else None
            except ValueError:
                page_count = None
        if not chunk:
            break
        entries.extend(chunk)
        if page_count is not None:
            if page >= page_count:
                break
        page += 1
    else:
        raise TraktError(
            f"Lettura cronologia incompleta: raggiunto il tetto di {HISTORY_MAX_PAGES} pagine; "
            "nessun dato inviato."
        )
    return entries


def push_to_trakt(payload: dict) -> dict:
    """Invia un payload di cronologia a POST /sync/history."""
    return api("POST", "/sync/history", body=payload)


def push_history_in_chunks(payload: dict, max_items: int = 250) -> dict | None:
    """Invia il payload a POST /sync/history a blocchi (film+episodi <= max_items per POST).

    Somma le risposte added/not_found dei blocchi; ritorna None se il payload è vuoto.
    Una serie spezzata su più blocchi viene ripetuta con gli episodi residui.
    """
    movies = list(payload.get("movies") or [])
    shows = list(payload.get("shows") or [])
    chunks: list[dict] = []
    current = {"movies": [], "shows": []}
    count = 0

    def flush():
        nonlocal current, count
        if current["movies"] or current["shows"]:
            chunks.append(current)
        current = {"movies": [], "shows": []}
        count = 0

    def add_episode(show_ids: dict, season_number: int, episode: dict):
        nonlocal count
        if count >= max_items:
            flush()
        same_show = next((s for s in current["shows"] if s["ids"] == show_ids), None)
        if same_show is None:
            same_show = {"ids": show_ids, "seasons": []}
            current["shows"].append(same_show)
        seasons = same_show["seasons"]
        if not seasons or seasons[-1]["number"] != season_number:
            seasons.append({"number": season_number, "episodes": []})
        seasons[-1]["episodes"].append(episode)
        count += 1

    for movie in movies:
        if count >= max_items:
            flush()
        current["movies"].append(movie)
        count += 1
    for show in shows:
        for season in show.get("seasons", []):
            for episode in season.get("episodes", []):
                add_episode(show["ids"], season["number"], episode)
    flush()
    if not chunks:
        return None

    added: dict = {}
    not_found: dict = {}
    for chunk in chunks:
        result = push_to_trakt(chunk) or {}
        for key, value in (result.get("added") or {}).items():
            added[key] = added.get(key, 0) + (value or 0)
        for key, value in (result.get("not_found") or {}).items():
            if not value:
                continue
            if isinstance(value, list):
                not_found.setdefault(key, []).extend(value)
            elif isinstance(value, dict):
                bucket = not_found.setdefault(key, {})
                for sub, items in value.items():
                    bucket.setdefault(sub, []).extend(items if isinstance(items, list) else [items])
            else:
                not_found.setdefault(key, []).append(value)
    return {"added": added, "not_found": not_found}
