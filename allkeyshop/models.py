#!/usr/bin/env python3
"""Costanti, risoluzione filtri e normalizzazione dei dati AllKeyShop."""

from datetime import date, timedelta
from urllib.parse import quote

# Endpoint interni di www.allkeyshop.com (pubblici, nessuna credenziale).
API_BASE = "https://www.allkeyshop.com"
SITE_BASE = "https://www.allkeyshop.com"
CATALOG_PATH = "/api/v2-1-250304/vakrs_catalogv2.php"
HISTORY_PATH = "/api/price_history_api.php"
REDIRECT_PATH = "/redirection/offer/{currency}/"
HISTORY_DATABASE = "allkeyshop.com"

CURRENCY = "EUR"
LOCALE = "en"
MAX_PER_PAGE = 24

# Campi richiesti all'API catalogo (obbligatori; campi sconosciuti -> HTTP 400).
SEARCH_FIELDS = ",".join(
    [
        "id",
        "name",
        "link",
        "type",
        "operating_system.id",
        "operating_system.name",
        "release_date",
        "assets.cover",
        "offers.price",
        "offers.merchant.name",
        "offers.edition.name",
        "offers.official_offer_reduction_percent",
        "offers.stock_status",
        "offers.voucher.code",
        "historical_low_offers.price",
        "historical_low_offers.date",
        "historical_low_offers.merchant.name",
    ]
)
DEALS_FIELDS = ",".join(
    [
        "id",
        "name",
        "link",
        "type",
        "operating_system.id",
        "operating_system.name",
        "release_date",
        "assets.cover",
        "offers.price",
        "offers.merchant.name",
        "offers.edition.name",
        "offers.official_offer_reduction_percent",
        "offers.stock_status",
        "offers.deal_score",
        "offers.voucher.code",
        "historical_low_offers.price",
        "historical_low_offers.date",
        "historical_low_offers.merchant.name",
        "official_offers.price",
    ]
)
DETAIL_FIELDS = ",".join(
    [
        "id",
        "name",
        "link",
        "type",
        "operating_system.id",
        "operating_system.name",
        "release_date",
        "assets.cover",
        "offers.price",
        "offers.merchant.name",
        "offers.edition.name",
        "offers.official_offer_reduction_percent",
        "offers.stock_status",
        "historical_low_offers.price",
        "historical_low_offers.date",
        "historical_low_offers.merchant.name",
    ]
)

# Alias di piattaforma -> id sistema operativo del catalogo.
PLATFORMS = {
    "pc": ["pc"],
    "ps": ["playstation-4", "playstation-5"],
    "xbox": ["xbox-one", "xbox-series-x"],
    "switch": ["switch", "switch-2"],
}
OS_NAMES = {
    "pc": "PC",
    "playstation-3": "PlayStation 3",
    "playstation-4": "PlayStation 4",
    "playstation-5": "PlayStation 5",
    "xbox-360": "Xbox 360",
    "xbox-one": "Xbox One",
    "xbox-series-x": "Xbox Series X|S",
    "3ds": "Nintendo 3DS",
    "wii-u": "Wii U",
    "switch": "Nintendo Switch",
    "switch-2": "Nintendo Switch 2",
}

TYPES = ("game", "dlc", "software", "account", "prepaids")
SORTS = {
    "score": ("deal_score", "desc"),
    "discount": ("deal_discount", "desc"),
    "recent": ("deal_score_recent", "desc"),
}


class AksError(Exception):
    """Errore di AllKeyShop, di rete o di dati non validi."""


def resolve_platform(value: str | None) -> list[str] | None:
    """Traduce --platform in lista di id OS; None se va mostrato tutto."""
    if value is None:
        return None
    key = "-".join(value.strip().lower().split())
    if not key or key in ("all", "tutte"):
        return None
    if key in PLATFORMS:
        return list(PLATFORMS[key])
    if key in OS_NAMES:
        return [key]
    valid = ", ".join(sorted(set(PLATFORMS) | set(OS_NAMES)))
    raise AksError(f"Piattaforma '{value}' non valida. Valori ammessi: {valid}.")


