#!/usr/bin/env python3
"""Helper condivisi dai moduli di comando: output JSON e formattazione media."""

import json


def print_json(data) -> None:
    """Stampa i dati in JSON grezzo (UTF-8, indentato)."""
    print(json.dumps(data, indent=2, ensure_ascii=False))


def media_title(media: dict) -> str:
    """Titolo leggibile di un oggetto media Trakt (movie/show/episode/season/person)."""
    if not media:
        return "-"
    if "title" in media:
        year = media.get("year")
        return f"{media['title']} ({year})" if year else media["title"]
    if "name" in media:
        return media["name"]
    if "number" in media:
        return f"Stagione {media['number']}"
    return "-"


def media_id(media: dict) -> str:
    """ID Trakt leggibile di un oggetto media (trakt o slug)."""
    ids = (media or {}).get("ids", {})
    value = ids.get("trakt")
    if value is not None:
        return str(value)
    return str(ids.get("slug") or ids.get("imdb") or ids.get("tmdb") or "-")


def truncate(text: str, width: int = 110) -> str:
    """Accorcia un testo su una riga."""
    if not text:
        return ""
    text = " ".join(text.split())
    return text if len(text) <= width else text[: width - 1] + "…"
