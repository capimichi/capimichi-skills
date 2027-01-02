#!/usr/bin/env python3
"""Bridge Telegram ↔ Claude Code via tmux: polling, debounce, iniezione, monitoraggio."""

import os
import re
import shlex
import sys
import time
from pathlib import Path

import client
import config
import paths
import session
import stt
import tmux
from client import TelegramError
from stt import SttError
from tmux import TmuxError

CLI_PATH = Path(__file__).resolve().parent / "cli.py"
HEREDOC = "TG_REPLY_EOF"
NOT_STARTED_MS = 20_000
DEBOUNCE_POLL_SLEEP = 0.5
TAIL_LINES = 15
TAIL_CHARS = 3000
INPUT_TAIL_LINES = 10
NOTIFY_TYPES = {"permission_prompt", "idle_prompt", "agent_needs_input"}
MEDIA_KEYS = (
    "photo",
    "document",
    "audio",
    "video",
    "video_note",
    "sticker",
    "animation",
    "location",
    "contact",
    "poll",
    "venue",
    "dice",
    "game",
    "invoice",
    "story",
    "successful_payment",
    "giveaway",
    "giveaway_winners",
    "paid_media",
    "shared",
)
INPUT_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"do you want to",
        r"yes, and don't ask again",
        r"enter to select",
        r"esc to cancel",
        r"\[y/n\]",
        r"\(y/n\)",
        r"waiting for your",
        r"❯\s*1\.",
    )
]


class BridgeError(RuntimeError):
    """Errore di avvio del bridge (configurazione, pannello, sessione)."""


class BridgeStop(RuntimeError):
    """Uscita ordinata dal loop (pannello/sessione sparita)."""


