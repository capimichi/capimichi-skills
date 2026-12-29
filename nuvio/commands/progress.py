#!/usr/bin/env python3
"""Progresso di visione Nuvio: elenco, aggiornamento, rimozione e report cronologia."""

import argparse
import csv
import sys

from commands._common import add_json, add_profile, checked_profile, episode_label, print_dry_run, print_json
from models import (
    build_progress_entry,
    group_report,
    normalize_content_type,
    parse_progress_item,
    to_ms,
)

TYPE_FILTERS = ("all", "movies", "series")
UPDATE_TYPES = ("movie", "series")
MIN_DELTA_HINT = (
    "ℹ️  Il server applica delta minimi (15 s di posizione, 30 s tra aggiornamenti): "
    "se il nuovo valore è troppo vicino a quello salvato, la chiamata può essere ignorata senza errore."
)


def _parse_position_ms(value: str, duration_sec: float | None) -> int:
    """Converte --position (secondi o 'NN%') in millisecondi; '%' richiede --duration."""
    text = str(value).strip()
    if text.endswith("%"):
        if duration_sec is None:
            raise ValueError("--position in percentuale richiede --duration.")
        try:
            pct = float(text[:-1])
        except ValueError as e:
            raise ValueError(f"Percentuale non valida: {value!r}.") from e
        if not 0 <= pct <= 100:
            raise ValueError("La percentuale di --position deve essere tra 0 e 100.")
        return int(round(duration_sec * 1000 * pct / 100))
    try:
        seconds = float(text)
    except ValueError as e:
        raise ValueError(f"Posizione non valida: {value!r} (secondi o NN%).") from e
    if seconds < 0:
        raise ValueError("--position non può essere negativo.")
    return int(round(seconds * 1000))


def _type_matches(item_type: str, media_type: str) -> bool:
    if media_type == "all":
        return True
    if media_type == "movies":
        return item_type == "movie"
    return item_type == "series"


def _resolve_title(client, item_type: str, content_id: str) -> str:
    """Titolo da Cinemeta se l'ID è IMDb, altrimenti l'ID stesso."""
    if content_id.startswith("tt"):
        return client.get_title(item_type, content_id)
    return content_id


def cmd_list(args: argparse.Namespace) -> int:
    """Elenca il progresso di visione salvato."""
    import client

    args_data: dict = {"p_profile_id": checked_profile(args.profile)}
    if args.limit is not None:
        args_data["p_limit"] = args.limit
    rows = client.rpc("sync_pull_watch_progress", args_data) or []
    items = []
    for raw in rows:
        ctype = normalize_content_type(raw.get("content_type"))
        if not _type_matches(ctype, args.media_type):
            continue
        items.append(parse_progress_item(raw, title=_resolve_title(client, ctype, raw.get("content_id", ""))))
        if args.limit is not None and len(items) >= args.limit:
            break
    if args.as_json:
        print_json(items)
        return 0
    if not items:
        print("Nessun progresso di visione salvato.")
        return 0
    for item in items:
        state = "Completato" if item["is_completed"] else f"{item['progress_percent']}%"
        print(
            f"• {item['title']} [{item['id']}]{episode_label(item['season'], item['episode'])}"
            f" · {state} · {item['last_watched']}"
        )
    return 0


def cmd_update(args: argparse.Namespace) -> int:
    """Registra/aggiorna il progresso di visione di un contenuto."""
    import client

    profile = checked_profile(args.profile)
    season, episode = args.season, args.episode
    if episode is not None and season is None:
        raise ValueError("--episode richiede --season.")
    position_ms = _parse_position_ms(args.position, args.duration)
    duration_ms = int(round(args.duration * 1000)) if args.duration is not None else 0
    if args.duration is not None and args.duration < 0:
        raise ValueError("--duration non può essere negativo.")
    content_type = args.type or ("series" if season is not None else "movie")
    entry = build_progress_entry(
        args.content_id, content_type, position_ms, duration_ms,
        last_watched=to_ms(args.last_watched) if args.last_watched else None,
        season=season, episode=episode, video_id=args.video_id,
    )
    if args.dry_run:
        print_dry_run({"p_entries": [entry]}, "sync_push_watch_progress", profile, args.as_json)
        return 0
    client.rpc("sync_push_watch_progress", {"p_entries": [entry], "p_profile_id": profile})
    if args.as_json:
        print_json({"updated": entry, "profile_id": profile})
        return 0
    print(f"✅ Progresso inviato per {args.content_id}{episode_label(season, episode)} (profilo {profile}).")
    print(MIN_DELTA_HINT)
    print("ℹ️  Il server può anche creare una voce in 'watched' quando il contenuto risulta completato.")
    return 0


