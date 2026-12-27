#!/usr/bin/env python3
"""
Amazon CLI Entrypoint.
Automazione e navigazione su Amazon.it con CloakBrowser: login, stato sessione, ricerca, ispezione prodotti, recensioni, carrello (lettura e aggiunta), liste dei desideri (lettura, aggiunta e rimozione) e ordini.
"""

import argparse
import json
import sys
from pathlib import Path

# Assicura import dei moduli locali
current_dir = Path(__file__).resolve().parent
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))

SORT_CHOICES = ["relevanceblender", "price-asc-rank", "price-desc-rank", "review-rank"]


def cmd_login(args: argparse.Namespace) -> int:
    from login import run_manual_login
    run_manual_login()
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    from browser import launch_amazon_browser, check_amazon_login, accept_cookies_if_present, AMAZON_BASE_URL
    print("Verifica stato di autenticazione...")
    context = launch_amazon_browser(headless=not args.visible)
    try:
        page = context.new_page()
        page.goto(AMAZON_BASE_URL, wait_until="domcontentloaded", timeout=20000)
        accept_cookies_if_present(page)
        status = check_amazon_login(page)
        if status["is_logged_in"]:
            print(f"🟢 Sessione autenticata: {status['user_greeting']}")
        else:
            print(f"🟡 Non autenticato: {status['user_greeting']}. Esegui 'cli.py login'.")
    finally:
        context.close()
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    from search import search_amazon
    results = search_amazon(query=args.query, limit=args.limit, headless=not args.visible, sort=args.sort)

    if args.as_json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return 0

    print("=" * 75)
    print(f"🔍 RISULTATI RICERCA AMAZON.IT PER: '{args.query}' (Trovati: {len(results)})")
    print("=" * 75)

    if not results:
        print("Nessun prodotto trovato o pagina protetta da verifica.")
        return 0

    for idx, item in enumerate(results, start=1):
        prime_badge = " [⚡ Prime]" if item["is_prime"] else ""
        spon_badge = " [Sponsorizzato]" if item["is_sponsored"] else ""
        badge_str = f" [{item['badge']}]" if item["badge"] else ""

        print(f"\n{idx}. {item['title'][:90]}...")
        print(f"   💰 Prezzo: {item['price']}{prime_badge}{badge_str}{spon_badge}")
        print(f"   ⭐ Valutazione: {item['rating']} ({item['reviews_count']} recensioni)")
        print(f"   🆔 ASIN: {item['asin']}")
        if item["url"]:
            print(f"   🔗 Link: {item['url']}")

    print("\n" + "=" * 75)
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    from inspect_product import inspect_product
    info = inspect_product(args.target, headless=not args.visible)

    if args.as_json:
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return 0

    print("=" * 75)
    print(f"📦 SCHEDA PRODOTTO: {info['title'] or 'Titolo non rilevato'}")
    print("=" * 75)
    print(f"🆔 ASIN:          {info['asin']}")
    print(f"💰 Prezzo:        {info['price'] or 'N/D'}")
    print(f"📦 Disponibilità: {info['availability'] or 'N/D'}")
    if info["seller"]:
        print(f"🏪 Venditore:     {info['seller']}")
    if info["rating"]:
        print(f"⭐ Valutazione:   {info['rating']} ({info['reviews_count']})")
    print(f"🔗 Link:          {info['url']}")

    if info["bullet_points"]:
        print("\n📝 Caratteristiche principali:")
        for pt in info["bullet_points"][:5]:
            print(f"  • {pt}")
    print("=" * 75)
    return 0


def cmd_cart(args: argparse.Namespace) -> int:
    from cart import get_cart_contents
    data = get_cart_contents(headless=not args.visible)

    if args.as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    print("=" * 70)
    print("🛒 CARRELLO AMAZON.IT")
    print("=" * 70)
    status_icon = "🟢 Connesso" if data["logged_in"] else "🟡 Anonimo / Non loggato"
    print(f"Stato sessione:  {status_icon}")
    print(f"Numero articoli: {data['items_count']}")
    print(f"Subtotale:       {data['subtotal']}")
    print("-" * 70)

    if not data["items"]:
        print("Il carrello è vuoto.")
    else:
        for idx, item in enumerate(data["items"], 1):
            print(f"{idx}. {item['title'][:80]}")
            print(f"   💰 Prezzo: {item['price']}  |  🔢 Quantità: {item['quantity']}  |  🆔 ASIN: {item['asin']}")

    print("=" * 70)
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    from cart import add_to_cart
    data = add_to_cart(args.target, quantity=args.quantity, headless=not args.visible)

    if args.as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    print("=" * 70)
    print("🛒 AGGIUNTA AL CARRELLO AMAZON.IT")
    print("=" * 70)
    print(f"🆔 ASIN:      {data['asin']}")
    if data["title"]:
        print(f"📦 Articolo:  {data['title'][:100]}")
    print(f"🔢 Quantità:  {data['quantity']}")
    print(f"🟢 Esito:     {'aggiunto' if data['added'] else 'NON confermato'}")
    if data["cart_count"] is not None:
        print(f"🧺 Carrello:  {data['cart_count']} articolo/i")
    if data["message"]:
        print(f"ℹ️  {data['message']}")
    print(f"🔗 Link:      {data['url']}")
    print("=" * 70)
    return 0


