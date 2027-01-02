# telegram-llm

Bridge **Telegram ↔ Claude Code via tmux**: dal telefono si mandano messaggi di testo e note vocali a una sessione **Claude Code già aperta** in un pannello tmux, che lavora nel terminale e risponde in chat in modo breve con il comando `reply`. Il listener (`bot`) è un processo Python deterministico esterno all'LLM: polling Telegram, debounce, trascrizione vocale, iniezione nel pannello e monitoraggio del turno non consumano token. Funziona con qualunque provider/modello dietro la CLI di Claude Code perché l'integrazione è a livello di terminale e di stato locale.

## Variabili d'ambiente

| Variabile | Obbligatoria | Default | Funzione |
| :--- | :--- | :--- | :--- |
| `TG_LLM_BOT_TOKEN` | Sì | — | Token del bot da `@BotFather` |
| `TG_LLM_ALLOWED_USER_ID` | Sì | — | ID numerico Telegram dell'unico utente autorizzato |
| `TG_LLM_CHAT_ID` | No | `TG_LLM_ALLOWED_USER_ID` | Chat destinataria; se diversa (gruppo) si accettano solo messaggi con `from.id == TG_LLM_ALLOWED_USER_ID` **e** `chat.id == TG_LLM_CHAT_ID` |
| `TG_LLM_TARGET_PANE` | No | wizard / `--pane` | ID stabile del pannello tmux bersaglio (es. `%3`) |
| `TG_LLM_DEBOUNCE_SEC` | No | `8` | Secondi di silenzio prima di chiudere il lotto |
| `TG_LLM_MAX_DEBOUNCE_SEC` | No | `45` | Durata massima della finestra di raggruppamento |
| `TG_LLM_TASK_TIMEOUT_SEC` | No | `300` | Soglia per l'avviso di turno lungo/bloccato |
| `TG_LLM_WATCH_INTERVAL_SEC` | No | `3` | Intervallo di controllo dello stato durante il turno |
| `TG_LLM_POLL_TIMEOUT_SEC` | No | `30` | Timeout del long polling `getUpdates` |
| `TG_LLM_STATE_DIR` | No | `$XDG_STATE_HOME/telegram-llm` | Directory di `state.json`, `offset.txt`, `pending.json`, lock |
| `TG_LLM_WHISPER_MODEL` | No | `mlx-community/whisper-large-v3-turbo` | Modello di `mlx_whisper` (directory o repo HF in cache) |
| `TG_LLM_WHISPER_LANGUAGE` | No | `it` | Lingua dei vocali (vuoto = rilevamento automatico) |
| `TG_LLM_WHISPER_PROMPT` | No | elenco di termini tecnici | `--initial-prompt` di Whisper (tenuto corto: elenco di parole, non frasi) |
| `TG_LLM_STT_TIMEOUT_SEC` | No | `180` | Timeout della trascrizione di un vocale |

Le variabili `TG_LLM_BOT_TOKEN`, `TG_LLM_ALLOWED_USER_ID` (e `TG_LLM_CHAT_ID`) devono essere presenti **sia** nel processo `bot` **sia** nella shell in cui gira Claude Code, perché `reply` legge le stesse variabili per inviare la risposta.

### Come ottenere i dati

1. **Token del bot**: su Telegram apri `@BotFather` → `/newbot` (nome e username, che deve finire con `bot`); BotFather risponde con il token `123456:ABC…`, che va in `TG_LLM_BOT_TOKEN`. Per un bot già esistente: `/token` e scegli il bot.
2. **ID utente** (`TG_LLM_ALLOWED_USER_ID`): il tuo ID numerico di Telegram. Dopo aver scritto qualcosa al bot:
   ```bash
   curl -s "https://api.telegram.org/bot$TG_LLM_BOT_TOKEN/getUpdates" | jq '.result[-1].message.from.id'
   ```
   (in alternativa scrivi a `@userinfobot`). Il bot lo usa per scartare chiunque altro.