def cmd_remove(args: argparse.Namespace) -> int:
    """Rimuove una voce di progresso dalla chiave progress_key."""
    import client

    profile = checked_profile(args.profile)
    if args.dry_run:
        print_dry_run({"p_keys": [args.progress_key]}, "sync_delete_watch_progress", profile, args.as_json)
        return 0
    client.rpc("sync_delete_watch_progress", {"p_keys": [args.progress_key], "p_profile_id": profile})
    if args.as_json:
        print_json({"deleted": args.progress_key, "profile_id": profile})
        return 0
    print(f"✅ Progresso rimosso: {args.progress_key} (profilo {profile}).")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    """Genera il report delle serie TV e film guardati su Nuvio."""
    import client

    profile = checked_profile(args.profile)
    if args.as_json:
        args.out_format = "json"
    rows = client.rpc("sync_pull_watch_progress", {"p_profile_id": profile}) or []
    items = []
    for raw in rows:
        ctype = normalize_content_type(raw.get("content_type"))
        if not _type_matches(ctype, args.media_type):
            continue
        items.append(parse_progress_item(raw, title=_resolve_title(client, ctype, raw.get("content_id", ""))))
        if args.limit is not None and len(items) >= args.limit:
            break

    if args.out_format == "json":
        print_json(items)
        return 0

    grouped = group_report(items)
    if args.out_format == "csv":
        fields = list(grouped["csv_rows"][0].keys()) if grouped["csv_rows"] else [
            "id", "title", "type", "season", "episode",
            "last_watched", "progress_percent", "is_completed",
        ]
        writer = csv.DictWriter(sys.stdout, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(grouped["csv_rows"])
        return 0

    series_list = grouped["series"]
    movies_list = grouped["movies"]
    print("=" * 70)
    print(f"📊 REPORT NUVIO - Totale elementi: {len(items)}")
    print("=" * 70)
    if args.media_type in ("all", "series"):
        print(f"\n📺 SERIE TV ({len(series_list)} elementi):")
        print("-" * 70)
        if not series_list:
            print("  Nessuna serie TV trovata.")
        for item in series_list:
            ep_str = episode_label(item.get("season"), item.get("episode")).strip() or "N/A"
            status = "Completato" if item["is_completed"] else f"In corso ({item['progress_percent']}%)"
            print(f"• {item['title']} [{item['id']}] - {ep_str}")
            print(f"  - Stato: {status}")
            print(f"  - Data ultima visione: {item['last_watched']}")
            print()
    if args.media_type in ("all", "movie"):
        print(f"\n🎬 FILM ({len(movies_list)} elementi):")
        print("-" * 70)
        if not movies_list:
            print("  Nessun film trovato.")
        for item in movies_list:
            status = "Completato" if item["is_completed"] else f"In corso ({item['progress_percent']}%)"
            print(f"• {item['title']} [{item['id']}]")
            print(f"  - Stato: {status}")
            print(f"  - Data ultima visione: {item['last_watched']}")
            print()
    return 0


def _add_type_filter(parser) -> None:
    parser.add_argument("--type", dest="media_type", choices=TYPE_FILTERS, default="all",
                        metavar="{all,series,movie}", help="Filtra per tipo (default: all).")


def register(subparsers: argparse._SubParsersAction) -> None:
    progress = subparsers.add_parser(
        "progress", help="Progresso di visione: elenca, aggiorna o rimuovi voci.",
        description="Gestione di watch_progress su Nuvio (lettura e scrittura).",
    )
    sub = progress.add_subparsers(dest="progress_command", required=True, metavar="<sottocomando>")

    p = sub.add_parser("list", help="Elenca il progresso di visione salvato.")
    add_profile(p)
    _add_type_filter(p)
    p.add_argument("--limit", type=int, default=None, metavar="N", help="Numero massimo di elementi.")
    add_json(p)
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("update", help="Registra o aggiorna il progresso di un contenuto.")
    p.add_argument("content_id", help="ID del contenuto (es. tt0944947).")
    p.add_argument("--position", required=True, metavar="SEC|NN%",
                   help="Posizione in secondi oppure percentuale (es. 75%%; richiede --duration).")
    p.add_argument("--duration", type=float, default=None, metavar="SEC",
                   help="Durata totale in secondi (obbligatoria se --position è percentuale).")
    p.add_argument("--type", choices=UPDATE_TYPES, default=None,
                   help="Tipo contenuto (default: series se c'è --season, altrimenti movie).")
    p.add_argument("--season", type=int, default=None, metavar="N", help="Numero stagione (serie).")
    p.add_argument("--episode", type=int, default=None, metavar="N", help="Numero episodio (richiede --season).")
    p.add_argument("--video-id", default=None, metavar="ID", help="ID del video/episodio (opzionale).")
    p.add_argument("--last-watched", default=None, metavar="ISO",
                   help="Data/ora visione in ISO 8601 (default: adesso).")
    add_profile(p)
    p.add_argument("--dry-run", action="store_true", help="Stampa il payload RPC senza inviarlo.")
    add_json(p)
    p.set_defaults(func=cmd_update)

    p = sub.add_parser("remove", help="Rimuove una voce di progresso tramite progress_key.")
    p.add_argument("progress_key", help="Chiave (es. tt0944947_s01e01 o tt0133093).")
    add_profile(p)
    p.add_argument("--dry-run", action="store_true", help="Stampa il payload RPC senza inviarlo.")
    add_json(p)
    p.set_defaults(func=cmd_remove)

    p = subparsers.add_parser("report", help="Report delle serie TV e film guardati su Nuvio.")
    add_profile(p)
    _add_type_filter(p)
    p.add_argument("--format", dest="out_format", choices=["text", "json", "csv"], default="text",
                   metavar="{text,json,csv}", help="Formato di output (default: text).")
    p.add_argument("--json", dest="as_json", action="store_true", help="Scorciatoia per --format json.")
    p.add_argument("--limit", type=int, default=50, metavar="N",
                   help="Numero massimo di elementi da mostrare (default: 50).")
    p.set_defaults(func=cmd_report)