def cmd_reviews(args: argparse.Namespace) -> int:
    from reviews import get_reviews
    data = get_reviews(args.target, pages=args.pages, headless=not args.visible)

    reviews = data["reviews"]
    if args.max is not None:
        reviews = reviews[: args.max]
    data["reviews"] = reviews

    if args.as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    print("=" * 75)
    print(f"⭐ RECENSIONI AMAZON.IT — {data['asin']}")
    print("=" * 75)
    if data["rating"]:
        print(f"Valutazione: {data['rating']}" + (f" — {data['total_ratings']}" if data["total_ratings"] else ""))
    if not reviews:
        if data["blocked"]:
            print("❌ Pagina protetta da verifica: riprovare con --visible.")
        else:
            print("Nessuna recensione testuale trovata.")
        print("=" * 75)
        return 0

    print("-" * 75)
    for idx, rev in enumerate(reviews, 1):
        stars = "★" * int(round(rev["rating"])) + "☆" * (5 - int(round(rev["rating"])))
        verified = " · acquisto verificato" if rev["verified"] else ""
        print(f"\n{idx}. {stars} {rev['title'] or '(senza titolo)'}")
        meta = rev["date"] or ""
        if rev["author"]:
            meta = f"{meta} · {rev['author']}" if meta else rev["author"]
        print(f"   {meta}{verified}")
        if rev["body"]:
            print(f"   {rev['body'][:600]}")
        if rev["helpful"]:
            print(f"   👍 {rev['helpful']}")

    print("\n" + "=" * 75)
    return 0


def cmd_orders(args: argparse.Namespace) -> int:
    from orders import _print_orders_text, get_amazon_orders

    year = getattr(args, "year", None)
    if year is not None and not 1990 <= year <= 2100:
        print(f"Errore: anno non valido ({year}). Usa un anno reale, es. --year 2020.", file=sys.stderr)
        return 2

    data = get_amazon_orders(
        limit=args.limit,
        headless=not args.visible,
        fetch_details=not args.no_details,
        search=getattr(args, "search", None),
        year=year,
    )

    if args.as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    _print_orders_text(data)
    return 0


def cmd_order_show(args: argparse.Namespace) -> int:
    import re

    from orders import _print_order_detail_text, get_order_detail

    order_id = args.order_id.strip()
    if not re.fullmatch(r"(?:[0-9]{3}|D01)-[0-9]{7}-[0-9]{7}", order_id):
        print(
            f"Errore: '{order_id}' non è un ID ordine valido. "
            "Formato atteso: 407-0887448-1865939",
            file=sys.stderr,
        )
        return 2

    data = get_order_detail(order_id, headless=not args.visible)

    if args.as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    _print_order_detail_text(data)
    return 0


def cmd_lists(args: argparse.Namespace) -> int:
    from lists import _print_lists_text, get_wishlists

    data = get_wishlists(headless=not args.visible)

    if args.as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    _print_lists_text(data)
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    from lists import _print_wishlist_text, get_wishlist

    data = get_wishlist(args.list_ref, headless=not args.visible)

    if args.as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 2 if data["error"] else 0

    _print_wishlist_text(data)
    return 2 if data["error"] else 0


def cmd_list_add(args: argparse.Namespace) -> int:
    from lists import _print_list_add_text, add_to_wishlist

    data = add_to_wishlist(args.list_ref, args.target, headless=not args.visible)

    if args.as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 2 if data["error"] else 0

    _print_list_add_text(data)
    return 2 if data["error"] else 0


