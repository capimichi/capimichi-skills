# plannotator — revisione di piani e diff nel browser

Plannotator apre un documento o un diff in una UI web locale: l'utente lo legge, lo
annota, approva o chiede modifiche, e il feedback torna alla conversazione. Qui
serve a due scopi, sempre **su richiesta esplicita**: rivedere il piano corrente e
rivedere le modifiche ai file. Niente script: si usa il binario nativo
`plannotator`, già in `PATH`.

Non installare il plugin Claude Code di Plannotator e non aggiungere hook: quelli
aprono la revisione a **ogni** uscita dal plan mode, mentre qui la revisione parte
solo quando l'utente la chiede.

## Quando usarla

Trigger per i piani: "rivedere / esaminare / controllare questo piano su
plannotator", "plan review", "voglio vedere il piano in plannotator", "annotami il
piano".

Trigger per i diff: "rivedere le modifiche / il diff", "code review", "guardare i
cambiamenti prima del commit", "revisione della PR".

Non usarla per annotare documenti generici o pagine web: per quelli c'è
`plannotator annotate <file>`.

## Individuare il file del piano

Il piano della sessione è un Markdown in `~/.claude/plans/<slug>.md`; il path esatto
arriva dal contesto della sessione. Se non è noto, chiederlo all'utente: non
indovinare l'ultimo file modificato.

## Comando

```bash
plannotator annotate <file-piano> --gate --json
```

- `--gate` aggiunge il pulsante **Approve** (decisione esplicita).
- `--json` restituisce un record con `decision` e, se c'è, `feedback`.
- Il file deve essere `.md` e non superare 2 MB.

### Se la sessione è in plan mode

In plan mode non si possono eseguire comandi che aprono il browser. Fornire
all'utente la riga pronta, con il prefisso `!` che la esegue nella sessione:

```
! plannotator annotate ~/.claude/plans/<slug>.md --gate
```

Il feedback compare in chat e il piano si corregge restando in plan mode.

### Fuori dal plan mode

Eseguire con timeout lungo o in background (fino a 2 ore): il processo **blocca**
fino alla decisione, che può richiedere minuti. Non interromperlo: una sessione
terminata senza decisione equivale a nessun feedback. Se una sessione viene
interrotta, rilanciare lo stesso comando: le bozze di annotazione vengono
ripristinate.

## Interpretare l'output

Con `--json`:

| `decision` | Significato | Azione |
| --- | --- | --- |
| `approved` | approvato | nessuna modifica; se c'è `feedback` sono note di indirizzo, non richieste di modifica |
| `annotated` | l'utente ha annotato | applicare `feedback` a piano o diff e riproporlo |
| `dismissed` (o output vuoto) | sessione chiusa senza decisione | nessuna azione |

Senza `--json` l'output è testuale: `The user approved.`, un messaggio
"Approved with Notes", il testo delle annotazioni, oppure vuoto.

Con `review --json` il record è `{decision, message}`: `message` contiene lo stesso
testo che stamperebbe la modalità plaintext (LGTM, feedback, chiusura).

## Revisione di un diff (modifiche ai file)

Serve un repo git (o GitButler, o un URL di PR/MR, o un file di diff). La UI mostra
le variazioni riga per riga; la decisione torna come per i piani.

| Obiettivo | Comando (dalla cartella del repo) |
| --- | --- |
| modifiche locali rispetto al base | `plannotator review --gate --json` |
| solo ciò che non è committato | `plannotator review --diff-type uncommitted --gate --json` |
| solo lo staging | `plannotator review --diff-type staged --gate --json` |
| branch contro un riferimento | `plannotator review --base origin/main --gate --json` |
| ultimo commit | `plannotator review --diff-type last-commit --gate --json` |
| PR/MR (GitHub, GitLab, Bitbucket, Forgejo/Gitea) | `plannotator review <URL> --gate --json` |
| diff statico | `plannotator review --patch-file <file.diff> --gate --json` |

- `--diff-type` accetta `since-base`, `local-vs-remote`, `uncommitted`, `staged`,
  `unstaged`, `last-commit`, `branch`, `merge-base`, `all`.
- Senza modifiche nel range scelto la sessione non parte: indicare `--diff-type` o
  `--base` corretti invece di tentare a caso.
- Per una PR, `--local` (default) prepara un checkout locale per accedere ai file;
  `--no-local` resta sul solo diff.
- Blocco, timeout e gestione dell'uscita sono identici ai piani: in plan mode si
  fornisce la riga con `!`, fuori dal plan mode si esegue in background con timeout
  lungo.
- Per un file non versionato o un documento qualsiasi: `plannotator annotate <file>`
  (mostra il contenuto, non la variazione).

## Comandi di contorno (solo se richiesti)

| Comando | Uso |
| --- | --- |
| `plannotator sessions` | elenca le sessioni vive e le riapre (`--open <n>`) |
| `plannotator archive` | archivio delle decisioni passate |
| `plannotator annotate <file.md> --gate --json` | stesso flusso su un altro Markdown |

Mai lanciare `plannotator` senza sottocomando: è l'entry point degli hook e si
aspetta JSON su stdin.

## Variabili d'ambiente (tutte opzionali)

| Variabile | Effetto | Default |
| --- | --- | --- |
| `PLANNOTATOR_PORT` | porta fissa del server locale | casuale (`19432` in remoto) |
| `PLANNOTATOR_BROWSER` | browser da usare; `none` stampa solo l'URL | browser di sistema |
| `PLANNOTATOR_DATA_DIR` | sposta la data dir | risolta da `plannotator data-dir` (`~/.plannotator`, fallback XDG) |
| `PLANNOTATOR_REMOTE` | modalità remota (SSH) | rilevata da SSH |

## Note

- Sessioni e archivio stanno nella data dir risolta da `plannotator data-dir`:
  default `~/.plannotator`; se quella cartella non esiste e `$XDG_DATA_HOME` è
  impostata a un path assoluto, vale `$XDG_DATA_HOME/plannotator` (il default
  implicito `~/.local/share` non viene applicato).
- Aggiornamento: release GitHub `backnotprop/plannotator` (verificare lo sha256
  dell'asset `plannotator-darwin-arm64`); rimozione con `plannotator uninstall`.
