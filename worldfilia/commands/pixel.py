#!/usr/bin/env python3
"""Gestione e iniezione Meta Pixel sulle campagne Worldfilia via browser."""

import argparse
import time


def cmd_set_sale(args: argparse.Namespace) -> int:
    """Imposta il codice Pixel (evento Purchase) nella sezione ON SALE di una campagna."""
    from browser import launch_worldfilia_browser
    from paths import get_cache_dir

    code = f"""<!-- Meta Pixel Code for Campaign #{args.campaign_id} (Purchase) -->
<script>
!function(f,b,e,v,n,t,s)
{{if(f.fbq)return;n=f.fbq=function(){{n.callMethod?
n.callMethod.apply(n,arguments):n.queue.push(arguments)}};
if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';
n.queue=[];t=b.createElement(e);t.async=!0;
t.src=v;s=b.getElementsByTagName(e)[0];
s.parentNode.insertBefore(t,s)}}(window, document,'script',
'https://connect.facebook.net/en_US/fbevents.js');
fbq('init', '{args.pixel_id}');
fbq('track', 'PageView');
fbq('track', 'Purchase', {{
  value: Number('[[commission]]') || {args.value},
  currency: 'EUR'
}});
</script>
<noscript>
 <img height="1" width="1" style="display:none"
 src="https://www.facebook.com/tr?id={args.pixel_id}&ev=Purchase&noscript=1"/>
</noscript>
"""

    cache_dir = get_cache_dir()
    print(f"Impostazione pixel ON SALE ({args.pixel_id}) sulla campagna #{args.campaign_id}...")
    context = launch_worldfilia_browser(headless=not args.visible)
    page = context.pages[0] if context.pages else context.new_page()

    try:
        url = f"https://portal.worldfilia.net/publisher/campaigns/{args.campaign_id}"
        page.goto(url, wait_until="domcontentloaded")
        time.sleep(4)

        no_thanks = page.locator("text=No thanks")
        if no_thanks.count() > 0:
            no_thanks.first.click()
            time.sleep(1)

        page.locator("text=POSTBACKS/PIXELS").first.click()
        time.sleep(2)

        page.locator("text=ON SALE").first.click()
        time.sleep(2)

        page.evaluate(
            """(c) => {
                const cmElement = document.querySelector('.CodeMirror');
                if (cmElement && cmElement.CodeMirror) {
                    cmElement.CodeMirror.setValue(c);
                    return true;
                }
                return false;
            }""",
            code,
        )
        time.sleep(1)

        confirm_btn = page.locator('button:has-text("Conferma")').first
        confirm_btn.click()
        time.sleep(3)
        page.screenshot(path=str(cache_dir / f"worldfilia_pixel_{args.campaign_id}_saved.png"))
        print("✅ Pixel salvato con successo!")
    finally:
        context.close()
    return 0


def cmd_set_click(args: argparse.Namespace) -> int:
    """Imposta il codice Pixel (evento ViewContent) nella sezione ON CLICK di una campagna."""
    from browser import launch_worldfilia_browser
    from paths import get_cache_dir

    code = f"""<!-- Meta Pixel Code for Campaign #{args.campaign_id} ON CLICK (ViewContent) -->
<script>
!function(f,b,e,v,n,t,s)
{{if(f.fbq)return;n=f.fbq=function(){{n.callMethod?
n.callMethod.apply(n,arguments):n.queue.push(arguments)}};
if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';
n.queue=[];t=b.createElement(e);t.async=!0;
t.src=v;s=b.getElementsByTagName(e)[0];
s.parentNode.insertBefore(t,s)}}(window, document,'script',
'https://connect.facebook.net/en_US/fbevents.js');
fbq('init', '{args.pixel_id}');
fbq('track', 'PageView');
fbq('track', 'ViewContent', {{
  content_name: '{args.product_name}',
  value: {args.value},
  currency: 'EUR'
}});
</script>
<noscript>
 <img height="1" width="1" style="display:none"
 src="https://www.facebook.com/tr?id={args.pixel_id}&ev=ViewContent&noscript=1"/>
</noscript>
"""

    cache_dir = get_cache_dir()
    print(f"Impostazione pixel ON CLICK ({args.pixel_id}) sulla campagna #{args.campaign_id}...")
    context = launch_worldfilia_browser(headless=not args.visible)
    page = context.pages[0] if context.pages else context.new_page()

    try:
        url = f"https://portal.worldfilia.net/publisher/campaigns/{args.campaign_id}"
        page.goto(url, wait_until="domcontentloaded")
        time.sleep(4)

        no_thanks = page.locator("text=No thanks")
        if no_thanks.count() > 0:
            no_thanks.first.click()
            time.sleep(1)

        page.locator("text=POSTBACKS/PIXELS").first.click()
        time.sleep(2)

        page.locator("text=ON CLICK").first.click()
        time.sleep(2)

        page.evaluate(
            """(c) => {
                const cmElement = document.querySelector('.CodeMirror');
                if (cmElement && cmElement.CodeMirror) {
                    cmElement.CodeMirror.setValue(c);
                    return true;
                }
                return false;
            }""",
            code,
        )
        time.sleep(1)

        confirm_btn = page.locator('button:has-text("Conferma")').first
        confirm_btn.click()
        time.sleep(3)
        page.screenshot(path=str(cache_dir / f"worldfilia_click_pixel_{args.campaign_id}_saved.png"))
        print("✅ Pixel ON CLICK salvato con successo!")
    finally:
        context.close()
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "pixel",
        help="Gestione e iniezione Meta Pixel sulle campagne Worldfilia via browser.",
    )
    sub = parser.add_subparsers(dest="pixel_command", required=True, metavar="<comando>")

    set_sale = sub.add_parser(
        "set-sale",
        help="Imposta il codice Pixel (evento Purchase) nella sezione ON SALE di una campagna.",
    )
    set_sale.add_argument("campaign_id", type=int, help="ID della campagna Worldfilia.")
    set_sale.add_argument("pixel_id", help="ID del Meta Pixel.")
    set_sale.add_argument("--value", default="24.00", help="Valore predefinito conversione (default: 24.00).")
    set_sale.add_argument("--visible", action="store_true", help="Mostra il browser durante l'operazione.")
    set_sale.set_defaults(func=cmd_set_sale)

    set_click = sub.add_parser(
        "set-click",
        help="Imposta il codice Pixel (evento ViewContent) nella sezione ON CLICK di una campagna.",
    )
    set_click.add_argument("campaign_id", type=int, help="ID della campagna Worldfilia.")
    set_click.add_argument("pixel_id", help="ID del Meta Pixel.")
    set_click.add_argument("--product-name", default="Prodotto", help="Nome prodotto per evento ViewContent.")
    set_click.add_argument("--value", default="49.99", help="Valore stimato carrello/click.")
    set_click.add_argument("--visible", action="store_true", help="Mostra il browser durante l'operazione.")
    set_click.set_defaults(func=cmd_set_click)
