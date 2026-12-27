---
name: trakt
description: Sincronizzazione visioni, scrobbling e tracciamento film/serie su Trakt.tv da Nuvio.
---

# Trakt API & Sync Skill

Questa skill fornisce gli strumenti per autenticarsi con le API di **Trakt.tv** e sincronizzare automaticamente la cronologia di visione dei film e delle serie TV da Nuvio.

---

## 🛠️ 1. Utilizzo CLI Unificata (`cli.py`)

La skill dispone di una CLI unificata basata su **argparse** posizionata in `$USER_SKILLS_DIR/trakt/cli.py`:

### A. Sincronizzazione da Nuvio a Trakt
Estrae le serie TV e i film guardati di recente su Nuvio e li invia a Trakt.tv:

```bash
# Sincronizzazione standard (ultimi 31 giorni)
python3 $USER_SKILLS_DIR/trakt/cli.py sync

# Simula l'operazione senza inviare modifiche (Dry-Run)
python3 $USER_SKILLS_DIR/trakt/cli.py sync --dry-run

# Specifica finestra temporale (es. ultimi 60 giorni) e soglia minima di progresso
python3 $USER_SKILLS_DIR/trakt/cli.py sync --days 60 --min-progress 75.0
```

### B. Autenticazione OAuth (Device Code Flow)
```bash
# Avvia il Device Code Flow: mostra URL e codice da inserire su Trakt
python3 $USER_SKILLS_DIR/trakt/cli.py auth
```
Il comando stampa `verification_url` (`https://auth.trakt.tv/activate`) e `user_code`, attende che il codice venga autorizzato sul sito Trakt e infine stampa i nuovi `TRAKT_ACCESS_TOKEN` e `TRAKT_REFRESH_TOKEN` da esportare nell'ambiente. Il Client ID deve appartenere a un'app Trakt di tipo PKCE/Device: non serve alcun Client Secret.

I token hanno durata di 7 giorni e il refresh token è monouso: per rinnovarli si usa `refresh_trakt_tokens()` in `client.py` (rotazione: salvare il nuovo refresh token).

---

## 🔐 2. Credenziali & Variabili d'Ambiente

| Variabile | Obbligatoria | Descrizione |
| :--- | :--- | :--- |
| `TRAKT_CLIENT_ID` | Sì | Client ID dell'app OAuth Trakt (PKCE, senza Client Secret) |
| `TRAKT_ACCESS_TOKEN` | Sì | Access token ottenuto con `auth` |
| `TRAKT_REFRESH_TOKEN` | Consigliata | Refresh token per rinnovare l'accesso (monouso) |
| `NUVIO_ACCESS_TOKEN` | Sì (per `sync`) | Token di accesso Nuvio |
| `NUVIO_API_KEY` | No | API key Nuvio |
| `NUVIO_BASE_URL` | No | URL base delle API Nuvio (default: `https://api.nuvio.tv`) |