def _is_separator(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return True
    return all(ch in "─━═—–-_│┃|╭╮╰╯┌┐└┘├┤┬┴┼═║╔╗╚╝ " for ch in stripped)


def useful_lines(text: str) -> list[str]:
    """Righe non vuote e non separatori, senza spazi finali."""
    return [line.rstrip() for line in text.splitlines() if not _is_separator(line)]


def detect_input_prompt(screen: str) -> bool:
    """Euristica: gli ultimi ~10 righe utili contengono un prompt di input/permesso."""
    tail = "\n".join(useful_lines(screen)[-INPUT_TAIL_LINES:])
    return any(pattern.search(tail) for pattern in INPUT_PATTERNS)


def tail_text(screen: str) -> str:
    """Ultime righe utili del pannello, con tetto di caratteri."""
    lines = useful_lines(screen)[-TAIL_LINES:]
    text = "\n".join(lines)
    if len(text) > TAIL_CHARS:
        text = "…" + text[-(TAIL_CHARS - 1) :]
    return text


def reply_instruction(pane: str) -> str:
    """Istruzione per Claude con il comando reply in heredoc quotato."""
    script = shlex.quote(str(CLI_PATH))
    return (
        f"Lavora in questo terminale (pannello {pane}). Rispondi in chat in 3–4 righe al massimo, "
        "senza blocchi di codice, usando esattamente questo comando:\n"
        f"python3 {script} reply - <<'{HEREDOC}'\n"
        "<testo della risposta>\n"
        f"{HEREDOC}\n"
        "Se ti serve una conferma o una scelta, chiedila con lo stesso comando e fermati: "
        "la risposta arriverà come nuovo messaggio."
    )


def build_prompt(pane: str, parts: list[str]) -> str:
    """Testo da iniettare nel pannello: prefisso, messaggi e istruzione finale."""
    body = "\n\n".join(parts)
    return (
        f"[Messaggio dal telefono via Telegram — pannello {pane}]\n\n"
        f"{body}\n\n"
        f"{reply_instruction(pane)}"
    )


class Bridge:
    """Stato e logica del bridge. Le dipendenze sono iniettabili per i test."""

    def __init__(
        self,
        cfg: config.Config,
        pane: str | None = None,
        *,
        api=client,
        tmux_mod=tmux,
        stt_mod=stt,
        find_session=session.find_for_pane,
        clock=time.monotonic,
        sleep=time.sleep,
        now=paths.now_ms,
    ) -> None:
        self.cfg = cfg
        self.pane = pane
        self.api = api
        self.tmux = tmux_mod
        self.stt = stt_mod
        self.find_session = find_session
        self.clock = clock
        self.sleep = sleep
        self.now = now
        self._backoff_sec = 1.0

    # ---- avvio -----------------------------------------------------------

    def resolve_pane(self) -> str:
        if self.pane:
            return config.validate_pane(self.pane)
        if self.cfg.target_pane:
            return config.validate_pane(self.cfg.target_pane)
        own = os.environ.get("TMUX_PANE")
        panes = [p for p in self.tmux.list_panes() if p["pane_id"] != own]
        if not panes:
            raise BridgeError("Nessun pannello tmux disponibile per il wizard.")
        print("Pannelli tmux disponibili:")
        for index, pane in enumerate(panes, 1):
            mark = (
                f" [Claude: {pane['claude_session'][:8]}]"
                if pane.get("claude_session")
                else ""
            )
            print(
                f"  {index}) {pane['pane_id']}  {pane['target']}  {pane['command']}{mark}"
            )
        try:
            raw = input("Numero o ID pannello bersaglio (es. %3): ").strip()
        except EOFError:
            raise BridgeError("Wizard interrotto: nessun pannello scelto.") from None
        if not raw:
            raise BridgeError("Wizard interrotto: nessun pannello scelto.")
        if raw.isdigit() and 1 <= int(raw) <= len(panes):
            raw = panes[int(raw) - 1]["pane_id"]
        return config.validate_pane(raw)

    def startup(self) -> None:
        self.pane = self.resolve_pane()
        if self.pane == os.environ.get("TMUX_PANE"):
            raise BridgeError(
                f"Il pannello bersaglio {self.pane} è quello del bot stesso: usa --pane <altro>."
            )
        if not self.tmux.pane_exists(self.pane):
            raise BridgeError(f"Pannello tmux {self.pane} non trovato.")
        sess = self.find_session(self.pane)
        if sess is None:
            raise BridgeError(
                f"Nessuna sessione Claude Code trovata nel pannello {self.pane}: "
                "avvia Claude Code nel pannello o scegli un altro --pane."
            )
        ts = self.now()
        paths.update_state(
            lambda s: s.update(
                {"status": "idle", "pane": self.pane, "updated_at_ms": ts}
            )
        )

    # ---- utilità ---------------------------------------------------------

    def notify(self, text: str) -> None:
        try:
            self.api.send_message(self.cfg.chat_id, text)
        except TelegramError as exc:
            print(f"(avviso Telegram non inviato: {exc})", file=sys.stderr)

    def _visible_tail(self) -> str:
        try:
            return tail_text(self.tmux.capture(self.pane, 40))
        except TmuxError:
            return ""

    def _fallback_tail(self) -> None:
        """Iniezione fallita ma pannello ancora presente: avvisa con l'ultimo schermo."""
        paths.clear_pending()
        paths.update_state(
            lambda s: s.update({"status": "idle", "updated_at_ms": self.now()})
        )
        tail = self._visible_tail()
        self.notify(f"❌ Invio nel pannello {self.pane} fallito. Ultime righe:\n{tail}")

    def classify(self, update: dict) -> tuple[str, object]:
        """Classifica un update: ('valid', item) | ('notify', testo) | ('skip', motivo)."""
        message = update.get("message") if isinstance(update, dict) else None
        if not isinstance(message, dict):
            return "skip", "non-messaggio"
        sender = message.get("from")
        chat = message.get("chat")
        from_id = sender.get("id") if isinstance(sender, dict) else None
        chat_id = chat.get("id") if isinstance(chat, dict) else None
        if not isinstance(from_id, int) or not isinstance(chat_id, int):
            return "skip", "servizio"
        if from_id != self.cfg.allowed_user_id or chat_id != self.cfg.chat_id:
            return "skip", "non autorizzato"
        text = message.get("text")
        if isinstance(text, str):
            stripped = text.strip()
            command = stripped.split()[0].split("@")[0] if stripped else ""
            if command == "/start":
                return "notify", f"✅ Online — pannello {self.pane}"
            return "valid", {
                "update_id": update["update_id"],
                "kind": "text",
                "text": stripped,
            }
        voice = message.get("voice")
        if isinstance(voice, dict) and voice.get("file_id"):
            return "valid", {
                "update_id": update["update_id"],
                "kind": "voice",
                "file_id": voice["file_id"],
            }
        for key in MEDIA_KEYS:
            if key in message:
                return "notify", f"⚠️ Tipo non supportato: {key} — manda testo o vocale"
        return "skip", "tipo sconosciuto"

    # ---- ascolto e debounce ---------------------------------------------

    def ingest(self, updates: list, batch: dict) -> None:
        """Processa una pagina di update aggiornando pending.json e offset.txt."""
        for update in updates:
            if not isinstance(update, dict):
                continue
            uid = update.get("update_id")
            if not isinstance(uid, int) or uid <= batch["cursor"]:
                continue
            batch["cursor"] = uid
            kind, payload = self.classify(update)
            if kind == "valid":
                if batch["pending"] is None:
                    batch["pending"] = {
                        "cursor": uid,
                        "created_at_ms": self.now(),
                        "items": [],
                    }
                items = batch["pending"]["items"]
                if not any(item.get("update_id") == uid for item in items):
                    items.append(payload)
                batch["pending"]["cursor"] = uid
                paths.save_pending(batch["pending"])
                paths.write_offset(uid + 1)
                if batch["first_valid_ms"] is None:
                    batch["first_valid_ms"] = self.now()
                batch["last_valid_ms"] = self.now()
            elif kind == "notify":
                # gli eventuali validi precedenti sono già persistiti in pending.json
                self.notify(str(payload))
                paths.write_offset(uid + 1)
            else:
                paths.write_offset(uid + 1)

    def debounce(self, batch: dict) -> None:
        """Attende silenzio (o tetto massimo) raccogliendo altri update."""
        while True:
            now = self.now()
            if (
                now - batch["last_valid_ms"] >= self.cfg.debounce_ms
                or now - batch["first_valid_ms"] >= self.cfg.max_debounce_ms
            ):
                return
            remaining = min(
                self.cfg.debounce_ms - (now - batch["last_valid_ms"]),
                self.cfg.max_debounce_ms - (now - batch["first_valid_ms"]),
            )
            # attende al più DEBOUNCE_POLL_SLEEP senza superare le scadenze di silenzio/tetto
            wait_s = max(0.0, min(DEBOUNCE_POLL_SLEEP, max(remaining, 0) / 1000.0))
            if wait_s > 0:
                self.sleep(wait_s)
            updates = self.api.get_updates(batch["cursor"] + 1, 0)
            if updates:
                self.ingest(updates, batch)

    # ---- elaborazione batch ----------------------------------------------

    def _transcribe_voices(self, pending: dict) -> None:
        for item in pending["items"]:
            if item.get("kind") != "voice" or item.get("failed"):
                continue
            if item.get("transcript"):
                continue
            try:
                audio_path = item.get("audio_path")
                if not audio_path or not Path(audio_path).is_file():
                    remote = self.api.get_file(item["file_id"])
                    destination = paths.audio_dir() / f"{item['update_id']}.ogg"
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    self.api.download_file(remote, destination)
                    item["audio_path"] = str(destination)
                    audio_path = str(destination)
                    paths.save_pending(pending)
                transcript = self.stt.transcribe(
                    Path(audio_path),
                    model=self.cfg.whisper_model,
                    language=self.cfg.whisper_language,
                    prompt=self.cfg.whisper_prompt,
                    timeout=self.cfg.stt_timeout_sec,
                )
                if not transcript:
                    raise SttError("nessun parlato riconosciuto")
                item["transcript"] = transcript
            except (TelegramError, SttError) as exc:
                item["failed"] = True
                item["error"] = str(exc)[:200]
                self.notify(f"❗ Trascrizione non riuscita: {str(exc)[:200]}")
            paths.save_pending(pending)

    def _usable_parts(self, pending: dict) -> list[str]:
        parts: list[str] = []
        for item in pending["items"]:
            if item.get("failed"):
                continue
            if item.get("kind") == "text" and str(item.get("text") or "").strip():
                parts.append(str(item["text"]).strip())
            elif item.get("kind") == "voice" and item.get("transcript"):
                parts.append(f"[vocale] {item['transcript']}")
        return parts

    def process_batch(self, pending: dict) -> None:
        """Trascrive, inietta e monitora un batch fino alla fine del turno."""
        self._transcribe_voices(pending)
        parts = self._usable_parts(pending)
        if not parts:
            paths.clear_pending()
            return
        prompt = build_prompt(self.pane, parts)

        # 1. attesa che il pannello sia libero e la sessione presente
        busy_notified = False
        while True:
            if not self.tmux.pane_exists(self.pane):
                self.notify(
                    f"❌ Pannello {self.pane} non trovato: riavvia il bot con --pane"
                )
                raise BridgeStop(
                    f"pannello {self.pane} non trovato prima dell'iniezione"
                )
            sess = self.find_session(self.pane)
            if sess is None:
                self.notify(
                    f"❌ Pannello {self.pane}/sessione Claude non trovata: riavvia il bot con --pane"
                )
                raise BridgeStop(f"sessione Claude non trovata per {self.pane}")
            if not session.is_busy(sess):
                break
            if not busy_notified:
                self.notify(
                    "⏳ Sessione occupata: invio appena finisce il turno in corso"
                )
                paths.update_state(lambda s: s.update({"busy_notified": True}))
                busy_notified = True
            self.sleep(self.cfg.watch_interval_sec)

        # 2. iniezione
        waiting_at_inject = self.tmux.claude_waiting(self.pane)
        ts = self.now()
        paths.update_state(
            lambda s: s.update(
                {
                    "status": "busy",
                    "pane": self.pane,
                    "replied": False,
                    "needs_input": False,
                    "timeout_notified": False,
                    "busy_notified": busy_notified,
                    "waiting_seen": waiting_at_inject,
                    "batch_started_at_ms": ts,
                    "injected_at_ms": None,
                    "pre_status_updated_at_ms": session.status_updated_at_ms(sess),
                    "updated_at_ms": ts,
                }
            )
        )
        start_ms = ts

        def on_before_enter() -> None:
            moment = self.now()
            current = self.find_session(self.pane)
            pre = session.status_updated_at_ms(current)
            paths.update_state(
                lambda s: s.update(
                    {
                        "injected_at_ms": moment,
                        "pre_status_updated_at_ms": (
                            pre
                            if pre is not None
                            else s.get("pre_status_updated_at_ms")
                        ),
                        "updated_at_ms": moment,
                    }
                )
            )

        try:
            self.tmux.inject(self.pane, prompt, on_before_enter)
        except TmuxError as exc:
            if not self.tmux.pane_exists(self.pane):
                # departed pannello: il batch resta in pending.json per il riavvio
                paths.update_state(
                    lambda s: s.update({"status": "idle", "updated_at_ms": self.now()})
                )
                self.notify(
                    f"❌ Pannello {self.pane} non trovato: riavvia il bot con --pane"
                )
                raise BridgeStop(str(exc)) from None
            self._fallback_tail()
            return
        paths.clear_pending()

        # 3. monitoraggio
        self._monitor(start_ms)

    def _monitor(self, start_ms: int) -> None:
        saw_busy = False
        idle_streak = 0
        notified_input = False
        timeout_notified = False
        waiting_prev = bool(self.tmux.claude_waiting(self.pane))
        # se era già acceso all'iniezione (stantio) si ignora finché non torna spento
        waiting_stale = waiting_prev
        while True:
            self.sleep(self.cfg.watch_interval_sec)
            if not self.tmux.pane_exists(self.pane):
                self.notify(
                    f"❌ Pannello/sessione chiusa durante il turno (pannello {self.pane})"
                )
                raise BridgeStop(f"pannello {self.pane} chiuso durante il turno")
            sess = self.find_session(self.pane)
            if sess is None:
                self.notify(
                    f"❌ Pannello/sessione chiusa durante il turno (pannello {self.pane})"
                )
                raise BridgeStop(
                    f"sessione Claude chiusa durante il turno ({self.pane})"
                )
            state = paths.load_state()
            now = self.now()
            injected_ms = state.get("injected_at_ms") or start_ms
            pre_ms = state.get("pre_status_updated_at_ms")
            updated = session.status_updated_at_ms(sess)
            busy = session.is_busy(sess)
            if busy:
                saw_busy = True
            hook_stop = (
                state.get("hook_pane") == self.pane
                and isinstance(state.get("hook_stop_at_ms"), int)
                and state["hook_stop_at_ms"] >= injected_ms
            )
            transition = updated is not None and pre_ms is not None and updated > pre_ms
            started = saw_busy or transition or hook_stop

            if session.is_idle(sess) and started:
                idle_streak += 1
                if idle_streak >= 2:
                    if not paths.load_state().get("replied"):
                        tail = self._visible_tail()
                        self.notify(
                            f"⚠️ Turno concluso senza reply. Ultime righe del pannello {self.pane}:\n{tail}"
                        )
                    paths.update_state(
                        lambda s: s.update(
                            {"status": "idle", "updated_at_ms": self.now()}
                        )
                    )
                    return
            else:
                idle_streak = 0

            if not started and now - start_ms >= NOT_STARTED_MS:
                self.notify(
                    f"❌ Il pannello {self.pane} non ha registrato il messaggio "
                    f"(nessun cambiamento di stato entro {NOT_STARTED_MS // 1000} s)."
                )
                paths.update_state(
                    lambda s: s.update({"status": "idle", "updated_at_ms": self.now()})
                )
                return

            if busy and not notified_input:
                waiting_now = self.tmux.claude_waiting(self.pane)
                if waiting_stale:
                    if not waiting_now:
                        waiting_stale = False
                        waiting_prev = False
                    waiting_rise = False
                else:
                    waiting_rise = waiting_now and not waiting_prev
                    waiting_prev = waiting_now
                hook_notify = (
                    state.get("hook_pane") == self.pane
                    and state.get("hook_notify_type") in NOTIFY_TYPES
                    and isinstance(state.get("hook_notify_at_ms"), int)
                    and state["hook_notify_at_ms"] >= injected_ms
                )
                heuristic = False
                if not (waiting_rise or hook_notify):
                    try:
                        heuristic = detect_input_prompt(
                            self.tmux.capture(self.pane, 30)
                        )
                    except TmuxError:
                        heuristic = False
                if waiting_rise or hook_notify or heuristic:
                    notified_input = True
                    paths.update_state(
                        lambda s: s.update(
                            {"needs_input": True, "updated_at_ms": self.now()}
                        )
                    )
                    tail = "\n".join(
                        useful_lines(self._visible_tail())[-INPUT_TAIL_LINES:]
                    )
                    self.notify(
                        f"⏸ Claude attende input nel pannello {self.pane}:\n{tail}"
                    )
            elif busy:
                waiting_now = self.tmux.claude_waiting(self.pane)
                if waiting_stale and not waiting_now:
                    waiting_stale = False
                    waiting_prev = False
                elif not waiting_stale:
                    waiting_prev = waiting_now

            if not timeout_notified and now - start_ms > self.cfg.task_timeout_ms:
                timeout_notified = True
                paths.update_state(
                    lambda s: s.update(
                        {"timeout_notified": True, "updated_at_ms": self.now()}
                    )
                )
                seconds = int(self.cfg.task_timeout_ms // 1000)
                self.notify(
                    f"⏱ Turno in corso da oltre {seconds} s: controlla al computer "
                    f"(pannello {self.pane})."
                )

    # ---- loop principale -------------------------------------------------

    def run(self) -> None:
        self.startup()
        pending = paths.load_pending()
        if pending and pending.get("items"):
            self.process_batch(pending)
        offset = paths.read_offset()
        if offset is None:
            last = self.api.get_updates(-1, 0)
            new_offset = 0
            if last:
                ids = [
                    u.get("update_id")
                    for u in last
                    if isinstance(u.get("update_id"), int)
                ]
                if ids:
                    new_offset = max(ids) + 1
            paths.write_offset(new_offset)
            offset = new_offset
        while True:
            try:
                updates = self.api.get_updates(offset, self.cfg.poll_timeout_sec)
            except TelegramError as exc:
                if not exc.transient:
                    raise
                print(
                    f"⚠️ {exc} — nuovo tentativo tra {self._backoff_sec:g} s",
                    file=sys.stderr,
                )
                self.sleep(self._backoff_sec)
                self._backoff_sec = min(5.0, self._backoff_sec * 2)
                continue
            self._backoff_sec = 1.0
            if not updates:
                continue
            batch = {
                "pending": None,
                "cursor": offset - 1,
                "first_valid_ms": None,
                "last_valid_ms": None,
            }
            self.ingest(updates, batch)
            if batch["pending"] is not None:
                self.debounce(batch)
                self.process_batch(batch["pending"])
            offset = paths.read_offset()
            if offset is None:
                offset = batch["cursor"] + 1


def run(pane: str | None = None) -> None:
    """Punto d'ingresso del comando `bot`: acquisisce il lock e avvia il bridge."""
    cfg = config.load_config()
    lock = paths.acquire_bot_lock()
    if lock is None:
        raise BridgeError(
            "Un'altra istanza del bot è già in esecuzione (bot.lock): stato lasciato invariato."
        )
    try:
        Bridge(cfg, pane).run()
    finally:
        try:
            paths.update_state(
                lambda s: s.update({"status": "idle", "updated_at_ms": paths.now_ms()})
            )
        finally:
            lock.release()
