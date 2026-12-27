#!/usr/bin/env python3
"""
Gestione delle liste dei desideri ("Liste") su Amazon.it.
Lettura elenco liste e contenuto, aggiunta e rimozione di articoli.

URL di riferimento:
- elenco liste   /hz/wishlist/ls
- singola lista  /hz/wishlist/ls/<LIST_ID>?viewType=list

Le scritture modificano l'account e verificano sempre l'esito rileggendo la lista.
"""

import html
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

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
from inspect_product import extract_asin

WISHLISTS_URL = f"{AMAZON_BASE_URL}/hz/wishlist/ls"
ALREADY_RE = re.compile(
    r"già (?:è |si trova |presente|nella tua lista|nella lista|aggiunto|nei preferiti)"
    r"|è già nella"
    r"|already in (?:your )?(?:list|wishlist)"
    r"|già nella tua lista",
    re.IGNORECASE,
)
ADDED_RE = re.compile(
    r"aggiunto (?:alla|a) (?:tua )?lista|aggiunto alla lista|nella tua lista"
    r"|articolo aggiunto a|added to (?:your )?(?:list|wishlist)",
    re.IGNORECASE,
)
EMPTY_RE = re.compile(
    r"lista (?:dei desideri )?è vuota|non hai ancora aggiunto|nessun articolo"
    r"|non ci sono articoli|0 articol",
    re.IGNORECASE,
)

ROW_SELECTOR = "li[data-id]"
MAX_SCROLLS = 40
SCROLL_STABLE = 2

_EXTRACT_LISTS_JS = """
() => {
  const out = [];
  const anchors = document.querySelectorAll('a[id^="wl-list-link-"], a[href*="/hz/wishlist/ls/"], a[href*="/baby-reg/"]');
  for (const a of anchors) {
    let id = '';
    if ((a.id || '').startsWith('wl-list-link-')) id = a.id.slice('wl-list-link-'.length);
    const href = a.getAttribute('href') || '';
    if (!id) {
      const m = href.match(/\\/(?:hz\\/wishlist\\/ls|baby-reg)\\/([A-Za-z0-9]{10,16})(?:[/?#]|$)/);
      if (m) id = m[1];
    }
    id = id.toUpperCase();
    if (!/^[A-Z0-9]{10,16}$/.test(id)) continue;
    const titleEl = document.getElementById('wl-list-entry-title-' + id);
    let name = titleEl ? (titleEl.textContent || '').trim() : '';
    if (!name) {
      name = (a.textContent || '').replace(/\\s+/g, ' ').trim();
      const privacyEl = document.getElementById('wl-list-entry-privacy-' + id);
      const priv = privacyEl ? (privacyEl.textContent || '').trim() : '';
      if (priv && name.endsWith(priv)) name = name.slice(0, -priv.length).trim();
    }
    const privacyEl = document.getElementById('wl-list-entry-privacy-' + id);
    const privacy = privacyEl ? (privacyEl.textContent || '').trim() : '';
    let url = '';
    try { url = new URL(href, location.origin).href; } catch (e) { url = ''; }
    let kind = 'wishlist';
    if (href.indexOf('/baby-reg/') !== -1) kind = 'registry';
    else if (href.indexOf('alexa-shopping-list') !== -1) kind = 'alexa';
    out.push({id: id, name: name, privacy: privacy, url: url, kind: kind});
  }
  return out;
}
"""


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _valid_asin(value: str) -> str:
    value = (value or "").strip().upper()
    return value if len(value) == 10 and value.isalnum() else ""


def _target_asin(target: str) -> str:
    """ASIN da ASIN o URL, riusando extract_asin con fallback case-insensitive."""
    asin = _valid_asin(extract_asin(target))
    if asin:
        return asin
    match = re.search(r"(?:/dp/|/gp/product/|/d/)([A-Za-z0-9]{10})", target or "")
    if match:
        return _valid_asin(match.group(1))
    return ""


