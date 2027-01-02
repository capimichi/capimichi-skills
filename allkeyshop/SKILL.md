# AllKeyShop

Interrogare [AllKeyShop](https://www.allkeyshop.com/) (comparatore di prezzi di key di giochi e
software per PC e console) tramite gli endpoint interni usati dal sito: ricerca giochi, offerte
del giorno, dettaglio di tutte le offerte per negozio e storico prezzi.

## Variabili d'ambiente

Nessuna. Gli endpoint sono pubblici e non richiedono credenziali.

## Comandi

Forma generale: `python3 $USER_SKILLS_DIR/allkeyshop/cli.py <comando> [opzioni]`. Ogni comando
accetta `--json` per l'output grezzo. I prezzi sono in EUR (locale `en`, link canonici
`www.allkeyshop.com`).

| Comando | Cosa fa | Opzioni principali |
| :--- | :--- | :--- |
| `search <nome>` | Cerca giochi per nome; lista compatta con id, piattaforma, prezzo minimo, negozio, sconto, minimo storico, link | `--platform`, `--type` (default `game`), `--limit` (1-24, default 10), `--page` |
| `deals` | Offerte del giorno ordinate per deal score | `--platform`, `--type` (default `game`), `--max-price`, `--sort` (`score`/`discount`/`recent`), `--limit` (default 15), `--page` |
| `game <id>` | Dettaglio di un prodotto: tutte le offerte con prezzo carta e PayPal, negozio, edizione, regione, coupon, note | `--limit` (default 15, `0` = tutte) |
| `history <id>` | Minimi storici (keyshop e ufficiale) e serie giornaliera dei prezzi | `--days` (default 30, `0` = tutto) |

```bash
python3 $USER_SKILLS_DIR/allkeyshop/cli.py search "cyberpunk 2077"
python3 $USER_SKILLS_DIR/allkeyshop/cli.py search "elden ring" --platform ps --limit 5
python3 $USER_SKILLS_DIR/allkeyshop/cli.py search "elden ring" --type all --limit 5
python3 $USER_SKILLS_DIR/allkeyshop/cli.py deals --platform pc --sort discount --limit 10
python3 $USER_SKILLS_DIR/allkeyshop/cli.py deals --max-price 5 --limit 10
python3 $USER_SKILLS_DIR/allkeyshop/cli.py game 10539 --limit 10
python3 $USER_SKILLS_DIR/allkeyshop/cli.py game 10539 --json
python3 $USER_SKILLS_DIR/allkeyshop/cli.py history 10539 --days 30
python3 $USER_SKILLS_DIR/allkeyshop/cli.py history 10539 --json
```

### Piattaforme (`--platform`)

`pc`, `ps` (PS4 + PS5), `xbox` (Xbox One + Series), `switch` (Switch + Switch 2), un id singolo
(`playstation-5`, `switch-2`, `xbox-one`, …) oppure `all` (default, tutte le piattaforme).

### Tipi (`--type`)

`game` è il default: esclude account e prepagate, che altrimenti inquinano i risultati (es.
«Cyberpunk 2077 PS5 Account» a 8,77 € al posto del gioco). Altri valori: `dlc`, `software`,
`account`, `prepaids`, `all`. Se una ricerca con `--type game` dà 0 risultati, riprova con
`--type all`.

## Come leggere i risultati

- **`game`**: le offerte sono ordinate con le disponibili prima, poi per prezzo carta crescente;
  le offerte esaurite (`dispo != 1`) restano in fondo con `[ESAURITO]`. `—` indica un prezzo
  assente (es. offerta senza prezzo carta).
  - `CARTA`: prezzo pagando con carta (`priceCard`); `PAYPAL`: prezzo con PayPal (`pricePaypal`).
  - `[UFFICIALE]`: negozio ufficiale; `[ACCOUNT]`: vendita di un account, non di una key (più
    economica ma con condizioni d'uso diverse); `[ESAURITO]`: non disponibile.
  - `COUPON`: codice da applicare al checkout; il link della migliore offerta lo include già.
  - Il link d'acquisto di ogni offerta è nel campo `buy_url` di `--json`. Sono link di
    redirezione (`/redirection/offer/...`) d'affiliato: usarli così come sono, senza ripulirli.
- **`search` / `deals`**: il prezzo è la migliore offerta del catalogo (carta); `min storico` è il
  minimo storico di sempre; in `deals` compare anche il prezzo ufficiale di riferimento.
- **`history`**: `lows` sono i minimi storici di sempre (keyshop e ufficiale) con negozio, data e
  regione; `daily` è la serie giornaliera a segmenti (`from`→`to`), filtrata sugli ultimi `--days`
  giorni.

## Note e limiti

- Sono endpoint interni del sito, non un'API pubblica documentata: possono cambiare senza
  preavviso. Il `robots.txt` di AllKeyShop consente il catalogo (`vakrs_catalogv2.php`) e lo
  storico (`price_history_api.php`).
- Rispettare il crawl-delay di 0,5 s: la CLI introduce un intervallo minimo tra richieste dello
  stesso processo (es. le 2 chiamate di `game`). **Non lanciare più `cli.py` in parallelo**: una
  chiamata alla volta.
- I prezzi sono uno snapshot (aggiornati dal sito ogni ~3 minuti): prima di un acquisto verifica
  sul link.
- `game` fa 2 richieste (catalogo per id + pagina prodotto); `search`/`deals`/`history` 1.
- Il catalogo restituisce la sola offerta migliore per prodotto; per l'elenco completo dei negozi
  serve `game <id>`.
- Un errore HTTP 400 mostra il messaggio dell'API; `Prodotto <id> non trovato` per id inesistenti.
