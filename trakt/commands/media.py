#!/usr/bin/env python3
"""Dettagli film, serie, stagioni, episodi e progresso di visione su Trakt."""

import argparse

from commands._common import media_id, print_json, truncate


def _render_media(media: dict) -> str:
    lines = [f"🎬 {media.get('title', '-')} ({media.get('year', '-')}) [{media_id(media)}]"]
    meta = []
    if media.get("rating"):
        meta.append(f"★ {media['rating']:.1f} ({media.get('votes', 0)} voti)")
    if media.get("runtime"):
        meta.append(f"{media['runtime']} min")
    if media.get("certification"):
        meta.append(media["certification"])
    if media.get("status"):
        meta.append(media["status"])
    if media.get("genres"):
        meta.append(", ".join(media["genres"]))
    if meta:
        lines.append("   " + " · ".join(meta))
    if media.get("network"):
        lines.append(f"   Rete: {media['network']}")
    if media.get("first_aired"):
        lines.append(f"   Prima messa in onda: {media['first_aired'][:10]}")
    if media.get("released"):
        lines.append(f"   Uscita: {media['released'][:10]}")
    if media.get("aired_episodes"):
        lines.append(f"   Episodi andati in onda: {media['aired_episodes']}")
    if media.get("overview"):
        lines.append("   " + truncate(media["overview"], 300))
    ids = media.get("ids", {})
    id_parts = [f"{k}={v}" for k, v in ids.items() if v]
    if id_parts:
        lines.append("   ID: " + ", ".join(id_parts))
    return "\n".join(lines)


def cmd_show(args: argparse.Namespace) -> int:
    """Mostra i dettagli di una serie."""
    import client

    data = client.api("GET", f"/shows/{client.resolve_path_id(args.id, 'show')}",
                      params={"extended": "full"}, auth=False)
    if args.as_json:
        print_json(data)
        return 0
    print(_render_media(data))
    return 0


def cmd_movie(args: argparse.Namespace) -> int:
    """Mostra i dettagli di un film."""
    import client

    data = client.api("GET", f"/movies/{client.resolve_path_id(args.id, 'movie')}",
                      params={"extended": "full"}, auth=False)
    if args.as_json:
        print_json(data)
        return 0
    print(_render_media(data))
    return 0


def cmd_episodes(args: argparse.Namespace) -> int:
    """Elenca stagioni o episodi di una serie."""
    import client

    show_id = client.resolve_path_id(args.id, "show")
    if args.season is None:
        path = f"/shows/{show_id}/seasons"
        params = {"extended": "full"}
        data = client.api("GET", path, params=params, auth=False)
        if args.as_json:
            print_json(data)
            return 0
        if not data:
            print("Nessuna stagione trovata.")
            return 0
        for s in data:
            ep_count = s.get("episode_count") or s.get("aired_episodes") or "-"
            rating = f" · ★ {s['rating']:.1f}" if s.get("rating") else ""
            print(f"Stagione {s.get('number')} — {s.get('title') or '-'} ({ep_count} episodi){rating} [{media_id(s)}]")
        return 0
    ext = "full" if args.full else "episodes"
    data = client.api("GET", f"/shows/{show_id}/seasons/{args.season}", params={"extended": ext}, auth=False)
    if args.as_json:
        print_json(data)
        return 0
    if not data:
        print("Nessun episodio trovato.")
        return 0
    for ep in data:
        aired = (ep.get("first_aired") or "")[:10]
        rating = f" ★{ep['rating']:.1f}" if ep.get("rating") else ""
        print(f"S{ep.get('season', args.season):02d}E{ep.get('number'):02d} {ep.get('title', '-')} [{media_id(ep)}] {aired}{rating}")
    return 0


def cmd_progress(args: argparse.Namespace) -> int:
    """Mostra il progresso di visione di una serie per l'utente autenticato."""
    import client

    show_id = client.resolve_path_id(args.id, "show")
    params = {}
    if args.specials:
        params["specials"] = "true"
    if args.hidden:
        params["hidden"] = "true"
    if args.last_activity:
        params["last_activity"] = args.last_activity
    data = client.api("GET", f"/shows/{show_id}/progress/watched", params=params or None)
    if args.as_json:
        print_json(data)
        return 0
    next_ep = data.get("next_episode")
    lines = [
        f"📺 Progresso serie {args.id}",
        f"   Episodi: {data.get('completed', 0)}/{data.get('aired', 0)}",
    ]
    nxt = f"S{next_ep.get('season', 0):02d}E{next_ep.get('number', 0):02d} {next_ep.get('title', '')}" if next_ep else "nessuno"
    lines.append(f"   Prossimo episodio: {nxt}")
    if data.get("last_watched_at"):
        lines.append(f"   Ultima visione: {data['last_watched_at'][:16].replace('T', ' ')}")
    stats = data.get("stats", {})
    if stats:
        lines.append(f"   Riproduzioni: {stats.get('play_count', 0)} · Minuti visti: {stats.get('minutes_watched', 0)} · Rimanenti: {stats.get('minutes_left', 0)}")
    for season in data.get("seasons", []):
        lines.append(f"   Stagione {season.get('number')}: {season.get('completed', 0)}/{season.get('aired', 0)}")
    print("\n".join(lines))
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    show = subparsers.add_parser(
        "show",
        help="Dettagli di una serie TV.",
        description="Mostra i dettagli completi di una serie (GET /shows/{id}?extended=full).",
    )
    show.add_argument("id", help="ID Trakt, slug, IMDb (tt…), tmdb:… o tvdb:… della serie.")
    show.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    show.set_defaults(func=cmd_show)

    movie = subparsers.add_parser(
        "movie",
        help="Dettagli di un film.",
        description="Mostra i dettagli completi di un film (GET /movies/{id}?extended=full).",
    )
    movie.add_argument("id", help="ID Trakt, slug o IMDb (tt…), tmdb:… del film.")
    movie.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    movie.set_defaults(func=cmd_movie)

    episodes = subparsers.add_parser(
        "episodes",
        help="Stagioni o episodi di una serie.",
        description="Elenca le stagioni di una serie oppure gli episodi di una stagione (GET /shows/{id}/seasons).",
    )
    episodes.add_argument("id", help="ID Trakt, slug, IMDb (tt…), tmdb:… o tvdb:… della serie.")
    episodes.add_argument("--season", type=int, metavar="N", help="Numero di stagione (0 = speciali). Senza: elenca le stagioni.")
    episodes.add_argument("--full", action="store_true", help="Con --season: dettagli completi degli episodi (extended=full).")
    episodes.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    episodes.set_defaults(func=cmd_episodes)

    progress = subparsers.add_parser(
        "progress",
        help="Progresso di visione di una serie per l'utente autenticato.",
        description="Mostra il progresso di visione di una serie (GET /shows/{id}/progress/watched).",
    )
    progress.add_argument("id", help="ID Trakt, slug, IMDb (tt…), tmdb:… o tvdb:… della serie.")
    progress.add_argument("--specials", action="store_true", help="Includi gli speciali (stagione 0).")
    progress.add_argument("--hidden", action="store_true", help="Includi le stagioni nascoste.")
    progress.add_argument("--last-activity", choices=("aired", "watched"), help="Base di calcolo di prossimo/ultimo episodio.")
    progress.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")
    progress.set_defaults(func=cmd_progress)
