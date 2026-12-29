#!/usr/bin/env python3
"""Trasformazione dati: parse degli ID Trakt e import cronologia da JSON esterni → payload Trakt."""

from datetime import datetime, timezone

IDS_KEYS = ("imdb", "tmdb", "tvdb", "trakt")


def parse_ids(valore: str) -> dict:
    """Converte un identificativo in un oggetto ids Trakt per i payload JSON.

    Accetta: `tt…` o `imdb:tt…`/`imdb-tt…` (IMDb), `tmdb:603`/`tmdb-603` (TMDB),
    `tvdb:81189`/`tvdb-81189` (TVDB), `trakt:1390` o un numero (ID Trakt),
    altrimenti slug Trakt.
    """
    raw = str(valore).strip()
    lowered = raw.lower()
    for prefix in ("imdb", "tmdb", "tvdb", "trakt"):
        for sep in (":", "-"):
            tag = prefix + sep
            if lowered.startswith(tag):
                value = raw[len(tag):]
                if prefix in ("tmdb", "tvdb", "trakt"):
                    if not value.isdigit():
                        raise ValueError(f"ID {prefix} non numerico: {valore}")
                    return {prefix: int(value)}
                return {prefix: value}
    if lowered.startswith("tt") and lowered[2:].isdigit():
        return {"imdb": raw}
    if raw.isdigit():
        return {"trakt": int(raw)}
    return {"slug": raw}


# ---------------------------------------------------------------- date

