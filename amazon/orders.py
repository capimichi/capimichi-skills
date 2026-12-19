#!/usr/bin/env python3
"""
Consultazione dello storico ordini su Amazon.it.
Richiede una sessione autenticata salvata tramite 'login.py'.

Amazon espone tre viste diverse, con markup diverso:

- lista ordini       /your-orders/orders            → blocchi `.order-card`
- ricerca storico    /your-orders/search?search=…   → blocchi `.a-fixed-left-grid`
  (paginata con `page=N`)
- dettaglio ordine   /gp/your-account/order-details → riepilogo + articoli

La ricerca testuale e il filtro per anno (`timeFilter=year-YYYY`) non sono
combinabili nell'URL: quando servono entrambi il filtro anno viene applicato
qui, in Python, sulla data di ogni risultato.
"""

import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus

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

ORDERS_URL = f"{AMAZON_BASE_URL}/your-orders/orders"
SEARCH_URL = f"{AMAZON_BASE_URL}/your-orders/search"
DETAIL_URL = f"{AMAZON_BASE_URL}/gp/your-account/order-details"

ORDER_ID_RE = re.compile(
    r"(?:ORDINE\s*#|Ordine\s*n\.?)\s*([0-9]{3}-[0-9]{7}-[0-9]{7}|D01-[0-9]{7}-[0-9]{7})",
    re.IGNORECASE,
)
ORDER_ID_HREF_RE = re.compile(r"orderID=([A-Z0-9]{3}-[0-9]{7}-[0-9]{7})")
ORDER_DATE_RE = re.compile(
    r"(?:ORDINE EFFETTUATO IL:|Ordine effettuato il:|ABBONAMENTO ADDEBITATO IN DATA)\s*"
    r"(\d{1,2}\s+\w+\s+\d{4})",
    re.IGNORECASE,
)
SEARCH_DATE_RE = re.compile(r"Ordinato in data\s+(\d{1,2}\s+\w+\s+\d{4})", re.IGNORECASE)
ORDER_TOTAL_RE = re.compile(r"TOTALE\s*:?\s*\n?\s*([\d.,]+)\s*€", re.IGNORECASE)
MATCH_COUNT_RE = re.compile(r"(\d+)\s+ordini? (?:corrispondent|effettuat)", re.IGNORECASE)
RECIPIENT_RE = re.compile(r"INVIA A\s*\n\s*(.+)", re.IGNORECASE)
PRICE_RE = re.compile(r"(\d+[.,]\d{2})\s*€")
QUANTITY_RE = re.compile(r"^\s*(\d{1,3})\s*(?:\n|$)")
PAGE_NUM_RE = re.compile(r"[?&]page=(\d+)")
STATUS_RE = re.compile(
    r"\b(Consegnato|In arrivo|Spedito|In preparazione|Annullato|Reso|Rimborsato)\b",
    re.IGNORECASE,
)

# Soglia minima per scartare link vuoti o etichette dell'interfaccia.
MIN_TITLE_LEN = 8
UI_LABELS = re.compile(
    r"^(visualizza|acquistalo|restituisci|traccia|ricevi|problemi|altre opzioni|"
    r"condividi|fai una domanda|scrivi una recensione|vedi il tuo articolo)",
    re.IGNORECASE,
)

# Pagine oltre questo limite non vengono richieste (protezione da loop).
MAX_PAGES = 50


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _year_of(date_text: str) -> Optional[int]:
    """Estrae l'anno da '12 agosto 2020'. Restituisce None se non è una data."""
    match = re.search(r"(\d{4})", date_text or "")
    return int(match.group(1)) if match else None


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
    if not order_id:
        # Fallback: l'ID è quasi sempre nel link al dettaglio.
        try:
            href = card.locator("a[href*='order-details?orderID=']").first.get_attribute("href")
        except Exception:
            href = ""
        order_id = ORDER_ID_HREF_RE.search(href or "") if href else None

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


def _parse_search_card(block) -> Optional[Dict[str, Any]]:
    """Estrae un risultato di ricerca dello storico ordini.

    Questo layout non ha `.order-card` né "ORDINE #": la data è in
    "Ordinato in data <data>" e l'ID solo nell'href di "Visualizza dettagli ordine".
    """
    try:
        href = block.locator("a[href*='order-details?orderID=']").first.get_attribute("href")
    except Exception:
        href = ""
    if not href:
        return None

    order_id = ORDER_ID_HREF_RE.search(href)
    if not order_id:
        return None

    try:
        text = block.inner_text(timeout=2000)
    except Exception:
        text = ""

    date_match = SEARCH_DATE_RE.search(text)
    return {
        "order_id": order_id.group(1),
        "order_date": _clean(date_match.group(1)) if date_match else "",
        "total": "",
        "recipient": "",
        "items": _product_titles(block),
        "items_detail": [],
    }


