#!/usr/bin/env python3
"""Gestione sitemap su Google Search Console."""

import argparse
import json
import sys


def cmd_sitemaps(args: argparse.Namespace) -> int:
    """Elenca le sitemap inviate e il loro stato."""
    import client

    _, webmasters = client.get_services()
    site_url = client.resolve_site_url(webmasters, site_arg=args.site)

    try:
        res = webmasters.sitemaps().list(siteUrl=site_url).execute()
    except Exception as err:
        print(f"API Error: {err}", file=sys.stderr)
        return 1

    sitemaps = res.get("sitemap", [])
    if args.as_json:
        print(json.dumps(sitemaps, indent=2))
        return 0

    if not sitemaps:
        print(f"No sitemaps found for {site_url}.")
        return 0

    print(f"\nSitemaps for {site_url}:")
    print(f"{'PATH':<50} | {'LAST SUBMITTED':<20} | {'STATUS'}")
    print("-" * 85)
    for sm in sitemaps:
        path = sm.get("path", "")
        last_sub = sm.get("lastSubmitted", "N/A")[:19]
        status = sm.get("status", "UNKNOWN")
        print(f"{path:<50} | {last_sub:<20} | {status}")
    return 0


def cmd_sitemap_submit(args: argparse.Namespace) -> int:
    """Invia una sitemap a Search Console."""
    import client

    _, webmasters = client.get_services()
    site_url = client.resolve_site_url(webmasters, site_arg=args.site, target_url=args.feedpath)

    try:
        webmasters.sitemaps().submit(siteUrl=site_url, feedpath=args.feedpath).execute()
        print(f"Successfully submitted sitemap '{args.feedpath}' to {site_url}!")
    except Exception as err:
        print(f"Error submitting sitemap: {err}", file=sys.stderr)
        return 1
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    sitemaps = subparsers.add_parser("sitemaps", help="Elenca le sitemap inviate e il loro stato.")
    sitemaps.add_argument("--site", help="Search Console siteUrl.")
    sitemaps.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    sitemaps.set_defaults(func=cmd_sitemaps)

    submit = subparsers.add_parser("sitemap-submit", help="Invia una sitemap a Search Console.")
    submit.add_argument("feedpath", help="URL completo della sitemap da inviare.")
    submit.add_argument("--site", help="Search Console siteUrl.")
    submit.set_defaults(func=cmd_sitemap_submit)
