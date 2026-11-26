#!/usr/bin/env python3
"""
Last.fm browser automation via CloakBrowser.

Gestisce login, lettura playlist, aggiunta e rimozione brani
sull'interfaccia web di Last.fm.
"""

import os
import sys
from pathlib import Path

BASE_URL = "https://www.last.fm"


def get_session_dir() -> str:
    """Directory persistente del profilo browser secondo XDG_DATA_HOME."""
    xdg_data = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    path = Path(xdg_data) / "lastfm" / "browser_session"
    path.mkdir(parents=True, exist_ok=True)
    return str(path)


def launch(headless: bool = True):
    """Avvia CloakBrowser con il profilo persistente della skill."""
    try:
        from cloakbrowser import launch_persistent_context
    except ImportError:
        sys.exit(
            "Errore: modulo 'cloakbrowser' non trovato. "
            "Installa le dipendenze: pip install -r $USER_SKILLS_DIR/last.fm/requirements.txt"
        )
    return launch_persistent_context(get_session_dir(), headless=headless)


def get_username(page) -> str | None:
    """Legge lo username dell'utente loggato dall'header, se presente."""
    page.goto(BASE_URL)
    page.wait_for_timeout(3000)
    element = page.query_selector(".auth-dropdown-profile-info .username")
    return element.inner_text().strip() if element else None


def list_playlists(page) -> list[dict]:
    """Elenca le playlist dell'utente loggato."""
    username = get_username(page)
    if not username:
        raise RuntimeError("Utente non loggato: esegui prima 'cli.py login'.")

    page.goto(f"{BASE_URL}/user/{username}/playlists")
    page.wait_for_timeout(3000)

    playlists = []
    for item in page.query_selector_all(".playlisting-playlists-item"):
        link = item.query_selector("a[href*='/playlists/']")
        if not link:
            continue
        href = link.get_attribute("href") or ""
        playlists.append({
            "title": link.inner_text().strip(),
            "url": f"{BASE_URL}{href}",
        })
    return playlists


def playlist_url(value: str) -> str:
    """Accetta un URL completo o solo l'ID di una playlist."""
    if value.startswith("http://") or value.startswith("https://"):
        return value
    username = os.environ.get("LASTFM_USERNAME")
    if not username:
        raise RuntimeError(
            "Per usare solo l'ID della playlist serve LASTFM_USERNAME nell'ambiente, "
            "altrimenti passa l'URL completo."
        )
    return f"{BASE_URL}/user/{username}/playlists/{value}"


def list_tracks(page, playlist: str) -> list[dict]:
    """Elenca i brani presenti in una playlist."""
    page.goto(playlist_url(playlist))
    page.wait_for_timeout(3000)

    tracks = []
    for index, row in enumerate(page.query_selector_all(".chartlist-row"), 1):
        artist_element = row.query_selector(".chartlist-artist")
        name_element = row.query_selector(".chartlist-name")
        tracks.append({
            "index": index,
            "artist": artist_element.inner_text().strip() if artist_element else "Sconosciuto",
            "title": name_element.inner_text().strip() if name_element else "Sconosciuta",
        })
    return tracks


def _open_search(page) -> bool:
    """Rende visibile il campo di ricerca brani nella pagina playlist."""
    search_input = page.query_selector("#track-search")
    if search_input and search_input.is_visible():
        return True
    button = page.query_selector(".btn-add-tracks")
    if button:
        button.evaluate("el => el.click()")
        page.wait_for_timeout(2000)
        search_input = page.query_selector("#track-search")
    return bool(search_input and search_input.is_visible())


def _search_and_add(page, query: str, expected_artist: str) -> bool:
    """Cerca un brano e lo aggiunge alla playlist se l'artista corrisponde."""
    if not _open_search(page):
        return False

    search_input = page.query_selector("#track-search")
    search_input.click()
    search_input.fill("")
    search_input.fill(query)

    search_button = page.query_selector('button.search-submit[data-analytics-action="search"]')
    if not search_button:
        return False
    search_button.evaluate("el => el.click()")
    page.wait_for_timeout(5000)

    for row in page.query_selector_all(".playlisting-search-dropdown .chartlist-row"):
        artist_element = row.query_selector(".chartlist-artist")
        artist_text = artist_element.inner_text().strip() if artist_element else ""
        if (
            expected_artist.lower() in artist_text.lower()
            or artist_text.lower() in expected_artist.lower()
        ):
            add_button = row.query_selector(".chartlist-action-button")
            if add_button:
                add_button.evaluate("el => el.click()")
                page.wait_for_timeout(5000)
                return True
    return False


def add_track(page, playlist: str, title: str, artist: str) -> bool:
    """Aggiunge un brano con ricerca a due stadi (solo titolo, poi titolo + artista)."""
    page.goto(playlist_url(playlist))
    page.wait_for_timeout(3000)

    if _search_and_add(page, title, artist):
        return True
    return _search_and_add(page, f"{title} {artist}", artist)


def remove_track(page, playlist: str, index: int) -> bool:
    """Rimuove il brano all'indice indicato (1-based) dalla playlist."""
    page.goto(playlist_url(playlist))
    page.wait_for_timeout(3000)

    rows = page.query_selector_all(".chartlist-row")
    if index < 1 or index > len(rows):
        raise RuntimeError(f"Indice {index} fuori intervallo: la playlist ha {len(rows)} brani.")

    row = rows[index - 1]
    more_button = row.query_selector(".chartlist-more-button")
    if not more_button:
        return False
    more_button.evaluate("el => el.click()")
    page.wait_for_timeout(1000)

    delete_button = row.query_selector(".more-item--delete")
    if not delete_button:
        return False
    delete_button.evaluate("el => el.click()")
    page.wait_for_timeout(5000)
    return True
