---
name: google/search-console
description: Inspect URL indexing status, coverage issues, canonical discrepancies, sitemaps, and search analytics performance in Google Search Console. Use whenever the user asks about Google Search Console, URL inspection, indexing errors, sitemaps, or organic search traffic.
---

# Google Search Console Skill

This skill allows the agent to interact with **Google Search Console** via the official API using an authenticated CLI helper based on argparse.

It supports inspecting URL indexing status, analyzing coverage errors (e.g. duplicate pages, canonical mismatches, crawl errors), checking submitted sitemaps, submitting new sitemaps, and querying search performance (clicks, impressions, CTR, average position).

---

## Requirements & Credentials

The CLI helper supports both **OAuth 2.0 Desktop Client** and **Google Cloud Service Account**:

| Variable | Default | Description |
| :--- | :--- | :--- |
| `SEARCH_CONSOLE_CREDENTIALS` | `$XDG_CONFIG_HOME/google-search-console/credentials.json` | OAuth 2.0 Desktop Client JSON |
| `SEARCH_CONSOLE_TOKEN` | `$XDG_STATE_HOME/google-search-console/token.json` | Token OAuth generato automaticamente |
| `SEARCH_CONSOLE_SERVICE_ACCOUNT` | `$XDG_CONFIG_HOME/google-search-console/service_account.json` | Service Account JSON key |
| `GSC_SITE_URL` (o `SEARCH_CONSOLE_SITE_URL`) | *(prima proprietà verificata)* | Proprietà Search Console predefinita |
| `XDG_CONFIG_HOME` | `~/.config` | Base della configurazione |
| `XDG_STATE_HOME` | `~/.local/state` | Base dello stato e dei token |

---

## Initial Authentication (OAuth 2.0)

If using OAuth and the token file does not exist or has expired, run:

```bash
python3 $USER_SKILLS_DIR/google/search-console/cli.py auth
```

This launches a local web server and opens the Google OAuth consent flow in the browser. Once authorized, the token is saved locally to `~/.local/state/google-search-console/token.json`.

---

## Command Reference

Execute all commands using `python3`:

```bash
python3 $USER_SKILLS_DIR/google/search-console/cli.py <subcommand> [options]
```

### 1. List Verified Properties
Lists all verified sites/properties in the Search Console account:

```bash
python3 $USER_SKILLS_DIR/google/search-console/cli.py sites
```
Options:
- `--json`: Output raw JSON list.

---

### 2. Inspect an Individual URL (URL Inspection API)
Inspects the live index status, coverage state, crawling details, and canonical declarations for any URL:

```bash
python3 $USER_SKILLS_DIR/google/search-console/cli.py inspect "https://memispaintings.com/gallery/"
```

Inspect with explicit site property:
```bash
python3 $USER_SKILLS_DIR/google/search-console/cli.py inspect "https://memispaintings.com/gallery/" --site "sc-domain:memispaintings.com"
```

Output raw JSON:
```bash
python3 $USER_SKILLS_DIR/google/search-console/cli.py inspect "https://memispaintings.com/gallery/" --json
```

**Key Information Returned**:
- **Verdict**: `PASS`, `NEUTRAL`, `FAIL`.
- **Coverage State**: e.g., *Submitted and indexed*, *Crawled - currently not indexed*, *Duplicate without user-selected canonical*, *Discovered - currently not indexed*.
- **User Canonical**: Canonical URL declared in HTML by the site.
- **Google Canonical**: Canonical URL chosen by Googlebot.
- **Robots.txt State**: `ALLOWED` or `DISALLOWED`.
- **Last Crawl Time** & **Crawled As** (`MOBILE` or `DESKTOP`).
- **Mobile Usability** & **Rich Results** detection.

---

### 3. View Sitemaps Status
Lists submitted sitemaps for a property, including status, last download date, error/warning count, and submitted vs indexed URL counts:

```bash
python3 $USER_SKILLS_DIR/google/search-console/cli.py sitemaps
```

Specific property:
```bash
python3 $USER_SKILLS_DIR/google/search-console/cli.py sitemaps --site "sc-domain:memispaintings.com"
```

---

### 4. Submit / Re-submit a Sitemap
Submits or asks Google to re-crawl a sitemap URL:

```bash
python3 $USER_SKILLS_DIR/google/search-console/cli.py sitemap-submit "https://memispaintings.com/sitemap.xml"
```

---

### 5. Search Analytics & Performance
Queries search performance data (clicks, impressions, CTR, position) over a specified time window:

```bash
# Top queries over the last 28 days
python3 $USER_SKILLS_DIR/google/search-console/cli.py performance --days 28

# Top pages
python3 $USER_SKILLS_DIR/google/search-console/cli.py performance --dimensions page --limit 20

# Performance for a specific page URL
python3 $USER_SKILLS_DIR/google/search-console/cli.py performance --page "https://memispaintings.com/gallery/" --dimensions query
```
