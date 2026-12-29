#!/usr/bin/env python3
"""Libreria Trakt: watchlist, raccolta, voti, cronologia e playback (list/add/remove)."""

import argparse

from commands._common import media_id, print_json
from models import parse_ids

LIB_TYPES = ("movies", "shows", "seasons", "episodes")
WRITE_TYPES = ("movies", "shows", "seasons", "episodes")


def _ids_body(type_: str, ids: list[str], extra: dict | None = None) -> dict:
    """Corpo JSON {movies|shows|seasons|episodes: [{ids, ...extra}]}."""
    items = []
    for raw in ids:
        item = {"ids": parse_ids(raw)}
        if extra:
            item.update(extra)
        items.append(item)
    return {type_: items}


def _render_write(result, verb: str) -> str:
    """Riassunto testuale della risposta di scrittura Trakt."""
    if not isinstance(result, dict):
        return f"✅ {verb} completato."
    lines = []
    for key in ("added", "existing", "deleted"):
        counts = result.get(key)
        if isinstance(counts, dict):
            parts = [f"{k}={v}" for k, v in counts.items() if v]
            if parts:
                lines.append(f"   {key}: " + ", ".join(parts))
    not_found = result.get("not_found")
    if isinstance(not_found, dict):
        parts = []
        for k, v in not_found.items():
            if isinstance(v, list) and v:
                labels = []
                for entry in v:
                    if isinstance(entry, dict):
                        ids = entry.get("ids", entry)
                        labels.append(str(ids.get("imdb") or ids.get("slug") or ids.get("trakt") or entry))
                    else:
                        labels.append(str(entry))
                parts.append(f"{k}: {', '.join(labels)}")
            elif isinstance(v, int) and v:
                parts.append(f"{k}={v}")
        if parts:
            lines.append("   non trovati: " + "; ".join(parts))
    if result.get("list"):
        lines.append(f"   lista: {result['list'].get('item_count', '-')} elementi")
    return (f"✅ {verb} completato.\n" + "\n".join(lines)) if lines else f"✅ {verb} completato."


def _item_label(item: dict) -> str:
    """Etichetta leggibile di un elemento della libreria (watchlist, raccolta, voti, cronologia)."""
    kind = item.get("type")
    if kind == "movie":
        media = item.get("movie", {})
        title = f"{media.get('title', '-')} ({media.get('year', '-')})"
        return f"🎬 {title} [{media_id(media)}]"
    if kind == "episode":
        show = item.get("show", {})
        ep = item.get("episode", {})
        s, n = ep.get("season"), ep.get("number")
        code = f"S{s:02d}E{n:02d}" if s is not None and n is not None else "-"
        return f"📺 {show.get('title', '-')} {code} {ep.get('title', '')} [{media_id(ep)}]"
    if kind == "season":
        show = item.get("show", {})
        season = item.get("season", {})
        return f"📺 {show.get('title', '-')} Stagione {season.get('number', '?')}"
    if kind == "show":
        media = item.get("show", {})
        return f"📺 {media.get('title', '-')} ({media.get('year', '-')}) [{media_id(media)}]"
    return f"• {item}"


def _with_meta(item: dict) -> str:
    """Aggiunge alla riga i metadati comuni (voto, data, progresso, note)."""
    extras = []
    if item.get("rating") is not None:
        extras.append(f"voto {item['rating']}/10")
    if item.get("progress") is not None:
        extras.append(f"{item['progress']:.1f}%")
    stamp = item.get("watched_at") or item.get("rated_at") or item.get("paused_at") or item.get("collected_at")
    if not stamp and item.get("last_watched_at"):
        stamp = item["last_watched_at"]
    if not stamp and item.get("listed_at"):
        stamp = item["listed_at"]
    if stamp:
        extras.append(str(stamp)[:16].replace("T", " "))
    if item.get("plays", 0) and item["plays"] > 1:
        extras.append(f"{item['plays']} visioni")
    if item.get("action"):
        extras.append(str(item["action"]))
    if item.get("id") is not None and "progress" in item:
        extras.append(f"id {item['id']}")
    if item.get("my_rating") is not None:
        extras.append(f"mio voto {item['my_rating']}/10")
    return ("  · " + " · ".join(extras)) if extras else ""


