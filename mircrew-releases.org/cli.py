#!/usr/bin/env python3
"""
Mircrew Releases CLI Entrypoint.
Automazione e interazione con Mircrew-releases.org: login, ricerca release ed estrazione magnet tramite CloakBrowser.
"""

import argparse
import json
import sys
from pathlib import Path

current_dir = Path(__file__).resolve().parent
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))

from client import MircrewBrowser


def cmd_status(args: argparse.Namespace) -> int:
    """Verifica se la sessione del profilo browser è autenticata."""
    with MircrewBrowser(headless=args.headless) as browser:
        if browser.is_logged_in():
            print("✅ Sessione attiva e autenticata su Mircrew.")
        else:
            print("❌ Sessione non autenticata o scaduta. Esegui 'cli.py login'.")
    return 0


def cmd_login(args: argparse.Namespace) -> int:
    """Effettua o aggiorna il login salvando la sessione persistente."""
    with MircrewBrowser(headless=args.headless) as browser:
        if browser.is_logged_in():
            print("✅ Sei già autenticato su Mircrew!")
            return 0
        print("Tentativo di autenticazione in corso...")
        try:
            ok = browser.login(username=args.username, password=args.password)
            if ok:
                print("🎉 Login effettuato con successo! Sessione salvata nel profilo.")
            else:
                print("❌ Login fallito. Controlla le credenziali o il captcha.")
        except Exception as exc:
            print(f"❌ Errore durante il login: {exc}", file=sys.stderr)
            return 1
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    """Cerca film, serie, musica o release sul tracker."""
    print(f"🔎 Ricerca su Mircrew per: '{args.query}'...")
    with MircrewBrowser(headless=args.headless) as browser:
        results = browser.search(args.query, title_only=not args.all_fields, limit=args.limit)
        if args.as_json:
            print(json.dumps(results, indent=2, ensure_ascii=False))
            return 0

        if not results:
            print(f"Nessun risultato trovato per '{args.query}'.")
            return 0

        print(f"\n✅ Trovati {len(results)} risultati:")
        print("=" * 80)
        for idx, item in enumerate(results, 1):
            category_tag = f"[{item['forum']}] " if item["forum"] else ""
            print(f"{idx:2d}. {category_tag}{item['title']}")
            print(f"    Topic ID: {item['id']} | URL: {item['url']}")
        print("=" * 80)

        if args.magnets:
            first = results[0]
            print(f"\n🧲 Estrazione magnet per: {first['title']}...")
            details = browser.get_topic_details(first["url"], auto_thank=True)
            if details["magnets"]:
                print(f"Trovati {len(details['magnets'])} magnet:")
                for magnet in details["magnets"]:
                    print(f"  -> {magnet}")
            else:
                print("Nessun link magnet trovato nel topic.")
    return 0


def cmd_magnets(args: argparse.Namespace) -> int:
    """Estrae i link magnet da un topic."""
    print(f"🧲 Recupero dettagli per topic: {args.topic}...")
    with MircrewBrowser(headless=args.headless) as browser:
        details = browser.get_topic_details(args.topic, auto_thank=not args.no_thank)
        if args.as_json:
            print(json.dumps(details, indent=2, ensure_ascii=False))
            return 0

        print(f"\nTitolo: {details['title']}")
        print(f"URL: {details['url']}")
        print("=" * 80)

        if details["magnets"]:
            print(f"\n✅ Trovati {len(details['magnets'])} link Magnet:")
            for idx, magnet in enumerate(details["magnets"], 1):
                print(f"[{idx}] {magnet}")
        else:
            print("\n⚠️ Nessun link Magnet trovato nel post.")

        if details["torrent_links"]:
            print(f"\n📁 Trovati {len(details['torrent_links'])} link Torrent:")
            for idx, torrent in enumerate(details["torrent_links"], 1):
                print(f"[{idx}] {torrent}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per la ricerca release ed estrazione magnet da Mircrew-releases.org.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    status = sub.add_parser("status", help="Verifica se la sessione del profilo browser è autenticata.")
    status.add_argument("--headless", action="store_true", help="Esegui in modalità headless.")
    status.set_defaults(func=cmd_status)

    login = sub.add_parser("login", help="Effettua o aggiorna il login salvando la sessione persistente.")
    login.add_argument("-u", "--username", default=None, help="Username Mircrew (default: env MIRCREW_USERNAME).")
    login.add_argument("-p", "--password", default=None, help="Password Mircrew (default: env MIRCREW_PASSWORD).")
    login.add_argument("--headless", action="store_true", help="Esegui in modalità headless.")
    login.set_defaults(func=cmd_login)

    search = sub.add_parser("search", help="Cerca film, serie, musica o release sul tracker.")
    search.add_argument("query", help="Testo da cercare.")
    search.add_argument("--all-fields", action="store_true", help="Cerca in tutti i campi (default: solo titolo del topic).")
    search.add_argument("-l", "--limit", type=int, default=15, metavar="N", help="Numero massimo di risultati (default: 15).")
    search.add_argument("--magnets", action="store_true", help="Estrae automaticamente i magnet del primo risultato.")
    search.add_argument("--headless", action="store_true", help="Esegui in modalità headless.")
    search.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    search.set_defaults(func=cmd_search)

    magnets = sub.add_parser("magnets", help="Estrae i link magnet da un topic (ID numerico o URL completo).")
    magnets.add_argument("topic", help="ID numerico o URL del topic.")
    magnets.add_argument("--no-thank", action="store_true", help="Non cliccare automaticamente sul tasto Ringrazia.")
    magnets.add_argument("--headless", action="store_true", help="Esegui in modalità headless.")
    magnets.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    magnets.set_defaults(func=cmd_magnets)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