3. **Chat** (`TG_LLM_CHAT_ID`): lasciala vuota per la chat privata 1:1; per un gruppo metti l'ID negativo del gruppo (visibile con `/getid` o nella risposta dell'API).
4. **Pannello bersaglio** (`TG_LLM_TARGET_PANE` o `--pane %N`): elencalo con `panes` (★ Claude = pannello con una sessione Claude Code) o scegli dal wizard all'avvio del bot.

### Requisiti

- `tmux` in `PATH` e una sessione Claude Code interattiva aperta nel pannello bersaglio.
- Per i vocali: `mlx_whisper` in `PATH` (Apple MLX, es. `uv tool install mlx-whisper`) e `ffmpeg`; il modello indicato in `TG_LLM_WHISPER_MODEL` viene scaricato in cache Hugging Face la prima volta. Senza `mlx_whisper` i testi funzionano ancora; i vocali vengono avvisati come trascrizione non riuscita.

Nessuna dipendenza Python esterna (solo standard library).

## Comandi

Forma: `python3 $USER_SKILLS_DIR/telegram-llm/cli.py <comando> ...`

- `bot [--pane %N]` — avvia il bridge (un solo processo alla volta, lock `bot.lock`). Senza `--pane` usa `TG_LLM_TARGET_PANE`, altrimenti mostra il wizard dei pannelli (esclude il pannello del bot, `$TMUX_PANE`).
- `reply <TESTO>` oppure `reply -` — invia una risposta sintetica su Telegram e segna il turno come risposto (`replied=true`). `-` legge da stdin: forma consigliata con heredoc quotato:
  ```bash
  python3 $USER_SKILLS_DIR/telegram-llm/cli.py reply - <<'TG_REPLY_EOF'
  <testo della risposta>
  TG_REPLY_EOF
  ```
  Rifiuta testo vuoto o di soli spazi. Con `--json` stampa `{sent, chat_id, chunks, chars}`.
- `hook` — hook **facoltativo** per Claude Code: legge l'evento JSON da stdin (`Stop`, `Notification`) e scrive in `state.json` `hook_stop_at_ms` / `hook_notify_at_ms` / `hook_notify_type` / `hook_pane`. Non fa chiamate di rete ed esce sempre 0.
- `status [--pane %N] [--json]` — stato del bridge (`state.json`), offset Telegram, batch in sospeso, pannello e stato della sessione Claude rilevata.
- `panes [--json]` — elenca i pannelli tmux disponibili come bersaglio (escluso il proprio `$TMUX_PANE`), con ★ per quelli con una sessione Claude.

### Hook: non necessari

Il bridge **non richiede hook**:

- **Fine turno**: legge in sola lettura `~/.claude/sessions/<pid>.json`, dove Claude Code (verificato con 2.1.352) scrive `status` (`idle`/`busy`), `tmux` (`0:@1.%9`, l'ultimo pezzo è il pannello), `statusUpdatedAt` (ms) e `pid`. Fine turno = sessione `idle` dopo l'iniezione, confermata da due controlli consecutivi.
- **Input/permessi**: l'hook tmux `claude-waiting` già presente nel tuo ambiente segna `@claude_waiting=1` sulla finestra su `Notification`; il bridge lo legge (considera acceso solo `"1"`, e ignora un valore già acceso all'iniezione finché non torna spento e poi si riaccende) e in più ha un'euristica sulle ultime ~10 righe utili del pannello (`do you want to`, `enter to select`, `esc to cancel`, `[y/n]`, …).

Se in futuro vuoi un segnale esplicito, aggiungi il comando `hook` a `settings.json` (esempio):
```json
{
  "hooks": {
    "Stop": [{"hooks": [{"type": "command", "command": "python3 $USER_SKILLS_DIR/telegram-llm/cli.py hook"}]}],
    "Notification": [{"matcher": "permission_prompt|idle_prompt|agent_needs_input", "hooks": [{"type": "command", "command": "python3 $USER_SKILLS_DIR/telegram-llm/cli.py hook"}]}]
  }
}
```
(il comando va con il percorso espanso, perché `settings.json` non espande `$USER_SKILLS_DIR`).

