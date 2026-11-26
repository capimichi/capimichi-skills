#!/usr/bin/env python3
"""
Lucida.to CLI Entrypoint.
Automazione e download di tracce musicali da Lucida.to tramite CloakBrowser.
"""

import argparse
import asyncio
import os
import sys
from pathlib import Path

current_dir = Path(__file__).resolve().parent
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))


def cmd_track(args: argparse.Namespace) -> int:
    """Scarica un singolo brano da un URL supportato."""
    try:
        from cloakbrowser import launch_persistent_context
    except ImportError:
        print(
            "Errore: modulo 'cloakbrowser' non trovato. "
            "Installa le dipendenze: pip install -r $USER_SKILLS_DIR/lucida.to/requirements.txt",
            file=sys.stderr,
        )
        return 1

    dest_dir = os.path.expanduser(args.output_dir)
    os.makedirs(dest_dir, exist_ok=True)

    xdg_data = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    profile_dir = os.path.join(xdg_data, "browser-profiles", "lucida")

    print(f"Avvio browser con profilo: {profile_dir}")
    context = launch_persistent_context(profile_dir, headless=not args.visible)
    page = context.new_page()
    page.set_viewport_size({"width": 1280, "height": 800})

    try:
        print("Navigazione su https://lucida.to/...")
        page.goto("https://lucida.to/")

        print("Attesa del caricamento interfaccia / Cloudflare...")
        page.wait_for_selector("#download", timeout=60000)

        print(f"Inserimento URL: {args.track_url}")
        page.locator("#download").fill(args.track_url)

        page.locator("#go").click()
        page.wait_for_timeout(3000)

        error_locator = page.locator("text=/An error occur/i")
        download_locator = page.locator(".download-button").or_(page.locator("text=/scarica traccia/i"))
        combined_locator = error_locator.or_(download_locator)

        print("Elaborazione in corso...")
        combined_locator.first.wait_for(state="visible", timeout=90000)

        if error_locator.is_visible():
            print("❌ Errore: il server Lucida ha restituito un errore per questo brano.")
            return 0

        if download_locator.first.is_visible():
            print("Brano pronto! Avvio del download...")
            downloads = []
            page.on("download", lambda download: downloads.append(download))
            download_locator.first.evaluate("el => el.click()")

            error_appeared = False
            for _ in range(45):
                page.wait_for_timeout(1000)
                if error_locator.is_visible():
                    error_appeared = True
                    break
                if downloads:
                    break

            if error_appeared or not downloads:
                print("❌ Errore o timeout durante l'avvio del download.")
                return 0

            download = downloads[0]
            dest_file = os.path.join(dest_dir, download.suggested_filename)
            download.save_as(dest_file)
            print(f"✅ Download completato: {dest_file}")
    finally:
        context.close()
    return 0


def cmd_batch(args: argparse.Namespace) -> int:
    """Esegue il download in batch da file CSV."""
    from batch_downloader import run_pipeline

    asyncio.run(run_pipeline(
        csv_path=os.path.expanduser(args.csv_path),
        output_dir=os.path.expanduser(args.output_dir),
        limit=args.limit,
        skip=args.skip,
        resume=not args.no_resume,
        group_albums=args.group_albums,
        filter_album=args.album,
        filter_artist=args.artist,
    ))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per l'automazione del download musicale da Lucida.to.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    track = sub.add_parser("track", help="Scarica un singolo brano da un URL supportato (es. Spotify, Amazon Music).")
    track.add_argument("track_url", help="URL del brano da scaricare.")
    track.add_argument("-o", "--output-dir", default="~/Downloads", help="Cartella di destinazione (default: ~/Downloads).")
    track.add_argument("--visible", action="store_true", help="Mostra il browser durante il download (default: headless).")
    track.set_defaults(func=cmd_track)

    batch = sub.add_parser("batch", help="Esegue il download in batch da file CSV (es. wishlist_tracks.csv).")
    batch.add_argument("--csv", dest="csv_path", default="~/Downloads/wishlist_tracks.csv", help="Percorso del file CSV.")
    batch.add_argument("-o", "--output-dir", default="~/Downloads", help="Directory base di salvataggio.")
    batch.add_argument("--skip", type=int, default=0, metavar="N", help="Numero di brani iniziali da saltare.")
    batch.add_argument("-l", "--limit", type=int, default=None, metavar="N", help="Limite di brani da elaborare.")
    batch.add_argument("--group-albums", action="store_true", help="Salva in cartelle <Artista>/<Album>/.")
    batch.add_argument("--album", default=None, help="Filtra per album specifico.")
    batch.add_argument("--artist", default=None, help="Filtra per artista specifico.")
    batch.add_argument("--no-resume", action="store_true", help="Non riprendere dai brani già scaricati.")
    batch.set_defaults(func=cmd_batch)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