def _items_from_current_page(page) -> List[Dict[str, Any]]:
    """Estrae TUTTI gli articoli dalla pagina di dettaglio già caricata."""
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
                "title": max(titles, key=len),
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


def _fetch_order_page(page, order_id: str) -> Dict[str, Any]:
    """Apre il dettaglio dell'ordine ed estrae in un solo passaggio articoli e riepilogo."""
    page.goto(f"{DETAIL_URL}?orderID={order_id}", wait_until="domcontentloaded", timeout=25000)
    page.wait_for_timeout(1200)
    return {
        "items": _items_from_current_page(page),
        "meta": _extract_detail_meta(page),
    }


def _extract_detail_meta(page) -> Dict[str, Any]:
    """Estrae data, totale, stato e link fattura dalla pagina di dettaglio."""
    try:
        body = page.locator("body").inner_text(timeout=6000)
    except Exception:
        body = ""

    date_match = ORDER_DATE_RE.search(body)
    # Lo stato va cercato solo nell'intestazione dell'ordine: più in basso ci sono
    # i suggerimenti ("Consegna GRATUITA domani...") che non riguardano l'ordine.
    header = body.split("Venduto da")[0]
    status_match = STATUS_RE.search(header)

    # Il totale va cercato nel riepilogo (#od-subtotals) o, in mancanza,
    # dopo la riga "Subtotale articoli" per non prendere i totali dei suggerimenti.
    total = ""
    try:
        summary = page.locator("#od-subtotals")
        if summary.count():
            rows = summary.first.inner_text(timeout=2000)
            totals = re.findall(r"([\d.,]+)\s*€", rows)
            total = totals[-1] if totals else ""
    except Exception:
        pass
    if not total:
        after_subtotal = re.split(r"Subtotale articoli", body, maxsplit=1)
        if len(after_subtotal) == 2:
            total_match = re.search(r"Totale\s*:?\s*\n?\s*([\d.,]+)\s*€", after_subtotal[1])
            total = total_match.group(1) if total_match else ""

    invoice_url = ""
    invoice_available = False
    try:
        invoice = page.locator("a:has-text('Fattura')").first
        if invoice.count():
            href = invoice.get_attribute("href") or ""
            # Nella maggior parte degli ordini il link è `javascript:void(0)`
            # (apre un modale): non è un URL apribile.
            if href.startswith("/") or href.startswith(AMAZON_BASE_URL):
                invoice_url = href if href.startswith("http") else AMAZON_BASE_URL + href
            invoice_available = True
    except Exception:
        pass

    return {
        "order_date": _clean(date_match.group(1)) if date_match else "",
        "status": _clean(status_match.group(1)) if status_match else "",
        "total": total,
        "invoice_url": invoice_url,
        "invoice_available": invoice_available,
    }


def _search_orders(page, term: str, limit: int, year: Optional[int]) -> Dict[str, Any]:
    """Cerca nello storico ordini, pagina i risultati e filtra per anno."""
    collected: List[Dict[str, Any]] = []
    seen_ids = set()
    total_matches = None
    page_num = 1
    max_page = 1

    while page_num <= min(max_page, MAX_PAGES):
        url = f"{SEARCH_URL}?search={quote_plus(term)}&page={page_num}"
        page.goto(url, wait_until="domcontentloaded", timeout=25000)
        page.wait_for_timeout(1400)
        accept_cookies_if_present(page, timeout_ms=1000)

        if page_num == 1:
            try:
                body = page.locator("body").inner_text(timeout=5000)
            except Exception:
                body = ""
            count_match = MATCH_COUNT_RE.search(body)
            if count_match:
                total_matches = int(count_match.group(1))
            for link in page.locator(".a-pagination a[href*='page=']").all():
                try:
                    href = link.get_attribute("href") or ""
                except Exception:
                    continue
                found = PAGE_NUM_RE.search(href)
                if found:
                    max_page = max(max_page, int(found.group(1)))

        blocks = page.locator(".a-fixed-left-grid").all()
        if not blocks:
            break

        for block in blocks:
            order = _parse_search_card(block)
            if not order or order["order_id"] in seen_ids:
                continue
            # Con --year e --search insieme il filtro va applicato qui: Amazon
            # ignora `timeFilter` sulla pagina di ricerca.
            if year and _year_of(order["order_date"]) != year:
                continue
            seen_ids.add(order["order_id"])
            collected.append(order)
            if len(collected) >= limit:
                break

        if len(collected) >= limit:
            break
        page_num += 1

    return {"orders": collected, "total_matches": total_matches}


