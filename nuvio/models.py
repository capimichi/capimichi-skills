#!/usr/bin/env python3
"""Trasformazione dei dati Nuvio: normalizzazione, parsing, payload e report."""

import time
from datetime import datetime

CSV_FIELDS = (
    "id", "title", "type", "season", "episode",
    "last_watched", "progress_percent", "is_completed",
)

SENSITIVE_KEY_PARTS = (
    "token", "credential", "secret", "password", "pin_hash", "session", "refresh",
)


def normalize_content_type(value) -> str:
    """Normalizza i tipi contenuto Nuvio: tv/show -> series, film -> movie."""
    text = (value or "").strip().lower()
    if text in ("tv", "show", "series"):
        return "series"
    if text in ("film", "movie"):
        return "movie"
    return text or "unknown"


def format_progress_key(content_id: str, season=None, episode=None) -> str:
    """Chiave di progresso come la calcola il server: content_id_s{season}e{episode} o content_id."""
    if season is not None and episode is not None:
        return f"{content_id}_s{season}e{episode}"
    return content_id


def from_ms(value) -> str:
    """Timestamp in millisecondi -> data/ora locale leggibile."""
    try:
        return datetime.fromtimestamp(float(value) / 1000).strftime("%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError, OSError, OverflowError):
        return str(value)


def to_ms(value) -> int:
    """Converte ISO 8601 o epoch (secondi o millisecondi) in millisecondi."""
    if isinstance(value, (int, float)):
        number = float(value)
        return int(number * 1000) if number < 1e11 else int(number)
    text = str(value).strip()
    if not text:
        raise ValueError("Data vuota.")
    try:
        number = float(text)
    except ValueError:
        number = None
    if number is not None:
        return int(number * 1000) if number < 1e11 else int(number)
    iso = text[:-1] + "+00:00" if text.endswith("Z") else text
    try:
        dt = datetime.fromisoformat(iso)
    except ValueError as e:
        raise ValueError(
            f"Data non valida: {value!r} (usa ISO 8601, es. 2026-12-01 o 2026-12-01T20:30:00)."
        ) from e
    return int(dt.timestamp() * 1000)


def parse_progress_item(raw: dict, title=None) -> dict:
    """Riga watch_progress -> elemento leggibile (percentuale, stato, date)."""
    cid = raw.get("content_id", "")
    ctype = normalize_content_type(raw.get("content_type"))
    season = raw.get("season")
    episode = raw.get("episode")
    pos = raw.get("position") or 0
    dur = raw.get("duration") or 0
    ts = raw.get("last_watched") or 0
    pct = round((pos / dur) * 100, 1) if dur > 0 else 0.0
    return {
        "id": cid,
        "title": title or raw.get("title") or cid,
        "type": ctype,
        "season": season,
        "episode": episode,
        "last_watched": from_ms(ts) if ts else "N/A",
        "timestamp_ms": ts,
        "progress_percent": pct,
        "position_sec": round(pos / 1000) if pos else 0,
        "duration_sec": round(dur / 1000) if dur else 0,
        "is_completed": pct >= 85.0,
    }


def parse_watched_item(raw: dict) -> dict:
    """Riga watched_items -> elemento leggibile."""
    cid = raw.get("content_id", "")
    ts = raw.get("watched_at") or 0
    return {
        "id": cid,
        "title": raw.get("title") or cid,
        "type": normalize_content_type(raw.get("content_type")),
        "season": raw.get("season"),
        "episode": raw.get("episode"),
        "watched_at": from_ms(ts) if ts else "N/A",
        "timestamp_ms": ts,
    }


def parse_library_item(raw: dict) -> dict:
    """Riga library_items -> elemento leggibile."""
    cid = raw.get("content_id", "")
    ts = raw.get("added_at") or 0
    return {
        "id": cid,
        "title": raw.get("name") or cid,
        "type": normalize_content_type(raw.get("content_type")),
        "added_at": from_ms(ts) if ts else "N/A",
        "timestamp_ms": ts,
        "imdb_rating": raw.get("imdb_rating"),
        "genres": raw.get("genres") or [],
        "poster_shape": raw.get("poster_shape"),
    }


def build_watched_item(content_id: str, content_type: str, title: str = "",
                       season=None, episode=None, watched_at=None) -> dict:
    """Payload di un elemento per sync_push_watched_items."""
    return {
        "content_id": content_id,
        "content_type": normalize_content_type(content_type),
        "title": title or "",
        "season": season,
        "episode": episode,
        "watched_at": int(watched_at if watched_at is not None else time.time() * 1000),
    }


def build_progress_entry(content_id: str, content_type: str, position, duration,
                         last_watched=None, season=None, episode=None, video_id=None) -> dict:
    """Payload di una voce per sync_push_watch_progress (posizione/durata in ms)."""
    return {
        "content_id": content_id,
        "content_type": normalize_content_type(content_type),
        "video_id": video_id or "",
        "season": season,
        "episode": episode,
        "position": int(position),
        "duration": int(duration),
        "last_watched": int(last_watched if last_watched is not None else time.time() * 1000),
        "progress_key": format_progress_key(content_id, season, episode),
    }


def build_library_item(content_id: str, content_type: str, name: str = "",
                       poster=None, poster_shape: str = "POSTER", background=None,
                       description=None, release_info=None, imdb_rating=None,
                       genres=None, addon_base_url=None, added_at=None) -> dict:
    """Payload di un elemento per sync_push_library_items."""
    return {
        "content_id": content_id,
        "content_type": normalize_content_type(content_type),
        "name": name or "",
        "poster": poster,
        "poster_shape": poster_shape or "POSTER",
        "background": background,
        "description": description,
        "release_info": release_info,
        "imdb_rating": imdb_rating,
        "genres": list(genres or []),
        "addon_base_url": addon_base_url,
        "added_at": int(added_at if added_at is not None else time.time() * 1000),
    }


def sanitize_export(data):
    """Rimuove ricorsivamente dall'export le chiavi sensibili; ritorna (dati_puliti, chiavi_rimosse)."""
    removed: list[str] = []

    def walk(value, path: str):
        if isinstance(value, dict):
            clean = {}
            for key, item in value.items():
                child = f"{path}.{key}" if path else str(key)
                if any(part in str(key).lower() for part in SENSITIVE_KEY_PARTS):
                    removed.append(child)
                    continue
                clean[key] = walk(item, child)
            return clean
        if isinstance(value, list):
            return [walk(item, f"{path}[{index}]") for index, item in enumerate(value)]
        return value

    return walk(data, ""), removed


def group_report(items: list) -> dict:
    """Raggruppa gli elementi del report in serie, film e righe CSV."""
    series = [item for item in items if item.get("type") == "series"]
    movies = [item for item in items if item.get("type") == "movie"]
    csv_rows = [{field: item.get(field) for field in CSV_FIELDS} for item in items]
    return {"series": series, "movies": movies, "csv_rows": csv_rows}