## Flusso operativo

1. **Avvio** — il bot prende `bot.lock` (una seconda istanza esce senza toccare `state.json`), risolve il pannello, verifica che ci sia una sessione Claude per quel pannello e imposta `status=idle`. Se esiste un batch in `pending.json` lo riprende prima di ascoltare. Al primissimo avvio (niente `offset.txt` e niente `pending.json`) **salta il vecchio backlog**: chiama `getUpdates(-1)` e parte dai messaggi nuovi.
2. **Ascolto** — long polling `getUpdates` (solo `message`). Utenti/chat non ammessi e update di servizio (senza `from`, `pinned_message`, …) vengono scartati avanzando l'offset. Per l'utente autorizzato: testo e `voice` sono validi; `/start` (anche `/start@nomebot`) riceve `✅ Online — pannello %N`; foto, documenti, audio, video, sticker, … ricevono `⚠️ Tipo non supportato: <tipo> — manda testo o vocale`.
3. **Debounce** — ricevuto il primo messaggio valido, il bot raccoglie altri messaggi finché passa `TG_LLM_DEBOUNCE_SEC` di silenzio o `TG_LLM_MAX_DEBOUNCE_SEC` dal primo. Ogni valido viene subito salvato in `pending.json` (0600) e `offset.txt` avanza fino a quel punto; le pagine da >100 update sono seguite con un cursore interno.
4. **Preparazione** — i vocali vengono scaricati in `$XDG_CACHE_HOME/telegram-llm/pending-audio/` (0600) e trascritti con `mlx_whisper`. Un vocale non trascrivibile viene avvisato **una sola volta** (`❗ Trascrizione non riuscita: …`); se il lotto ha solo vocali falliti non si inietta nulla e il batch viene archiviato (nessun loop). Il testo da iniettare inizia con `[Messaggio dal telefono via Telegram — pannello %N]`, segue il contenuto (testi così come sono, vocali come `[vocale] …`) e l'istruzione a rispondere in 3–4 righe con `reply - <<'TG_REPLY_EOF'` (percorso assoluto calcolato a runtime).
5. **Iniezione e monitoraggio** — se la sessione è occupata (`busy`) il bot avvisa una volta `⏳ Sessione occupata: invio appena finisce il turno in corso` e attende che torni `idle`. Poi inietta con bracketed paste (`load-buffer` → `paste-buffer -p`), aspetta una pausa scalata sulla lunghezza (0.5–2 s) e manda `Enter`; subito prima di `Enter` campiona `injected_at_ms` e `pre_status_updated_at_ms`. Dopo l'iniezione `pending.json` viene rimosso e la carta audio cancellata. Durante il turno controlla ogni `TG_LLM_WATCH_INTERVAL_SEC`:
   - **fine turno** (`idle` dopo l'iniezione, due controlli consecutivi): se `reply` è stato chiamato torna in ascolto; altrimenti invia le ultime ~15 righe utili del pannello (`capture-pane -p -J`, separatori rimossi) con `⚠️ Turno concluso senza reply…`;
   - **attesa non partita**: se entro 20 s la sessione non è mai passata a `busy` e lo stato non è cambiato → `❌ Il pannello non ha registrato il messaggio` e torna in ascolto;
   - **input/permessi** (mentre `busy`): un solo `⏸ Claude attende input nel pannello %N:` con le ultime righe, se `@claude_waiting` scatta 0→1 dopo l'iniezione, oppure l'hook `Notification` è recente, oppure l'euristica trova un prompt nelle ultime ~10 righe utili;
   - **timeout**: oltre `TG_LLM_TASK_TIMEOUT_SEC` un solo avviso `⏱ Turno in corso da oltre N s…`; si continua a monitorare fino a `idle`;
   - **pannello/sessione spariti**: prima dell'iniezione `❌ Pannello/sessione non trovata` ed esce (il batch resta in `pending.json` per il riavvio); durante il turno `❌ Pannello/sessione chiusa durante il turno` ed esce.
6. **Ripresa** — tornato `idle`, riprende il long polling: i messaggi arrivati durante il turno sono rimasti in coda su Telegram (l'offset non è stato confermato con una `getUpdates` successiva).

## Stato locale (XDG)

| Percorso | Contenuto |
| :--- | :--- |
| `$XDG_STATE_HOME/telegram-llm/state.json` | `status` (`idle`/`busy`), `pane`, `replied`, `needs_input`, `busy_notified`, `timeout_notified`, `waiting_seen`, `batch_started_at_ms`, `injected_at_ms`, `pre_status_updated_at_ms`, `hook_*`, `last_reply_at_ms` (tutti i tempi in ms) |
| `$XDG_STATE_HOME/telegram-llm/offset.txt` | Watermark Telegram: tutti gli update precedenti sono in `pending.json` o già gestiti |
| `$XDG_STATE_HOME/telegram-llm/pending.json` | Batch in attesa (testi, vocali con `file_id`/`audio_path`/`transcript`): sopravvive a crash e riavvii |
| `$XDG_STATE_HOME/telegram-llm/state.lock`, `bot.lock` | Lock `flock`: scritture concorrenti di `state.json` e istanza unica del bot |
| `$XDG_CACHE_HOME/telegram-llm/pending-audio/` | File `.ogg` dei vocali in lavorazione (0600, rimossi a fine batch) |

Directory 0700, file di stato 0600, scritture atomiche (`mkstemp` + `fchmod` + `fsync` + `os.replace`).

## Sicurezza

- Autenticazione solo su `TG_LLM_ALLOWED_USER_ID` numerico (in gruppo anche `chat.id == TG_LLM_CHAT_ID`). Il long polling non richiede IP pubblico, port forwarding né tunnel.
- Il token non viene mai stampato né incluso nei messaggi d'errore: gli errori della Bot API sono sanificati (anche la parte segreta del token viene sostituita) e rilanciati senza catena.
- Lo stato e i vocali scaricati sono in directory private (0700/0600). La cronologia dei messaggi resta su Telegram: non usare il bot per segreti.

## Limiti noti (v1)

- **Un `reply` intermedio disattiva l'anti-silenzio**: se Claude manda un aggiornamento ("sto compilando…") e poi finisce senza risposta finale, `replied` è già `true` e il fallback con le righe del pannello non parte.
- **`TG_LLM_BOT_TOKEN` nell'ambiente di Claude Code** è leggibile da qualunque comando eseguito dalla sessione; in v2 potrebbe stare in un file 0600 sotto XDG letto solo dalla CLI.
- `~/.claude/sessions/*.json` è uno schema interno di Claude Code (qui verificato su 2.1.352): il bridge lo valida (`status`, `tmux`, `statusUpdatedAt` in ms, `pid`) ed esce con un errore esplicito se cambia.
- La Telegram Bot API non notifica quando si sta registrando un vocale: si compensa col debounce (finestra più ampia se i vocali sono lunghi).
- Un solo turno alla volta: messaggi inviati durante il turno restano su Telegram (di norma fino a ~24 h) e vengono ripresi dopo la fine del turno. Nessun `/stop` o `/screen` in v1.
- Un crash durante il debounce non perde nulla (il lotto è già in `pending.json`); la cancellazione di `pending.json` avviene solo dopo l'iniezione riuscita.
- Senza `mlx_whisper`/`ffmpeg` i vocali falliscono con avviso; i testi funzionano.

## Idee v2

- Comandi rapidi durante il turno (`/stop` → `Escape`/`Ctrl+C`, `/screen` → ultime righe), `/hold` e `/go` per registrare più vocali senza debounce.
- Output lunghi come file `.txt`/`.md` o pulsante "Mostra tutto"; conferma della trascrizione con Invia/Annulla.
- Coda locale e multi-pannello selezionabile da chat; token in file 0600 XDG.
