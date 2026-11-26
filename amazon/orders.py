#!/usr/bin/env python3
"""
Consultazione degli ordini recenti su Amazon.it.
Richiede una sessione autenticata salvata tramite 'login.py'.

La pagina "I miei ordini" mostra solo una parte degli articoli di ogni ordine
(e nasconde il resto in un carosello "Previous/Next page"). Per ottenere
l'elenco completo dei prodotti il modulo apre la pagina di dettaglio del
singolo ordine, dove ogni articolo è contenuto in un blocco `.a-fixed-left-grid`.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from browser import (
    AMAZON_BASE_URL,
    accept_cookies_if_present,
    check_amazon_login,
    launch_amazon_browser,
    take_screenshot,
)

ORDER_ID_RE = re.compile(
    r"(?:ORDINE\s*#|Ordine\s*n\.?)\s*([0-9]{3}-[0-9]{7}-[0-9]{7}|D01-[0-9]{7}-[0-9]{7})",
    re.IGNORECASE,
)
ORDER_DATE_RE = re.compile(
    r"(?:ORDINE EFFETTUATO IL:|ABBONAMENTO ADDEBITATO IN DATA)\s*\n?\s*"
    r"(\d{1,2}\s+\w+\s+\d{4})",
    re.IGNORECASE,
)
ORDER_TOTAL_RE = re.compile(r"TOTALE\s*\n?\s*([\d.,]+)\s*€", re.IGNORECASE)
RECIPIENT_RE = re.compile(r"INVIA A\s*\n\s*(.+)", re.IGNORECASE)
PRICE_RE = re.compile(r"(\d+[.,]\d{2})\s*€")
QUANTITY_RE = re.compile(r"^\s*(\d{1,3})\s*(?:\n|$)")

# Soglia minima per scartare link vuoti o etichette dell'interfaccia.
MIN_TITLE_LEN = 8
UI_LABELS = re.compile(
    r"^(visualizza|acquistalo|restituisci|traccia|ricevi|problemi|altre opzioni|"
    r"condividi|fai una domanda|scrivi una recensione|vedi il tuo articolo)",
    re.IGNORECASE,
)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _product_titles(scope) -> List[str]:
    """Estrae i titoli dei prodotti (link /dp/) da un locator, scartando il rumore UI."""
    titles: List[str] = []
    for link in scope.locator("a[href*='/dp/']").all():
        try:
            title = _clean(link.inner_text(timeout=800))
        except Exception:
            continue
        if len(title) < MIN_TITLE_LEN or UI_LABELS.match(title):
            continue
        if title not in titles:
            titles.append(title)
    return titles


def _parse_order_card(card) -> Dict[str, Any]:
    """Estrae ID, data, totale, destinatario e articoli visibili da una card ordine."""
    try:
        text = card.inner_text(timeout=3000)
    except Exception:
        text = ""

    order_id = ORDER_ID_RE.search(text)
    order_date = ORDER_DATE_RE.search(text)
    total = ORDER_TOTAL_RE.search(text)
    recipient = RECIPIENT_RE.search(text)

    return {
        "order_id": order_id.group(1) if order_id else "",
        "order_date": _clean(order_date.group(1)) if order_date else "",
        "total": total.group(1) if total else "",
        "recipient": _clean(recipient.group(1)) if recipient else "",
        "items": _product_titles(card),
        "items_detail": [],
    }


def _extract_items_from_detail(page, order_id: str) -> List[Dict[str, Any]]:
    """Apre la pagina di dettaglio dell'ordine ed estrae TUTTI gli articoli."""
    if not order_id:
        return []

    url = f"{AMAZON_BASE_URL}/gp/your-account/order-details?orderID={order_id}"
    page.goto(url, wait_until="domcontentloaded", timeout=25000)
    page.wait_for_timeout(900)

    items: List[Dict[str, Any]] = []
    for block in page.locator(".a-fixed-left-grid").all():
        try:
            text = block.inner_text(timeout=1200)
        except Exception:
            continue
        # I blocchi articolo contengono sempre venditore e/o info di reso.
        if "Venduto da" not in text and "Restituisci" not in text:
            continue

        titles = _product_titles(block)
        if not titles:
            continue
        title = max(titles, key=len)

        quantity = 1
        qty_match = QUANTITY_RE.match(text)
        if qty_match:
            try:
                quantity = int(qty_match.group(1))
            except ValueError:
                quantity = 1

        price = PRICE_RE.search(text)
        items.append(
            {
                "title": title,
                "quantity": quantity,
                "price": price.group(1) if price else "",
            }
        )

    # Deduplica mantenendo l'ordine di apparizione.
    unique: List[Dict[str, Any]] = []
    seen = set()
    for item in items:
        if item["title"] in seen:
            continue
        seen.add(item["title"])
        unique.append(item)
    return unique