# ---------------------------------------------------------------- watchlist

def cmd_watchlist_list(args: argparse.Namespace) -> int:
    """Elenca la watchlist."""
    import client

    if args.type:
        path = f"/sync/watchlist/{args.type}" + (f"/{args.sort}" if args.sort else "")
    else:
        path = "/sync/watchlist"
    params = {"limit": args.limit, "page": args.page}
    data = client.api("GET", path, params=params)
    if args.as_json:
        print_json(data)
        return 0
    if not data:
        print("Watchlist vuota.")
        return 0
    for item in data:
        print(f"• {_item_label(item)}{_with_meta(item)}")
    return 0


def cmd_watchlist_add(args: argparse.Namespace) -> int:
    """Aggiunge elementi alla watchlist."""
    import client

    result = client.api("POST", "/sync/watchlist", body=_ids_body(args.type, args.ids))
    if args.as_json:
        print_json(result)
        return 0
    print(_render_write(result, "Aggiunta alla watchlist"))
    return 0


def cmd_watchlist_remove(args: argparse.Namespace) -> int:
    """Rimuove elementi dalla watchlist."""
    import client

    result = client.api("POST", "/sync/watchlist/remove", body=_ids_body(args.type, args.ids))
    if args.as_json:
        print_json(result)
        return 0
    print(_render_write(result, "Rimozione dalla watchlist"))
    return 0


# ---------------------------------------------------------------- collection

def cmd_collection_list(args: argparse.Namespace) -> int:
    """Elenca la raccolta (film o serie)."""
    import client

    params = {}
    if args.metadata:
        params["extended"] = "metadata"
    data = client.api("GET", f"/sync/collection/{args.type}", params=params or None)
    if args.as_json:
        print_json(data)
        return 0
    if not data:
        print("Raccolta vuota.")
        return 0
    for item in data:
        if args.type == "movies":
            print(f"• 🎬 {_item_label(item).replace('🎬 ', '', 1)}{_with_meta(item)}")
        else:
            show = item.get("show", {})
            seasons = item.get("seasons") or []
            total = sum(len(s.get("episodes", [])) for s in seasons)
            print(f"• 📺 {show.get('title', '-')} ({show.get('year', '-')}) [{media_id(show)}] — {len(seasons)} stagioni, {total} episodi{_with_meta(item)}")
    return 0


def cmd_collection_add(args: argparse.Namespace) -> int:
    """Aggiunge elementi alla raccolta."""
    import client

    extra = {"collected_at": args.collected_at} if args.collected_at else None
    result = client.api("POST", "/sync/collection", body=_ids_body(args.type, args.ids, extra))
    if args.as_json:
        print_json(result)
        return 0
    print(_render_write(result, "Aggiunta alla raccolta"))
    return 0


def cmd_collection_remove(args: argparse.Namespace) -> int:
    """Rimuove elementi dalla raccolta."""
    import client

    result = client.api("POST", "/sync/collection/remove", body=_ids_body(args.type, args.ids))
    if args.as_json:
        print_json(result)
        return 0
    print(_render_write(result, "Rimozione dalla raccolta"))
    return 0


# ---------------------------------------------------------------- ratings

def cmd_ratings_list(args: argparse.Namespace) -> int:
    """Elenca i voti espressi."""
    import client

    path = "/sync/ratings"
    if args.rating is not None and not 1 <= args.rating <= 10:
        raise ValueError("Il voto deve essere un intero tra 1 e 10.")
    if args.type == "all":
        if args.rating is not None:
            path += f"/all/{args.rating}"
    else:
        path += f"/{args.type}" + (f"/{args.rating}" if args.rating is not None else "")
    params = {"limit": args.limit, "page": args.page}
    data = client.api("GET", path, params=params)
    if args.as_json:
        print_json(data)
        return 0
    if not data:
        print("Nessun voto trovato.")
        return 0
    for item in data:
        print(f"• {_item_label(item)}{_with_meta(item)}")
    return 0


