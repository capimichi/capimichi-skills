#!/usr/bin/env python3
"""
Visualizzazione e ispezione rapida del carrello Amazon.it.
Utilizza la sessione salvata nella directory XDG.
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
)
from inspect_product import extract_asin


def get_cart_contents(headless: bool = True) -> Dict[str, Any]:
    cart_url = f"{AMAZON_BASE_URL}/gp/cart/view.html"
    context = launch_amazon_browser(headless=headless)
    page = context.pages[0] if context.pages else context.new_page()

    result: Dict[str, Any] = {
        "logged_in": False,
        "subtotal": "0,00 €",
        "items_count": 0,
        "items": [],
    }

    try:
        page.goto(cart_url, wait_until="domcontentloaded", timeout=20000)
        page.wait_for_timeout(1000)
        accept_cookies_if_present(page, timeout_ms=1000)

        login_status = check_amazon_login(page)
        result["logged_in"] = login_status["is_logged_in"]

        # Subtotale
        try:
            subtotal_elem = page.locator(
                "#sc-subtotal-amount-activecart .sc-price, #sc-subtotal-amount-buybox .sc-price, #sc-subtotal-amount-activecart"
            ).first
            if subtotal_elem.count() > 0:
                result["subtotal"] = subtotal_elem.inner_text(timeout=1000).strip().replace("\xa0", " ")
        except Exception:
            pass

        # Articoli attivi nel carrello (utilizziamo il form del carrello attivo per evitare elementi salvati per dopo o sponsorizzati)
        items = page.locator("#activeCartViewForm [data-asin]").all()
        for it in items:
            try:
                asin = it.get_attribute("data-asin") or ""
                if not asin or len(asin) != 10:
                    continue

                # Titolo
                title = ""
                title_elem = it.locator(".a-truncate-cut, .sc-product-title, a[href*='/dp/']").first
                if title_elem.count() > 0:
                    title = title_elem.inner_text(timeout=1000).strip()
                if not title:
                    continue

                # Prezzo
                price = "N/D"
                price_elem = it.locator(".sc-price, .sc-product-price, .a-price .a-offscreen").first
                if price_elem.count() > 0:
                    price = price_elem.inner_text(timeout=1000).strip().replace("\xa0", " ")

                # Quantità
                qty = "1"
                try:
                    qty_elem = it.locator(".sc-action-quantity legend, .sc-action-quantity, span.a-dropdown-prompt").first
                    if qty_elem.count() > 0:
                        txt = qty_elem.inner_text(timeout=800)
                        m = re.search(r"(\d+)", txt)
                        if m:
                            qty = m.group(1)
                except Exception:
                    pass

                result["items"].append({
                    "asin": asin,
                    "title": title,
                    "price": price,
                    "quantity": qty,
                })
            except Exception:
                continue

        result["items_count"] = len(result["items"])

        if not headless:
            print("[INFO] Finestra visibile: chiusura automatica tra 3 secondi...")
            page.wait_for_timeout(3000)

    finally:
        try:
            context.close()
        except Exception:
            pass

    return result


def add_to_cart(asin_or_url: str, quantity: int = 1, headless: bool = True) -> Dict[str, Any]:
    """
    Aggiunge un articolo al carrello, riusando la sessione persistente.

    Args:
        asin_or_url: ASIN da 10 caratteri oppure URL completo del prodotto.
        quantity: pezzi da aggiungere (minimo 1).
        headless: se False apre una finestra visibile.

    Returns:
        Dizionario con asin, url, title, quantity, added, logged_in, cart_count e message.
    """
    asin = extract_asin(asin_or_url)
    target_url = asin_or_url if asin_or_url.startswith("http") else f"{AMAZON_BASE_URL}/dp/{asin}"
    quantity = max(1, int(quantity))

    result: Dict[str, Any] = {
        "asin": asin,
        "url": target_url,
        "title": "",
        "quantity": quantity,
        "added": False,
        "logged_in": False,
        "cart_count": None,
        "message": "",
    }

    context = launch_amazon_browser(headless=headless)
    page = context.pages[0] if context.pages else context.new_page()

    try:
        page.goto(target_url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(1200)
        accept_cookies_if_present(page)

        result["logged_in"] = check_amazon_login(page)["is_logged_in"]

        try:
            title_elem = page.locator("#productTitle").first
            if title_elem.count() > 0:
                result["title"] = title_elem.inner_text(timeout=2000).strip()
        except Exception:
            pass

        # Quantità: il select del buybox esiste solo per alcuni prodotti.
        if quantity > 1:
            try:
                qty_select = page.locator("#quantity, select[name='quantity']").first
                if qty_select.count() > 0:
                    qty_select.select_option(str(quantity), timeout=2000)
                    page.wait_for_timeout(600)
            except Exception:
                pass

        try:
            page.wait_for_selector("#add-to-cart-button", timeout=15000)
        except Exception:
            result["message"] = "Pulsante 'Aggiungi al carrello' non presente: prodotto non acquistabile o pagina cambiata."
            return result

        page.click("#add-to-cart-button")
        page.wait_for_timeout(3500)

        # Amazon propone una garanzia/protezione acquisti subito dopo l'aggiunta.
        for selector in [
            "#attachSiNoCoverage",
            "#siNoCoverage",
            "input[name='continue'][value*='No']",
            "button[name='continue']",
        ]:
            try:
                button = page.locator(selector).first
                if button.is_visible(timeout=1200):
                    button.click()
                    page.wait_for_timeout(1800)
                    break
            except Exception:
                continue

        body = _normalize_text(page.inner_text("body")[:6000])
        result["added"] = (
            "aggiunto al carrello" in body
            or "/cart/" in page.url
            or "subtotale carrello" in body
        )

        try:
            count_elem = page.locator("#nav-cart-count").first
            if count_elem.count() > 0:
                result["cart_count"] = count_elem.inner_text(timeout=1000).strip()
        except Exception:
            pass

        if not result["added"]:
            result["message"] = "Aggiunta non confermata dalla pagina: verificare il carrello."
        elif not result["logged_in"]:
            result["message"] = "Aggiunto, ma senza login il carrello ospite non viene conservato."

        if not headless:
            print("[INFO] Finestra visibile: chiusura automatica tra 3 secondi...")
            page.wait_for_timeout(3000)
    finally:
        try:
            context.close()
        except Exception:
            pass

    return result


def _normalize_text(text: str) -> str:
    return " ".join((text or "").split()).lower()


def main():
    parser = argparse.ArgumentParser(description="Ispeziona il carrello di Amazon.it")
    parser.add_argument("--visible", action="store_true", help="Mostra il browser")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    data = get_cart_contents(headless=not args.visible)

    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return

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


if __name__ == "__main__":
    main()