def _list_orders(page, limit: int, year: Optional[int]) -> Dict[str, Any]:
    """Elenca gli ordini recenti, eventualmente filtrati per anno, via startIndex."""
    collected: List[Dict[str, Any]] = []
    total_matches = None
    start_index = 0

    while len(collected) < limit and start_index < 200:
        url = ORDERS_URL
        params = []
        if year:
            params.append(f"timeFilter=year-{year}")
        if start_index:
            params.append(f"startIndex={start_index}")
        if params:
            url = f"{ORDERS_URL}?{'&'.join(params)}"
        page.goto(url, wait_until="domcontentloaded", timeout=25000)
        page.wait_for_timeout(1200)
        accept_cookies_if_present(page, timeout_ms=1000)

        if start_index == 0:
            try:
                body = page.locator("body").inner_text(timeout=5000)
            except Exception:
                body = ""
            count_match = MATCH_COUNT_RE.search(body)
            if count_match:
                total_matches = int(count_match.group(1))

        try:
            page.wait_for_selector(".order-card", timeout=8000)
        except Exception:
            pass

        cards = page.locator(".order-card").all()
        if not cards:
            break

        for card in cards:
            if len(collected) >= limit:
                break
            collected.append(_parse_order_card(card))

        start_index += len(cards)
        if len(cards) < 10:
            break

    return {"orders": collected, "total_matches": total_matches}


def get_amazon_orders(
    limit: int = 5,
    headless: bool = True,
    fetch_details: bool = True,
    search: Optional[str] = None,
    year: Optional[int] = None,
) -> Dict[str, Any]:
    """Restituisce gli ordini, dal più recente, con ricerca testuale e filtro per anno."""
    context = launch_amazon_browser(headless=headless)
    page = context.pages[0] if context.pages else context.new_page()

    result: Dict[str, Any] = {
        "logged_in": False,
        "orders_count": 0,
        "total_matches": None,
        "search": search or "",
        "year": year,
        "orders": [],
        "warning": "",
    }

    try:
        page.goto(ORDERS_URL, wait_until="domcontentloaded", timeout=25000)
        page.wait_for_timeout(1200)
        accept_cookies_if_present(page, timeout_ms=1000)
        login_status = check_amazon_login(page)
        result["logged_in"] = login_status["is_logged_in"]

        if not result["logged_in"]:
            take_screenshot(page, "orders_login_required.png")
            return result

        if search:
            found = _search_orders(page, search, limit, year)
            if found["total_matches"] is None:
                found["total_matches"] = len(found["orders"])
        else:
            found = _list_orders(page, limit, year)

        parsed_orders = found["orders"]
        result["total_matches"] = found["total_matches"]

        if not parsed_orders:
            # Distinguo "nessun risultato" da "layout cambiato": se la pagina non
            # espone nemmeno il conteggio ordini, la struttura non è quella attesa.
            has_links = page.locator("a[href*='order-details?orderID=']").count() > 0
            if not has_links and result["total_matches"] is None:
                take_screenshot(page, "orders_no_layout.png")
                result["warning"] = (
                    "Nessun ordine riconosciuto: il layout della pagina non è quello atteso. "
                    "Screenshot in $XDG_CACHE_HOME/amazon/screenshots/orders_no_layout.png"
                )

        if fetch_details:
            for order in parsed_orders:
                if not order["order_id"]:
                    continue
                try:
                    detail = _fetch_order_page(page, order["order_id"])
                except Exception:
                    detail = {"items": [], "meta": {}}
                detail_items = detail["items"]
                if detail_items:
                    order["items_detail"] = detail_items
                    order["items"] = [item["title"] for item in detail_items]
                # La ricerca storico non mostra totale/data nel primo layout:
                # li recupero dal dettaglio se mancano.
                if not order["total"]:
                    order["total"] = detail["meta"].get("total", "")
                if not order["order_date"]:
                    order["order_date"] = detail["meta"].get("order_date", "")

        result["orders"] = parsed_orders
        result["orders_count"] = len(parsed_orders)

    finally:
        try:
            context.close()
        except Exception:
            pass

    return result