def _find_asin_in_obj(obj: Any) -> str:
    if isinstance(obj, dict):
        for key, value in obj.items():
            if isinstance(value, str):
                asin = _valid_asin(value)
                if asin and key.lower() in ("asin", "itemasin", "productasin", "canonicalasin"):
                    return asin
                match = re.search(r"ASIN:([A-Za-z0-9]{10})", value)
                if match:
                    asin = _valid_asin(match.group(1))
                    if asin:
                        return asin
            found = _find_asin_in_obj(value)
            if found:
                return found
    elif isinstance(obj, list):
        for value in obj:
            found = _find_asin_in_obj(value)
            if found:
                return found
    return ""


def _asin_from_reposition_params(raw: str) -> str:
    """Estrae l'ASIN dal JSON `data-reposition-action-params` (es. itemExternalId: ASIN:XXXX|...)."""
    if not raw:
        return ""
    text = html.unescape(raw)
    try:
        asin = _find_asin_in_obj(json.loads(text))
        if asin:
            return asin
    except Exception:
        pass
    match = re.search(r'"(?:asin|itemAsin|productAsin|canonicalAsin)"\s*:\s*"([A-Za-z0-9]{10})"', text)
    if match:
        return _valid_asin(match.group(1))
    match = re.search(r"ASIN:([A-Za-z0-9]{10})", text)
    if match:
        return _valid_asin(match.group(1))
    match = re.search(r"[?&]asin=([A-Za-z0-9]{10})", text)
    if match:
        return _valid_asin(match.group(1))
    return ""


def _asin_from_delete_params(raw: str) -> str:
    """Estrae l'ASIN da `data-reg-item-delete` (JSON con campo asin o itemExternalId)."""
    if not raw:
        return ""
    text = html.unescape(raw)
    try:
        return _find_asin_in_obj(json.loads(text))
    except Exception:
        pass
    return _asin_from_reposition_params(raw)


def _asin_of_row(row) -> str:
    """
    Unico estrattore ASIN di una riga della lista, usato da lettura, rimozione e
    verifica post-aggiunta: data-asin, poi JSON di posizionamento/eliminazione,
    poi i link prodotto.
    """
    try:
        asin = _valid_asin(row.get_attribute("data-asin") or "")
        if asin:
            return asin
    except Exception:
        pass
    for attr in ("data-reposition-action-params", "data-action-params"):
        try:
            asin = _asin_from_reposition_params(row.get_attribute(attr) or "")
            if asin:
                return asin
        except Exception:
            continue
    try:
        node = row.locator("[data-reg-item-delete]").first
        if node.count() > 0:
            asin = _asin_from_delete_params(node.get_attribute("data-reg-item-delete") or "")
            if asin:
                return asin
    except Exception:
        pass
    try:
        for link in row.locator("a[href*='/dp/'], a[href*='/gp/product/']").all():
            asin = _target_asin(link.get_attribute("href") or "")
            if asin:
                return asin
    except Exception:
        pass
    return ""


def _extract_lists(page) -> List[Dict[str, Any]]:
    """Estrae le liste dalla pagina indice, filtrando per forma dell'ID."""
    raw: List[Any] = []
    try:
        raw = page.evaluate(_EXTRACT_LISTS_JS) or []
    except Exception:
        raw = []

    by_id: Dict[str, Dict[str, Any]] = {}
    order: List[str] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        list_id = (entry.get("id") or "").upper()
        if not re.fullmatch(r"[A-Z0-9]{10,16}", list_id):
            continue
        name = _clean(entry.get("name") or "")
        if not name:
            continue
        if list_id not in by_id:
            url = entry.get("url") or _wishlist_url(list_id)
            by_id[list_id] = {
                "id": list_id,
                "name": name,
                "privacy": _clean(entry.get("privacy") or ""),
                "kind": entry.get("kind") or "wishlist",
                "count": None,
                "url": _wishlist_url(list_id),
                "page_url": url,
            }
            order.append(list_id)

    return [by_id[i] for i in order]


def _resolve_list_ref(page, list_ref: str):
    """Risolve il riferimento prima sugli ID reali, poi sul nome esatto (case-insensitive)."""
    ref = _clean(list_ref)
    lists = _extract_lists(page)
    for entry in lists:
        if entry["id"] == ref.upper():
            return entry, lists
    ref_lower = ref.lower()
    for entry in lists:
        if entry["name"].strip().lower() == ref_lower:
            return entry, lists
    return None, lists


