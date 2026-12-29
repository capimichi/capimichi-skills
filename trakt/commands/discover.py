#!/usr/bin/env python3
"""Ricerca e scoperta su Trakt.tv: search, trending, popular, related, recommendations, calendar."""

import argparse
from datetime import datetime, timezone

from commands._common import media_id, media_title, print_json

SEARCH_TYPES = ("movie", "show", "episode", "person", "list")
SEARCH_KINDS = {"movie": "movie", "show": "show", "episode": "episode", "person": "person", "list": "list"}


def _media_of(item: dict, kind: str) -> dict:
    """Estrae l'oggetto media da un elemento di lista/ricerca."""
    if isinstance(item, dict) and kind in item:
        return item[kind]
    return item if isinstance(item, dict) else {}


def _label(item: dict, kind: str) -> str:
    """Titolo leggibile di un elemento di ricerca/lista."""
    media = _media_of(item, kind)
    if kind == "list" and not media:
        media = item.get("list", {}) if isinstance(item, dict) else {}
    title = media.get("title") or media.get("name") or "-"
    year = media.get("year")
    season, number = media.get("season"), media.get("number")
    code = f" S{season:02d}E{number:02d}" if season is not None and number is not None else ""
    year_part = f" ({year})" if year else ""
    return f"{title}{code}{year_part}"


def _render_list(items: list, kind: str) -> None:
    if not items:
        print("Nessun risultato.")
        return
    for item in items:
        media = _media_of(item, kind)
        if kind == "list" and isinstance(item, dict):
            media = item.get("list", media)
        extra = ""
        if isinstance(item, dict) and item.get("watchers") is not None:
            extra = f" — {item['watchers']} spettatori"
        if kind == "episode" and isinstance(item, dict) and item.get("show"):
            extra = f" — {item['show'].get('title', '')}" + extra
        if kind == "list" and isinstance(item, dict):
            user = (item.get("user") or {}).get("username")
            if user:
                extra += f" — @{user}"
        print(f"• {_label(item, kind)} [{media_id(media) if media else '-'}]{extra}")


def cmd_search(args: argparse.Namespace) -> int:
    """Cerca film, serie, episodi, persone o liste."""
    import client

    kind = SEARCH_KINDS[args.type]
    params = {"query": args.query, "limit": args.limit, "page": args.page, "extended": "full"}
    if args.fields:
        params["fields"] = args.fields
    data = client.api("GET", f"/search/{args.type}", params=params, auth=False)
    if args.as_json:
        print_json(data)
        return 0
    _render_list(data, kind)
    return 0


def _cmd_trending_or_popular(args: argparse.Namespace, mode: str) -> int:
    import client

    kind = "movie" if args.kind == "movies" else "show"
    params = {"limit": args.limit, "page": args.page, "extended": "full"}
    data = client.api("GET", f"/{args.kind}/{mode}", params=params, auth=False)
    if args.as_json:
        print_json(data)
        return 0
    _render_list(data, kind)
    return 0


def cmd_trending(args: argparse.Namespace) -> int:
    """Mostra i titoli di tendenza (film o serie)."""
    return _cmd_trending_or_popular(args, "trending")


def cmd_popular(args: argparse.Namespace) -> int:
    """Mostra i titoli popolari (film o serie)."""
    return _cmd_trending_or_popular(args, "popular")


def cmd_related(args: argparse.Namespace) -> int:
    """Mostra titoli correlati a un film o a una serie."""
    import client

    kind = args.kind
    folder = "movies" if kind == "movie" else "shows"
    path = f"/{folder}/{client.resolve_path_id(args.id, kind)}/related"
    data = client.api("GET", path, params={"limit": args.limit, "page": args.page, "extended": "full"}, auth=False)
    if args.as_json:
        print_json(data)
        return 0
    _render_list(data, kind)
    return 0


def cmd_recommendations(args: argparse.Namespace) -> int:
    """Mostra i consigli personalizzati di Trakt."""
    import client

    kind = "movie" if args.kind == "movies" else "show"
    params = {"limit": args.limit, "page": args.page, "extended": "full"}
    if args.ignore_collected:
        params["ignore_collected"] = "true"
    if args.ignore_watchlisted:
        params["ignore_watchlisted"] = "true"
    data = client.api("GET", f"/recommendations/{args.kind}", params=params)
    if args.as_json:
        print_json(data)
        return 0
    _render_list(data, kind)
    return 0