def resolve_type(value: str | None) -> str | None:
    """Traduce --type in valore API; None se 'all' (nessun filtro)."""
    if value is None:
        return None
    key = value.strip().lower()
    if key in ("", "all"):
        return None
    if key not in TYPES:
        valid = ", ".join(TYPES + ("all",))
        raise AksError(f"Tipo '{value}' non valido. Valori ammessi: {valid}.")
    return key


def parse_product_id(value) -> int:
    """Valida un id prodotto numerico positivo."""
    text = str(value).strip()
    if not text.isdigit() or int(text) <= 0:
        raise AksError(
            f"ID prodotto non valido: '{value}' (atteso un intero positivo)."
        )
    return int(text)


def _to_float(value) -> float | None:
    """Converte un prezzo in float, None se assente o non numerico."""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def build_buy_url(offer_id, merchant_id, coupon: str | None = None) -> str:
    """Ricostruisce il link di redirezione dell'offerta come fa il sito."""
    base = f"{SITE_BASE}{REDIRECT_PATH.format(currency=CURRENCY.lower())}{quote(str(offer_id), safe='')}"
    query = (
        f"locale={quote(LOCALE, safe='')}&merchant={quote(str(merchant_id), safe='')}"
    )
    if coupon:
        query += f"&coupon={quote(str(coupon), safe='')}"
    return f"{base}?{query}"


def normalize_product(raw: dict) -> dict:
    """Normalizza un prodotto del catalogo in una struttura compatta."""
    offers = raw.get("offers") or []
    offer = offers[0] if offers and isinstance(offers[0], dict) else {}
    history = raw.get("historical_low_offers") or []
    low = history[0] if history and isinstance(history[0], dict) else None
    official = raw.get("official_offers") or []
    official_price = (
        official[0].get("price") if official and isinstance(official[0], dict) else None
    )
    os_info = raw.get("operating_system") or {}
    voucher = offer.get("voucher") or {}
    return {
        "id": raw.get("id"),
        "name": raw.get("name"),
        "type": raw.get("type"),
        "platform": os_info.get("name"),
        "platform_id": os_info.get("id"),
        "release_date": raw.get("release_date"),
        "price": _to_float(offer.get("price")),
        "merchant": (offer.get("merchant") or {}).get("name"),
        "edition": (offer.get("edition") or {}).get("name"),
        "discount_percent": _to_float(offer.get("official_offer_reduction_percent")),
        "deal_score": _to_float(offer.get("deal_score")),
        "stock_status": offer.get("stock_status"),
        "voucher": voucher.get("code") or None,
        "official_price": _to_float(official_price),
        "historical_low": (
            {
                "price": _to_float(low.get("price")),
                "date": low.get("date"),
                "merchant": (low.get("merchant") or {}).get("name"),
            }
            if low
            else None
        ),
        "cover": (raw.get("assets") or {}).get("cover"),
        "link": raw.get("link"),
    }


def _clean_text(value) -> str | None:
    """Rimuove BOM e spazi dai testi provenienti dalle API."""
    if value is None:
        return None
    cleaned = str(value).replace("\ufeff", "").strip()
    return cleaned or None


def normalize_offers(page_data: dict) -> list[dict]:
    """Estrae e ordina le offerte dal blocco gamePageTrans della pagina prodotto.

    Ordine: offerte disponibili prima, poi per prezzo carta (fallback PayPal,
    prezzo base, infinito); le offerte esaurite restano in fondo.
    """
    merchants = page_data.get("merchants") or {}
    editions = page_data.get("editions") or {}
    regions = page_data.get("regions") or {}
    offers = []
    for price in page_data.get("prices") or []:
        if not isinstance(price, dict):
            continue
        merchant_id = price.get("merchant")
        merchant = merchants.get(str(merchant_id)) or {}
        edition = editions.get(str(price.get("edition"))) or {}
        region = regions.get(str(price.get("region"))) or {}
        coupon = price.get("voucher_code") or None
        offer_id = price.get("id")
        offers.append(
            {
                "id": offer_id,
                "card_price": _to_float(price.get("priceCard")),
                "paypal_price": _to_float(price.get("pricePaypal")),
                "base_price": _to_float(price.get("price")),
                "original_price": _to_float(price.get("originalPrice")),
                "merchant": merchant.get("name") or price.get("merchantName"),
                "merchant_id": merchant_id,
                "edition": edition.get("name"),
                "region": _clean_text(
                    region.get("filter_name") or region.get("region_name")
                ),
                "coupon": coupon,
                "coupon_discount": _to_float(price.get("voucher_discount_value")),
                "account": bool(price.get("account")),
                "official": bool(price.get("isOfficial")),
                "in_stock": price.get("dispo") == 1,
                "activation": price.get("activationPlatform"),
                "buy_url": (
                    build_buy_url(offer_id, merchant_id, coupon)
                    if offer_id is not None
                    else None
                ),
            }
        )
    return sorted(offers, key=_offer_sort_key)