def get_amazon_orders(
    limit: int = 5,
    headless: bool = True,
    fetch_details: bool = True,
) -> Dict[str, Any]:
    orders_url = f"{AMAZON_BASE_URL}/your-orders/orders"
    context = launch_amazon_browser(headless=headless)
    page = context.pages[0] if context.pages else context.new_page()

    result: Dict[str, Any] = {
        "logged_in": False,
        "orders_count": 0,
        "orders": [],
    }

    try:
        parsed_orders: List[Dict[str, Any]] = []
        start_index = 0

        # Amazon mostra 10 ordini per pagina: pagina finché non raggiungo il limite.
        while len(parsed_orders) < limit and start_index < 200:
            url = orders_url if start_index == 0 else f"{orders_url}?startIndex={start_index}"
            page.goto(url, wait_until="domcontentloaded", timeout=25000)
            page.wait_for_timeout(1200)
            accept_cookies_if_present(page, timeout_ms=1000)

            if start_index == 0:
                login_status = check_amazon_login(page)
                result["logged_in"] = login_status["is_logged_in"]

            try:
                page.wait_for_selector(".order-card", timeout=8000)
            except Exception:
                pass

            cards = page.locator(".order-card").all()
            if not cards:
                break

            for card in cards:
                if len(parsed_orders) >= limit:
                    break
                parsed_orders.append(_parse_order_card(card))

            start_index += len(cards)
            if len(cards) < 10:
                break

        if not parsed_orders and not result["logged_in"]:
            take_screenshot(page, "orders_login_required.png")
            return result

        if fetch_details:
            for order in parsed_orders:
                if not order["order_id"]:
                    continue
                try:
                    detail_items = _extract_items_from_detail(page, order["order_id"])
                except Exception:
                    detail_items = []
                if detail_items:
                    order["items_detail"] = detail_items
                    order["items"] = [item["title"] for item in detail_items]

        result["orders"] = parsed_orders
        result["orders_count"] = len(parsed_orders)

    finally:
        try:
            context.close()
        except Exception:
            pass

    return result


def main():
    parser = argparse.ArgumentParser(description="Mostra gli ordini recenti su Amazon.it")
    parser.add_argument("--limit", "-l", type=int, default=5, help="Numero di ordini da mostrare")
    parser.add_argument("--visible", action="store_true", help="Mostra il browser")
    parser.add_argument(
        "--no-details",
        action="store_true",
        help="Non aprire le pagine di dettaglio (più veloce, ma elenca solo gli articoli visibili in lista)",
    )
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    data = get_amazon_orders(
        limit=args.limit,
        headless=not args.visible,
        fetch_details=not args.no_details,
    )

    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return

    print("=" * 70)
    print("📦 I MIEI ORDINI AMAZON.IT")
    print("=" * 70)

    if not data["logged_in"]:
        print("❌ Non risulti autenticato!")
        print("Esegui prima lo script per effettuare il login manuale:")
        print("  python3 login.py")
        print("=" * 70)
        return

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


if __name__ == "__main__":
    main()
