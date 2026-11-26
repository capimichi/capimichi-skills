#!/usr/bin/env python3
"""Ispezione URL su Google Search Console."""

import argparse
import json
import sys


def cmd_inspect(args: argparse.Namespace) -> int:
    """Ispeziona un URL specifico (indicizzazione, copertura, canonical)."""
    import client

    sc_service, webmasters = client.get_services()
    site_url = client.resolve_site_url(webmasters, site_arg=args.site, target_url=args.url)

    body = {
        "inspectionUrl": args.url,
        "siteUrl": site_url,
        "languageCode": args.lang,
    }

    try:
        res = sc_service.urlInspection().index().inspect(body=body).execute()
    except Exception as err:
        print(f"API Error: {err}", file=sys.stderr)
        return 1

    result = res.get("inspectionResult", {})
    if args.as_json:
        print(json.dumps(result, indent=2))
        return 0

    index_status = result.get("indexStatusResult", {})
    verdict = index_status.get("verdict", "UNKNOWN")
    coverage_state = index_status.get("coverageState", "Unknown")
    crawled_as = index_status.get("crawledAs", "Unknown")
    last_crawl = index_status.get("lastCrawlTime", "Never")
    page_fetch = index_status.get("pageFetchState", "Unknown")
    robots_txt = index_status.get("robotsTxtState", "Unknown")
    indexing_state = index_status.get("indexingState", "Unknown")
    user_canonical = index_status.get("userCanonical", "None")
    google_canonical = index_status.get("googleCanonical", "None")

    symbol = "🟢" if verdict == "PASS" else ("🟡" if verdict == "NEUTRAL" else "🔴")

    print("\n" + "=" * 60)
    print(f"Search Console URL Inspection: {args.url}")
    print(f"Property: {site_url}")
    print("=" * 60)
    print(f"Verdict:           {symbol} {verdict}")
    print(f"Coverage State:    {coverage_state}")
    print(f"Crawled As:        {crawled_as}")
    print(f"Last Crawl Time:   {last_crawl}")
    print(f"Page Fetch State:  {page_fetch}")
    print(f"Robots.txt State:  {robots_txt}")
    print(f"Indexing State:    {indexing_state}")
    print(f"User Canonical:    {user_canonical}")
    print(f"Google Canonical:  {google_canonical}")

    mobile = result.get("mobileUsabilityResult", {})
    if mobile:
        m_verdict = mobile.get("verdict", "N/A")
        print(f"Mobile Usability:  {m_verdict}")
    print("=" * 60 + "\n")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "inspect",
        help="Ispeziona un URL specifico (indicizzazione, copertura, canonical).",
    )
    parser.add_argument("url", help="URL da ispezionare.")
    parser.add_argument("--site", help="Search Console siteUrl (es. sc-domain:example.com).")
    parser.add_argument("--lang", default="it", help="Codice lingua per i messaggi (default: it).")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    parser.set_defaults(func=cmd_inspect)