def cmd_ratings_add(args: argparse.Namespace) -> int:
    """Assegna un voto a uno o più elementi."""
    import client

    if not 1 <= args.rating <= 10:
        raise ValueError("Il voto deve essere un intero tra 1 e 10.")
    extra = {"rating": args.rating}
    if args.rated_at:
        extra["rated_at"] = args.rated_at
    result = client.api("POST", "/sync/ratings", body=_ids_body(args.type, args.ids, extra))
    if args.as_json:
        print_json(result)
        return 0
    print(_render_write(result, f"Voto {args.rating}/10 registrato"))
    return 0


def cmd_ratings_remove(args: argparse.Namespace) -> int:
    """Rimuove il voto da uno o più elementi."""
    import client

    result = client.api("POST", "/sync/ratings/remove", body=_ids_body(args.type, args.ids))
    if args.as_json:
        print_json(result)
        return 0
    print(_render_write(result, "Rimozione voti"))
    return 0


# ---------------------------------------------------------------- history

def cmd_history_list(args: argparse.Namespace) -> int:
    """Elenca la cronologia di visione."""
    import client

    path = "/sync/history"
    if args.type:
        path += f"/{args.type}"
        if args.item_id:
            if not str(args.item_id).isdigit():
                raise ValueError("--item-id deve essere un ID numerico Trakt.")
            path += f"/{args.item_id}"
    elif args.item_id:
        raise ValueError("--item-id richiede --type.")
    params = {
        "start_at": args.start_at,
        "end_at": args.end_at,
        "limit": args.limit,
        "page": args.page,
        "extended": "full",
    }
    data = client.api("GET", path, params=params)
    if args.as_json:
        print_json(data)
        return 0
    if not data:
        print("Cronologia vuota.")
        return 0
    for item in data:
        print(f"• {_item_label(item)}{_with_meta(item)}")
    return 0


def cmd_history_add(args: argparse.Namespace) -> int:
    """Aggiunge elementi alla cronologia di visione."""
    import client

    extra = {"watched_at": args.watched_at} if args.watched_at else None
    result = client.api("POST", "/sync/history", body=_ids_body(args.type, args.ids, extra))
    if args.as_json:
        print_json(result)
        return 0
    print(_render_write(result, "Aggiunta alla cronologia"))
    return 0


def cmd_history_remove(args: argparse.Namespace) -> int:
    """Rimuove voci dalla cronologia (per tipo/id, per history id o tutto con --all)."""
    import client

    if args.all:
        if args.ids or args.history_ids or args.type:
            raise ValueError("--all non si combina con tipo, id o --history-ids.")
        history_ids: list[int] = []
        page = 1
        while True:
            chunk = client.api("GET", "/sync/history", params={"limit": 250, "page": page})
            if not chunk:
                break
            history_ids.extend(int(entry["id"]) for entry in chunk)
            if len(chunk) < 250:
                break
            page += 1
        if not history_ids:
            if args.as_json:
                print_json({"deleted": {"movies": 0, "episodes": 0}, "not_found": {"ids": []}})
            else:
                print("Cronologia già vuota.")
            return 0
        deleted = 0
        for i in range(0, len(history_ids), 250):
            result = client.api("POST", "/sync/history/remove", body={"ids": history_ids[i:i + 250]})
            d = (result or {}).get("deleted", {})
            deleted += int(d.get("movies", 0)) + int(d.get("episodes", 0))
        if args.as_json:
            print_json({"deleted_total": deleted, "ids_sent": len(history_ids)})
        else:
            print(f"✅ Rimozione completa cronologia: {deleted} voci eliminate su {len(history_ids)} inviate.")
        return 0
    if args.history_ids:
        if args.ids or args.type:
            raise ValueError("--history-ids non si combina con tipo/id.")
        try:
            raw_ids = [int(v) for v in args.history_ids]
        except ValueError as e:
            raise ValueError("--history-ids accetta solo ID numerici di cronologia.") from e
        result = client.api("POST", "/sync/history/remove", body={"ids": raw_ids})
    else:
        if not args.type or not args.ids:
            raise ValueError("Specifica tipo e id, oppure --history-ids, oppure --all.")
        result = client.api("POST", "/sync/history/remove", body=_ids_body(args.type, args.ids))
    if args.as_json:
        print_json(result)
        return 0
    print(_render_write(result, "Rimozione dalla cronologia"))
    return 0


# ---------------------------------------------------------------- playback

