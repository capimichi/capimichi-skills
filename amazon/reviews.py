#!/usr/bin/env python3
"""
Lettura delle recensioni di un prodotto Amazon.it.

Estrae la distribuzione del voto, il numero di valutazioni e le recensioni
testuali (titolo, stelle, data, autore, acquisto verificato, voti di utilità)
dalla pagina pubblica delle recensioni.
"""

import json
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

REVIEW_SELECTOR = '[data-hook="review"], article.arp-review'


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


def _click_load_more(page, previous_count: int) -> bool:
    """Clicca "Carica altre recensioni" (layout arp) e attende i nuovi elementi."""
    buttons = page.query_selector_all("button")

    def label(button) -> str:
        try:
            return (button.inner_text() or "").strip().lower()
        except Exception:
            return ""

    target = next((b for b in buttons if "carica altre recensioni" in label(b)), None)
    if target is None:
        target = next((b for b in buttons if "carica altro" in label(b)), None)
    if target is None:
        return False

    try:
        target.scroll_into_view_if_needed(timeout=2000)
    except Exception:
        pass
    try:
        page.evaluate("(button) => button.click()", target)
        page.wait_for_function(
            f"n => document.querySelectorAll({json.dumps(REVIEW_SELECTOR)}).length > n",
            arg=previous_count,
            timeout=10000,
        )
    except Exception:
        return False
    page.wait_for_timeout(800)
    return True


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
        first_url = (
            f"{AMAZON_BASE_URL}/product-reviews/{asin}/"
            f"?reviewerType=all_reviews&pageNumber=1"
        )
        data["url"] = first_url
        page.goto(first_url, wait_until="domcontentloaded", timeout=40000)
        accept_cookies_if_present(page, timeout_ms=1500)
        page.wait_for_timeout(1200)

        try:
            page.wait_for_selector(REVIEW_SELECTOR, timeout=12000)
        except Exception:
            pass

        target_pages = max(1, pages)
        loaded_pages = 1
        collected: List[Dict[str, Any]] = []
        replace_next = True
        while True:
            if loaded_pages == 1:
                summary = page.eval_on_selector_all(
                    '[data-hook="rating-out-of-text"], [data-hook="total-review-count"]',
                    "els => els.map(e => e.innerText.trim())",
                )
                if summary:
                    data["rating"] = summary[0]
                if len(summary) > 1:
                    data["total_ratings"] = summary[1]
                # Fallback per il layout "arp", dove i riepiloghi non hanno data-hook.
                if not data["rating"] or not data["total_ratings"]:
                    labels = page.eval_on_selector_all(
                        '[aria-label*="su 5"]',
                        "els => els.map(e => e.getAttribute('aria-label') || '')",
                    )
                    labels = [label for label in labels if label]
                    # Prima l'etichetta di riepilogo, che contiene il totale valutazioni.
                    ordered = [l for l in labels if "valutazion" in l.lower()] + labels
                    for label in ordered:
                        if not data["rating"]:
                            match = re.search(r"(\d+[.,]\d+)\s*su\s*5", label)
                            if match:
                                data["rating"] = match.group(1)
                        if not data["total_ratings"]:
                            match = re.search(r"([\d.]+)\s*valutazion", label)
                            if match:
                                data["total_ratings"] = match.group(1)
                if not data["rating"] or not data["total_ratings"]:
                    page_text = page.inner_text("body")
                    if not data["rating"]:
                        match = re.search(r"(\d+[.,]\d+)\s*su\s*5", page_text)
                        if match:
                            data["rating"] = match.group(1)
                    if not data["total_ratings"]:
                        match = re.search(r"([\d.]+)\s*valutazion", page_text)
                        if match:
                            data["total_ratings"] = match.group(1)

            found = page.eval_on_selector_all(
                REVIEW_SELECTOR,
                """els => els.map(e => {
                    const g = s => { const n = e.querySelector(s); return n ? n.innerText.trim() : ''; };
                    const starEl = e.querySelector('.arp-stars-sprite');
                    const starMatch = starEl ? (starEl.className.match(/a-star-small-(\\d)/) || []) : [];
                    return {
                        title: g('[data-hook="review-title"]') || g('.arp-review-title-content') || g('.arp-review-title'),
                        stars: g('[data-hook="review-star-rating"]') || g('[data-hook="cmps-review-star-rating"]'),
                        star_class: starMatch[1] || '',
                        author: g('.a-profile-name'),
                        date: g('[data-hook="review-date"]') || g('.arp-review-date'),
                        body: g('[data-hook="review-body"]') || g('.arp-rich-review-content') || g('.arp-review-body'),
                        helpful: g('[data-hook="helpful-vote-statement"]'),
                        verified: !!e.querySelector('[data-hook="avp-badge"], .arp-verified')
                    };
                })""",
            )

            if not found:
                if loaded_pages == 1:
                    body = _normalize(page.inner_text("body")[:4000])
                    captcha_dom = bool(
                        page.query_selector(
                            '#captchacharacters, form[action*="validateCaptcha"]'
                        )
                    )
                    data["blocked"] = captcha_dom or any(
                        marker in body
                        for marker in (
                            "inserisci i caratteri",
                            "digita i caratteri",
                            "non sei un robot",
                            "captcha",
                            "robot check",
                            "automated access",
                        )
                    )
                break

            items: List[Dict[str, Any]] = []
            for item in found:
                stars = _stars_from_text(item.get("stars", ""))
                if not stars and item.get("star_class"):
                    try:
                        stars = float(item["star_class"])
                    except ValueError:
                        pass
                if not stars:
                    stars = _stars_from_text(item.get("title", ""))
                items.append(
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

            if replace_next:
                collected = items
            else:
                collected.extend(items)

            if loaded_pages >= target_pages:
                break

            # Layout nuovo: le pagine si accumulano col pulsante "Carica altre recensioni".
            if _click_load_more(page, len(found)):
                replace_next = True
                loaded_pages += 1
                continue

            # Layout vecchio: paginazione via URL, se esiste il link alla pagina dopo.
            if not page.query_selector(f"a[href*='pageNumber={loaded_pages + 1}']"):
                break
            page.goto(
                f"{AMAZON_BASE_URL}/product-reviews/{asin}/"
                f"?reviewerType=all_reviews&pageNumber={loaded_pages + 1}",
                wait_until="domcontentloaded",
                timeout=40000,
            )
            accept_cookies_if_present(page, timeout_ms=1500)
            page.wait_for_timeout(1200)
            try:
                page.wait_for_selector(REVIEW_SELECTOR, timeout=12000)
            except Exception:
                pass
            replace_next = False
            loaded_pages += 1

        data["reviews"] = collected

        if not headless:
            print("[INFO] Finestra visibile: chiusura automatica tra 3 secondi...")
            page.wait_for_timeout(3000)
    finally:
        try:
            context.close()
        except Exception:
            pass

    return data