def _unsupported_kind_message(entry: Dict[str, Any]) -> str:
    kind = entry.get("kind") or "wishlist"
    label = {"registry": "un Baby Registry", "alexa": "una lista della spesa Alexa"}.get(kind, f"tipo '{kind}'")
    return (
        f"Lista '{entry['name']}' ({entry['id']}) è {label}, non una lista dei desideri "
        "standard: questa skill gestisce solo le liste dei desideri."
    )


def _format_available_lists(lists: List[Dict[str, Any]]) -> str:
    if not lists:
        return "nessuna lista riconosciuta nella pagina"
    return ", ".join(f"{e['name'] or '(senza nome)'} [{e['id']}]" for e in lists)


def _wishlist_url(list_id: str, filter_mode: Optional[str] = None) -> str:
    url = f"{WISHLISTS_URL}/{list_id}?viewType=list"
    if filter_mode:
        url += f"&filter={filter_mode}"
    return url


def _goto_wishlists_index(page) -> Dict[str, Any]:
    page.goto(WISHLISTS_URL, wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(1800)
    accept_cookies_if_present(page, timeout_ms=1500)
    return check_amazon_login(page)


def _load_wishlist(page, url: str) -> None:
    page.goto(url, wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(1800)
    accept_cookies_if_present(page, timeout_ms=1500)


def _body_text(page, limit: int = 6000) -> str:
    try:
        return _clean(page.inner_text("body")[:limit])
    except Exception:
        return ""


def _row_count(page) -> int:
    try:
        return page.locator(ROW_SELECTOR).count()
    except Exception:
        return 0


def _scroll_wishlist(page, max_scrolls: int = MAX_SCROLLS, pause_ms: int = 800) -> int:
    """Scorre la lista fino a caricare tutte le righe (infinite scroll)."""
    last = -1
    stable = 0
    for _ in range(max_scrolls):
        count = _row_count(page)
        if count == last:
            stable += 1
            if stable >= SCROLL_STABLE:
                break
        else:
            stable = 0
            last = count
        try:
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        except Exception:
            break
        page.wait_for_timeout(pause_ms)
    return _row_count(page)


def _row_text_content(row, selectors: List[str]) -> str:
    for selector in selectors:
        try:
            node = row.locator(selector).first
            if node.count() > 0:
                text = _clean(node.text_content(timeout=600) or "")
                if text:
                    return text
        except Exception:
            continue
    return ""


def _row_text(row, selectors: List[str], timeout: int = 600) -> str:
    for selector in selectors:
        try:
            node = row.locator(selector).first
            if node.count() > 0:
                text = _clean(node.inner_text(timeout=timeout))
                if text:
                    return text
        except Exception:
            continue
    return ""


def _extract_item(row) -> Optional[Dict[str, Any]]:
    try:
        asin = _asin_of_row(row)
        title = _row_text(
            row,
            ["a[id^='itemName']", "a.wl-info-action", "a[href*='/dp/']", "a[href*='/gp/product/']", "h2"],
        )
        if not title:
            title = _row_text_content(row, ["a[id^='itemName']", "h2"])
        if not asin and not title:
            return None

        price = (
            _row_text(row, [".a-price .a-offscreen", "[id^='itemPrice'] .a-offscreen", "[id^='itemPrice']", ".wl-price"])
            or "N/D"
        )

        quantity = "1"
        qty_text = _row_text_content(row, ["[id^='itemRequested_']", "[id^='itemQuantity_']"])
        if not qty_text:
            try:
                qty_input = row.locator("input[name$='[quantity]']").first
                if qty_input.count() > 0:
                    qty_text = qty_input.input_value(timeout=600)
            except Exception:
                qty_text = ""
        match = re.search(r"(\d+)", qty_text or "")
        if match:
            quantity = match.group(1)

        priority = _row_text_content(row, ["[id^='itemPriorityLabel_']"])
        comment = _row_text_content(row, ["[id^='itemComment_']"])
        added = _row_text(row, [".dateAddedText", "[id^='itemAddedDate_']"])

        return {
            "asin": asin,
            "title": title,
            "price": price,
            "quantity": quantity,
            "priority": priority,
            "comment": comment,
            "added": added,
            "url": f"{AMAZON_BASE_URL}/dp/{asin}" if asin else "",
        }
    except Exception:
        return None


def _collect_items(page) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    try:
        rows = page.locator(ROW_SELECTOR).all()
    except Exception:
        return items
    seen = set()
    for row in rows:
        item = _extract_item(row)
        if not item:
            continue
        key = item["asin"] or item["title"]
        if key in seen:
            continue
        seen.add(key)
        items.append(item)
    return items


def _find_row_by_asin(page, asin: str):
    try:
        rows = page.locator(ROW_SELECTOR).all()
    except Exception:
        return None
    for row in rows:
        if _asin_of_row(row) == asin:
            return row
    return None


def _open_list_dropdown(page) -> bool:
    """Apre il menu a tendina del selettore lista (chevron), mai il bottone principale."""
    selectors = [
        "#wishListDropDown input.a-button-input",
        "#wishListDropDown input[data-action='atwl-splitbutton-arrow']",
        "#add-to-wishlist-button",
        "#wishlistButtonStack .a-button-dropdown input.a-button-input",
        "#wishlistButtonStack [aria-haspopup]",
    ]
    for selector in selectors:
        try:
            btn = page.locator(selector).first
            if btn.count() > 0:
                btn.click(force=True, timeout=2000)
                page.wait_for_timeout(1800)
                return True
        except Exception:
            continue
    return False


def _click_list_entry(page, list_id: str) -> bool:
    """Clicca la voce della lista nel menu a tendina: `a#atwl-link-to-list-<ID>`."""
    anchor = page.locator(f"a#atwl-link-to-list-{list_id}").first
    if anchor.count() == 0:
        anchor = page.locator(f"[data-atwl-dd*='{list_id}']").first
    if anchor.count() == 0:
        return False
    inner = anchor.locator("span[data-action='atwl-dd']").first
    target = inner if inner.count() > 0 else anchor
    try:
        target.click(force=True, timeout=3000)
        page.wait_for_timeout(2500)
        return True
    except Exception:
        return False


def _text_after_add(page) -> str:
    texts: List[str] = []
    for selector in (".a-popover", "[role='dialog']", "[role='alert']", "#wishlistButtonStack"):
        try:
            for node in page.locator(selector).all():
                if node.is_visible(timeout=400):
                    text = _clean(node.inner_text(timeout=800))
                    if text:
                        texts.append(text)
        except Exception:
            continue
    if texts:
        return _clean(" ".join(texts))
    return _body_text(page)


def _click_delete_on_row(page, row) -> bool:
    selectors = [
        "span[data-action='reg-item-delete'] input[type='submit']",
        "input[name='submit.deleteItem']",
        "input[name^='submit.delete']",
        "[data-reg-item-delete] input[type='submit']",
    ]
    for selector in selectors:
        try:
            node = row.locator(selector).first
            if node.count() > 0:
                node.click(force=True, timeout=3000)
                return True
        except Exception:
            continue
    return False


def _confirm_delete_popover(page) -> bool:
    """Se compare un popover di conferma eliminazione, clicca il bottone di conferma."""
    texts = ("elimina", "rimuovi", "conferma", "sì", "si", "delete", "remove", "confirm")
    selectors = [
        ".a-popover input[name^='submit.delete']",
        ".a-popover input[type='submit']",
        ".a-popover button",
        ".a-popover a.a-button-text",
    ]
    for selector in selectors:
        try:
            for node in page.locator(selector).all():
                if not node.is_visible(timeout=300):
                    continue
                text = _clean(node.inner_text(timeout=400)).lower()
                if any(text == t or text.startswith(t) for t in texts):
                    node.click()
                    return True
        except Exception:
            continue
    return False


def _already_in_list(page, list_id: str, asin: str) -> bool:
    for filter_mode in (None, "all"):
        _load_wishlist(page, _wishlist_url(list_id, filter_mode))
        _scroll_wishlist(page)
        if _find_row_by_asin(page, asin) is not None:
            return True
    return False


def get_wishlists(headless: bool = True) -> Dict[str, Any]:
    """Elenca le liste dei desideri dell'account."""
    context = launch_amazon_browser(headless=headless)
    page = context.pages[0] if context.pages else context.new_page()
    result: Dict[str, Any] = {"logged_in": False, "lists": [], "warning": ""}

    try:
        login_status = _goto_wishlists_index(page)
        result["logged_in"] = login_status["is_logged_in"]
        if not result["logged_in"]:
            take_screenshot(page, "wishlists_login_required.png")
            result["warning"] = (
                "Sessione non autenticata: esegui 'cli.py login'. "
                "Screenshot in $XDG_CACHE_HOME/amazon/screenshots/wishlists_login_required.png"
            )
            return result

        lists = _extract_lists(page)
        result["lists"] = lists
        if not lists:
            take_screenshot(page, "wishlists_no_layout.png")
            result["warning"] = (
                "Nessuna lista riconosciuta: il layout della pagina non è quello atteso. "
                "Screenshot in $XDG_CACHE_HOME/amazon/screenshots/wishlists_no_layout.png"
            )
    finally:
        try:
            context.close()
        except Exception:
            pass

    return result


def get_wishlist(list_ref: str, headless: bool = True) -> Dict[str, Any]:
    """Legge il contenuto di una lista, caricando tutte le righe con scroll progressivo."""
    context = launch_amazon_browser(headless=headless)
    page = context.pages[0] if context.pages else context.new_page()
    result: Dict[str, Any] = {
        "logged_in": False,
        "list": None,
        "items": [],
        "count": 0,
        "warning": "",
        "error": "",
    }

    try:
        login_status = _goto_wishlists_index(page)
        result["logged_in"] = login_status["is_logged_in"]
        if not result["logged_in"]:
            take_screenshot(page, "wishlists_login_required.png")
            result["warning"] = (
                "Sessione non autenticata: esegui 'cli.py login'. "
                "Screenshot in $XDG_CACHE_HOME/amazon/screenshots/wishlists_login_required.png"
            )
            return result

        entry, lists = _resolve_list_ref(page, list_ref)
        if entry is None:
            result["error"] = (
                f"Lista '{list_ref}' non trovata. Liste disponibili: {_format_available_lists(lists)}"
            )
            return result

        result["list"] = entry
        if (entry.get("kind") or "wishlist") != "wishlist":
            result["error"] = _unsupported_kind_message(entry)
            return result
        _load_wishlist(page, _wishlist_url(entry["id"]))
        _scroll_wishlist(page)
        items = _collect_items(page)
        result["items"] = items
        result["count"] = len(items)

        if not items and _row_count(page) == 0 and not EMPTY_RE.search(_body_text(page)):
            take_screenshot(page, "wishlist_no_layout.png")
            result["warning"] = (
                "Nessun articolo riconosciuto e la pagina non indica una lista vuota: "
                "il layout non è quello atteso. Screenshot in "
                "$XDG_CACHE_HOME/amazon/screenshots/wishlist_no_layout.png"
            )
    finally:
        try:
            context.close()
        except Exception:
            pass

    return result


def add_to_wishlist(list_ref: str, asin_or_url: str, headless: bool = True) -> Dict[str, Any]:
    """
    Aggiunge un articolo a una lista dei desideri e verifica l'esito rileggendo la lista.
    Articolo già presente: no-op idempotente (already_present=True, added=False).
    """
    asin = _target_asin(asin_or_url)
    target_url = asin_or_url if asin_or_url.startswith("http") else f"{AMAZON_BASE_URL}/dp/{asin}"
    result: Dict[str, Any] = {
        "logged_in": False,
        "list": None,
        "asin": asin,
        "url": target_url,
        "title": "",
        "added": False,
        "already_present": False,
        "count": None,
        "message": "",
        "warning": "",
        "error": "",
    }
    if not asin:
        result["error"] = f"ASIN non valido in '{asin_or_url}': attesi 10 caratteri alfanumerici."
        return result

    context = launch_amazon_browser(headless=headless)
    page = context.pages[0] if context.pages else context.new_page()

    try:
        login_status = _goto_wishlists_index(page)
        result["logged_in"] = login_status["is_logged_in"]
        if not result["logged_in"]:
            take_screenshot(page, "wishlist_add_login_required.png")
            result["error"] = (
                "Sessione non autenticata: esegui 'cli.py login'. Nessuna modifica eseguita."
            )
            return result

        entry, lists = _resolve_list_ref(page, list_ref)
        if entry is None:
            result["error"] = (
                f"Lista '{list_ref}' non trovata. Liste disponibili: {_format_available_lists(lists)}"
            )
            return result
        result["list"] = entry
        if (entry.get("kind") or "wishlist") != "wishlist":
            result["error"] = _unsupported_kind_message(entry)
            return result

        # Presenza già effettiva (unpurchased o all): no-op senza toccare la pagina prodotto.
        for filter_mode in (None, "all"):
            _load_wishlist(page, _wishlist_url(entry["id"], filter_mode))
            _scroll_wishlist(page)
            items = _collect_items(page)
            existing = next((i for i in items if i["asin"] == asin), None)
            if existing is not None:
                result["title"] = existing["title"]
                result["count"] = len(items)
                result["already_present"] = True
                result["message"] = "Articolo già presente nella lista: nessuna modifica."
                return result

        page.goto(target_url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(1500)
        accept_cookies_if_present(page, timeout_ms=1500)

        if not check_amazon_login(page)["is_logged_in"]:
            take_screenshot(page, "wishlist_add_login_required.png")
            result["error"] = (
                "Sessione non più autenticata sulla pagina prodotto. Nessuna modifica eseguita."
            )
            return result

        try:
            title_node = page.locator("#productTitle").first
            if title_node.count() > 0:
                result["title"] = _clean(title_node.inner_text(timeout=1500))
        except Exception:
            pass

        if not _open_list_dropdown(page):
            take_screenshot(page, "wishlist_add_no_dropdown.png")
            result["warning"] = (
                "Menu del selettore lista non trovato. Screenshot in "
                "$XDG_CACHE_HOME/amazon/screenshots/wishlist_add_no_dropdown.png"
            )
            result["message"] = "Aggiunta non eseguita: selettore lista non riconosciuto."
            return result

        if not _click_list_entry(page, entry["id"]):
            take_screenshot(page, "wishlist_add_no_entry.png")
            result["warning"] = (
                f"Voce della lista '{entry['name']}' ({entry['id']}) non trovata nel menu. "
                "Screenshot in $XDG_CACHE_HOME/amazon/screenshots/wishlist_add_no_entry.png"
            )
            result["message"] = "Aggiunta non eseguita: voce lista non riconosciuta."
            return result

        confirm_text = _text_after_add(page)
        already_text = bool(ALREADY_RE.search(confirm_text or ""))
        added_text = bool(ADDED_RE.search(confirm_text or ""))

        # Verifica: rilegge sempre la lista
        _load_wishlist(page, _wishlist_url(entry["id"]))
        _scroll_wishlist(page)
        items = _collect_items(page)
        result["count"] = len(items)
        in_list = any(item["asin"] == asin for item in items)

        if in_list and not already_text:
            result["added"] = True
            result["already_present"] = False
            if not added_text:
                result["message"] = "Aggiunto (confermato dalla rilettura della lista)."
        elif in_list and already_text:
            result["already_present"] = True
            result["added"] = False
            result["message"] = "Articolo già presente nella lista (segnalato dalla pagina): nessuna modifica."
        elif already_text:
            result["already_present"] = True
            result["message"] = (
                "La pagina segnala l'articolo come già presente, ma non compare nella "
                "rilettura della lista: verificare con 'cli.py list'."
            )
        else:
            result["message"] = "Aggiunta non confermata dalla rilettura della lista."
    finally:
        try:
            context.close()
        except Exception:
            pass

    return result


def remove_from_wishlist(list_ref: str, asin_or_url: str, headless: bool = True) -> Dict[str, Any]:
    """
    Toglie un articolo da una lista dei desideri e verifica l'esito rileggendo la lista.
    Se l'ASIN non compare, ritenta con i filtri 'all' e 'purchased'.
    """
    asin = _target_asin(asin_or_url)
    result: Dict[str, Any] = {
        "logged_in": False,
        "list": None,
        "asin": asin,
        "title": "",
        "removed": False,
        "found": False,
        "count": None,
        "message": "",
        "warning": "",
        "error": "",
    }
    if not asin:
        result["error"] = f"ASIN non valido in '{asin_or_url}': attesi 10 caratteri alfanumerici."
        return result

    context = launch_amazon_browser(headless=headless)
    page = context.pages[0] if context.pages else context.new_page()

    try:
        login_status = _goto_wishlists_index(page)
        result["logged_in"] = login_status["is_logged_in"]
        if not result["logged_in"]:
            take_screenshot(page, "wishlist_remove_login_required.png")
            result["error"] = (
                "Sessione non autenticata: esegui 'cli.py login'. Nessuna modifica eseguita."
            )
            return result

        entry, lists = _resolve_list_ref(page, list_ref)
        if entry is None:
            result["error"] = (
                f"Lista '{list_ref}' non trovata. Liste disponibili: {_format_available_lists(lists)}"
            )
            return result
        result["list"] = entry
        if (entry.get("kind") or "wishlist") != "wishlist":
            result["error"] = _unsupported_kind_message(entry)
            return result

        row = None
        for filter_mode in (None, "all", "purchased"):
            _load_wishlist(page, _wishlist_url(entry["id"], filter_mode))
            _scroll_wishlist(page)
            row = _find_row_by_asin(page, asin)
            if row is not None:
                break

        if row is None:
            take_screenshot(page, "wishlist_remove_not_found.png")
            result["warning"] = (
                "ASIN non trovato nella lista (possibile articolo acquistato/nascosto o "
                "variante con ASIN diverso). Screenshot in "
                "$XDG_CACHE_HOME/amazon/screenshots/wishlist_remove_not_found.png"
            )
            result["message"] = "Articolo non presente nella lista: nessuna modifica eseguita."
            return result

        result["found"] = True
        result["title"] = _row_text(row, ["a[id^='itemName']", "a[href*='/dp/']", "h2"])

        if not _click_delete_on_row(page, row):
            take_screenshot(page, "wishlist_remove_no_delete.png")
            result["warning"] = (
                "Pulsante elimina non trovato sulla riga. Screenshot in "
                "$XDG_CACHE_HOME/amazon/screenshots/wishlist_remove_no_delete.png"
            )
            result["message"] = "Rimozione non eseguita: controllo elimina non riconosciuto."
            return result

        page.wait_for_timeout(1200)
        _confirm_delete_popover(page)
        page.wait_for_timeout(1800)

        _load_wishlist(page, _wishlist_url(entry["id"]))
        _scroll_wishlist(page)
        items = _collect_items(page)
        result["count"] = len(items)
        if not any(item["asin"] == asin for item in items):
            result["removed"] = True
        else:
            result["message"] = "L'articolo risulta ancora presente dopo la rilettura della lista."
    finally:
        try:
            context.close()
        except Exception:
            pass

    return result


def _print_lists_text(data: Dict[str, Any]) -> None:
    print("=" * 70)
    print("📝 LE MIE LISTE AMAZON.IT")
    print("=" * 70)
    if not data["logged_in"]:
        print("❌ Non risulti autenticato!")
        print("Esegui prima: python3 $USER_SKILLS_DIR/amazon/cli.py login")
        print("=" * 70)
        return
    if data.get("warning"):
        print(f"⚠️  {data['warning']}")
    lists = data["lists"]
    print(f"Liste trovate: {len(lists)}")
    print("-" * 70)
    if not lists:
        print("Nessuna lista trovata.")
    else:
        for idx, entry in enumerate(lists, 1):
            privacy = f"  ·  {entry['privacy']}" if entry.get("privacy") else ""
            print(f"{idx}. {entry['name'] or '(senza nome)'}  —  ID: {entry['id']}{privacy}")
    print("=" * 70)


def _print_wishlist_text(data: Dict[str, Any]) -> None:
    print("=" * 70)
    entry = data.get("list")
    if not data["logged_in"]:
        print("📝 LISTA AMAZON.IT")
        print("=" * 70)
        print("❌ Non risulti autenticato!")
        print("Esegui prima: python3 $USER_SKILLS_DIR/amazon/cli.py login")
        print("=" * 70)
        return
    if not entry:
        print("📝 LISTA AMAZON.IT")
        print("=" * 70)
        if data.get("error"):
            print(f"❌ {data['error']}")
        print("=" * 70)
        return
    print(f"📝 LISTA «{entry['name']}» — ID {entry['id']}")
    print("=" * 70)
    if data.get("warning"):
        print(f"⚠️  {data['warning']}")
    print(f"Articoli: {data['count']}")
    print("-" * 70)
    if not data["items"]:
        print("La lista è vuota.")
    else:
        for idx, item in enumerate(data["items"], 1):
            print(f"{idx}. {item['title'][:80] or '(senza titolo)'}")
            details = [f"💰 Prezzo: {item['price']}", f"🔢 Quantità: {item['quantity']}"]
            if item["asin"]:
                details.append(f"🆔 ASIN: {item['asin']}")
            print("   " + "  |  ".join(details))
            if item["priority"]:
                print(f"   ⭐ Priorità: {item['priority']}")
            if item["comment"]:
                print(f"   💬 Commento: {item['comment'][:200]}")
    print("=" * 70)


def _print_list_add_text(data: Dict[str, Any]) -> None:
    print("=" * 70)
    print("📝 AGGIUNTA ALLA LISTA AMAZON.IT")
    print("=" * 70)
    if not data["logged_in"]:
        print("❌ Non risulti autenticato!")
        print("Esegui prima: python3 $USER_SKILLS_DIR/amazon/cli.py login")
        print("=" * 70)
        return
    if data.get("error"):
        print(f"❌ {data['error']}")
        print("=" * 70)
        return
    entry = data["list"]
    print(f"📝 Lista:    {entry['name']} (ID {entry['id']})")
    print(f"🆔 ASIN:     {data['asin']}")
    if data["title"]:
        print(f"📦 Articolo: {data['title'][:100]}")
    if data["already_present"]:
        esito = "già presente (nessuna modifica)"
    elif data["added"]:
        esito = "aggiunto"
    else:
        esito = "NON confermato"
    print(f"🟢 Esito:    {esito}")
    if data["count"] is not None:
        print(f"🧺 Lista:    {data['count']} articolo/i")
    if data["message"]:
        print(f"ℹ️  {data['message']}")
    if data["warning"]:
        print(f"⚠️  {data['warning']}")
    print(f"🔗 Prodotto: {data['url']}")
    print("=" * 70)


def _print_list_remove_text(data: Dict[str, Any]) -> None:
    print("=" * 70)
    print("📝 RIMOZIONE DALLA LISTA AMAZON.IT")
    print("=" * 70)
    if not data["logged_in"]:
        print("❌ Non risulti autenticato!")
        print("Esegui prima: python3 $USER_SKILLS_DIR/amazon/cli.py login")
        print("=" * 70)
        return
    if data.get("error"):
        print(f"❌ {data['error']}")
        print("=" * 70)
        return
    entry = data["list"]
    print(f"📝 Lista:    {entry['name']} (ID {entry['id']})")
    print(f"🆔 ASIN:     {data['asin']}")
    if data["title"]:
        print(f"📦 Articolo: {data['title'][:100]}")
    if data["removed"]:
        esito = "rimosso"
    elif data["found"]:
        esito = "NON confermato"
    else:
        esito = "articolo non trovato nella lista"
    print(f"🟢 Esito:    {esito}")
    if data["count"] is not None:
        print(f"🧺 Lista:    {data['count']} articolo/i")
    if data["message"]:
        print(f"ℹ️  {data['message']}")
    if data["warning"]:
        print(f"⚠️  {data['warning']}")
    print("=" * 70)
