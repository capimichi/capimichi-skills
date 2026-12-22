# mail — posta con notmuch e himalaya

Gestione delle email con gli strumenti nativi già installati. Niente script: si
usano direttamente `notmuch`, `himalaya`, `mbsync` e `sync-mail`.

| Strumento | Ruolo |
| --- | --- |
| `notmuch` | indice locale delle Maildir: ricerca full-text, thread, lettura, tag |
| `himalaya` | client IMAP/SMTP: caselle reali sul server, UID IMAP, invio e risposta |
| `mbsync` | sincronizza le Maildir locali con IMAP e alimenta notmuch |
| `sync-mail` | wrapper di `mbsync` + `notmuch new` + tag `spam`/`trash`, con lock e log |

Le stesse caselle esistono in entrambi i sistemi, ma notmuch lavora su una copia
locale mentre himalaya parla direttamente col server. Un messaggio nuovo non è
visibile a notmuch finché non si sincronizza.

## Regola: sincronizza prima di cercare o leggere

Prima di ogni ricerca o lettura con notmuch, aggiorna caselle e indice:

```bash
sync-mail all
```

Equivale a `mbsync -a && notmuch new`, più i tag `spam`/`trash`. Se `sync-mail` non
c'è:

```bash
mbsync -a && notmuch new
notmuch tag +spam -unread -- 'folder:/Spam/ or folder:/Junk/ or folder:/Bulk/'
notmuch tag +trash -unread -- 'folder:/Trash/ or folder:/Deleted/ or folder:/Cestino/'
```

- Una sola casella: `sync-mail info@michelecapicchioni.com` (oppure
  `mbsync info@michelecapicchioni.com && notmuch new`).
- Non serve ripeterlo se il sync è appena stato fatto; altrimenti non cercare mai
  su un indice non aggiornato.
- Se il sync fallisce (rete, server), dillo: un risultato vuoto non significa
  "nessuna email", significa solo che l'indice non ha visto nulla.
- Il sync può durare minuti con tutte le caselle; limitarlo a una casella quando
  la domanda riguarda solo quella.

## Caselle