def cmd_list_remove(args: argparse.Namespace) -> int:
    from lists import _print_list_remove_text, remove_from_wishlist

    data = remove_from_wishlist(args.list_ref, args.target, headless=not args.visible)

    if args.as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 2 if data["error"] else 0

    _print_list_remove_text(data)
    return 2 if data["error"] else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per l'automazione e navigazione su Amazon.it.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    login = sub.add_parser("login", help="Avvia il browser visibile per effettuare il login manuale su Amazon.it.")
    login.set_defaults(func=cmd_login)

    status = sub.add_parser("status", help="Verifica se la sessione salvata nella directory XDG è autenticata.")
    status.add_argument("--visible", action="store_true", help="Mostra il browser invece di eseguire in headless.")
    status.set_defaults(func=cmd_status)

    search = sub.add_parser("search", help="Cerca prodotti su Amazon.it.")
    search.add_argument("query", help="Testo da cercare su Amazon.it.")
    search.add_argument("--limit", "-l", type=int, default=10, help="Numero massimo di risultati da mostrare (default: 10).")
    search.add_argument(
        "--sort",
        choices=SORT_CHOICES,
        default="relevanceblender",
        help="Criterio di ordinamento.",
    )
    search.add_argument("--visible", action="store_true", help="Mostra il browser durante l'esecuzione.")
    search.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    search.set_defaults(func=cmd_search)

    inspect = sub.add_parser("inspect", help="Ispeziona un prodotto per ASIN (10 caratteri) o URL.")
    inspect.add_argument("target", help="ASIN (10 caratteri) o URL del prodotto.")
    inspect.add_argument("--visible", action="store_true", help="Mostra il browser durante l'esecuzione.")
    inspect.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    inspect.set_defaults(func=cmd_inspect)

    cart = sub.add_parser("cart", help="Mostra il contenuto e subtotale del carrello Amazon.it.")
    cart.add_argument("--visible", action="store_true", help="Mostra il browser durante l'esecuzione.")
    cart.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    cart.set_defaults(func=cmd_cart)

    add = sub.add_parser("add", help="Aggiunge un articolo al carrello per ASIN (10 caratteri) o URL.")
    add.add_argument("target", help="ASIN (10 caratteri) o URL del prodotto.")
    add.add_argument("--quantity", "-q", type=int, default=1, help="Pezzi da aggiungere (default: 1).")
    add.add_argument("--visible", action="store_true", help="Mostra il browser durante l'esecuzione.")
    add.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    add.set_defaults(func=cmd_add)

    reviews = sub.add_parser("reviews", help="Legge le recensioni di un prodotto per ASIN o URL.")
    reviews.add_argument("target", help="ASIN (10 caratteri) o URL del prodotto.")
    reviews.add_argument("--pages", "-p", type=int, default=1, help="Pagine di recensioni da leggere, 10 per pagina (default: 1).")
    reviews.add_argument("--max", "-m", type=int, default=None, help="Numero massimo di recensioni da mostrare.")
    reviews.add_argument("--visible", action="store_true", help="Mostra il browser durante l'esecuzione.")
    reviews.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    reviews.set_defaults(func=cmd_reviews)

    orders = sub.add_parser(
        "orders",
        help="Elenco, ricerca per parola chiave o per anno degli ordini (richiede sessione autenticata).",
    )
    orders.add_argument("--limit", "-l", type=int, default=5, help="Numero massimo di ordini da mostrare (default: 5).")
    orders.add_argument(
        "--search",
        "-s",
        metavar="TESTO",
        help="Cerca nello storico ordini per parola chiave (es. \"lavatrice\").",
    )
    orders.add_argument(
        "--year",
        "-y",
        type=int,
        metavar="ANNO",
        help="Filtra per anno di acquisto (es. 2020). Combinabile con --search.",
    )
    orders.add_argument("--visible", action="store_true", help="Mostra il browser durante l'esecuzione.")
    orders.add_argument(
        "--no-details",
        action="store_true",
        help="Non aprire il dettaglio ordine (più veloce, elenca solo gli articoli visibili in lista).",
    )
    orders.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    orders.set_defaults(func=cmd_orders)

    orders_sub = orders.add_subparsers(dest="orders_command", metavar="<sottocomando>")
    show = orders_sub.add_parser("show", help="Mostra il dettaglio completo di un singolo ordine.")
    show.add_argument("order_id", help="ID ordine, es. 407-0887448-1865939.")
    show.add_argument(
        "--visible",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Mostra il browser durante l'esecuzione.",
    )
    show.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Output in formato JSON.",
    )
    show.set_defaults(func=cmd_order_show)

    lists = sub.add_parser("lists", help="Elenca le liste dei desideri dell'account Amazon.it.")
    lists.add_argument("--visible", action="store_true", help="Mostra il browser durante l'esecuzione.")
    lists.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    lists.set_defaults(func=cmd_lists)

    list_cmd = sub.add_parser("list", help="Mostra il contenuto di una lista dei desideri (per ID o nome esatto).")
    list_cmd.add_argument("list_ref", help="ID della lista (13 caratteri) oppure nome esatto.")
    list_cmd.add_argument("--visible", action="store_true", help="Mostra il browser durante l'esecuzione.")
    list_cmd.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    list_cmd.set_defaults(func=cmd_list)

    add_list = sub.add_parser(
        "list-add",
        help="Aggiunge un articolo a una lista dei desideri. Modifica l'account: solo su richiesta esplicita.",
    )
    add_list.add_argument("list_ref", help="ID della lista (13 caratteri) oppure nome esatto.")
    add_list.add_argument("target", help="ASIN (10 caratteri) o URL del prodotto.")
    add_list.add_argument("--visible", action="store_true", help="Mostra il browser durante l'esecuzione.")
    add_list.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    add_list.set_defaults(func=cmd_list_add)

    remove_list = sub.add_parser(
        "list-remove",
        help="Toglie un articolo da una lista dei desideri. Modifica l'account: solo su richiesta esplicita.",
    )
    remove_list.add_argument("list_ref", help="ID della lista (13 caratteri) oppure nome esatto.")
    remove_list.add_argument("target", help="ASIN (10 caratteri) o URL del prodotto.")
    remove_list.add_argument("--visible", action="store_true", help="Mostra il browser durante l'esecuzione.")
    remove_list.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    remove_list.set_defaults(func=cmd_list_remove)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
