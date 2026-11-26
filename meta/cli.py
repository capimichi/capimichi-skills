#!/usr/bin/env python3
"""
Meta CLI Entrypoint.
Automazione e navigazione su Facebook, Meta Business Suite e Ads Manager tramite CloakBrowser.
"""

import argparse
import os
import sys
import time
from pathlib import Path

# Assicura import del package quando lo script viene eseguito direttamente.
current_dir = Path(__file__).resolve().parent
repo_root = current_dir.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

def env(name: str) -> str:
    """Legge una variabile d'ambiente obbligatoria, con errore esplicito."""
    value = os.environ.get(name)
    if not value:
        sys.exit(f"❌ Variabile d'ambiente {name} non impostata.")
    return value


def asset_id() -> str:
    return env("META_ASSET_ID")


def ad_account_id() -> str:
    return env("META_AD_ACCOUNT_ID")


def bm_home_url() -> str:
    return f"https://business.facebook.com/latest/home?asset_id={asset_id()}"


def adsmanager_url() -> str:
    return f"https://adsmanager.facebook.com/adsmanager/manage/campaigns?act={ad_account_id()}"


def cmd_login(args: argparse.Namespace) -> int:
    """Avvia il browser per il login interattivo a Meta/Facebook."""
    from meta.login import main as run_login

    run_login()
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    """Verifica se la sessione persistente è autenticata su Meta Business Suite."""
    from meta.browser import launch_meta_browser

    print("Verifica stato di autenticazione su Meta Business Suite...")
    context = launch_meta_browser(headless=not args.visible)
    try:
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(bm_home_url(), wait_until="domcontentloaded", timeout=25000)
        time.sleep(4)
        if "login" not in page.url and ("business.facebook.com" in page.url or "meta" in page.url):
            print("🟢 Sessione attiva e autenticata su Meta Business Suite!")
            print(f"   URL: {page.url}")
        else:
            print("🟡 Sessione non autenticata o richiesta verifica. Esegui 'cli.py login'.")
    finally:
        context.close()
    return 0


def cmd_billing(args: argparse.Namespace) -> int:
    """Ispeziona lo stato contabile o apre la schermata pagamenti."""
    if args.open_ui:
        from meta.open_billing import open_billing

        open_billing()
    else:
        from meta.get_account_status import inspect_billing

        inspect_billing(headless=not args.visible)
    return 0


def _keep_open(context) -> None:
    """Mantiene la finestra aperta finché l'utente non la chiude o preme Ctrl+C."""
    print("La finestra rimarrà aperta finché non la chiudi o premi Ctrl+C.")
    try:
        while True:
            time.sleep(2)
            if not context.pages or all(p.is_closed() for p in context.pages):
                break
    except KeyboardInterrupt:
        pass
    finally:
        try:
            context.close()
        except Exception:
            pass


def cmd_ads_manager(args: argparse.Namespace) -> int:
    """Apre o verifica la schermata di Gestione Inserzioni (Ads Manager)."""
    from meta.browser import launch_meta_browser

    url = adsmanager_url()
    print(f"Apertura Meta Ads Manager (Account #{ad_account_id()})...")
    context = launch_meta_browser(headless=not args.open_ui)
    page = context.pages[0] if context.pages else context.new_page()
    page.goto(url)
    print(f"Ads Manager aperto su: {url}")

    if args.open_ui:
        _keep_open(context)
    return 0


def cmd_suite(args: argparse.Namespace) -> int:
    """Apre Meta Business Suite per la gestione di pagine e risorse."""
    from meta.browser import launch_meta_browser

    url = bm_home_url()
    print(f"Apertura Meta Business Suite (Asset #{asset_id()})...")
    context = launch_meta_browser(headless=not args.open_ui)
    page = context.pages[0] if context.pages else context.new_page()
    page.goto(url)

    if args.open_ui:
        _keep_open(context)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per l'automazione e gestione di Meta Business Suite e Ads Manager.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    login = sub.add_parser("login", help="Avvia il browser per effettuare il login interattivo a Meta/Facebook.")
    login.set_defaults(func=cmd_login)

    status = sub.add_parser("status", help="Verifica se la sessione persistente è autenticata su Meta Business Suite.")
    status.add_argument("--visible", action="store_true", help="Mostra il browser durante la verifica.")
    status.set_defaults(func=cmd_status)

    billing = sub.add_parser(
        "billing",
        help="Ispeziona lo stato contabile o apre la schermata pagamenti per inserimento carta.",
    )
    billing.add_argument(
        "--open-ui",
        action="store_true",
        help="Apre la finestra visibile per inserimento sicuro di carte o PayPal.",
    )
    billing.add_argument("--visible", action="store_true", help="Mostra il browser durante l'ispezione.")
    billing.set_defaults(func=cmd_billing)

    ads_manager = sub.add_parser(
        "ads-manager",
        help="Apre o verifica la schermata di Gestione Inserzioni (Ads Manager).",
    )
    ads_manager.add_argument(
        "--open-ui",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Apre la finestra visibile di Ads Manager (default: attivo; --no-open-ui per la modalità headless).",
    )
    ads_manager.set_defaults(func=cmd_ads_manager)

    suite = sub.add_parser("suite", help="Apre Meta Business Suite per la gestione di pagine e risorse.")
    suite.add_argument(
        "--open-ui",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Apre la finestra visibile (default: attivo; --no-open-ui per la modalità headless).",
    )
    suite.set_defaults(func=cmd_suite)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