Le Maildir locali stanno in `~/.local/share/mail/<indirizzo>`. Gli account
himalaya hanno lo stesso nome (l'indirizzo email).

```bash
# Caselle note ai due sistemi
ls ~/.local/share/mail
himalaya account list

# Cartelle locali e caselle IMAP di una casella
mbsync -l info@michelecapicchioni.com
himalaya mailbox list -a info@michelecapicchioni.com --json
```

L'account predefinito di himalaya è `capimichi@gmail.com`, ma le risposte vanno
inviate dalla casella del messaggio: non affidarti al default, ricavala dal
percorso del file o passala con `-a`.

I nomi delle cartelle possono differire: per `info@michelecapicchioni.com` la
locale `Sent` corrisponde alla remota `INBOX.Sent`; per Gmail valgono le alias
configurate (`[Gmail]/Posta inviata`, `[Gmail]/Bozze`, ecc.). Per Gmail la casella
predefinita si chiama `Inbox`, non `INBOX`.

## Cercare con notmuch

```bash
notmuch search --format=json --output=summary --limit 20 '<query>'
```

La query è quella di notmuch:

| Prefisso | Significato |
| --- | --- |
| `from:` `to:` `subject:` `body:` | campi del messaggio |
| `attachment:` `mimetype:` | allegati e tipo MIME |
| `tag:` `id:` `thread:` | tag notmuch, Message-ID, thread |
| `folder:` `path:` | cartella Maildir (regex, es. `folder:/Sent/`) e percorso |
| `date:` `after:` `before:` | data, con `AAAA-MM-GG` |

Si combinano con `and`, `or`, `not` e parentesi; `*` corrisponde a tutto. I
messaggi con tag `spam` e `deleted` sono esclusi dalla configurazione di notmuch:
per vederli va nominato il tag nella query. `*` non si può combinare con `and`:
quando serve un filtro, ometti `*` (es. `tag:unread and from:valentina`).

Esempi:

```bash
notmuch search --format=json --output=summary --limit 10 'from:valentina'
notmuch search --format=json --output=summary --limit 10 'subject:fattura and after:2026-11-01'
notmuch search --format=json --output=summary --limit 10 'tag:unread and path:/info@michelecapicchioni.com/'
notmuch search --format=json --output=summary --limit 10 'attachment:pdf'
```

Ogni risultato è un thread con `thread`, `date_relative`, `authors`, `subject`,
`matched`, `total`, `tags` e `query`: il primo elemento di `query` contiene gli
`id:` dei messaggi che hanno corrisposto alla ricerca (separati da spazio). Per i
soli Message-ID usa `--output=messages`, per i percorsi dei file `--output=files`.

## Leggere con notmuch

```bash
# Un messaggio: header + corpo testuale
notmuch show --format=text --body=true 'id:CC05B199990B4A8E87ED2859BA5B940B@iss.local'

# Forma strutturata, utile per estrarre campi e allegati
notmuch show --format=json --entire-thread=false 'id:<message-id>'

# Intera conversazione
notmuch show --format=json --entire-thread=true 'thread:000000000000cbc1'

# Messaggio originale RFC 5322
notmuch show --format=raw 'id:<message-id>'
```

- `--format=text` non decodifica le parti HTML: le segnala come `Non-text part`.
  Se il corpo è vuoto o solo HTML usa `--format=raw` e leggi il messaggio grezzo,
  oppure leggilo dal server con himalaya (sotto).
- `--format=json` contiene `headers`, `tags`, `filename`, e `body`: le parti
  `text/plain` hanno il campo `content`, quelle HTML no.
- Le parti con `filename` sono allegati; il percorso del file indica casella e
  cartella: `~/.local/share/mail/<account>/<cartella>/cur/...`.
- Leggere non sposta e non cancella nulla. Per segnare come letto:
  `notmuch tag -unread -- 'id:<message-id>'` (il flag arriva al server al sync
  successivo).

### Leggere direttamente dal server

Quando l'indice è indietro, il messaggio è solo HTML o serve il contenuto esatto
del server, usa himalaya (non serve il sync):

```bash
himalaya envelope list -a info@michelecapicchioni.com -m INBOX -s 10
himalaya envelope search -a info@michelecapicchioni.com -m INBOX after 2026-12-01
himalaya message read <uid> -a info@michelecapicchioni.com -m INBOX
himalaya message read <uid> -a info@michelecapicchioni.com -m INBOX --raw
```

La query di `himalaya envelope search` è diversa da quella di notmuch: condizioni
`date`, `after`, `before`, `from`, `to`, `subject`, `body`, `flag`, combinate con
`and`, `or`, `not`.

## Rispondere con himalaya

La risposta è un'azione verso l'esterno: **non inviare senza una conferma esplicita
dell'utente**. Prima mostra l'anteprima.

### 1. Individua messaggio, casella e cartella

```bash
notmuch search --format=json --output=messages --limit 1 '<query>'
notmuch search --format=json --output=files --limit 1 'id:<message-id>'
```

Dal percorso ricava l'account (primo componente dopo `~/.local/share/mail/`) e la
cartella (componenti prima di `cur/`, `new/` o `tmp/`). Se il messaggio è in più
copie, scegli la casella giusta o chiedi.

### 2. Trova l'UID IMAP del messaggio originale

Gli ID di himalaya sono UID validi solo dentro una casella, non Message-ID. Cerca
nella casella IMAP corrispondente (per `INBOX` locale: `Inbox` per Gmail, `INBOX`
altrove):

```bash
himalaya envelope search --json -a info@michelecapicchioni.com -m INBOX from '<mittente>'
himalaya envelope search --json -a info@michelecapicchioni.com -m INBOX subject '<oggetto>'
```

Confronta il campo `message-id` con quello di notmuch e prendi `id` (l'UID).
Se i risultati sono troncati o il messaggio è vecchio, prova l'altro criterio
(`subject`/`from`) o la ricerca profonda, lenta:

```bash
printf 'a1 SELECT "INBOX"\r\na2 UID SEARCH HEADER Message-ID "<message-id>"\r\n' \
  | himalaya imap raw -a info@michelecapicchioni.com
```

Se la cartella locale non ha una corrispondenza ovvia sul server, elenca le
caselle con `himalaya mailbox list -a <account> --json` e scegli quella giusta
(es. `INBOX.Sent`, `[Gmail]/Posta inviata`).

### 3. Prepara l'anteprima (non invia)

```bash
himalaya message reply <uid> -a info@michelecapicchioni.com -m INBOX \
  --body 'Grazie, prendo nota.'

# Solo i campi decodificati, senza MIME
himalaya message reply --json <uid> -a info@michelecapicchioni.com -m INBOX \
  --body 'Grazie, prendo nota.'
```

Senza `--send` himalaya stampa il messaggio composto e non invia né salva nulla.
Per testi lunghi usa `--body-file <file>`.

himalaya compila `In-Reply-To`, `References`, l'oggetto `Re:`, la citazione e la
firma configurata; la destinazione usa `Reply-To` se presente, altrimenti `From`.
Con `--posting-style top|bottom|none` scegli dove sta il testo rispetto alla
citazione.

### 4. Invia solo dopo conferma

```bash
himalaya message reply <uid> -a info@michelecapicchioni.com -m INBOX \
  --body-file /tmp/risposta.txt --save 'INBOX.Sent' --send
```

- La copia va nella casella Sent: per Gmail basta l'alias configurato
  (`[Gmail]/Posta inviata`); per gli altri account indica quella corretta
  (`INBOX.Sent` per `info@michelecapicchioni.com`) oppure usa `--no-save`.
- Dopo l'invio segna il messaggio e aggiorna l'indice:
  `notmuch tag +replied -unread -- 'id:<message-id>'`, poi `sync-mail <account>`
  per indicizzare la copia salvata.

Per un messaggio nuovo (non una risposta):

```bash
himalaya message compose -a <casella> --to <destinatario> --subject '<oggetto>' \
  --body '<testo>' --send
```

## Tag e flag

`notmuch new` assegna `unread` ai nuovi messaggi; `sync-mail` assegna `spam` e
`trash`. La configurazione `maildir.synchronize_flags=true` fa corrispondere i tag
ai flag IMAP (`unread` ↔ `\Seen`, `replied` ↔ `\Answered`, `flagged` ↔
`\Flagged`): le modifiche ai tag viaggiano verso il server al sync successivo.

```bash
notmuch tag -unread -- 'from:valentina and tag:unread'
notmuch tag +flagged -- 'id:<message-id>'
notmuch tag +spam -unread -- 'folder:/Spam/ or folder:/Junk/'
```

I tag non spostano i file: archiviare significa spostare il messaggio in un'altra
cartella, non togliere un tag.

## Scaricare allegati

Con himalaya, dopo aver trovato UID e casella:

```bash
himalaya attachment list <uid> -a <casella> -m <mailbox>
himalaya attachment download <uid> -a <casella> -m <mailbox> -d ~/Downloads
```

## Note

- `notmuch` risponde solo su ciò che mbsync ha già scaricato: per le email
  recenti verifica con himalaya, che legge il server in tempo reale.
- Gli UID di himalaya valgono solo dentro una casella; non sono Message-ID.
- La ricerca e l'invio richiedono rete; la lettura di notmuch no.
- La configurazione e le credenziali restano nei file esistenti di notmuch, isync
  e himalaya: non vanno lette né stampate.
- Per un risultato vuoto o inatteso, prima controlla che il sync sia andato a buon
  fine, poi riprova con una query più larga o direttamente via himalaya.