def cmd_playback_list(args: argparse.Namespace) -> int:
    """Elenca gli elementi in riproduzione (playback progress)."""
    import client

    path = "/sync/playback" + (f"/{args.type}" if args.type else "")
    data = client.api("GET", path)
    if args.as_json:
        print_json(data)
        return 0
    if not data:
        print("Nessun elemento in riproduzione.")
        return 0
    for item in data:
        print(f"• {_item_label(item)}{_with_meta(item)}")
    return 0


def cmd_playback_remove(args: argparse.Namespace) -> int:
    """Rimuove un elemento dal playback progress."""
    import client

    if not str(args.id).isdigit():
        raise ValueError("L'ID del playback è un intero.")
    client.api("DELETE", f"/sync/playback/{args.id}")
    if args.as_json:
        print_json({"deleted": int(args.id)})
    else:
        print(f"✅ Playback {args.id} rimosso.")
    return 0


# ---------------------------------------------------------------- registration

def _add_json(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", dest="as_json", action="store_true", help="Output grezzo in formato JSON.")


def _add_type_ids(parser: argparse.ArgumentParser, help_type: str) -> None:
    parser.add_argument("type", choices=WRITE_TYPES, help=help_type)
    parser.add_argument("ids", nargs="+", help="Uno o più ID: Trakt, slug, IMDb (tt…), tmdb:… o tvdb:…")


def register(subparsers: argparse._SubParsersAction) -> None:
    wl = subparsers.add_parser("watchlist", help="Watchlist: elenca, aggiungi o rimuovi.", description="Gestione watchlist Trakt.")
    wl_sub = wl.add_subparsers(dest="watchlist_command", required=True, metavar="<sottocomando>")

    p = wl_sub.add_parser("list", help="Elenca la watchlist.")
    p.add_argument("--type", choices=LIB_TYPES, help="Filtra per tipo.")
    p.add_argument("--sort", choices=("rank", "added", "released", "title"), help="Ordinamento (richiede --type).")
    p.add_argument("--limit", type=int, default=20, metavar="N", help="Numero massimo di elementi (default: 20).")
    p.add_argument("--page", type=int, default=1, metavar="N", help="Numero di pagina (default: 1).")
    _add_json(p)
    p.set_defaults(func=cmd_watchlist_list)

    p = wl_sub.add_parser("add", help="Aggiunge elementi alla watchlist.")
    _add_type_ids(p, "Tipo di elemento da aggiungere.")
    _add_json(p)
    p.set_defaults(func=cmd_watchlist_add)

    p = wl_sub.add_parser("remove", help="Rimuove elementi dalla watchlist.")
    _add_type_ids(p, "Tipo di elemento da rimuovere.")
    _add_json(p)
    p.set_defaults(func=cmd_watchlist_remove)

    col = subparsers.add_parser("collection", help="Raccolta: elenca, aggiungi o rimuovi.", description="Gestione raccolta Trakt.")
    col_sub = col.add_subparsers(dest="collection_command", required=True, metavar="<sottocomando>")

    p = col_sub.add_parser("list", help="Elenca la raccolta.")
    p.add_argument("--type", choices=("movies", "shows"), default="movies", help="Tipo: movies o shows (default: movies).")
    p.add_argument("--metadata", action="store_true", help="Includi i metadati dei media (extended=metadata).")
    _add_json(p)
    p.set_defaults(func=cmd_collection_list)

    p = col_sub.add_parser("add", help="Aggiunge elementi alla raccolta.")
    _add_type_ids(p, "Tipo di elemento da aggiungere.")
    p.add_argument("--collected-at", metavar="ISO", help="Data di raccolta UTC (es. 2026-01-31T20:00:00.000Z).")
    _add_json(p)
    p.set_defaults(func=cmd_collection_add)

    p = col_sub.add_parser("remove", help="Rimuove elementi dalla raccolta.")
    _add_type_ids(p, "Tipo di elemento da rimuovere.")
    _add_json(p)
    p.set_defaults(func=cmd_collection_remove)

    rat = subparsers.add_parser("ratings", help="Voti: elenca, aggiungi o rimuovi.", description="Gestione voti Trakt (1-10).")
    rat_sub = rat.add_subparsers(dest="ratings_command", required=True, metavar="<sottocomando>")

    p = rat_sub.add_parser("list", help="Elenca i voti espressi.")
    p.add_argument("--type", choices=LIB_TYPES + ("all",), default="all", help="Tipo di elemento (default: all).")
    p.add_argument("--rating", type=int, metavar="N", help="Filtra per voto specifico (1-10).")
    p.add_argument("--limit", type=int, default=20, metavar="N", help="Numero massimo di elementi (default: 20).")
    p.add_argument("--page", type=int, default=1, metavar="N", help="Numero di pagina (default: 1).")
    _add_json(p)
    p.set_defaults(func=cmd_ratings_list)

    p = rat_sub.add_parser("add", help="Assegna un voto a uno o più elementi.")
    _add_type_ids(p, "Tipo di elemento da votare.")
    p.add_argument("--rating", type=int, required=True, metavar="N", help="Voto da 1 a 10.")
    p.add_argument("--rated-at", metavar="ISO", help="Data del voto UTC (es. 2026-01-31T20:00:00.000Z).")
    _add_json(p)
    p.set_defaults(func=cmd_ratings_add)

    p = rat_sub.add_parser("remove", help="Rimuove il voto da uno o più elementi.")
    _add_type_ids(p, "Tipo di elemento di cui rimuovere il voto.")
    _add_json(p)
    p.set_defaults(func=cmd_ratings_remove)

    hist = subparsers.add_parser("history", help="Cronologia di visione: elenca, aggiungi o rimuovi.", description="Gestione cronologia Trakt.")
    hist_sub = hist.add_subparsers(dest="history_command", required=True, metavar="<sottocomando>")

    p = hist_sub.add_parser("list", help="Elenca la cronologia di visione.")
    p.add_argument("--type", choices=LIB_TYPES, help="Filtra per tipo.")
    p.add_argument("--item-id", metavar="ID", help="Filtra per ID Trakt del titolo (richiede --type).")
    p.add_argument("--start-at", metavar="ISO", help="Data inizio UTC (es. 2026-01-01T00:00:00.000Z).")
    p.add_argument("--end-at", metavar="ISO", help="Data fine UTC (es. 2026-01-31T23:59:59.000Z).")
    p.add_argument("--limit", type=int, default=20, metavar="N", help="Numero massimo di elementi (default: 20).")
    p.add_argument("--page", type=int, default=1, metavar="N", help="Numero di pagina (default: 1).")
    _add_json(p)
    p.set_defaults(func=cmd_history_list)

    p = hist_sub.add_parser("add", help="Aggiunge elementi alla cronologia.")
    _add_type_ids(p, "Tipo di elemento da aggiungere.")
    p.add_argument("--watched-at", metavar="ISO", help="Data di visione UTC (es. 2026-01-31T20:00:00.000Z).")
    _add_json(p)
    p.set_defaults(func=cmd_history_add)

    p = hist_sub.add_parser("remove", help="Rimuove voci dalla cronologia.")
    p.add_argument("type", nargs="?", choices=WRITE_TYPES, help="Tipo di elemento da rimuovere (con gli id).")
    p.add_argument("ids", nargs="*", help="ID degli elementi da rimuovere.")
    p.add_argument("--history-ids", nargs="+", metavar="ID", help="ID numerici delle singole voci di cronologia (campo id della lista).")
    p.add_argument("--all", action="store_true", help="Svuota l'intera cronologia di visione (operazione irreversibile).")
    _add_json(p)
    p.set_defaults(func=cmd_history_remove)

    from commands import history_import

    history_import.register_history(hist_sub)

    pb = subparsers.add_parser("playback", help="Playback progress: elenca o rimuovi.", description="Gestione playback progress Trakt.")
    pb_sub = pb.add_subparsers(dest="playback_command", required=True, metavar="<sottocomando>")

    p = pb_sub.add_parser("list", help="Elenca gli elementi in riproduzione.")
    p.add_argument("--type", choices=("movies", "episodes"), help="Filtra per tipo.")
    _add_json(p)
    p.set_defaults(func=cmd_playback_list)

    p = pb_sub.add_parser("remove", help="Rimuove un elemento dal playback progress.")
    p.add_argument("id", help="ID del playback item (campo id di 'playback list').")
    _add_json(p)
    p.set_defaults(func=cmd_playback_remove)
