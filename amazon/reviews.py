#!/usr/bin/env python3
"""
Lettura delle recensioni di un prodotto Amazon.it.

Estrae la distribuzione del voto, il numero di valutazioni e le recensioni
testuali (titolo, stelle, data, autore, acquisto verificato, voti di utilità)
dalla pagina pubblica delle recensioni.
"""

import re
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, List

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from browser import (  # noqa: E402
    AMAZON_BASE_URL,
    accept_cookies_if_present,
    launch_amazon_browser,
)
from inspect_product import extract_asin  # noqa: E402

REVIEW_SELECTOR = '[data-hook="review"]'


def _stars_from_text(text: str) -> float:
    """Converte '4,5 su 5 stelle' (o '4.5 out of 5 stars') in float."""
    match = re.search(r"(\d+[.,]\d+|\d+)\s*(?:su|out of)\s*5", text or "")
    if not match:
        return 0.0
    return float(match.group(1).replace(",", "."))


def _clean_title(raw: str) -> str:
    """Rimuove dal titolo della recensione la riga con le stelle premessa da Amazon."""
    lines = [line.strip() for line in (raw or "").splitlines() if line.strip()]
    if lines and _stars_from_text(lines[0]) > 0:
        lines = lines[1:]
    return " ".join(lines)


def _clean_text(text: str) -> str:
    """Normalizza gli spazi, togliendo il carattere 'Leggi di più' residuo."""
    cleaned = " ".join((text or "").split())
    cleaned = re.sub(r"\s*Leggi di più\s*$", "", cleaned)
    return cleaned


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFKD", value or "").lower()


def get_reviews(
    asin_or_url: str,
    pages: int = 1,
    headless: bool = True,
) -> Dict[str, Any]:
    """
    Legge le recensioni di un prodotto.

    Args:
        asin_or_url: ASIN da 10 caratteri oppure URL completo del prodotto.
        pages: numero di pagine di recensioni da leggere (10 recensioni per pagina).
        headless: se False apre una finestra visibile.

    Returns:
        Dizionario con asin, url, rating, total_ratings, reviews e blocked.
    """
    asin = extract_asin(asin_or_url)
    context = launch_amazon_browser(headless=headless)
    page = context.pages[0] if context.pages else context.new_page()

    data: Dict[str, Any] = {
        "asin": asin,
        "url": "",
        "rating": "",
        "total_ratings": "",
        "reviews": [],
        "blocked": False,
    }

    try:
        for page_number in range(1, max(1, pages) + 1):
            url = (
                f"{AMAZON_BASE_URL}/product-reviews/{asin}/"
                f"?reviewerType=all_reviews&pageNumber={page_number}"
            )
            if page_number == 1:
                data["url"] = url

            page.goto(url, wait_until="domcontentloaded", timeout=40000)
            accept_cookies_if_present(page, timeout_ms=1500)
            page.wait_for_timeout(1200)

            try:
                page.wait_for_selector(REVIEW_SELECTOR, timeout=12000)
            except Exception:
                pass

            if page_number == 1:
                summary = page.eval_on_selector_all(
                    '[data-hook="rating-out-of-text"], [data-hook="total-review-count"]',
                    "els => els.map(e => e.innerText.trim())",
                )
                if summary:
                    data["rating"] = summary[0]
                if len(summary) > 1:
                    data["total_ratings"] = summary[1]

            found = page.eval_on_selector_all(
                REVIEW_SELECTOR,
                """els => els.map(e => {
                    const g = s => { const n = e.querySelector(s); return n ? n.innerText.trim() : ''; };
                    return {
                        title: g('[data-hook="review-title"]'),
                        stars: g('[data-hook="review-star-rating"]') || g('[data-hook="cmps-review-star-rating"]'),
                        author: g('.a-profile-name'),
                        date: g('[data-hook="review-date"]'),
                        body: g('[data-hook="review-body"]'),
                        helpful: g('[data-hook="helpful-vote-statement"]'),
                        verified: !!e.querySelector('[data-hook="avp-badge"]')
                    };
                })""",
            )

            if not found:
                if page_number == 1:
                    body = _normalize(page.inner_text("body")[:4000])
                    data["blocked"] = any(
                        marker in body
                        for marker in ("verifica", "robot", "captcha", "inserisci i caratteri")
                    )
                break

            for item in found:
                stars = _stars_from_text(item.get("stars", ""))
                if not stars:
                    stars = _stars_from_text(item.get("title", ""))
                data["reviews"].append(
                    {
                        "title": _clean_title(item.get("title", "")),
                        "rating": stars,
                        "author": _clean_text(item.get("author", "")),
                        "date": _clean_text(item.get("date", "")),
                        "body": _clean_text(item.get("body", "")),
                        "helpful": _clean_text(item.get("helpful", "")),
                        "verified": bool(item.get("verified")),
                    }
                )

            # Se la pagina non ha un link alla successiva, inutile proseguire.
            if not page.query_selector("li.a-last a, a[href*='pageNumber=" + str(page_number + 1) + "']"):
                break

        if not headless:
            print("[INFO] Finestra visibile: chiusura automatica tra 3 secondi...")
            page.wait_for_timeout(3000)
    finally:
        try:
            context.close()
        except Exception:
            pass

    return data