def _offer_sort_key(offer: dict):
    """Chiave di ordinamento sicura anche con prezzi carta mancanti."""
    card = offer["card_price"]
    fallback_price = card
    if fallback_price is None:
        fallback_price = offer["paypal_price"]
    if fallback_price is None:
        fallback_price = offer["base_price"]
    if fallback_price is None:
        fallback_price = float("inf")
    paypal = (
        offer["paypal_price"] if offer["paypal_price"] is not None else float("inf")
    )
    return (not offer["in_stock"], card is None, fallback_price, paypal)


def _party_name(mapping: dict, ident) -> str | None:
    """Nome di un merchant/regione dallo storico prezzi."""
    entry = mapping.get(str(ident)) or {}
    if isinstance(entry, dict):
        return entry.get("name")
    return None


def _low_entry(entry, merchants: dict, regions: dict) -> dict | None:
    """Converte un minimo storico [prezzo, merchant, data, regione]."""
    if not isinstance(entry, (list, tuple)) or len(entry) < 4:
        return None
    price, merchant_id, when, region_id = entry[:4]
    timestamp = str(when or "")
    return {
        "price": _to_float(price),
        "merchant": _party_name(merchants, merchant_id),
        "date": timestamp[:10] or None,
        "timestamp": timestamp or None,
        "region": _party_name(regions, region_id),
    }


def normalize_history(raw: dict, product_id: int | None = None) -> dict:
    """Normalizza lo storico prezzi (minimi storici e serie giornaliera)."""
    if not isinstance(raw, dict) or (
        "error" in raw and "lows" not in raw and "daily" not in raw
    ):
        error = raw.get("error") if isinstance(raw, dict) else None
        detail = f" ({error})" if error else ""
        raise AksError(f"Storico prezzi non disponibile per l'id {product_id}{detail}.")
    merchants = raw.get("merchants") or {}
    regions = raw.get("regions") or {}
    lows_raw = raw.get("lows") or {}
    daily_raw = raw.get("daily") or {}
    lows = {}
    for party in ("keyshop", "official"):
        low = _low_entry(lows_raw.get(party), merchants, regions)
        if low is not None:
            lows[party] = low
    daily = {}
    for party in ("keyshop", "official"):
        series = []
        for row in daily_raw.get(party) or []:
            if not isinstance(row, (list, tuple)) or len(row) < 6:
                continue
            series.append(
                {
                    "from": row[0],
                    "to": row[1],
                    "price": _to_float(row[2]),
                    "merchant": _party_name(merchants, row[3]),
                    "region": _party_name(regions, row[5]),
                }
            )
        daily[party] = series
    if not lows and not any(daily.values()):
        raise AksError(f"Storico prezzi non disponibile per l'id {product_id}.")
    return {"id": product_id, "lows": lows, "daily": daily}


def filter_days(series: list[dict], days: int, today: date | None = None) -> list[dict]:
    """Segmenti della serie giornaliera che si sovrappongono agli ultimi N giorni (0 = tutti)."""
    if days <= 0:
        return list(series)
    cutoff = (today or date.today()) - timedelta(days=days)
    result = []
    for segment in series:
        try:
            end = date.fromisoformat(str(segment.get("to")))
        except ValueError:
            continue
        if end >= cutoff:
            result.append(segment)
    return result
