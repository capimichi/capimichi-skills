#!/usr/bin/env python3
"""Client HTTP per le API interne e le pagine prodotto di AllKeyShop."""

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from models import (
    API_BASE,
    CATALOG_PATH,
    CURRENCY,
    DEALS_FIELDS,
    DETAIL_FIELDS,
    HISTORY_DATABASE,
    HISTORY_PATH,
    LOCALE,
    MAX_PER_PAGE,
    SEARCH_FIELDS,
    AksError,
)

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
TIMEOUT = 20
MIN_INTERVAL = 0.5  # crawl-delay richiesto da llms.txt: max 2 richieste/s per processo
_LAST_REQUEST = 0.0
_PAGE_DATA_RE = re.compile(r"var\s+gamePageTrans\s*=\s*")


class AksHttpError(AksError):
    """Errore HTTP con codice, per distinguere 404 da altri errori."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def _throttle() -> None:
    """Attende il tempo residuo per rispettare l'intervallo minimo tra richieste."""
    global _LAST_REQUEST
    now = time.monotonic()
    wait = MIN_INTERVAL - (now - _LAST_REQUEST)
    if wait > 0:
        time.sleep(wait)
        now = time.monotonic()
    _LAST_REQUEST = now


def _get(path: str, params: dict | None = None) -> bytes:
    """GET su www.allkeyshop.com, con throttling e traduzione degli errori."""
    url = API_BASE + path
    if params:
        query = {k: v for k, v in params.items() if v is not None}
        if query:
            url += "?" + urllib.parse.urlencode(query)
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json, text/html;q=0.9",
        "Accept-Language": "en-US,en;q=0.9",
    }
    request = urllib.request.Request(url, headers=headers)
    _throttle()
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.read()
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        if e.code == 400:
            raise AksHttpError(
                f"Richiesta rifiutata dall'API: {_api_message(raw)}", e.code
            ) from None
        if e.code == 404:
            raise AksHttpError("Pagina non trovata.", e.code) from None
        raise AksHttpError(f"Errore HTTP {e.code} da AllKeyShop.", e.code) from None
    except urllib.error.URLError as e:
        raise AksError(f"Errore di rete verso AllKeyShop: {e.reason}") from None
    except TimeoutError:
        raise AksError("Timeout della richiesta verso AllKeyShop.") from None


def _api_message(raw: str) -> str:
    """Messaggio leggibile da una risposta di errore (JSON o testo)."""
    try:
        data = json.loads(raw)
    except ValueError:
        return raw.strip()[:300] or "errore sconosciuto"
    if isinstance(data, dict):
        message = data.get("message") or data.get("error")
        if message:
            return str(message)
    return raw.strip()[:300] or "errore sconosciuto"


def _decode_json(raw: bytes, what: str) -> dict:
    """Decodifica una risposta JSON in dizionario."""
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise AksError(f"Risposta JSON non valida da {what}.") from None
    if not isinstance(data, dict):
        raise AksError(f"Risposta inattesa da {what}.")
    return data


def _catalog_params(**extra) -> dict:
    """Parametri base comuni alle query del catalogo."""
    params = {
        "action": "CatalogV2",
        "locale": LOCALE,
        "currency": CURRENCY,
        "price_mode": "price_card",
        "rating_min": 0,
        "deal_score_min": 0,
        "deal_score_max": 1,
        "region_activation": "true",
    }
    params.update({k: v for k, v in extra.items() if v is not None})
    return params


def catalog(
    *,
    search_name: str | None = None,
    product_id: int | None = None,
    platform_ids: list[str] | None = None,
    product_type: str | None = None,
    max_price: float | None = None,
    sort_field: str = "popularity",
    sort_order: str = "desc",
    page: int = 1,
    per_page: int = 24,
    fields: str = SEARCH_FIELDS,
) -> dict:
    """Interroga l'API catalogo CatalogV2 e restituisce la risposta grezza."""
    per_page = max(1, min(int(per_page), MAX_PER_PAGE))
    params = _catalog_params(
        search_name=search_name,
        id=product_id,
        operating_systems=" ".join(platform_ids) if platform_ids else None,
        type=product_type,
        price_max=max_price,
        sort_field=sort_field,
        sort_order=sort_order,
        pagenum=max(1, int(page)),
        per_page=per_page,
        fields=fields,
    )
    raw = _get(CATALOG_PATH, params)
    data = _decode_json(raw, "API catalogo")
    if "products" not in data:
        raise AksError(
            f"Risposta inattesa dall'API catalogo: {_api_message(raw.decode('utf-8', 'replace'))}"
        )
    return data


def search(
    query: str,
    *,
    platform_ids: list[str] | None = None,
    product_type: str | None = "game",
    limit: int = 10,
    page: int = 1,
) -> dict:
    """Cerca prodotti per nome, ordinati per popolarità."""
    return catalog(
        search_name=query,
        platform_ids=platform_ids,
        product_type=product_type,
        sort_field="popularity",
        sort_order="desc",
        page=page,
        per_page=limit,
        fields=SEARCH_FIELDS,
    )


def deals(
    *,
    platform_ids: list[str] | None = None,
    product_type: str | None = "game",
    max_price: float | None = None,
    sort_field: str = "deal_score",
    sort_order: str = "desc",
    limit: int = 15,
    page: int = 1,
) -> dict:
    """Offerte del giorno ordinate per deal score, sconto o recenti."""
    return catalog(
        platform_ids=platform_ids,
        product_type=product_type,
        max_price=max_price,
        sort_field=sort_field,
        sort_order=sort_order,
        page=page,
        per_page=limit,
        fields=DEALS_FIELDS,
    )


def catalog_product(product_id: int) -> dict:
    """Restituisce il prodotto del catalogo con l'id dato."""
    data = catalog(product_id=product_id, per_page=1, fields=DETAIL_FIELDS)
    products = data.get("products") or []
    if not products:
        raise AksError(f"Prodotto {product_id} non trovato.")
    return products[0]


def extract_page_data(html: str) -> dict | None:
    """Estrae il blocco JSON `gamePageTrans` dalla pagina prodotto."""
    match = _PAGE_DATA_RE.search(html)
    if not match:
        return None
    try:
        data, _ = json.JSONDecoder().raw_decode(html, match.end())
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def product_page(link: str) -> dict:
    """Scarica la pagina prodotto e restituisce il blocco `gamePageTrans`."""
    parsed = urllib.parse.urlsplit(link or "")
    if parsed.scheme != "https" or parsed.netloc != "www.allkeyshop.com":
        raise AksError(
            f"Link prodotto non valido (atteso https://www.allkeyshop.com/...): {link!r}"
        )
    path = parsed.path or "/"
    raw = _get(path, urllib.parse.parse_qs(parsed.query) or None)
    html = raw.decode("utf-8", "replace")
    data = extract_page_data(html)
    if data is None:
        raise AksError(
            "Formato pagina prodotto non riconosciuto (blocco gamePageTrans assente)."
        )
    return data


def price_history(product_id: int) -> dict:
    """Scarica lo storico prezzi (minimi storici e serie giornaliera)."""
    params = {
        "normalised_name": product_id,
        "currency": CURRENCY,
        "database": HISTORY_DATABASE,
        "daily": 1,
    }
    raw = _get(HISTORY_PATH, params)
    return _decode_json(raw, "API storico prezzi")
