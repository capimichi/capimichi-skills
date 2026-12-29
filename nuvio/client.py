#!/usr/bin/env python3
"""Client per l'API di Nuvio (backend Supabase-compatibile: Auth + PostgREST RPC)."""

import base64
import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

import paths

DEFAULT_BASE_URL = "https://api.nuvio.tv"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
EXPIRY_MARGIN_SEC = 60
CINEMETA_URL = "https://v3-cinemeta.strem.io/meta/{kind}/{id}.json"

_TITLE_CACHE: dict = {}


class NuvioError(Exception):
    """Errore restituito dall'API Nuvio o dalla configurazione."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class NuvioAuthError(NuvioError):
    """Token mancante, non valido o scaduto."""


def load_config() -> dict:
    """Legge la configurazione Nuvio dalle variabili d'ambiente."""
    api_key = os.environ.get("NUVIO_API_KEY")
    if not api_key:
        raise NuvioError("Variabile NUVIO_API_KEY non impostata nell'ambiente.")
    base_url = (os.environ.get("NUVIO_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
    return {
        "base_url": base_url,
        "api_key": api_key,
        "access_token": os.environ.get("NUVIO_ACCESS_TOKEN") or "",
        "refresh_token": os.environ.get("NUVIO_REFRESH_TOKEN") or "",
        "email": os.environ.get("NUVIO_EMAIL") or "",
    }


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def jwt_claims(token: str) -> dict:
    """Claim del payload JWT (senza verifica della firma); dict vuoto se non decodificabile."""
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        data = json.loads(base64.urlsafe_b64decode(payload).decode("utf-8"))
    except (IndexError, ValueError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def token_expired(token: str, margin: int = EXPIRY_MARGIN_SEC) -> bool:
    """True se il JWT è scaduto (con margine di clock skew). Non decodificabile -> False."""
    exp = jwt_claims(token).get("exp")
    if not isinstance(exp, (int, float)):
        return False
    return time.time() >= exp - margin


def _load_cache(base_url: str) -> dict:
    """Cache token valida solo se riferita allo stesso base_url."""
    cache = paths.load_tokens()
    if cache.get("base_url") != base_url:
        return {}
    return cache


def _error_detail(status: int, raw_body: str) -> str:
    """Estrae il messaggio leggibile dal corpo d'errore (PostgREST / GoTrue / testo)."""
    try:
        data = json.loads(raw_body)
    except (ValueError, TypeError):
        data = None
    if isinstance(data, dict):
        parts = []
        for key in ("error_description", "message", "msg", "error", "hint", "details"):
            value = data.get(key)
            if value:
                parts.append(str(value))
        if parts:
            return " - ".join(dict.fromkeys(parts))
    generic = {
        400: "richiesta non valida",
        401: "autenticazione richiesta",
        403: "permesso negato",
        404: "risorsa non trovata",
        409: "conflitto",
        429: "troppe richieste",
        500: "errore interno del server",
    }
    return raw_body.strip()[:300] or generic.get(status, "nessun dettaglio")


def _send(method: str, url: str, headers: dict, json_body=None, timeout: int = 30):
    """Esegue una richiesta HTTP e restituisce il JSON (None se corpo vuoto)."""
    data = json.dumps(json_body).encode("utf-8") if json_body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw.strip() else None
    except urllib.error.HTTPError as e:
        raw_body = e.read().decode("utf-8", "replace")
        message = f"HTTP {e.code}: {_error_detail(e.code, raw_body)}"
        if e.code in (401, 403):
            raise NuvioAuthError(message, status=e.code) from e
        raise NuvioError(message, status=e.code) from e
    except urllib.error.URLError as e:
        raise NuvioError(f"Errore di rete Nuvio: {e.reason}") from e


def _auth_headers(api_key: str, token: str | None = None) -> dict:
    headers = {
        "apikey": api_key,
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _refresh_request(base_url: str, api_key: str, refresh_token: str) -> dict:
    """Chiama POST /auth/v1/token?grant_type=refresh_token e ritorna la risposta GoTrue."""
    url = f"{base_url}/auth/v1/token?grant_type=refresh_token"
    body = {"refresh_token": refresh_token}
    data = _send("POST", url, _auth_headers(api_key), body)
    if not isinstance(data, dict) or not data.get("access_token"):
        raise NuvioError("Risposta di refresh inattesa: access_token assente.")
    return data


def _save_refreshed(cache: dict, response: dict, refresh_token: str, seed_hash: str) -> dict:
    """Aggiorna e salva la cache con i nuovi token (refresh token ruotato dal server)."""
    expires_in = response.get("expires_in")
    now = time.time()
    new_cache = {
        "base_url": cache.get("base_url") if cache else None,
        "access_token": response["access_token"],
        "refresh_token": response.get("refresh_token") or refresh_token,
        "expires_at": int(now + float(expires_in)) if expires_in else None,
        "seed_refresh_sha256": seed_hash,
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    paths.save_tokens(new_cache)
    return new_cache


def _refresh_locked(cfg: dict, cache: dict) -> dict:
    """Esegue il refresh sotto lock e salva la cache. Ritorna la cache aggiornata."""
    env_rt = cfg.get("refresh_token") or ""
    env_hash = _sha256(env_rt) if env_rt else ""
    cached_rt = cache.get("refresh_token") or ""
    cached_seed = cache.get("seed_refresh_sha256") or ""
    if env_rt and env_hash != cached_seed:
        use_rt, seed_hash = env_rt, env_hash
    elif cached_rt:
        use_rt, seed_hash = cached_rt, cached_seed or env_hash
    elif env_rt:
        use_rt, seed_hash = env_rt, env_hash
    else:
        raise NuvioAuthError(
            "Nessun refresh token disponibile: imposta NUVIO_REFRESH_TOKEN "
            "(oppure NUVIO_ACCESS_TOKEN); in alternativa esegui 'cli.py auth refresh' con la cache."
        )
    response = _refresh_request(cfg["base_url"], cfg["api_key"], use_rt)
    cache["base_url"] = cfg["base_url"]
    return _save_refreshed(cache, response, use_rt, seed_hash)


def _resolve_token(cfg: dict, force_refresh: bool = False) -> tuple[str, str]:
    """Decide quale access token usare: env valido, cache valida o refresh sotto lock."""
    env_token = cfg.get("access_token") or ""
    if not force_refresh and env_token and not token_expired(env_token):
        return env_token, "env"
    cache = _load_cache(cfg["base_url"])
    cached_token = cache.get("access_token") or ""
    if not force_refresh and cached_token and not token_expired(cached_token):
        return cached_token, "cache"
    with paths.tokens_lock():
        # Rilettura sotto lock: un altro processo può aver già ruotato i token.
        cache = _load_cache(cfg["base_url"])
        cached_token = cache.get("access_token") or ""
        if not force_refresh and cached_token and not token_expired(cached_token):
            return cached_token, "cache"
        cache = _refresh_locked(cfg, cache)
        return cache["access_token"], "refresh"


def resolve_token(cfg: dict | None = None) -> str:
    """Restituisce un access token valido (env, cache XDG o refresh)."""
    cfg = cfg or load_config()
    token, _ = _resolve_token(cfg)
    return token


def refresh_after_401(cfg: dict, failed_token: str) -> str:
    """Dopo un 401: riusa un token cache diverso e valido, altrimenti ruota il refresh token."""
    with paths.tokens_lock():
        cache = _load_cache(cfg["base_url"])
        cached_token = cache.get("access_token") or ""
        if cached_token and cached_token != failed_token and not token_expired(cached_token):
            return cached_token
        cache = _refresh_locked(cfg, cache)
        return cache["access_token"]


def auth_refresh() -> dict:
    """Forza un refresh dei token e restituisce la nuova cache."""
    cfg = load_config()
    with paths.tokens_lock():
        cache = _load_cache(cfg["base_url"])
        return _refresh_locked(cfg, cache)


def token_state() -> dict:
    """Stato non segreto del token in uso (per 'auth status'): fonte, email, scadenza.

    Non esegue refresh: se il token migliore è scaduto lo segnala come tale.
    """
    cfg = load_config()
    env_token = cfg.get("access_token") or ""
    cache_token = _load_cache(cfg["base_url"]).get("access_token") or ""
    if env_token and not token_expired(env_token):
        token, source = env_token, "env"
    elif cache_token and not token_expired(cache_token):
        token, source = cache_token, "cache"
    elif env_token:
        token, source = env_token, "env (scaduto)"
    elif cache_token:
        token, source = cache_token, "cache (scaduto)"
    else:
        token, source = "", "nessuno"
    claims = jwt_claims(token)
    exp = claims.get("exp")
    expires_at = (
        datetime.fromtimestamp(exp, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        if isinstance(exp, (int, float)) else None
    )
    cache = _load_cache(cfg["base_url"])
    return {
        "base_url": cfg["base_url"],
        "email": claims.get("email") or cfg.get("email") or None,
        "user_id": claims.get("sub"),
        "role": claims.get("role"),
        "source": source,
        "expires_at": expires_at,
        "expired": token_expired(token, margin=0),
        "refresh_token_available": bool(cfg.get("refresh_token") or cache.get("refresh_token")),
        "cache_file": str(paths.tokens_file()) if cache else None,
    }


def api(method: str, path: str, json_body=None, params: dict | None = None, auth: bool = True):
    """Chiama l'API Nuvio (path relativo a base_url). Su 401 rinnova e ritenta una volta."""
    cfg = load_config()
    url = cfg["base_url"] + path
    if params:
        query = {k: v for k, v in params.items() if v is not None}
        if query:
            url += "?" + urllib.parse.urlencode(query)
    if not auth:
        return _send(method, url, _auth_headers(cfg["api_key"]), json_body)
    token = resolve_token(cfg)
    try:
        return _send(method, url, _auth_headers(cfg["api_key"], token), json_body)
    except NuvioAuthError as e:
        if e.status != 401:
            raise
        new_token = refresh_after_401(cfg, token)
        try:
            return _send(method, url, _auth_headers(cfg["api_key"], new_token), json_body)
        except NuvioAuthError as retry_error:
            if retry_error.status == 401:
                raise NuvioAuthError(
                    f"{retry_error}. Verifica i token o esegui 'cli.py auth refresh'.",
                    status=401,
                ) from retry_error
            raise


def rpc(name: str, args: dict | None = None, auth: bool = True):
    """Chiama una funzione PostgREST: POST /rest/v1/rpc/{name} con argomenti JSON."""
    return api("POST", f"/rest/v1/rpc/{name}", json_body=args or {}, auth=auth)


def select(table: str, params: dict | None = None):
    """Legge righe da una tabella PostgREST (SELECT soggetta a RLS)."""
    return api("GET", f"/rest/v1/{table}", params=params)


def fetch_cinemeta_meta(content_type: str, content_id: str) -> dict:
    """Metadati (nome, poster, background, descrizione, generi) da Cinemeta Stremio; {} se non trovati."""
    if not content_id:
        return {}
    kind = "series" if content_type == "series" else "movie"
    key = f"{kind}:{content_id}"
    if key in _TITLE_CACHE:
        return _TITLE_CACHE[key]
    url = CINEMETA_URL.format(kind=kind, id=urllib.parse.quote(content_id, safe=""))
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    meta = {}
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        raw = data.get("meta") if isinstance(data, dict) else None
        if isinstance(raw, dict):
            meta = {k: raw.get(k) for k in (
                "name", "poster", "background", "description", "releaseInfo", "imdbRating", "genres",
            ) if raw.get(k) is not None}
    except Exception:
        meta = {}
    _TITLE_CACHE[key] = meta
    return meta


def get_title(content_type: str, content_id: str) -> str:
    """Titolo da Cinemeta; ripiega sull'ID se non disponibile."""
    meta = fetch_cinemeta_meta(content_type, content_id)
    return meta.get("name") or content_id or "Sconosciuto"
