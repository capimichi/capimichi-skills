#!/usr/bin/env python3
"""
Client per le API REST di ListenBrainz.

Usa solo la standard library (urllib) e legge il token da LISTENBRAINZ_TOKEN.
"""

import json
import os
import urllib.error
import urllib.request

API_BASE = "https://api.listenbrainz.org"
RECORDING_URL = "https://musicbrainz.org/recording/{}"


def get_token() -> str:
    """Restituisce il token utente dalle variabili d'ambiente."""
    token = os.environ.get("LISTENBRAINZ_TOKEN")
    if not token:
        raise RuntimeError(
            "Variabile LISTENBRAINZ_TOKEN non trovata nell'ambiente."
        )
    return token


def _request(method: str, path: str, payload: dict | None = None, auth: bool = True) -> dict:
    url = f"{API_BASE}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if auth:
        headers["Authorization"] = f"Token {get_token()}"

    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read().decode("utf-8")
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} su {method} {url}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Errore connessione verso {url}: {exc.reason}") from exc


def parse_track(value: str) -> dict:
    """
    Converte un valore 'mbid', 'mbid|Titolo|Artista' in una traccia JSPF.
    """
    parts = [part.strip() for part in value.split("|")]
    mbid = parts[0]
    if not mbid:
        raise RuntimeError(f"MBID non valido: '{value}'")

    track = {"identifier": RECORDING_URL.format(mbid)}
    if len(parts) > 1 and parts[1]:
        track["title"] = parts[1]
    if len(parts) > 2 and parts[2]:
        track["creator"] = parts[2]
    return track


def create_playlist(title: str, description: str, tracks: list[dict], public: bool = True) -> str:
    """Crea una playlist e restituisce il suo MBID."""
    payload = {
        "playlist": {
            "title": title,
            "annotation": description,
            "extension": {
                "https://musicbrainz.org/doc/jspf#playlist": {"public": public}
            },
            "track": tracks,
        }
    }
    result = _request("POST", "/1/playlist/create", payload)
    mbid = result.get("playlist_mbid")
    if not mbid:
        raise RuntimeError(f"Risposta inattesa da ListenBrainz: {result}")
    return mbid


def get_playlist(mbid: str) -> dict:
    """Recupera i dati di una playlist."""
    return _request("GET", f"/1/playlist/{mbid}").get("playlist", {})


def add_tracks(mbid: str, tracks: list[dict]) -> None:
    """Aggiunge tracce in coda alla playlist."""
    _request("POST", f"/1/playlist/{mbid}/item/add", {"playlist": {"track": tracks}})


def delete_tracks(mbid: str, index: int, count: int = 1) -> None:
    """Rimuove 'count' tracce a partire da 'index' (0-based)."""
    _request("POST", f"/1/playlist/{mbid}/item/delete", {"index": index, "count": count})


def delete_playlist(mbid: str) -> None:
    """Elimina l'intera playlist."""
    _request("POST", f"/1/playlist/{mbid}/delete")