def cmd_calendar(args: argparse.Namespace) -> int:
    """Mostra il calendario delle uscite (serie o film)."""
    import client

    scope = "all" if args.all else "my"
    start = args.start_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    path = f"/calendars/{scope}/{args.type}"
    if args.filter:
        path += f"/{args.filter}"
    path += f"/{start}/{args.days}"
    data = client.api("GET", path, params={"extended": "full"}, auth=not args.all)
    if args.as_json:
        print_json(data)
        return 0
    if not data:
        print("Nessuna uscita nel periodo indicato.")
        return 0
    if args.type == "movies":
        for item in data:
            movie = item.get("movie", {})
            print(f"{item.get('released', '-')} · {media_title(movie)} [{media_id(movie)}]")
        return 0
    for item in data:
        show = item.get("show", {})
        episode = item.get("episode", {})
        season, number = episode.get("season"), episode.get("number")
        code = f"S{season:02d}E{number:02d}" if season is not None and number is not None else "-"
        aired = (item.get("first_aired") or "")[:16].replace("T", " ")
        print(f"{aired} · {show.get('title', '-')} {code} {episode.get('title', '')} [ep {media_id(episode)}]")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    search = subparsers.add_parser(
        "search",
        help="Cerca film, serie, episodi, persone o liste su Trakt.",
        description="Ricerca testuale su Trakt (GET /search/{type}).",
    )
    search.add_argument("type", choices=SEARCH_TYPES, help="Tipo di risultato da cercare.")
    search.add_argument("query", help="Testo da cercare.")
    search.add_argument("--limit", type=int, default=10, metavar="N", help="Numero massimo di risultati (default: 10).")
    search.add_argument("--page", type=int, default=1, metavar="N", help="Numero di pagina (default: 1).")
    search.add_argument("--fields", help="Campi testuali su cui cercare (es. title, overview, name).")
    search.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    search.set_defaults(func=cmd_search)

    for name, func, help_text, desc in (
        ("trending", cmd_trending, "Titoli di tendenza su Trakt.", "Mostra i film o le serie di tendenza (GET /movies|shows/trending)."),
        ("popular", cmd_popular, "Titoli popolari su Trakt.", "Mostra i film o le serie più popolari (GET /movies|shows/popular)."),
    ):
        parser = subparsers.add_parser(name, help=help_text, description=desc)
        parser.add_argument("kind", choices=("movies", "shows"), help="Tipo: movies o shows.")
        parser.add_argument("--limit", type=int, default=10, metavar="N", help="Numero massimo di risultati (default: 10).")
        parser.add_argument("--page", type=int, default=1, metavar="N", help="Numero di pagina (default: 1).")
        parser.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
        parser.set_defaults(func=func)

    related = subparsers.add_parser(
        "related",
        help="Titoli correlati a un film o a una serie.",
        description="Mostra titoli correlati a un film o a una serie (GET /movies|shows/{id}/related).",
    )
    related.add_argument("kind", choices=("movie", "show"), help="Tipo: movie o show.")
    related.add_argument("id", help="ID Trakt, slug, IMDb (tt…), tmdb:… o tvdb:… del titolo.")
    related.add_argument("--limit", type=int, default=10, metavar="N", help="Numero massimo di risultati (default: 10).")
    related.add_argument("--page", type=int, default=1, metavar="N", help="Numero di pagina (default: 1).")
    related.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    related.set_defaults(func=cmd_related)

    reco = subparsers.add_parser(
        "recommendations",
        help="Consigli personalizzati di Trakt (film o serie).",
        description="Mostra i consigli personalizzati per l'utente autenticato (GET /recommendations/{type}).",
    )
    reco.add_argument("kind", choices=("movies", "shows"), help="Tipo: movies o shows.")
    reco.add_argument("--limit", type=int, default=10, metavar="N", help="Numero massimo di risultati (default: 10).")
    reco.add_argument("--page", type=int, default=1, metavar="N", help="Numero di pagina (default: 1).")
    reco.add_argument("--ignore-collected", action="store_true", help="Esclude i titoli già in raccolta.")
    reco.add_argument("--ignore-watched", "--ignore-watchlisted", dest="ignore_watchlisted", action="store_true",
                      help="Esclude i titoli già in watchlist.")
    reco.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    reco.set_defaults(func=cmd_recommendations)

    calendar = subparsers.add_parser(
        "calendar",
        help="Calendario uscite: episodi delle serie o film.",
        description="Mostra le uscite in calendario (GET /calendars/my|all/{shows|movies}).",
    )
    calendar.add_argument("--type", choices=("shows", "movies"), default="shows", help="Tipo di contenuto (default: shows).")
    calendar.add_argument("--filter", choices=("new", "premieres", "finales"), help="Filtro per le serie: nuovi show, anteprime di stagione, finali.")
    calendar.add_argument("--start-date", metavar="YYYY-MM-DD", help="Data di inizio (default: oggi UTC).")
    calendar.add_argument("--days", type=int, default=7, metavar="N", help="Numero di giorni da mostrare (default: 7).")
    calendar.add_argument("--all", action="store_true", help="Calendario globale di tutti gli utenti invece del proprio.")
    calendar.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    calendar.set_defaults(func=cmd_calendar)