def _ms_to_iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _parse_date(value) -> int | None:
    """Converte un timestamp (ms, secondi, numerico stringa o ISO) in millisecondi epoch.

    None se assente/non parsabile; 0 o negativi sono considerati mancanti. Le date ISO
    senza fuso sono interpretate come ora locale e convertite in UTC.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        ms = float(value)
        if ms <= 0:
            return None
        return int(ms) if ms >= 1e11 else int(ms * 1000)
    text = str(value).strip()
    if not text:
        return None
    try:
        number = float(text)
    except ValueError:
        number = None
    if number is not None:
        return _parse_date(number)
    iso = text[:-1] + "+00:00" if text.endswith(("Z", "z")) else text
    try:
        dt = datetime.fromisoformat(iso)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.astimezone()
    return int(dt.timestamp() * 1000)


# ---------------------------------------------------------------- classificazione input

def _normalize_type(value) -> str:
    text = str(value or "").strip().lower()
    if text in ("series", "tv", "show"):
        return "series"
    if text in ("movie", "film"):
        return "movie"
    return ""


def _to_int(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _scalar_ids(ids) -> list[tuple[str, str]]:
    """Coppie (tipo, valore) scalari e valorizzate da un dict ids Trakt (ignora annidati/None)."""
    out = []
    if not isinstance(ids, dict):
        return out
    for key in IDS_KEYS:
        value = ids.get(key)
        if value is None or isinstance(value, (dict, list, bool)):
            continue
        text = str(value).strip()
        if text:
            out.append((key, text))
    return out


def _ids_keys(ids: dict, season: int | None = None, episode: int | None = None) -> set:
    """Chiavi canoniche di un elemento (film o episodio di serie)."""
    if season is None:
        return {("movie", k, v) for k, v in _scalar_ids(ids)}
    return {("episode", k, v, season, episode) for k, v in _scalar_ids(ids)}


def _classify(item):
    """Classifica una voce di input.

    Ritorna (info, reason): info è None se non importabile, altrimenti un dict con
    kind, ids, season, episode, ms, is_progress, percent, id, title.
    """
    if not isinstance(item, dict):
        return None, "voce non valida (non è un oggetto)"
    raw_id = item.get("id")
    title = item.get("title")
    raw_type = item.get("type")
    if raw_id is None or not str(raw_id).strip():
        return None, "id mancante"
    try:
        ids = parse_ids(raw_id)
    except ValueError as e:
        return None, f"id non valido ({e})"
    if not ids or not any(str(v).strip() for v in ids.values()):
        return None, "id non valido"
    kind = _normalize_type(raw_type)
    if not kind:
        return None, f"tipo sconosciuto ({raw_type!r})"

    percent = item.get("progress_percent")
    is_progress = percent is not None or "last_watched" in item
    if is_progress:
        if percent is None:
            pct_value = None
        else:
            try:
                pct_value = float(percent)
            except (TypeError, ValueError):
                return None, f"progresso non valido ({percent!r})"
        date_raw = item.get("timestamp_ms") if item.get("timestamp_ms") is not None else item.get("last_watched")
    else:
        if "watched_at" not in item and "timestamp_ms" not in item:
            return None, "voce né watched né progress"
        pct_value = None
        date_raw = item.get("timestamp_ms") if item.get("timestamp_ms") is not None else item.get("watched_at")

    season = episode = None
    if kind == "series":
        season = _to_int(item.get("season"))
        episode = _to_int(item.get("episode"))
        if season is None or episode is None:
            return None, "serie senza stagione/episodio"
    return {
        "id": raw_id,
        "title": title,
        "kind": kind,
        "ids": ids,
        "season": season,
        "episode": episode,
        "ms": _parse_date(date_raw),
        "is_progress": is_progress,
        "percent": pct_value,
    }, None


# ---------------------------------------------------------------- payload

def _episode_count(payload: dict) -> int:
    return sum(len(season.get("episodes", [])) for show in payload.get("shows", []) for season in show.get("seasons", []))


def build_history_payload(items: list, min_progress: float = 60.0) -> tuple[dict, dict]:
    """Trasforma voci JSON (watched/progress) nel payload POST /sync/history di Trakt.

    Restituisce (payload, stats). Le voci watched sono sempre incluse; le voci progress
    solo se progress_percent >= min_progress. Le date mancanti non vengono inventate:
    le voci senza data sono scartate e conteggiate in stats["no_date"].
    """
    entries: list[dict] = []
    key_index: dict = {}
    skipped_candidates: list[set] = []
    no_date = 0
    not_importable: list[dict] = []

    def merge_into(entry: dict, info: dict):
        if info["ms"] is not None and (entry["ms"] is None or info["ms"] > entry["ms"]):
            entry["ms"] = info["ms"]

    for item in items:
        info, reason = _classify(item)
        if info is None:
            raw = item if isinstance(item, dict) else {}
            not_importable.append({
                "id": raw.get("id"), "title": raw.get("title"), "type": raw.get("type"), "reason": reason,
            })
            continue
        keys = _ids_keys(info["ids"], info["season"], info["episode"])
        if info["is_progress"] and info["percent"] is not None and info["percent"] < min_progress:
            skipped_candidates.append(keys)
            continue
        found = []
        for key in keys:
            entry = key_index.get(key)
            if entry is not None and entry not in found:
                found.append(entry)
        if found:
            entry = found[0]
            for other in found[1:]:
                merge_into(entry, {"ms": other["ms"]})
                entry["keys"] |= other["keys"]
                for key in other["keys"]:
                    key_index[key] = entry
                entries.remove(other)
            merge_into(entry, info)
            entry["keys"] |= keys
        else:
            entry = {
                "kind": info["kind"], "ids": info["ids"], "season": info["season"],
                "episode": info["episode"], "ms": info["ms"], "keys": set(keys),
            }
            entries.append(entry)
        for key in entry["keys"]:
            key_index[key] = entry

    valid_keys: set = set()
    movies: list[dict] = []
    shows_map: dict = {}
    for entry in entries:
        if entry["ms"] is None:
            no_date += 1
            continue
        valid_keys |= entry["keys"]
        watched_at = _ms_to_iso(entry["ms"])
        if entry["kind"] == "movie":
            movies.append({"watched_at": watched_at, "ids": entry["ids"]})
        else:
            show_key = tuple(sorted((k, str(v)) for k, v in entry["ids"].items()))
            show = shows_map.setdefault(show_key, {"ids": entry["ids"], "seasons": {}})
            show["seasons"].setdefault(entry["season"], {})[entry["episode"]] = watched_at

    skipped_below = sum(1 for keys in skipped_candidates if not (keys & valid_keys))

    movies.sort(key=lambda m: (m["watched_at"], sorted(m["ids"].items())))
    shows: list[dict] = []
    episodes_count = 0
    for show in shows_map.values():
        seasons_payload = []
        for season_number, episodes in sorted(show["seasons"].items()):
            episodes_payload = [{"number": number, "watched_at": episodes[number]}
                                for number in sorted(episodes)]
            episodes_count += len(episodes_payload)
            seasons_payload.append({"number": season_number, "episodes": episodes_payload})
        shows.append({"ids": show["ids"], "seasons": seasons_payload})

    payload = {"movies": movies, "shows": shows}
    stats = {
        "input_items": len(items),
        "movies": len(movies),
        "shows": len(shows),
        "episodes": episodes_count,
        "skipped_below_threshold": skipped_below,
        "skipped_existing": {"movies": 0, "episodes": 0},
        "no_date": no_date,
        "not_importable": not_importable,
        "min_progress": float(min_progress),
    }
    return payload, stats


# ---------------------------------------------------------------- --skip-existing

def history_keys(entries: list) -> set:
    """Chiavi (film/episodi) dalla cronologia Trakt restituita da GET /sync/history."""
    keys: set = set()
    for entry in entries or []:
        if not isinstance(entry, dict):
            continue
        kind = entry.get("type")
        if kind == "movie":
            for id_type, value in _scalar_ids((entry.get("movie") or {}).get("ids")):
                keys.add(("movie", id_type, value))
        elif kind == "episode":
            episode = entry.get("episode") or {}
            season = _to_int(episode.get("season"))
            number = _to_int(episode.get("number"))
            if season is None or number is None:
                continue
            for id_type, value in _scalar_ids((entry.get("show") or {}).get("ids")):
                keys.add(("episode", id_type, value, season, number))
    return keys


def filter_existing(payload: dict, keys: set) -> tuple[dict, dict]:
    """Rimuove dal payload film/episodi già presenti (almeno una chiave in comune).

    Pota le stagioni rimaste senza episodi e le serie rimaste senza stagioni.
    Ritorna (payload_filtrato, {"movies": saltati, "episodes": saltati}).
    """
    kept_movies: list[dict] = []
    skipped_movies = 0
    for movie in payload.get("movies", []):
        movie_keys = _ids_keys(movie.get("ids") or {})
        if movie_keys & keys:
            skipped_movies += 1
        else:
            kept_movies.append(movie)

    kept_shows: list[dict] = []
    skipped_episodes = 0
    for show in payload.get("shows", []):
        show_ids = show.get("ids") or {}
        seasons = []
        for season in show.get("seasons", []):
            season_number = season.get("number")
            episodes = []
            for episode in season.get("episodes", []):
                ep_keys = _ids_keys(show_ids, season_number, episode.get("number"))
                if ep_keys & keys:
                    skipped_episodes += 1
                else:
                    episodes.append(episode)
            if episodes:
                seasons.append({"number": season_number, "episodes": episodes})
        if seasons:
            kept_shows.append({"ids": show_ids, "seasons": seasons})
    return ({"movies": kept_movies, "shows": kept_shows},
            {"movies": skipped_movies, "episodes": skipped_episodes})
