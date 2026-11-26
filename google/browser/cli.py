#!/usr/bin/env python3
"""
Google & Web Browser CLI Entrypoint.
Automazione e navigazione stealth su Google e siti web tramite CloakBrowser.
"""

import argparse
import json
import sys
from pathlib import Path

current_dir = Path(__file__).resolve().parent
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))


def cmd_search(args: argparse.Namespace) -> int:
    """Esegue una ricerca su Google ed estrae i risultati organici."""
    from client import search_google

    results = search_google(
        query=args.query,
        limit=args.limit,
        headless=not args.visible,
        language=args.language,
        country=args.country,
    )

    if args.as_json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return 0

    print("=" * 75)
    print(f"🔎 RISULTATI GOOGLE SEARCH: '{args.query}' (Trovati: {len(results)})")
    print("=" * 75)

    if not results:
        print("Nessun risultato organico trovato o blocco temporaneo.")
        return 0

    for idx, item in enumerate(results, 1):
        print(f"\n{idx:2d}. {item['title']}")
        print(f"    🔗 {item['url']}")
        if item["snippet"]:
            print(f"    📝 {item['snippet']}")

    print("\n" + "=" * 75)
    return 0


def cmd_open(args: argparse.Namespace) -> int:
    """Apre un URL web con CloakBrowser stealth."""
    from client import open_webpage

    is_visible = args.visible or args.interactive
    data = open_webpage(
        url=args.url,
        headless=not is_visible,
        wait_sec=args.wait,
        screenshot_name=args.screenshot,
        extract_text=args.extract_text,
        interactive=args.interactive,
    )

    print(f"✅ Titolo pagina: {data['title']}")
    print(f"🔗 URL finale:    {data['final_url']}")
    if data["screenshot"]:
        print(f"📸 Screenshot:    {data['screenshot']}")

    if args.extract_text and data["text"]:
        print("\n--- TESTO ESTRATTO (anteprima) ---")
        print(data["text"][:1500])
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    """Ispeziona metadati e selettori CSS di una pagina web."""
    from client import inspect_webpage

    data = inspect_webpage(url=args.url, selector=args.selector, headless=not args.visible)

    if args.as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    print("=" * 75)
    print(f"🔍 ISPEZIONE PAGINA: {data['title']}")
    print(f"🔗 URL: {data['url']}")
    if data["description"]:
        print(f"📝 Descrizione: {data['description']}")
    print("=" * 75)

    if args.selector and data.get("elements"):
        print(f"\nElementi trovati per '{args.selector}' ({len(data['elements'])}):")
        for element in data["elements"]:
            href_part = f" -> {element['href']}" if element.get("href") else ""
            print(f"  [{element['index']}] {element['text']}{href_part}")
    elif data.get("headings"):
        print("\nIntestazioni rilevate:")
        for heading in data["headings"]:
            print(f"  • {heading}")

    print("=" * 75)
    return 0


def cmd_session_status(args: argparse.Namespace) -> int:
    """Verifica se il profilo locale ha un account Google autenticato."""
    from client import check_google_session

    print("Verifica sessione Google in corso...")
    status = check_google_session(headless=not args.visible)
    if status["is_logged_in"]:
        print(f"🟢 {status['account_info']}")
    else:
        print(f"🟡 {status['account_info']}")
        print("Puoi autenticarti eseguendo: python3 $USER_SKILLS_DIR/google/browser/cli.py session login")
    return 0


def cmd_session_login(args: argparse.Namespace) -> int:
    """Apre una finestra visibile per il login manuale su Google."""
    from client import open_webpage

    print("Apertura finestra di login su Google Accounts...")
    open_webpage(
        url="https://accounts.google.com/ServiceLogin",
        headless=False,
        interactive=True,
    )
    print("Sessione browser aggiornata e salvata nel profilo XDG.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per la navigazione e ricerca web su Google tramite CloakBrowser.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    search = sub.add_parser("search", help="Esegue una ricerca su Google ed estrae i risultati organici.")
    search.add_argument("query", help="Testo da cercare.")
    search.add_argument("-l", "--limit", type=int, default=10, metavar="N", help="Numero massimo di risultati (default: 10).")
    search.add_argument("--language", default="it", help="Codice lingua dei risultati (default: it).")
    search.add_argument("--country", default="it", help="Codice geografico del paese (default: it).")
    search.add_argument("--visible", action="store_true", help="Mostra il browser durante la ricerca.")
    search.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    search.set_defaults(func=cmd_search)

    open_page = sub.add_parser("open", help="Apre un qualsiasi URL web con CloakBrowser stealth.")
    open_page.add_argument("url", help="URL da aprire.")
    open_page.add_argument("--visible", action="store_true", help="Mostra la finestra del browser.")
    open_page.add_argument("-i", "--interactive", action="store_true", help="Mantiene aperta la finestra per interazione manuale.")
    open_page.add_argument("-w", "--wait", type=int, default=5, metavar="SEC", help="Secondi di attesa caricamento (default: 5).")
    open_page.add_argument("-s", "--screenshot", default=None, help="Nome file screenshot in $XDG_CACHE_HOME/google-browser/.")
    open_page.add_argument("--text", dest="extract_text", action="store_true", help="Estrae e stampa il testo della pagina.")
    open_page.set_defaults(func=cmd_open)

    inspect = sub.add_parser("inspect", help="Ispeziona metadati e selettori CSS di una pagina web.")
    inspect.add_argument("url", help="URL da ispezionare.")
    inspect.add_argument("--selector", default=None, help="Selettore CSS da estrarre (es. 'h2', 'article a').")
    inspect.add_argument("--visible", action="store_true", help="Mostra il browser durante l'ispezione.")
    inspect.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    inspect.set_defaults(func=cmd_inspect)

    session = sub.add_parser("session", help="Gestione della sessione persistente e del profilo Google.")
    session_sub = session.add_subparsers(dest="session_command", required=True, metavar="<comando>")

    status = session_sub.add_parser("status", help="Verifica se il profilo locale ha un account Google autenticato.")
    status.add_argument("--visible", action="store_true", help="Mostra il browser durante il controllo.")
    status.set_defaults(func=cmd_session_status)

    login = session_sub.add_parser("login", help="Apre una finestra visibile per il login manuale su Google.")
    login.set_defaults(func=cmd_session_login)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
