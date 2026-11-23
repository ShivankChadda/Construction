"""Live watch: a copy of every message to and from the bot, for the people marked `watch: true` in the roster.

Copies are collected while one incoming message (or one scheduled job) is handled, then sent as one digest,
so a watcher gets a readable "Abbas typed X → the bot sent Y to Abbas and Z to Dad" instead of a copy per
message. The same text or file sent to several people appears once with all their names. Copies are sent
straight through WhatsApp and are not recorded as bot messages, so replying to one does nothing.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from . import clock, render
from .roster import Roster
from .whatsapp import REENGAGEMENT_ERROR, WhatsApp, WhatsAppError

log = logging.getLogger(__name__)


@dataclass
class _Entry:
    kind: str  # "in" (someone wrote to the bot) or "out" (the bot wrote to someone)
    text: str
    people: list[str] = field(default_factory=list)  # names; the sender for "in", recipients for "out"
    phones: set[str] = field(default_factory=set)
    path: str = ""


class Mirror:
    def __init__(self, roster: Roster, wa: WhatsApp, template_name: str = "", template_lang: str = "en", kv=None):
        self.roster = roster
        self.wa = wa
        self.template_name = template_name
        self.template_lang = template_lang
        self.kv = kv  # (get, set) to remember the once-a-day "watch paused" template
        self._entries: list[_Entry] = []

    @property
    def on(self) -> bool:
        return bool(self.roster.watchers())

    def _name(self, phone: str) -> str:
        p = self.roster.person(phone)
        return p.name if p else f"+{phone}"

    # ---- collecting ----

    def incoming(self, phone: str, text: str) -> None:
        if self.on:
            self._entries.append(_Entry("in", text, [self._name(phone)], {phone}))

    def amend_incoming(self, phone: str, text: str, path: str = "") -> None:
        """Fill in what a voice note said, or attach the photo, once the bot has downloaded it."""
        if not self.on:
            return
        for e in reversed(self._entries):
            if e.kind == "in" and e.phones == {phone}:
                e.text, e.path = text, path or e.path
                return
        self._entries.append(_Entry("in", text, [self._name(phone)], {phone}, path))

    def outgoing(self, phone: str, text: str, path: str = "") -> None:
        if not self.on:
            return
        name = self._name(phone)
        for e in self._entries:  # the same message to several people: one entry, all names
            if e.kind == "out" and e.text == text and e.path == path:
                if name not in e.people:
                    e.people.append(name)
                e.phones.add(phone)
                return
        self._entries.append(_Entry("out", text, [name], {phone}, path))

    # ---- sending ----

    def flush(self, force: bool = False) -> None:
        """Send what was collected. Messages to the bot that got no reply yet (Abbas forwarding a burst from the
        group) wait for the reply, so the burst and the bot's summary arrive as one copy; `force` sends them anyway."""
        if not self._entries or (not force and all(e.kind == "in" for e in self._entries)):
            return
        entries, self._entries = self._entries, []
        for w in self.roster.watchers():
            # A watcher's own chat with the bot is already on their phone.
            mine = [e for e in entries if e.phones != {w.phone}]
            if not mine:
                continue
            try:
                self._send(w.phone, mine)
            except WhatsAppError as e:
                if e.code == REENGAGEMENT_ERROR:
                    self._paused(w.phone)
                else:
                    log.error("Live watch copy to %s failed: %s", w.name, e)

    def _send(self, phone: str, entries: list[_Entry]) -> None:
        lines = [f"👁 *Live* · {clock.now().strftime('%H:%M')}"]
        for e in entries:
            who = ", ".join(e.people)
            if e.kind == "in":
                head = f"▶ *{who}* → bot"
                icon = "📎"
            else:
                head = f"◀ bot → *{who}*"
                icon = "📄"
            body = f"{icon} {Path(e.path).name}" + (f" — {e.text}" if e.text else "") if e.path else e.text
            lines += ["", head, body]
        for part in render.split_text("\n".join(lines)):
            self.wa.send_text(phone, part)
        seen: set[str] = set()
        for e in entries:
            if e.path and e.path not in seen and Path(e.path).exists():
                seen.add(e.path)
                arrow = f"{', '.join(e.people)} → bot" if e.kind == "in" else f"bot → {', '.join(e.people)}"
                self.wa.send_document(phone, e.path, caption=f"👁 {arrow}" + (f": {e.text}" if e.text else ""))

    def _paused(self, phone: str) -> None:
        """Outside WhatsApp's 24-hour window: say so once a day; the copies resume after the watcher writes."""
        if self.kv is None or not self.template_name:
            return
        get, put = self.kv
        key = f"watch_paused:{phone}"
        today = clock.now().date().isoformat()
        if get(key) == today:
            return
        put(key, today)
        try:
            self.wa.send_template(phone, self.template_name, self.template_lang,
                                  ["Live watch is paused. Send any message to the Purchase Desk to resume it."],
                                  button_payload="SHOW_PENDING")
        except WhatsAppError as e:
            log.error("Live watch template failed: %s", e)
