#!/usr/bin/env python3
"""
AllKeyShop CLI - Ricerca giochi, offerte del giorno, dettaglio offerte e storico prezzi.
"""

import argparse
import json
import sys

import client
import models
from models import AksError

MAX_LIMIT = models.MAX_PER_PAGE


def _money(value) -> str:
    return f"€{value:.2f}" if value is not None else "—"


def _pct(value) -> str:
    return f"-{value:.0f}%" if value is not None else "—"


def _trunc(text, width: int) -> str:
    text = "" if text is None else str(text)
    return text if len(text) <= width else text[: width - 1] + "…"


def _table(headers: list[str], rows: list[list[str]]) -> None:
    """Stampa una tabella semplice allineata a sinistra."""
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))
    print("  ".join(h.ljust(widths[i]) for i, h in enumerate(headers)).rstrip())
    for row in rows:
        print("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)).rstrip())


def _check_limit(limit: int) -> None:
    if not 1 <= limit <= MAX_LIMIT:
        raise AksError(f"--limit deve essere tra 1 e {MAX_LIMIT}.")


def _check_page(page: int) -> None:
    if page < 1:
        raise AksError("--page deve essere almeno 1.")


def _product_lines(products: list[dict], show_deal: bool = False) -> None:
    """Blocchi compatti: id, nome, piattaforma, anno, prezzo, negozio, sconto, link."""
    for index, product in enumerate(products, 1):
        year = (product.get("release_date") or "")[:4] or "—"
        kind = (
            f" [{product['type']}]" if product.get("type") not in (None, "game") else ""
        )
        parts = [f"[{product.get('id')}] {product.get('name')}{kind}"]
        parts.append(f"{(product.get('platform') or '—')}, {year}")
        offer = f"{_money(product.get('price'))} {product.get('merchant') or '—'} ({_pct(product.get('discount_percent'))})"
        if show_deal and product.get("official_price") is not None:
            offer += f", ufficiale {_money(product['official_price'])}"
        parts.append(offer)
        low = product.get("historical_low")
        if low and low.get("price") is not None:
            parts.append(
                f"min storico {_money(low['price'])} ({low.get('merchant') or '—'}, {low.get('date') or '—'})"
            )
        if product.get("voucher"):
            parts.append(f"coupon {product['voucher']}")
        print(f"{index:2d}. " + " — ".join(parts))
        if product.get("link"):
            print(f"    {product['link']}")


def cmd_search(args: argparse.Namespace) -> int:
    """Cerca giochi (o altri tipi) per nome e mostra le offerte migliori."""
    platform_ids = models.resolve_platform(args.platform)
    product_type = models.resolve_type(args.type)
    _check_limit(args.limit)
    _check_page(args.page)
    data = client.search(
        args.query,
        platform_ids=platform_ids,
        product_type=product_type,
        limit=args.limit,
        page=args.page,
    )
    products = [models.normalize_product(p) for p in data.get("products") or []]
    pagination = data.get("pagination") or {}
    if args.as_json:
        if not products and args.type.lower() == "game":
            print(
                "Nessun risultato tra i giochi; riprova con --type all.",
                file=sys.stderr,
            )
        print(
            json.dumps(
                {
                    "query": args.query,
                    "platform": args.platform,
                    "type": args.type,
                    "currency": models.CURRENCY,
                    "pagination": pagination,
                    "products": products,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    print(
        f"Risultati per '{args.query}': {pagination.get('total', len(products))} "
        f"(pagina {pagination.get('pagenum', args.page)}/{max(pagination.get('total_pages', 1), 1)})"
    )
    if not products:
        print("Nessun risultato.")
        if args.type.lower() == "game":
            print("Nessun risultato tra i giochi; riprova con --type all.")
        return 0
    _product_lines(products)
    return 0


def cmd_deals(args: argparse.Namespace) -> int:
    """Mostra le offerte del giorno (migliori sconti) filtrabili."""
    platform_ids = models.resolve_platform(args.platform)
    product_type = models.resolve_type(args.type)
    _check_limit(args.limit)
    _check_page(args.page)
    if args.max_price is not None and args.max_price < 0:
        raise AksError("--max-price deve essere un numero non negativo.")
    sort_field, sort_order = models.SORTS[args.sort]
    data = client.deals(
        platform_ids=platform_ids,
        product_type=product_type,
        max_price=args.max_price,
        sort_field=sort_field,
        sort_order=sort_order,
        limit=args.limit,
        page=args.page,
    )
    products = [models.normalize_product(p) for p in data.get("products") or []]
    pagination = data.get("pagination") or {}
    if args.as_json:
        print(
            json.dumps(
                {
                    "sort": args.sort,
                    "platform": args.platform,
                    "type": args.type,
                    "max_price": args.max_price,
                    "currency": models.CURRENCY,
                    "pagination": pagination,
                    "products": products,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    print(
        f"Offerte del giorno ({pagination.get('total', len(products))} totali, "
        f"pagina {pagination.get('pagenum', args.page)}/{max(pagination.get('total_pages', 1), 1)})"
    )
    if not products:
        print("Nessuna offerta.")
        return 0
    _product_lines(products, show_deal=True)
    return 0


def cmd_game(args: argparse.Namespace) -> int:
    """Dettaglio di un gioco: tutte le offerte per negozio con carta e PayPal."""
    product_id = models.parse_product_id(args.id)
    if args.limit < 0:
        raise AksError("--limit deve essere 0 (tutte) o un intero positivo.")
    product = models.normalize_product(client.catalog_product(product_id))
    page_data = client.product_page(product.get("link") or "")
    offers = models.normalize_offers(page_data)
    total = len(offers)
    shown = offers if args.limit == 0 else offers[: args.limit]
    best = offers[0] if offers else None
    if args.as_json:
        print(
            json.dumps(
                {
                    "currency": models.CURRENCY,
                    "product": product,
                    "offers_total": total,
                    "offers": shown,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    print(
        f"{product.get('name')} — {product.get('platform')} ({product.get('type')}) — id {product.get('id')}"
    )
    if product.get("release_date"):
        print(f"Uscita: {product['release_date']}")
    if product.get("link"):
        print(f"Link: {product['link']}")
    if product.get("cover"):
        print(f"Copertina: {product['cover']}")
    low = product.get("historical_low")
    if low and low.get("price") is not None:
        print(
            f"Minimo storico: {_money(low['price'])} su {low.get('merchant') or '—'} ({low.get('date') or '—'})"
        )
    if not offers:
        print("Nessuna offerta disponibile.")
        return 0
    exhausted = sum(1 for o in offers if not o["in_stock"])
    note = f"{total} offerte" + (
        f", di cui {exhausted} esaurite in fondo" if exhausted else ""
    )
    print(
        f"Offerte: {note} — mostrate {len(shown)} (ordinamento: disponibili, prezzo carta)"
    )
    headers = [
        "#",
        "CARTA",
        "PAYPAL",
        "NEGOZIO",
        "EDIZIONE",
        "REGIONE",
        "COUPON",
        "NOTE",
    ]
    rows = []
    for index, offer in enumerate(shown, 1):
        notes = []
        if not offer["in_stock"]:
            notes.append("[ESAURITO]")
        if offer["official"]:
            notes.append("[UFFICIALE]")
        if offer["account"]:
            notes.append("[ACCOUNT]")
        rows.append(
            [
                str(index),
                _money(offer["card_price"]),
                _money(offer["paypal_price"]),
                _trunc(offer["merchant"], 18),
                _trunc(offer["edition"], 16),
                _trunc(offer["region"], 24),
                _trunc(offer["coupon"], 14),
                " ".join(notes),
            ]
        )
    _table(headers, rows)
    if best and best.get("buy_url"):
        flag = " [ACCOUNT]" if best["account"] else ""
    print(
        f"Acquista (migliore offerta, {best.get('merchant')}{flag}): {best['buy_url']}"
    )
    print(
        "Link d'acquisto di ogni offerta disponibili con --json. Prezzi indicativi: verifica sul link."
    )
    return 0


def cmd_history(args: argparse.Namespace) -> int:
    """Storico prezzi: minimi storici e serie giornaliera recente."""
    product_id = models.parse_product_id(args.id)
    if args.days < 0:
        raise AksError("--days deve essere 0 (tutto) o un intero positivo.")
    history = models.normalize_history(client.price_history(product_id), product_id)
    daily = {
        party: models.filter_days(series, args.days)
        for party, series in history["daily"].items()
    }
    if args.as_json:
        print(
            json.dumps(
                {
                    "id": product_id,
                    "days": args.days,
                    "currency": models.CURRENCY,
                    "lows": history["lows"],
                    "daily": daily,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    labels = {"keyshop": "Keyshop", "official": "Ufficiale"}
    print(f"Storico prezzi — id {product_id} ({models.CURRENCY})")
    for party in ("keyshop", "official"):
        low = history["lows"].get(party)
        if low:
            print(
                f"Minimo storico {labels[party]}: {_money(low['price'])} — {low.get('merchant') or '—'} — "
                f"{low.get('date') or '—'} ({low.get('region') or '—'})"
            )
        else:
            print(f"Minimo storico {labels[party]}: —")
    window = f"ultimi {args.days} giorni" if args.days > 0 else "tutto lo storico"
    for party in ("keyshop", "official"):
        series = daily.get(party) or []
        if not series:
            continue
        print(
            f"\nSerie giornaliera {labels[party]} ({window}, {len(series)} segmenti):"
        )
        rows = [
            [
                str(s.get("from") or "—"),
                str(s.get("to") or "—"),
                _money(s.get("price")),
                _trunc(s.get("merchant") or "—", 18),
                _trunc(s.get("region") or "—", 24),
            ]
            for s in series
        ]
        _table(["DAL", "AL", "PREZZO", "NEGOZIO", "REGIONE"], rows)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per AllKeyShop: ricerca giochi, offerte del giorno, dettaglio offerte e storico prezzi.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    p_search = sub.add_parser("search", help="Cerca giochi o prodotti per nome.")
    p_search.add_argument("query", help="Nome (o parte del nome) del gioco o prodotto.")
    p_search.add_argument(
        "--platform",
        help="Piattaforma: pc, ps, xbox, switch, id OS (es. switch-2) o all (default).",
    )
    p_search.add_argument(
        "--type",
        default="game",
        help="Tipo: game (default), dlc, software, account, prepaids o all.",
    )
    p_search.add_argument(
        "--limit", type=int, default=10, help="Numero di risultati, 1-24 (default 10)."
    )
    p_search.add_argument(
        "--page", type=int, default=1, help="Pagina dei risultati (default 1)."
    )
    p_search.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="Output grezzo in formato JSON.",
    )
    p_search.set_defaults(func=cmd_search)

    p_deals = sub.add_parser("deals", help="Offerte del giorno (migliori sconti).")
    p_deals.add_argument(
        "--platform", help="Piattaforma: pc, ps, xbox, switch, id OS o all (default)."
    )
    p_deals.add_argument(
        "--type",
        default="game",
        help="Tipo: game (default), dlc, software, account, prepaids o all.",
    )
    p_deals.add_argument("--max-price", type=float, help="Prezzo massimo in EUR.")
    p_deals.add_argument(
        "--sort",
        choices=sorted(models.SORTS),
        default="score",
        help="Ordine: score (default), discount o recent.",
    )
    p_deals.add_argument(
        "--limit", type=int, default=15, help="Numero di offerte, 1-24 (default 15)."
    )
    p_deals.add_argument(
        "--page", type=int, default=1, help="Pagina dei risultati (default 1)."
    )
    p_deals.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="Output grezzo in formato JSON.",
    )
    p_deals.set_defaults(func=cmd_deals)

    p_game = sub.add_parser(
        "game",
        help="Dettaglio offerte di un prodotto (tutti i negozi, carta e PayPal).",
    )
    p_game.add_argument("id", help="ID prodotto AllKeyShop (es. 10539).")
    p_game.add_argument(
        "--limit",
        type=int,
        default=15,
        help="Offerte da mostrare: 15 (default) o 0 per tutte.",
    )
    p_game.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="Output grezzo in formato JSON.",
    )
    p_game.set_defaults(func=cmd_game)

    p_history = sub.add_parser(
        "history", help="Storico prezzi: minimi storici e serie giornaliera."
    )
    p_history.add_argument("id", help="ID prodotto AllKeyShop (es. 10539).")
    p_history.add_argument(
        "--days",
        type=int,
        default=30,
        help="Ultimi N giorni della serie: 30 (default) o 0 per tutto.",
    )
    p_history.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="Output grezzo in formato JSON.",
    )
    p_history.set_defaults(func=cmd_history)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (AksError, ValueError) as e:
        sys.exit(f"❌ {e}")
    except KeyboardInterrupt:
        sys.exit(130)