def get_order_detail(order_id: str, headless: bool = True) -> Dict[str, Any]:
    """Restituisce il dettaglio completo di un singolo ordine dato il suo ID."""
    result: Dict[str, Any] = {
        "logged_in": False,
        "order_id": order_id,
        "order_date": "",
        "status": "",
        "total": "",
        "invoice_url": "",
        "invoice_available": False,
        "items_count": 0,
        "items_detail": [],
    }

    context = launch_amazon_browser(headless=headless)
    page = context.pages[0] if context.pages else context.new_page()

    try:
        page.goto(f"{DETAIL_URL}?orderID={order_id}", wait_until="domcontentloaded", timeout=25000)
        page.wait_for_timeout(1500)
        accept_cookies_if_present(page, timeout_ms=1000)

        login_status = check_amazon_login(page)
        result["logged_in"] = login_status["is_logged_in"]
        if not result["logged_in"]:
            take_screenshot(page, "order_detail_login_required.png")
            return result

        meta = _extract_detail_meta(page)
        result.update(meta)
        items = _items_from_current_page(page)
        result["items_detail"] = items
        result["items_count"] = len(items)
        if not items and not meta["order_date"]:
            take_screenshot(page, "order_detail_no_layout.png")
            result["warning"] = (
                "Ordine non riconosciuto: verifica l'ID o il layout della pagina non è quello atteso."
            )
    finally:
        try:
            context.close()
        except Exception:
            pass

    return result


def _print_orders_text(data: Dict[str, Any]) -> None:
    """Stampa in forma leggibile il risultato di una ricerca/elenco ordini."""
    print("=" * 70)
    if data.get("search") or data.get("year"):
        filters = []
        if data.get("search"):
            filters.append(f"ricerca: \"{data['search']}\"")
        if data.get("year"):
            filters.append(f"anno: {data['year']}")
        print(f"📦 ORDINI AMAZON.IT — {' · '.join(filters)}")
    else:
        print("📦 I MIEI ORDINI AMAZON.IT")
    print("=" * 70)

    if not data["logged_in"]:
        print("❌ Non risulti autenticato!")
        print("Esegui prima il comando per effettuare il login manuale:")
        print("  python3 $USER_SKILLS_DIR/amazon/cli.py login")
        print("=" * 70)
        return

    if data.get("total_matches") is not None:
        extra = " per la ricerca" if data.get("search") else ""
        print(f"Ordini corrispondenti{extra}: {data['total_matches']} (mostrati: {data['orders_count']})")
    else:
        print(f"Ordini estratti: {data['orders_count']}")
    print("-" * 70)

    if data.get("warning"):
        print(f"⚠️  {data['warning']}")

    if not data["orders"]:
        print("Nessun ordine trovato con questi criteri.")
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


def _print_order_detail_text(data: Dict[str, Any]) -> None:
    """Stampa in forma leggibile il dettaglio di un singolo ordine."""
    print("=" * 70)
    print(f"📦 ORDINE AMAZON.IT #{data['order_id']}")
    print("=" * 70)

    if not data["logged_in"]:
        print("❌ Non risulti autenticato! Esegui prima: cli.py login")
        print("=" * 70)
        return

    if data.get("warning"):
        print(f"⚠️  {data['warning']}")

    print(f"📅 Data:    {data['order_date'] or 'N/D'}")
    print(f"🚚 Stato:   {data['status'] or 'N/D'}")
    print(f"💰 Totale:  {data['total'] or 'N/D'} €")
    if data["invoice_url"]:
        print(f"🧾 Fattura: {data['invoice_url']}")
    elif data.get("invoice_available"):
        print("🧾 Fattura: disponibile (link nel dettaglio ordine su Amazon)")

    print("-" * 70)
    if not data["items_detail"]:
        print("Nessun articolo riconosciuto nella pagina.")
    else:
        print(f"Articoli ({data['items_count']}):")
        for item in data["items_detail"]:
            qty = f"{item['quantity']} × " if item["quantity"] > 1 else ""
            price = f" — {item['price']} €" if item["price"] else ""
            print(f"  • {qty}{item['title'][:100]}{price}")
    print("=" * 70)
