"""HTTP client per Crawl4AI (stack locale dietro Traefik/Sablier)."""

import os
import sys
import time
from urllib.parse import urlsplit, urlunsplit

try:
    import httpx
except ImportError:
    sys.exit(
        "Errore: modulo 'httpx' non trovato. Installa le dipendenze: "
        "pip install -r $USER_SKILLS_DIR/crawl4ai/requirements.txt"
    )

CRAWL4AI_URL = os.environ.get("CRAWL4AI_URL", "http://crawl4ai.localhost").rstrip("/")

# Sablier tiene la richiesta finché il container non è pronto: serve margine.
TIMEOUT = 90.0


def _localize(url):
    """macOS non risolve *.localhost con la libc: ci si connette a 127.0.0.1
    e si manda il nome originale nell'header Host (Traefik instrada su quello)."""
    parts = urlsplit(url)
    if parts.hostname and parts.hostname.endswith(".localhost"):
        netloc = "127.0.0.1" + (f":{parts.port}" if parts.port else "")
        target = urlunsplit(
            (parts.scheme, netloc, parts.path, parts.query, parts.fragment)
        )
        return target, parts.hostname
    return url, None


def _request(method, url, **kwargs):
    """Una richiesta con un retry: la prima dopo un cold start può fare race."""
    target, virtual_host = _localize(url)
    headers = dict(kwargs.pop("headers", {}) or {})
    if virtual_host:
        headers["Host"] = virtual_host

    last_error = None
    for attempt in range(2):
        try:
            # Sablier risponde con un redirect alla prima richiesta dopo il cold start.
            with httpx.Client(timeout=TIMEOUT, follow_redirects=True) as client:
                response = client.request(method, target, headers=headers, **kwargs)
            if response.status_code in (502, 503, 504) and attempt == 0:
                time.sleep(2)
                continue
            response.raise_for_status()
            return response
        except (httpx.ConnectError, httpx.ReadTimeout) as exc:
            last_error = exc
            if attempt == 0:
                time.sleep(2)
                continue
            break
        except httpx.HTTPStatusError as exc:
            body = exc.response.text[:300]
            sys.exit(f"Errore HTTP {exc.response.status_code} da {url}: {body}")
    sys.exit(f"Servizio non raggiungibile su {url}: {last_error}")


def read(url):
    token = os.environ.get("CRAWL4AI_API_TOKEN")
    if not token:
        sys.exit("Errore: variabile CRAWL4AI_API_TOKEN non trovata nell'ambiente.")

    response = _request(
        "POST",
        f"{CRAWL4AI_URL}/md",
        headers={"Authorization": f"Bearer {token}"},
        json={"url": url},
    )
    data = response.json()
    return {
        "url": data.get("url", url),
        "markdown": data.get("markdown", ""),
    }
