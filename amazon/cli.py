#!/usr/bin/env python3
"""
Amazon CLI Entrypoint.
Automazione e navigazione su Amazon.it con CloakBrowser: login, stato sessione, ricerca, ispezione prodotti, carrello e ordini.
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


def cmd_orders(args: argparse.Namespace) -> int:
    from orders import get_amazon_orders
    data = get_amazon_orders(limit=args.limit, headless=not args.visible, fetch_details=not args.no_details)

    if args.as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    print("=" * 70)
    print("📦 I MIEI ORDINI AMAZON.IT")
    print("=" * 70)

    if not data["logged_in"]:
        print("❌ Non risulti autenticato!")
        print("Esegui prima il comando per effettuare il login manuale:")
        print("  python3 amazon/cli.py login")
        print("=" * 70)
        return 0

    print(f"Ordini estratti: {data['orders_count']}")
    print("-" * 70)

    if not data["orders"]:
        print("Nessun ordine trovato nella pagina recente.")
    else:
        for idx, o in enumerate(data["orders"], 1):
            print(f"\n{idx}. Ordine #{o['order_id'] or 'N/D'}")
            print(f"   📅 Data: {o['order_date'] or 'N/D'}  |  💰 Totale: {o['total'] or 'N/D'} €")
            if o["recipient"]:
                print(f"   👤 Destinatario: {o['recipient']}")
            if o.get("items_detail"):
                print("   Articoli:")
                for item in o["items_detail"]:
                    qty = f"{item['quantity']} × " if item["quantity"] > 1 else ""
                    price = f" — {item['price']} €" if item["price"] else ""
                    print(f"     • {qty}{item['title'][:80]}{price}")
            elif o["items"]:
                print("   Articoli:")
                for item in o["items"]:
                    print(f"     • {item[:80]}")

    print("\n" + "=" * 70)
    return 0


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

    orders = sub.add_parser("orders", help="Mostra gli ordini recenti su Amazon.it (richiede sessione autenticata).")
    orders.add_argument("--limit", "-l", type=int, default=5, help="Numero di ordini da mostrare (default: 5).")
    orders.add_argument("--visible", action="store_true", help="Mostra il browser durante l'esecuzione.")
    orders.add_argument(
        "--no-details",
        action="store_true",
        help="Non aprire il dettaglio ordine (più veloce, elenca solo gli articoli visibili in lista).",
    )
    orders.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    orders.set_defaults(func=cmd_orders)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
