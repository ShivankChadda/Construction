"""The purchase workflow, driven by WhatsApp messages.

    Site posts in the group ──Himani/Sowmya forward──▶ REQ-NIC-0012 (items N17, N18…) ──▶ consolidated list
    Abbas ──"N17 N18 Om se, N19 nahi mila, N20 already sent"──▶ draft purchase list PS-0042,
          one purchase indent per shop (last rates, checks; not-available / already-sent items noted) ──📤──▶
    Approver ──"yes" / "3 nahi" / button──▶ signed list + one signed indent per shop ──▶ office prints them
    Krishna ──photo of the shop's bill──▶ checked against the indent ──✅──▶ records (+ Tally voucher no.)
    Abbas ──dispatch details──▶ Delivery Slip DS-0004, reconciled with indents and bills ──✅ Issue──▶
          engineer, Krishna, Abbas
    Engineer ──photo of the signed slip / "All received" / shortage──▶ site stock

Messages are short; documents come when a button is tapped. Everything is searchable on the records page.

Every handler runs under one lock: messages are processed one at a time.
"""

from __future__ import annotations

import json
import logging
import re
import threading
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import httpx

from . import approval, clock, render, store
from .approval import Decision
from .config import Settings
from .db import DB
from .fmt import inr, lakh, qty
from .google_sync import GoogleSync, enqueue, process_queue
from .llm import (DISPATCH_WORDS, UNITS, ParsedDispatchItem, ParsedItem, ParsedSlipLine, ParseError, Parser, ReqParse,
                  norm_key, norm_unit)
from .links import LinkKeys
from .models import (APPROVED, BILLED, BUY, CANCELLED, DISPATCH_DRAFT, DRAFT, DROP, IN_TRANSIT, PART_BILLED, PARTIAL,
                     PENDING, PENDING_STOCK, REJECTED, SENT, Challan, Dispatch, Flag, Slip)
from .pdf import (render_challan_pdf, render_delivery_slip_pdf, render_indents_pdf, render_requirements_pdf,
                  render_slip_pdf)
from .rates import RateBook
from .rates import record as record_rate
from .roster import READERS, RECORDS_ROLES, Person, Roster
from .signing import Signer, canonical, verify_code
from .speech import Speech, SpeechError
from .whatsapp import REENGAGEMENT_ERROR, DeliveryFailure, Incoming, WhatsApp, WhatsAppError

log = logging.getLogger(__name__)

# WhatsApp allows free-form messages only within 24h of the person's last message to us.
# Slightly less, so a send doesn't race the cut-off.
WINDOW = timedelta(hours=23, minutes=30)

HELP_WORDS = {"help", "menu", "start", "hi", "hello", "namaste", "madad", "?"}
# Greetings, compared with repeated letters squeezed ("helllo" -> "helo", "good morning" -> "god morning").
_GREETINGS = {"hi", "hey", "helo", "hlo", "hy", "hai there", "namaste", "namaskar", "namskar", "pranam", "salam",
              "asalamualaikum", "asalam alaikum", "salam alaikum", "ram ram", "jai shri ram", "gm", "god morning",
              "god afternon", "god evening", "start", "help", "menu", "madad"}
_GREETING_FILLER = {"sir", "ji", "bhai", "bhaiya", "team", "al", "everyone", "there", "bot", "desk", "purchase", "kec",
                    "madam", "mam", "dear", "boss", "uncle", "to", "you", "again", "guys", "friends", "please"}
# Questions about the bot itself, rather than about material.
_HELP_QUESTIONS = re.compile(
    r"\b(what\s*(is|s)?\s+(my|mera)\s+(role|job|work|kaam)|my role|who am i|what am i|"
    r"what (can|should|do) i do|what do i (do|send|type|write)|how (does|do) (this|it|you) work|how (it|this) works|"
    r"how (to|do i|can i|should i) use|what (is|are) (this|you)|who are you|what can you do|i need help|help me|"
    r"(mera|meri|mere) (role|kaam|kam|duty|job)|(mujhe|hume|humein|hamein|hamko|mujhko) kya karna|kya karna (hai|h)\b|"
    r"kaise (use|chalaye|chalana|chalate|kare|karu|karein|karte)|(ye|yeh|yah) kya (hai|h)\b|(aap|ap|tum) kaun|"
    r"kya kar sakt|commands?|options)\b")


def _squeeze(text: str) -> list[str]:
    t = re.sub(r"[^a-z\s]", " ", text.lower())
    return [re.sub(r"(.)\1+", r"\1", w) for w in t.split()]


def is_greeting(text: str) -> bool:
    """'helllo!', 'Good morning sir', 'Namaste ji 🙏' — but not 'hello cement 50 bag'."""
    if re.search(r"\d", text):
        return False
    words = _squeeze(text)
    if not words or len(words) > 5:
        return False
    for n in (3, 2, 1):
        if " ".join(words[:n]) in _GREETINGS:
            return all(w in _GREETING_FILLER for w in words[n:])
    return False


def is_help_question(text: str) -> bool:
    """'What is my role?', 'how does this work', 'mujhe kya karna hai' — short, no quantities."""
    t = re.sub(r"[^a-z\s]", " ", text.lower())
    return not re.search(r"\d", text) and len(t.split()) <= 10 and bool(_HELP_QUESTIONS.search(" ".join(t.split())))
# A photo or message that is a shop's bill rather than a requirement list.
BILL_WORDS = re.compile(r"\b(bill|invoice|cash ?memo|challan|receipt|parchi|purchi)\b", re.IGNORECASE)
# A photo from a site that is the signed delivery slip coming back.
RECEIPT_WORDS = re.compile(r"\b(ds-?\d+|delivery|slip|received|receiving|signed|mila|aa gaya|aagaya|pahunch)\b",
                           re.IGNORECASE)
# Indian vehicle registration: AN01F3868, AN 01 AB 1234, AN-01-F-3868.
VEHICLE_RE = re.compile(r"\b([A-Z]{2})[ -]?(\d{1,2})[ -]?([A-Z]{0,3})[ -]?(\d{4})\b", re.IGNORECASE)
# "tally 1234", "voucher no 45", "TL/2026/45": a Tally voucher number on its own.
TALLY_RE = re.compile(r"^\s*(?:tally\s*)?(?:v(?:oucher|ch)?\.?\s*(?:no\.?|number)?\s*)?[:#-]?\s*"
                      r"([A-Za-z0-9][A-Za-z0-9/\-]{0,24})\s*$", re.IGNORECASE)


def vehicle_no(text: str) -> str:
    m = VEHICLE_RE.search(text or "")
    return "".join(m.groups()).upper() if m else ""


_VEHICLE_FILLER = {"vehicle", "no", "no.", "number", "gaadi", "gadi", "gaddi", "truck", "bus", "tempo", "pickup", "reg",
                   "registration", "is", "hai", "-", ":"}


def only_vehicle(text: str) -> str:
    """The vehicle number when a message says nothing else ("AN01F3868", "gaadi no AN 01 F 3868")."""
    m = VEHICLE_RE.search(text or "")
    if not m:
        return ""
    rest = (text[:m.start()] + " " + text[m.end():]).lower().split()
    return vehicle_no(text) if all(w in _VEHICLE_FILLER for w in rest) else ""


class UserError(Exception):
    """A problem the sender can fix; the message is shown to them as-is."""


@dataclass
class Content:
    text: str
    attachments: list[tuple[bytes, str]]
    source: str
    heard: str = ""
    saved_path: str = ""


class Bot:
    def __init__(self, settings: Settings, db: DB, roster: Roster, wa: WhatsApp, parser: Parser,
                 speech: Speech, signer: Signer, gsync: GoogleSync | None = None):
        self.s = settings
        self.db = db
        self.roster = roster
        self.wa = wa
        self.parser = parser
        self.speech = speech
        self.signer = signer
        self.gsync = gsync
        self.links = LinkKeys.from_settings(settings.records_key, settings.database_path)
        self.lock = threading.RLock()
        self._sync_lock = threading.Lock()
        self._zoho_lock = threading.Lock()
        self._timers: dict[str, threading.Timer] = {}
        self._holding = ""  # phone whose messages are kept, not sent, while its 24h window is closed
        clock.set_timezone(settings.timezone)

    # ================================================================ entry

    def handle(self, msg: Incoming) -> None:
        with self.lock:
            if not msg.wamid or not self.db.mark_processed(msg.wamid):
                return
            self.db.kv_set(f"last_in:{msg.phone}", clock.now_iso())  # opens WhatsApp's 24h window
            person = self.roster.person(msg.phone)
            if person is None:
                self._unknown_sender(msg)
                return
            self.wa.mark_read(msg.wamid)
            try:
                self._route(person, msg)
            except UserError as e:
                self._text(person, str(e))
            except (ParseError, SpeechError) as e:
                log.warning("Could not read message from %s: %s", person.name, e)
                self._text(person, f"⚠️ Sorry, I couldn't read that ({e}). Please try again, or type it as text.")
            except Exception:
                log.exception("Failed handling %s from %s", msg.wamid, person.name)
                self._text(person, "⚠️ Something went wrong on my side. Please try again in a minute.")
        self.sync_soon()

    def sync_soon(self) -> None:
        if self.gsync is None or not self._sync_lock.acquire(blocking=False):
            return

        def run():
            try:
                process_queue(self.db, self.gsync, self.roster)
            finally:
                self._sync_lock.release()

        threading.Thread(target=run, daemon=True).start()

    def _route(self, p: Person, msg: Incoming) -> None:
        if msg.kind == "button":
            return self._button(p, msg)
        if msg.kind == "reaction":
            # A 👍 on a slip may just mean "seen", so it only ever leads to a confirm tap.
            ob = self.db.outbound(msg.context_id) if msg.context_id and msg.text else None
            if p.role == "approver" and ob and (ob["entity"] or "").startswith("slip:"):
                _, sid, ver = ob["entity"].split(":")
                slip = store.load_slip(self.db, int(sid))
                d = approval.read_decision(msg.text, len(slip.lines))
                if d.kind in (approval.APPROVE_ALL, approval.REJECT_ALL) and slip.status == PENDING and slip.version == int(ver):
                    self._ask_confirm(p, slip, int(ver), d, f"{msg.text} (reaction)", msg.wamid)
            return
        text = msg.text.strip()
        if msg.kind == "text" and (text.lower() in HELP_WORDS or is_greeting(text)
                                   or (not msg.context_id and is_help_question(text))):
            self._db_state_clear_if(p, ("QUERY", "PARTIAL_CONFIRM", "VOICE_CONFIRM", "GRN_DETAIL"))
            return self._text(p, render.help_text(p, self.roster))
        if msg.context_id:
            ob = self.db.outbound(msg.context_id)
            if ob and self._on_quote(p, msg, ob):
                return
        handler = {"engineer": self._as_engineer, "logistics": self._as_logistics, "approver": self._as_approver,
                   "observer": self._as_observer, "accounts": self._as_accounts, "office": self._as_office,
                   "buyer": self._as_observer}[p.role]
        handler(p, msg)

    def _db_state_clear_if(self, p: Person, states: tuple[str, ...]) -> None:
        state, _ = self.db.get_state(p.phone)
        if state in states:
            self.db.set_state(p.phone, "")

    def _unknown_sender(self, msg: Incoming) -> None:
        today = clock.now().date().isoformat()
        key = f"unknown:{msg.phone}"
        self.db.audit(msg.phone, "unknown_sender", "", name=msg.profile_name, text=msg.text[:200])
        if self.db.kv_get(key) != today:
            self.db.kv_set(key, today)
            office = [x.name for x in self.roster.people if x.monitor] or [x.name for x in self.roster.by_role("office")]
            self.wa.send_text(msg.phone, f"🙏 Namaste! This is the *Purchase Desk* of {self.roster.company.name}. "
                                         "Your number isn't registered with me yet, so I can't help with this. "
                                         f"Please ask {' or '.join(office[:2]) or 'the office'} to add you, then "
                                         "send *hi* again.")

    # ================================================================ sending

    def _text(self, to: Person | str, text: str, kind: str = "info", entity: str = "", reply_to: str = "") -> str:
        phone = to.phone if isinstance(to, Person) else to
        wamid = ""
        for part in render.split_text(text):
            wamid = self._out(phone, kind, entity, {"t": "text", "body": part},
                              lambda: self.wa.send_text(phone, part, reply_to=reply_to))
        return wamid

    def _buttons(self, to: Person, body: str, buttons: list[tuple[str, str]], kind: str = "info", entity: str = "",
                 header_path: str = "") -> str:
        payload = {"t": "buttons", "body": body, "buttons": buttons}
        if header_path:
            payload["header_path"] = header_path
        return self._out(to.phone, kind, entity, payload,
                         lambda: self.wa.send_buttons(to.phone, body, buttons, header_path=header_path))

    def _doc(self, to: Person, path: str, caption: str, kind: str = "info", entity: str = "") -> str:
        return self._out(to.phone, kind, entity, {"t": "doc", "path": path, "caption": caption},
                         lambda: self.wa.send_document(to.phone, path, caption=caption))

    def _out(self, phone: str, kind: str, entity: str, payload: dict, send) -> str:
        """Send one message and keep what it said, so it can be sent again if WhatsApp drops it."""
        if phone == self._holding:
            wamid = f"held.{uuid4().hex}"
            self.db.record_outbound(wamid, phone, kind, entity, json.dumps(payload, ensure_ascii=False), failed=True)
            return wamid
        wamid = send()
        self.db.record_outbound(wamid, phone, kind, entity, json.dumps(payload, ensure_ascii=False))
        return wamid

    def _notice(self, to: Person, text: str, buttons: list[tuple[str, str]] | None = None, kind: str = "notice",
                entity: str = "", summary: str = "") -> bool:
        """A short update. Documents are not sent with it: each button fetches one when tapped."""
        buttons = buttons or []

        def send():
            if buttons and len(text) <= 1000:
                self._buttons(to, text, buttons, kind=kind, entity=entity)
            else:
                self._text(to, text, kind=kind, entity=entity)
                if buttons:
                    self._buttons(to, "Open:", buttons, kind=kind, entity=entity)

        first = re.sub(r"[*_~]", "", text.strip().splitlines()[0] if text.strip() else "")
        return self._notify(to, summary or first[:200], send, entity)

    def _tell(self, people: list[Person], text: str, buttons: list[tuple[str, str]] | None = None,
              skip: tuple[str, ...] = (), kind: str = "notice", entity: str = "") -> None:
        """The same short update to several people, once each."""
        seen = set(skip)
        for person in people:
            if person.phone in seen:
                continue
            seen.add(person.phone)
            self._notice(person, text, buttons, kind=kind, entity=entity)

    def records_url(self, p: Person, q: str = "") -> str:
        from urllib.parse import quote

        url = f"{self.s.public_base_url.rstrip('/')}/records?k={self.links.token(p.phone)}"
        return url + (f"&q={quote(q)}" if q else "")

    def _send_records_link(self, p: Person, q: str = "", body: str = "") -> None:
        if p.role not in RECORDS_ROLES:
            return self._text(p, "The records page is for the head office. Ask the office for any old record.")
        what = f"everything about *{q}*" if q else "every requisition, indent, bill and delivery"
        self.wa_link(p, body or f"🔎 Records: {what}. Your personal link; please don't forward it.",
                     "🔗 Open records", self.records_url(p, q))

    def wa_link(self, p: Person, body: str, button: str, url: str) -> str:
        return self._out(p.phone, "link", "", {"t": "link", "body": body, "button": button, "url": url},
                         lambda: self.wa.send_link(p.phone, body, button, url))

    # ---- documents on demand ----

    def _doc_button(self, p: Person, kind: str, arg: str) -> None:
        """DOC:<kind>:<arg> buttons: send the one document asked for."""
        if kind == "rec":
            return self._send_records_link(p, arg)
        if kind == "list":
            site = None if arg == "ALL" else arg
            if p.role == "engineer" and site != p.site:
                return self._text(p, "That list is for the office.")
            return self._send_list_pdf(p, site)
        if kind in ("ds", "sds"):
            d = store.load_dispatch(self.db, int(arg))
            if d is None or (p.role == "engineer" and d.site_code != p.site):
                return self._text(p, "That delivery slip is for another site.")
            if kind == "ds":
                return self._doc(p, d.pdf_path or "", f"{d.dispatch_no} · delivery slip to {self.roster.site_name(d.site_code)}")
            pages = [m for m in d.signed_media if Path(m).exists()]
            if not pages:
                return self._text(p, f"No signed copy of {d.dispatch_no} has come back yet.")
            for i, m in enumerate(pages, start=1):
                self._doc(p, m, f"{d.dispatch_no} · signed at site" + (f" (photo {i})" if len(pages) > 1 else ""))
            return
        if p.role == "engineer":
            return self._text(p, "That document is for the office.")
        if kind == "slip":
            slip = store.load_slip(self.db, int(arg))
            if slip is None or not slip.pdf_path:
                return self._text(p, "That list isn't available.")
            label = {APPROVED: "signed", PARTIAL: "signed, partly approved", REJECTED: "rejected"}.get(slip.status, "pending")
            return self._doc(p, slip.pdf_path, f"{slip.slip_no} — purchase list ({label})"
                             + (f" · code {slip.verify_code}" if slip.verify_code else ""))
        if kind == "ind":
            slip = store.load_slip(self.db, int(arg))
            challans = store.challans_for_slip(self.db, slip.id) if slip else []
            if not challans:
                return self._text(p, "No purchase indents were issued for that list.")
            path = self._indents_pdf(slip, challans)
            return self._doc(p, str(path), f"{slip.slip_no} · {render.n_word(len(challans), 'purchase indent')}, "
                                           "one shop per page — print and give each to its shop")
        if kind == "bill":
            bill = store.load_bill(self.db, int(arg))
            pages = [m for m in (bill.media if bill else []) if Path(m).exists()]
            if not pages:
                return self._text(p, "There is no photo of that bill (it was typed in).")
            for i, m in enumerate(pages, start=1):
                self._doc(p, m, f"{bill.bill_ref} · {bill.vendor or 'shop'} bill" + (f" (page {i})" if len(pages) > 1 else ""))
            return
        self._text(p, "That document isn't available.")

    def _indents_pdf(self, slip: Slip, challans: list[Challan]) -> Path:
        path = Path(self.s.pdf_dir) / f"{slip.slip_no}_indents.pdf"
        render_indents_pdf(challans, self.roster, path, verify_url=self.verify_url,
                           buyer=self._buyer_names(), slip_no=slip.slip_no)
        return path

    def _buyer_names(self) -> str:
        return " or ".join(x.name for x in self.roster.buyers())

    def _send_list_pdf(self, p: Person, site_code: str | None = None) -> None:
        items = [i for i in store.open_items(self.db) if site_code is None or i["site_code"] == site_code]
        where = self.roster.site_name(site_code) if site_code else "all sites"
        if not items:
            return self._text(p, f"✅ Nothing is pending for {where}.")
        stamp = clock.now().strftime('%Y%m%d-%H%M')
        path = Path(self.s.pdf_dir) / "lists" / f"requirements-{site_code or 'all'}-{stamp}.pdf"
        render_requirements_pdf(items, self.roster, path, site_code=site_code)
        self._doc(p, str(path), f"Material requirement list — {where}, {render.n_items(len(items))} pending (A4)")

    def _notify(self, to: Person, summary: str, send, entity: str = "") -> str:
        """Run `send()`; if the person is outside WhatsApp's 24h window, send the approved
        template instead. Tapping its button re-sends what's pending.

        Returns "sent", "template" or "failed". "sent" only means Meta accepted it: when we
        don't know the person's window, Meta may still refuse it seconds later, and
        on_delivery_failure then sends the template."""
        if self._window_open(to.phone) is False:
            return self._hold(to, summary, send, entity)
        try:
            send()
            return "sent"
        except WhatsAppError as e:
            if e.code != REENGAGEMENT_ERROR:
                log.error("WhatsApp send to %s failed: %s", to.name, e)
                return "failed"
            self._mark_window_closed(to.phone)
            return self._hold(to, summary, send, entity)

    def _hold(self, to: Person, summary: str, send, entity: str) -> str:
        """Keep the messages for when the person taps the template's button, and send the template."""
        self._holding = to.phone
        try:
            send()
        finally:
            self._holding = ""
        return self._reengage(to, summary, entity)

    def _window_open(self, phone: str) -> bool | None:
        """Whether this person wrote to us within WhatsApp's 24h window; None when we don't know."""
        last = self.db.kv_get(f"last_in:{phone}")
        if last:
            return clock.now() - clock.parse(last) < WINDOW
        return False if self.db.kv_get(f"closed:{phone}") else None

    def _mark_window_closed(self, phone: str) -> None:
        self.db.kv_set(f"last_in:{phone}", "")
        self.db.kv_set(f"closed:{phone}", clock.now_iso())

    def _reengage(self, to: Person, summary: str, entity: str = "") -> str:
        try:
            wamid = self.wa.send_template(to.phone, self.s.wa_template_name, self.s.wa_template_lang,
                                          [summary], button_payload="SHOW_PENDING")
        except WhatsAppError as e:
            log.error("Template to %s failed: %s", to.name, e)
            return "failed"
        self.db.record_outbound(wamid, to.phone, "template", entity)
        self.db.kv_set(f"reengaged:{to.phone}", clock.now_iso())
        return "template"

    def on_delivery_failure(self, f: DeliveryFailure) -> None:
        """Meta accepted one of our messages, then reported it undeliverable (status webhook)."""
        with self.lock:
            ob = self.db.outbound(f.wamid)
            person = self.roster.person(f.phone)
            if ob is None or person is None:
                return
            self.db.run("UPDATE outbound SET failed_at = ? WHERE wamid = ?", (clock.now_iso(), f.wamid))
            entity = ob["entity"] or ""
            slip = self._slip_of(entity)
            if f.code == REENGAGEMENT_ERROR and ob["kind"] != "template":
                self._mark_window_closed(f.phone)
                # One approval card is three messages (PDF, list, buttons): act on the first failure only.
                last = self.db.kv_get(f"reengaged:{f.phone}")
                if last and clock.now() - clock.parse(last) < timedelta(minutes=10):
                    return
                summary = (self._approval_summary(slip) if slip and slip.status == PENDING
                           else "a new message from the Purchase Desk is waiting for you")
                if self._reengage(person, summary, entity) == "template":
                    if slip and slip.status == PENDING:
                        self._tell_preparer(slip, person, f"ℹ️ {person.name} hasn't messaged the Purchase Desk in the last "
                                            f"24 hours, so WhatsApp only allows a short notification. {person.name} sees "
                                            f"{slip.slip_no} after tapping *Show details* on it. Call if it's urgent.", "template")
                    return
                f = DeliveryFailure(f.wamid, f.phone, f.code, "the notification could not be sent either")
            if slip and slip.status == PENDING:
                self._tell_preparer(slip, person, f"⚠️ WhatsApp could not deliver {slip.slip_no} to {person.name} "
                                    f"({f.reason}). Please call.", "failed")

    def _slip_of(self, entity: str) -> Slip | None:
        if not entity.startswith("slip:"):
            return None
        return store.load_slip(self.db, int(entity.split(":")[1]))

    def _tell_preparer(self, slip: Slip, about: Person, text: str, tag: str) -> None:
        key = f"delivery_note:{tag}:{slip.id}:{slip.version}:{about.phone}"
        if self.db.kv_get(key):
            return
        self.db.kv_set(key, clock.now_iso())
        prep = self.roster.person(slip.prepared_by_phone)
        if prep is not None and prep.phone != about.phone:
            self._notify(prep, f"{slip.slip_no}: delivery to {about.name}", lambda: self._text(prep, text))

    # ================================================================ buttons & quotes

    def _button(self, p: Person, msg: Incoming) -> None:
        action, *args = msg.button_id.split(":")
        if action == "SHOW_PENDING":
            return self._show_missed(p)
        if action == "DOC" and len(args) >= 2:
            return self._doc_button(p, args[0], ":".join(args[1:]))
        role_actions = {
            "engineer": {"RQ_OK", "RQ_EDIT", "RQ_X", "GR_ALL", "GR_SHORT", "SG_OK", "SG_FIX", "PH_SLIP", "PH_REQ",
                         "DS_PICK"},
            "logistics": {"RQ_OK", "RQ_EDIT", "RQ_X", "SL_SEND", "SL_EDIT", "SL_X", "SL_CO", "SITE", "PH_REQ", "PH_DSP",
                          "DS_OK", "DS_X"},
            "office": {"RQ_OK", "RQ_EDIT", "RQ_X", "SITE"},
            "approver": {"AP_YES", "AP_NO", "AP_ASK", "AP_PYES", "AP_PNO"},
        }.get(p.role, set())
        if p in self.roster.bill_recorders():
            role_actions = role_actions | {"BL_OK", "BL_X", "PH_BILL", "PH_REQ"}
        if action not in role_actions:
            return self._text(p, "That button isn't for you.")
        if p.role in ("logistics", "office") and action != "SITE":
            self._flush_batch(p.phone)
        if action in ("DS_OK", "DS_X"):
            return self._dispatch_button(p, action, int(args[0]))
        if action in ("SG_OK", "SG_FIX", "DS_PICK"):
            return self._signed_slip_button(p, action, args)
        if action in ("PH_SLIP", "PH_DSP"):
            return self._photo_kind_chosen(p, action)
        if action.startswith("RQ_"):
            return self._req_button(p, action, int(args[0]))
        if action.startswith("SL_"):
            return self._slip_button(p, action, int(args[0]), args[1] if len(args) > 1 else "")
        if action.startswith("GR_"):
            return self._grn_button(p, action, int(args[0]))
        if action == "SITE":
            return self._site_chosen(p, args[0], args[1] if len(args) > 1 else None)
        if action in ("PH_BILL", "PH_REQ"):
            return self._photo_kind_chosen(p, action)
        if action in ("BL_OK", "BL_X"):
            return self._bill_button(p, action, int(args[0]))
        slip_id, version = int(args[0]), int(args[1])
        if action == "AP_YES":
            return self._approver_decides(p, slip_id, version, Decision(approval.APPROVE_ALL), "✅ Approve all (button)", msg.wamid)
        if action == "AP_NO":
            return self._approver_decides(p, slip_id, version, Decision(approval.REJECT_ALL), "❌ Reject (button)", msg.wamid)
        if action == "AP_ASK":
            self.db.set_state(p.phone, "QUERY", {"slip_id": slip_id, "version": version})
            slip = store.load_slip(self.db, slip_id)
            return self._text(p, f"Type your question about {slip.slip_no} — I'll send it to logistics.")
        if action in ("AP_PYES", "AP_PNO"):
            return self._confirm_pending_decision(p, action == "AP_PYES", msg.wamid)

    def _on_quote(self, p: Person, msg: Incoming, ob) -> bool:
        entity = ob["entity"] or ""
        if entity.startswith("bill:") and p in self.roster.bill_recorders() and msg.kind == "text":
            bill = store.load_bill(self.db, int(entity.split(":")[1]))
            m = TALLY_RE.match(msg.text)
            if bill and bill.status == "RECORDED" and m and re.search(r"\d", m.group(1)):
                self._set_tally(p, bill, m.group(1))
                return True
        if entity.startswith("bill:") and p.role in ("approver", "accounts", "observer", "office"):
            # A reply on a shop bill is a comment for logistics and accounts, never a decision on a pending list.
            bill = store.load_bill(self.db, int(entity.split(":")[1]))
            text = self._content(msg).text if msg.kind == "audio" else msg.text
            to = {x.phone: x for x in self.roster.by_role("logistics") + self.roster.bill_recorders() if x.phone != p.phone}
            for l in to.values():
                self._notify(l, f"{p.name} commented on bill {bill.bill_ref}", lambda l=l: self._text(
                    l, f"💬 *{p.name} on bill {bill.bill_ref}* ({bill.vendor}):\n{text}"))
            self.db.audit(p.phone, "bill_comment", bill.bill_ref, text=text)
            self._text(p, f"Sent to {', '.join(l.name for l in self.roster.by_role('logistics')) or 'logistics'}.")
            return True
        if p.role == "approver" and entity.startswith("slip:"):
            _, sid, ver = entity.split(":")
            content = self._content(msg) if msg.kind == "audio" else None
            text = content.heard if content else msg.text
            self._approver_text(p, int(sid), int(ver), text, msg.wamid, voice=content is not None)
            return True
        if p.role == "logistics" and ob["kind"] == "query" and entity.startswith("slip:"):
            _, sid, ver = entity.split(":")
            slip = store.load_slip(self.db, int(sid))
            text = self._content(msg).text if msg.kind == "audio" else msg.text
            for a in self.roster.by_role("approver"):
                self._notify(a, f"{p.name} replied about {slip.slip_no}", lambda a=a: self._text(
                    a, f"💬 *{p.name} replied about {slip.slip_no}:*\n{text}\n\n_Reply to this message to answer, "
                       f"or say yes / no to decide._", kind="reply", entity=entity))
            self.db.audit(p.phone, "query_reply", slip.slip_no, text=text)
            self._text(p, f"Sent to {', '.join(a.name for a in self.roster.by_role('approver'))}.")
            return True
        if p.role == "engineer" and ob["kind"] == "grn" and entity.startswith("dsp:"):
            d = store.load_dispatch(self.db, int(entity.split(":")[1]))
            if d and d.site_code == p.site and d.status == "OPEN":
                self._grn_detail(p, msg, {"dispatch_id": d.id})
                return True
        return False

    # ================================================================ content

    def _content(self, msg: Incoming) -> Content:
        if msg.kind == "text":
            return Content(msg.text, [], "text")
        if msg.kind in ("audio", "image", "document"):
            data, mime = self.wa.download_media(msg.media_id)
            mime = (msg.mime or mime or "").split(";")[0]
            ext = {"audio/ogg": "ogg", "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp",
                   "application/pdf": "pdf", "audio/mpeg": "mp3", "audio/mp4": "m4a"}.get(mime, "bin")
            path = Path(self.s.pdf_dir).parent / "media" / f"{re.sub(r'[^A-Za-z0-9]', '_', msg.wamid)[-40:]}.{ext}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            if msg.kind == "audio":
                heard = self.speech.transcribe(data, mime)
                if not heard:
                    raise UserError("🎙 I couldn't hear anything in that voice note. Please try again closer to the phone.")
                return Content(heard, [], "voice", heard=heard, saved_path=str(path))
            if mime.startswith("image/") or mime == "application/pdf":
                return Content(msg.text, [(data, mime)], "image", saved_path=str(path))
            raise UserError("I can read text, voice notes, photos and PDFs. Please send the list in one of those.")
        raise UserError("I can read text, voice notes, photos and PDFs.")

    # ================================================================ engineer

    def _as_engineer(self, p: Person, msg: Incoming) -> None:
        state, data = self.db.get_state(p.phone)
        if state == "GRN_DETAIL":
            return self._grn_detail(p, msg, data)
        if state == "SLIP_CONFIRM" and msg.kind in ("text", "audio"):  # a typed correction of what was read
            return self._grn_detail(p, msg, {"dispatch_id": data["dispatch_id"]})
        t = msg.text.strip().lower()
        if msg.kind in ("image", "document") and self._slip_candidates(p):
            return self._engineer_photo(p, self._content(msg))
        if msg.kind == "text":
            if re.fullmatch(r"(stock|stok|maal|inventory)", t):
                return self._text(p, render.stock_text(store.stock_summary(self.db, p.site), self.roster, p.site))
            if re.match(r"^(used|use|consumed|kharch|lagaya|lag gaya)\b", t):
                return self._usage(p, msg.text)
            if re.fullmatch(r"(status|my requests|pending|requests)", t):
                return self._engineer_status(p)
            if re.fullmatch(r"(receive|received|deliveries|delivery|mila|aa gaya|aagaya)", t):
                return self._deliveries_due(p)
        self._requisition_input(p, msg, p.site, p)

    def _requisition_input(self, sender: Person, msg: Incoming | None, site_code: str, engineer: Person | None,
                           content: Content | None = None) -> None:
        content = content or self._content(msg)
        eng_phone = engineer.phone if engineer else f"site:{site_code}"
        eng_name = engineer.name if engineer else f"{self.roster.site_name(site_code)} site"
        draft_id = store.draft_requisition_id(self.db, eng_phone, sender.phone)
        if draft_id:
            draft = store.load_requisition(self.db, draft_id)
            if draft.site_code != site_code:
                self.db.run("UPDATE requisitions SET status = 'CANCELLED' WHERE id = ?", (draft_id,))
                draft_id, draft = None, None
        else:
            draft = None
        current = [ParsedItem(i.name, i.item_key, i.qty, i.unit, i.spec) for i in draft.items] if draft else None
        parsed = self.parser.parse_requisition(content.text, self.roster.site_name(site_code),
                                               store.known_item_keys(self.db), current, content.attachments)
        if not parsed.items:
            if draft:
                return self._text(sender, "I couldn't see any change to your list in that. Send e.g. \"cement 60 bag\" "
                                          "or \"remove sand\", or tap ✅ Confirm on the list above.")
            said = (content.text or "").strip()
            if said.endswith("?") or re.match(r"(?i)(what|who|how|why|when|where|which|kya|kab|kaise|kyun|kaun|kahan)\b", said):
                # A question, not a list: answer with what the bot does, not with an error.
                return self._text(sender, "🙂 I'm the purchase assistant, so I can't answer that one. For anything "
                                          "else, please ask in the group or call the office.\n\n"
                                  + render.help_text(sender, self.roster))
            return self._text(sender, "🙂 I didn't find any materials in that, so nothing was noted.\n"
                                      "To send a requirement, write one item per line, like:\n_Cement 50 bag_\n"
                                      "_Sariya 12mm 2 ton_\n_Balu 3 truck_\nOr send a 🎙 voice note or a 📷 photo "
                                      "of the list.\n\nSend *hi* to see everything I can do.")
        now = clock.now_iso()
        with self.db.transaction():
            if draft_id is None:
                draft_id = self.db.run(
                    "INSERT INTO requisitions(site_code, engineer_phone, engineer_name, entered_by_phone, status, source, "
                    "raw_text, needed_by, urgent, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (site_code, eng_phone, eng_name, sender.phone, DRAFT, content.source, content.text,
                     parsed.needed_by, int(parsed.urgent), now, now),
                )
            else:
                self.db.run(
                    "UPDATE requisitions SET raw_text = raw_text || char(10) || '---' || char(10) || ?, "
                    "needed_by = CASE WHEN ? != '' THEN ? ELSE needed_by END, urgent = MAX(urgent, ?), "
                    "updated_at = ?, reminded_at = NULL WHERE id = ?",
                    (content.text, parsed.needed_by, parsed.needed_by, int(parsed.urgent), now, draft_id),
                )
                self.db.run("DELETE FROM req_items WHERE requisition_id = ?", (draft_id,))
            for n, it in enumerate(parsed.items, start=1):
                self.db.run(
                    "INSERT INTO req_items(requisition_id, line_no, name, item_key, qty, unit, spec) VALUES (?,?,?,?,?,?,?)",
                    (draft_id, n, it.name, it.item_key or norm_key(it.name), it.qty, norm_unit(it.unit), it.spec),
                )
            if content.saved_path:
                self.db.run("UPDATE requisitions SET media_link = ? WHERE id = ?", (content.saved_path, draft_id))
        if content.saved_path and self.gsync:
            month = clock.now().strftime("%Y-%m")
            enqueue(self.db, "file", f"{content.saved_path}|Originals/{self.roster.site_name(site_code)}/{month}")
        req = store.load_requisition(self.db, draft_id)
        self.db.audit(sender.phone, "req_draft", f"req:{draft_id}", source=content.source, items=len(req.items))
        card = render.req_card(req, self.roster, heard=content.heard, unclear=parsed.unclear, note=parsed.note)
        self._text(sender, card, kind="req", entity=f"req:{draft_id}")
        self._buttons(sender, "Is this list correct? You can also just send changes, e.g. \"cement 60 bag\" or \"remove sand\".",
                      [(f"RQ_OK:{draft_id}", "✅ Confirm"), (f"RQ_EDIT:{draft_id}", "✏️ Change"), (f"RQ_X:{draft_id}", "❌ Cancel")],
                      kind="req", entity=f"req:{draft_id}")

    def _req_button(self, p: Person, action: str, req_id: int) -> None:
        req = store.load_requisition(self.db, req_id)
        if req is None or p.phone not in (req.engineer_phone, req.entered_by_phone):
            return self._text(p, "That list isn't yours.")
        if req.status != DRAFT:
            return self._text(p, f"This list was already {'sent as ' + req.req_no if req.req_no else req.status.lower()}.")
        if action == "RQ_EDIT":
            return self._text(p, "OK — send the changes, e.g. \"cement 60 bag\", \"remove sand\", or the full list again.")
        if action == "RQ_X":
            self.db.run("UPDATE requisitions SET status = 'CANCELLED', updated_at = ? WHERE id = ?", (clock.now_iso(), req_id))
            self.db.audit(p.phone, "req_cancel", f"req:{req_id}")
            return self._text(p, "❌ List cancelled. Send a new one any time.")
        self._submit_requisition(p, req)

    def _submit_requisition(self, p: Person, req) -> None:
        req = self._assign_numbers(req)
        req_no = req.req_no
        self.db.audit(p.phone, "req_submit", req_no, items=len(req.items))
        enqueue(self.db, "req", req.id)
        logistics = self.roster.by_role("logistics")
        self._text(p, f"✅ Sent to {', '.join(l.name for l in logistics) or 'logistics'} as *{req_no}*.\n"
                      "You'll get a message when the material is dispatched.")
        card = render.req_card(req, self.roster)
        who = f"from {req.engineer_name}" + (" (entered by you)" if req.entered_by_logistics else "")
        for l in logistics:
            if l.phone == p.phone:
                continue
            self._notify(l, f"New requirement {req_no} from {self.roster.site_name(req.site_code)}",
                         lambda l=l: self._text(l, f"📥 *New requirement {who}*\n\n{card}\n\nReply *list* to see all open items.",
                                                kind="req", entity=f"req:{req.id}"))
        if req.entered_by_logistics:
            how = "logged this requirement from the group" if req.source == "group" else "entered this requirement"
            for e in self.roster.engineers_for(req.site_code):
                self._notify(e, f"Requirement {req_no} logged for your site",
                             lambda e=e: self._text(e, f"ℹ️ {p.name} {how} for your site:\n\n{card}\n\n"
                                                       "If anything is wrong, tell him."))

    def _engineer_status(self, p: Person) -> None:
        rows = self.db.q(
            "SELECT ri.ref, ri.name, ri.qty, ri.unit, ri.status, r.req_no FROM req_items ri "
            "JOIN requisitions r ON r.id = ri.requisition_id WHERE r.site_code = ? AND r.status = 'SUBMITTED' "
            "ORDER BY ri.id DESC LIMIT 40", (p.site,))
        if not rows:
            return self._text(p, "No open requirements for your site.")
        label = {"OPEN": "⏳ waiting for slip", "IN_SLIP": "🧾 waiting for approval", "ORDERED": "✅ approved",
                 "REJECTED": "❌ not approved", "CANCELLED": "cancelled"}
        lines = [f"📋 *{self.roster.site_name(p.site)} – open requirements*"]
        lines += [f"{r['ref']} {r['name']} {qty(r['qty'])} {r['unit']} — {label.get(r['status'], r['status'])}" for r in rows]
        self._text(p, "\n".join(lines))

    # ================================================================ logistics

    def _as_logistics(self, p: Person, msg: Incoming) -> None:
        if not msg.forwarded:
            self._flush_batch(p.phone)
        state, data = self.db.get_state(p.phone)
        content = self._content(msg) if msg.kind != "text" else Content(msg.text, [], "text")
        text = content.text.strip()
        t = text.lower()
        if state == "AWAIT_SITE":
            site = self.roster.find_site(t)
            if site:
                return self._site_chosen(p, site.code)
            self.db.set_state(p.phone, "")
        records_bills = p in self.roster.bill_recorders()
        if msg.kind in ("image", "document") and not msg.forwarded:
            if BILL_WORDS.search(text) and not DISPATCH_WORDS.search(text):
                if not records_bills:
                    return self._bills_go_to_accounts(p)
                return self._bill_input(p, content)
            draft_bill = store.draft_bill_id(self.db, p.phone)
            if records_bills and draft_bill and not text and self._recent(store.load_bill(self.db, draft_bill).created_at, minutes=15):
                return self._bill_input(p, content)  # the next page of the same bill
            if records_bills and store.open_challans(self.db) and not store.draft_slip_id(self.db, p.phone):
                return self._ask_photo_kind(p, content)
            if not DISPATCH_WORDS.search(text) and not store.draft_slip_id(self.db, p.phone) and self._awaiting_dispatch():
                return self._ask_photo_kind(p, content, choices=[("PH_DSP", "🚚 Dispatch list"), ("PH_REQ", "📋 Requirement")])
        if msg.kind == "text" and not msg.forwarded and "\n" in text and re.match(r"^\s*(bill|invoice|cash ?memo)\b", t):
            return self._bill_input(p, content) if records_bills else self._bills_go_to_accounts(p)
        if msg.kind == "text" and not msg.forwarded:
            drafts = store.draft_dispatches(self.db, p.phone)
            if drafts and only_vehicle(text):
                return self._set_vehicle(p, drafts[-1], only_vehicle(text))
            if self._common_command(p, text):
                return
            if re.match(r"^(dispatch|dispatched|shipped|sent|loaded)\b", t) and approval.find_slip_number(t):
                return self._dispatch_command(p, text)
            if re.match(r"^(edit|change|revise|withdraw)\b", t) and approval.find_slip_number(t):
                return self._withdraw_slip(p, approval.find_slip_number(t))
            if self._edit_open_item(p, text):
                return
        if not msg.forwarded and self.roster.multi_company:
            co = self.roster.company_only(text, [v.name for v in self.roster.vendors])
            if co:  # "Kailash Construction" / "sab KC ke liye": the company for the list being drafted
                draft_id = store.draft_slip_id(self.db, p.phone)
                if draft_id:
                    return self._set_draft_company(p, store.load_slip(self.db, draft_id), co.code, only_missing=False)
                return self._text(p, f"There's no purchase list in progress. Say the company with the list, e.g. "
                                     f"_{co.core} ke liye: N1 N2 Om Traders_")
        m = re.match(r"^\s*([a-z ]{3,20})\s*:\s*(.+)$", text, re.IGNORECASE | re.DOTALL)
        site = self.roster.find_site(m.group(1)) if m else None
        if site:  # "Nicobar: cement 50 bag"
            body = Content(m.group(2), content.attachments, content.source, content.heard, content.saved_path)
            return self._group_requirement(p, body, site.code, forwarded=msg.forwarded)
        letters = "".join(s.letter for s in self.roster.sites)
        has_refs = bool(re.search(rf"\b[{letters}]\d{{1,5}}\b", text, re.IGNORECASE))
        # His dispatch posts from the group: "Car Nicobar Sector - items handed over to Prem…"
        if DISPATCH_WORDS.search(text) and not has_refs:
            return self._dispatch_report(p, content)
        # Anything forwarded from the group, and photos of lists, are site requirements.
        if msg.forwarded or (content.source == "image" and not store.draft_slip_id(self.db, p.phone)):
            return self._group_requirement(p, content, forwarded=msg.forwarded)
        self._slip_input(p, text)

    def _common_command(self, p: Person, text: str) -> bool:
        """Commands every head-office person can send. True if handled."""
        t = text.strip().lower()
        m = re.fullmatch(r"(?:list|open|items|requirements?|pending list)(?:\s+(?:pdf|print))?(?:\s+(?:for\s+)?([a-z /]+?))?"
                         r"(?:\s+(?:pdf|print))?", t)
        if m or (t == "pending" and p.role in ("logistics", "office")):
            site = self.roster.find_site(m.group(1)) if m and m.group(1) and m.group(1) not in ("all", "sites", "all sites") else None
            if m and m.group(1) and m.group(1) not in ("all", "sites", "all sites") and site is None:
                self._text(p, f"I don't know the site \"{m.group(1)}\". Sites: "
                              + ", ".join(s.name for s in self.roster.sites) + ".")
                return True
            self._open_list(p, site.code if site else None)
            return True
        m = re.fullmatch(r"(?:records?|dashboard|find|search|trace|history)(?:\s+(.+))?", t)
        if m:
            self._send_records_link(p, (m.group(1) or "").strip())
            return True
        if re.fullmatch(r"(slips|indents)", t) or (t == "status" and p.role == "logistics"):
            self._slip_status(p)
            return True
        if t in ("status", "progress", "kya chal raha hai"):
            from .records import pipeline_text
            self._text(p, pipeline_text(self.db, self.roster, clock.now()))
            return True
        if re.fullmatch(r"(stock|stok)", t):
            self._text(p, render.stock_text(store.stock_summary(self.db), self.roster))
            return True
        if re.fullmatch(r"(report|summary|hisab|hisaab|spend)", t):
            self._text(p, self._report())
            return True
        if re.fullmatch(r"(lists|approved|recent|decided)", t):
            self._recent_decided(p)
            return True
        m = re.fullmatch(r"ps[-\s]*0*(\d{1,5})", t)
        if m and p.role != "approver":
            self._send_slip_copy(p, int(m.group(1)))
            return True
        m = re.fullmatch(r"tally\s+(bl-?\s*\d+)\s+(\S+)", t)
        if m and p in self.roster.bill_recorders():
            bill = store.bill_by_ref(self.db, m.group(1))
            if bill is None or bill.status != "RECORDED":
                self._text(p, f"There's no recorded bill {m.group(1).upper()}.")
            else:
                self._set_tally(p, bill, text.split()[-1])
            return True
        return False

    def _bills_go_to_accounts(self, p: Person) -> None:
        names = " or ".join(x.name for x in self.roster.bill_recorders())
        self._text(p, f"🧾 Shop bills and challans now go to *{names}*. Please hand the bill over (or forward this photo "
                      f"to {names}); it is checked against the indent when recorded.")

    def _awaiting_dispatch(self) -> bool:
        return any(store.undispatched_lines(self.db, s.code) for s in self.roster.sites)

    # ================================================================ office (Himani, Sowmya)

    def _as_office(self, p: Person, msg: Incoming) -> None:
        if not msg.forwarded:
            self._flush_batch(p.phone)
        state, _ = self.db.get_state(p.phone)
        content = self._content(msg) if msg.kind != "text" else Content(msg.text, [], "text")
        text = content.text.strip()
        if state == "AWAIT_SITE":
            site = self.roster.find_site(text.lower())
            if site:
                return self._site_chosen(p, site.code)
            self.db.set_state(p.phone, "")
        m = re.match(r"^\s*([a-z ]{3,20})\s*:\s*(.+)$", text, re.IGNORECASE | re.DOTALL)
        site = self.roster.find_site(m.group(1)) if m else None
        if msg.forwarded:
            if site:  # "Kamorta: binding wire 25 kg" — the site named up front
                body = Content(m.group(2), content.attachments, content.source, content.heard, content.saved_path)
                return self._group_requirement(p, body, site.code, forwarded=True)
            return self._group_requirement(p, content, forwarded=True)
        if msg.kind in ("image", "document") and BILL_WORDS.search(text):
            if p in self.roster.bill_recorders():
                return self._bill_input(p, content)
            return self._bills_go_to_accounts(p)
        if msg.kind == "text":
            if self._common_command(p, text) or self._edit_open_item(p, text):
                return
            if site:  # "Nicobar: cement 50 bag" — typed for a site, e.g. after a phone call
                return self._group_requirement(p, Content(m.group(2), [], "text"), site.code, forwarded=False)
            return self._text(p, render.help_text(p, self.roster))
        # A photo or voice note sent directly (not forwarded): a requirement for a site.
        self._group_requirement(p, content, forwarded=False)

    # ================================================================ accounts (Krishna)

    def _as_accounts(self, p: Person, msg: Incoming) -> None:
        state, data = self.db.get_state(p.phone)
        content = self._content(msg) if msg.kind != "text" else Content(msg.text, [], "text")
        text = content.text.strip()
        t = text.lower()
        if state == "AWAIT_TALLY" and msg.kind != "text":
            self.db.set_state(p.phone, "")
        if state == "AWAIT_TALLY" and msg.kind == "text":
            self.db.set_state(p.phone, "")
            m = TALLY_RE.match(text)
            bill = store.load_bill(self.db, data.get("bill_id", 0))
            if m and re.search(r"\d", m.group(1)) and bill and not re.fullmatch(r"(skip|later|baad mein)", t):
                return self._set_tally(p, bill, m.group(1))
            if re.fullmatch(r"(skip|later|baad mein|no)", t):
                return self._text(p, f"OK. Send *tally {bill.bill_ref if bill else 'BL-…'} <voucher no.>* when it's in Tally.")
        if msg.kind in ("image", "document"):
            return self._bill_input(p, content)  # accounts photographs bills; a second page joins the first
        if msg.kind == "text" and "\n" in text and re.match(r"^\s*(bill|invoice|cash ?memo|challan)\b", t):
            return self._bill_input(p, content)
        if msg.kind == "text" and (self._common_command(p, text)):
            return
        if re.fullmatch(r"(pending|slips)", t):
            return self._show_pending(p)
        self._text(p, render.help_text(p, self.roster))

    def _set_tally(self, p: Person, bill, voucher: str) -> None:
        voucher = voucher.strip().upper()[:25]
        clash = self.db.one("SELECT bill_ref FROM bills WHERE tally_ref = ? AND id != ? AND status = 'RECORDED'",
                            (voucher, bill.id))
        self.db.run("UPDATE bills SET tally_ref = ?, tally_at = ? WHERE id = ?", (voucher, clock.now_iso(), bill.id))
        self.db.audit(p.phone, "bill_tally", bill.bill_ref, voucher=voucher, previous=bill.tally_ref)
        enqueue(self.db, "bill", bill.id)
        msg = f"📒 {bill.bill_ref} ({bill.vendor}) — Tally voucher *{voucher}* saved."
        if clash:
            msg += f"\n⚠️ The same voucher number is already on {clash['bill_ref']}. Please check."
        self._text(p, msg)

    # ================================================================ forwarded from the group

    def _group_requirement(self, p: Person, content: Content, site_code: str | None = None, forwarded: bool = True) -> None:
        site = self.roster.site(site_code) if site_code else self.roster.find_site_in_text(content.text)
        if forwarded:
            return self._log_forwarded(p, content, site)
        if site is None:
            return self._ask_site(p, "req", content, "Which site is this requirement for?")
        engineers = self.roster.engineers_for(site.code)
        self._requisition_input(p, None, site.code, engineers[0] if engineers else None, content=content)

    def _log_forwarded(self, p: Person, content: Content, site) -> None:
        """Abbas forwards the day's group posts, often many at once. Each is logged straight away;
        one summary follows when he stops forwarding, instead of a confirm tap per message."""
        batch = self._batch(p.phone)
        preview = (content.text.strip().splitlines() or [""])[0][:60] or {"voice": "(voice note)"}.get(content.source, "(photo)")
        if p.role != "logistics" and re.search(r"\b(dispatch(?:ed)?|loaded|handed over|departed|shipped)\b", content.text,
                                               re.IGNORECASE):
            # Abbas's own dispatch posts in the group are not requirements; he sends dispatches to the bot himself.
            batch["skipped"].append(f"{preview} (dispatch post)")
            self.db.kv_set(f"batch:{p.phone}", json.dumps(batch))
            return self._arm_flush(p.phone)
        parsed = self.parser.parse_requisition(content.text, site.name if site else "", store.known_item_keys(self.db),
                                               None, content.attachments)
        if not parsed.items:  # chat, reminders, "ok sir"
            batch["skipped"].append(preview)
        elif site is None:  # keep what was read; ask for the site in the summary
            token = f"{self.db.next_counter('stash'):x}"
            self.db.kv_set(f"stash:{token}", json.dumps({
                "text": content.text, "source": content.source, "path": content.saved_path, "preview": preview,
                "needed_by": parsed.needed_by, "urgent": parsed.urgent,
                "items": [vars(i) for i in parsed.items]}))
            batch["unassigned"].append(token)
        else:
            batch["reqs"].append(self._auto_requisition(p, site.code, content, parsed))
        self.db.kv_set(f"batch:{p.phone}", json.dumps(batch))
        self._arm_flush(p.phone)

    def _batch(self, phone: str) -> dict:
        raw = self.db.kv_get(f"batch:{phone}")
        return json.loads(raw) if raw else {"reqs": [], "skipped": [], "unassigned": []}

    def _arm_flush(self, phone: str) -> None:
        if self.s.forward_batch_seconds <= 0:
            return self._flush_batch(phone)
        old = self._timers.pop(phone, None)
        if old:
            old.cancel()

        def fire():
            with self.lock:
                self._flush_batch(phone)
            self.sync_soon()

        t = threading.Timer(self.s.forward_batch_seconds, fire)
        t.daemon = True
        self._timers[phone] = t
        t.start()

    def flush_batches(self) -> None:
        with self.lock:
            for row in self.db.q("SELECT k FROM kv WHERE k LIKE 'batch:%'"):
                self._flush_batch(row["k"].split(":", 1)[1])

    def _flush_batch(self, phone: str) -> None:
        t = self._timers.pop(phone, None)
        if t:
            t.cancel()
        batch = self._batch(phone)
        self.db.run("DELETE FROM kv WHERE k = ?", (f"batch:{phone}",))
        p = self.roster.person(phone)
        if p is None or not any(batch.values()):
            return
        reqs = [store.load_requisition(self.db, rid) for rid in batch["reqs"]]
        n_msgs = len(reqs) + len(batch["skipped"]) + len(batch["unassigned"])
        lines = [f"📥 *Logged from the group* — {n_msgs} message{'s' if n_msgs != 1 else ''}"]
        by_site: dict[str, list] = {}
        for r in reqs:
            by_site.setdefault(r.site_code, []).append(r)
        for site in self.roster.sites:
            for r in by_site.get(site.code, []):
                lines += ["", f"📍 *{site.name.upper()}* — {r.req_no}" + (" 🔴 URGENT" if r.urgent else "")]
                lines += [f"{it.ref} {it.name} — {qty(it.qty) + ' ' + it.unit if it.qty else 'qty ?'}" for it in r.items]
        if batch["skipped"]:
            lines += ["", "⚪ No materials found, not logged: " + "; ".join(f"\"{s}\"" for s in batch["skipped"][:5])]
        if reqs and reqs[0].items:
            ref = reqs[0].items[0].ref
            lines += ["", f"To fix: *{ref} 60 {reqs[0].items[0].unit}* (change qty) · *remove {ref}*"]
        summary = "\n".join(lines)
        if reqs:
            # One message: what was logged, and the consolidated list ready to print.
            ready = self._list_ready_line(p, reqs)
            one_site = f"For one site send *list {self.roster.site_name(reqs[0].site_code).lower()}*."
            body = f"{summary}\n\n{ready}\n{one_site}"
            if len(body) > 1000:
                self._text(p, summary)
                body = f"{ready}\n{one_site}"
            self._buttons(p, body, [("DOC:list:ALL", "🖨 Full list (A4)")], kind="list")
            self._tell(self.roster.by_role("logistics"), ready, [("DOC:list:ALL", "📄 Full list"),
                                                                  ("DOC:rec:", "🔗 Records")],
                       skip=(p.phone,), kind="list")
        elif batch["skipped"]:
            self._text(p, summary)
        for token in batch["unassigned"]:
            stash = json.loads(self.db.kv_get(f"stash:{token}") or "{}")
            self._ask_site_for(p, token, stash.get("preview", ""))
        # The site's own people see what was logged for them — the check on whoever forwarded it.
        for site_code, rs in by_site.items():
            items = "\n".join(f"{it.ref} {it.name} — {qty(it.qty)} {it.unit}" for r in rs for it in r.items)
            for e in self.roster.engineers_for(site_code):
                self._notify(e, f"Requirements logged for {self.roster.site_name(site_code)}", lambda e=e, items=items: self._text(
                    e, f"ℹ️ {p.name} logged these requirements for {self.roster.site_name(site_code)} from the group:\n\n"
                       f"{items}\n\nIf anything is wrong, tell {p.name}."))

    def _list_ready_line(self, p: Person, reqs) -> str:
        pending = store.open_items(self.db)
        per_site = " · ".join(f"{self.roster.site_name(s.code)} {n}" for s in self.roster.sites
                              if (n := sum(1 for i in pending if i["site_code"] == s.code)))
        new = sum(len(r.items) for r in reqs)
        return (f"📋 *Consolidated list ready* — {render.n_items(len(pending))} pending ({per_site}), "
                f"{new} new from {p.name}.")

    def _ask_site_for(self, p: Person, token: str, preview: str) -> None:
        if len(self.roster.sites) <= 3:
            self._buttons(p, f"Which site is this for?\n_{preview}_", [(f"SITE:{s.code}:{token}", s.name) for s in self.roster.sites])
        else:
            self._text(p, f"Which site is this for? Forward it again with the site name.\n_{preview}_")

    def _auto_requisition(self, p: Person, site_code: str, content: Content, parsed) -> int:
        engineers = self.roster.engineers_for(site_code)
        req_id = self._insert_requisition(p, site_code, engineers[0] if engineers else None, "group", content, parsed)
        req = self._assign_numbers(store.load_requisition(self.db, req_id))
        self.db.audit(p.phone, "req_logged_from_group", req.req_no, items=len(req.items))
        enqueue(self.db, "req", req.id)
        return req_id

    def _insert_requisition(self, sender: Person, site_code: str, engineer: Person | None, source: str,
                            content: Content, parsed) -> int:
        now = clock.now_iso()
        with self.db.transaction():
            req_id = self.db.run(
                "INSERT INTO requisitions(site_code, engineer_phone, engineer_name, entered_by_phone, status, source, "
                "raw_text, needed_by, urgent, media_link, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (site_code, engineer.phone if engineer else f"site:{site_code}",
                 engineer.name if engineer else f"{self.roster.site_name(site_code)} site", sender.phone, DRAFT, source,
                 content.text, parsed.needed_by, int(parsed.urgent), content.saved_path, now, now))
            for n, it in enumerate(parsed.items, start=1):
                self.db.run(
                    "INSERT INTO req_items(requisition_id, line_no, name, item_key, qty, unit, spec) VALUES (?,?,?,?,?,?,?)",
                    (req_id, n, it.name, it.item_key or norm_key(it.name), it.qty, norm_unit(it.unit), it.spec))
        if content.saved_path and self.gsync:
            enqueue(self.db, "file", f"{content.saved_path}|Originals/{self.roster.site_name(site_code)}/{clock.now().strftime('%Y-%m')}")
        return req_id

    def _assign_numbers(self, req):
        site = self.roster.site(req.site_code)
        now = clock.now_iso()
        with self.db.transaction():
            req_no = f"REQ-{site.code}-{self.db.next_counter(f'req:{site.code}'):04d}"
            for it in req.items:
                self.db.run("UPDATE req_items SET ref = ? WHERE id = ?", (f"{site.letter}{self.db.next_counter(f'ref:{site.code}')}", it.id))
            self.db.run("UPDATE requisitions SET req_no = ?, status = 'SUBMITTED', submitted_at = ?, updated_at = ? WHERE id = ?",
                        (req_no, now, now, req.id))
        return store.load_requisition(self.db, req.id)

    def _edit_open_item(self, p: Person, text: str) -> bool:
        """'remove N12' / 'N12 60 bag' — fix what was logged, before it goes on a slip."""
        letters = "".join(s.letter for s in self.roster.sites)
        draft_id = store.draft_slip_id(self.db, p.phone)
        if draft_id:  # while drafting a slip, refs in a message are slip edits
            on_slip = {l.ref for l in store.load_slip(self.db, draft_id).lines if l.ref}
            if on_slip & {r.upper() for r in re.findall(rf"[{letters}]\d+", text, re.IGNORECASE)}:
                return False
        m = re.fullmatch(rf"\s*(?:remove|cancel|delete|hatao)\s+((?:[{letters}]\d+[\s,]*)+)", text, re.IGNORECASE)
        if m:
            refs = [r.upper() for r in re.findall(rf"[{letters}]\d+", m.group(1), re.IGNORECASE)]
            done = []
            for ref in refs:
                it = store.item_by_ref(self.db, ref)
                if it and it["status"] == "OPEN":
                    self.db.run("UPDATE req_items SET status = 'CANCELLED' WHERE id = ?", (it["id"],))
                    enqueue(self.db, "req", it["requisition_id"])
                    done.append(f"{ref} {it['name']}")
            self.db.audit(p.phone, "req_items_cancel", ",".join(refs))
            self._text(p, ("🗑 Removed: " + ", ".join(done)) if done else "Nothing removed — those refs are not open.")
            return True
        units = "|".join(sorted({*UNITS, "bags", "nos", "pcs", "ton", "tons", "kgs"}, key=len, reverse=True))
        m = re.fullmatch(rf"\s*([{letters}]\d+)\s+(?:qty\s*)?(\d+(?:\.\d+)?)\s*({units})\.?\s*", text, re.IGNORECASE)
        if m:
            it = store.item_by_ref(self.db, m.group(1).upper())
            if not it or it["status"] != "OPEN":
                self._text(p, f"{m.group(1).upper()} is not an open requirement.")
                return True
            self.db.run("UPDATE req_items SET qty = ?, unit = ? WHERE id = ?", (float(m.group(2)), norm_unit(m.group(3)), it["id"]))
            enqueue(self.db, "req", it["requisition_id"])
            self.db.audit(p.phone, "req_item_edit", it["ref"], qty=float(m.group(2)), unit=m.group(3))
            self._text(p, f"✏️ {it['ref']} {it['name']} — now {m.group(2)} {norm_unit(m.group(3))}.")
            return True
        return False

    def _ask_site(self, p: Person, kind: str, content: Content, question: str) -> None:
        mime = content.attachments[0][1] if content.attachments else ""
        self.db.set_state(p.phone, "AWAIT_SITE", {"kind": kind, "text": content.text, "source": content.source,
                                                  "heard": content.heard, "path": content.saved_path, "mime": mime})
        preview = content.text.strip().splitlines()[0][:80] if content.text.strip() else "(photo)"
        if len(self.roster.sites) <= 3:
            self._buttons(p, f"{question}\n_{preview}_", [(f"SITE:{s.code}", s.name) for s in self.roster.sites])
        else:
            self._text(p, f"{question} Reply with the site name.\n_{preview}_")

    def _site_chosen(self, p: Person, site_code: str, token: str | None = None) -> None:
        if token is not None:  # a forwarded message that named no site
            raw = self.db.kv_get(f"stash:{token}")
            self.db.run("DELETE FROM kv WHERE k = ?", (f"stash:{token}",))
            if not raw or not self.roster.site(site_code):
                return self._text(p, "Already done.")
            data = json.loads(raw)
            parsed = ReqParse(items=[ParsedItem(**i) for i in data["items"]], needed_by=data["needed_by"], urgent=data["urgent"])
            content = Content(data["text"], [], data["source"], "", data.get("path", ""))
            batch = self._batch(p.phone)
            batch["reqs"].append(self._auto_requisition(p, site_code, content, parsed))
            self.db.kv_set(f"batch:{p.phone}", json.dumps(batch))
            return self._flush_batch(p.phone)
        state, data = self.db.get_state(p.phone)
        self.db.set_state(p.phone, "")
        if state != "AWAIT_SITE" or not self.roster.site(site_code):
            return self._text(p, "That question has expired. Please forward the message again.")
        attachments = []
        if data.get("path") and data.get("mime") and Path(data["path"]).exists():
            attachments = [(Path(data["path"]).read_bytes(), data["mime"])]
        content = Content(data["text"], attachments, data["source"], data.get("heard", ""), data.get("path", ""))
        if data["kind"] == "dispatch":
            return self._dispatch_report(p, content, site_code)
        self._group_requirement(p, content, site_code, forwarded=data["source"] == "group")

    def _open_list(self, p: Person, site_code: str | None = None) -> None:
        items = [i for i in store.open_items(self.db) if site_code is None or i["site_code"] == site_code]
        if p.role == "logistics":
            self._text(p, render.open_list(items, self.roster, site_code))  # refs to dictate the plan from
        elif items:
            per_site = " · ".join(f"{self.roster.site_name(s.code)} {n}" for s in self.roster.sites
                                  if (n := sum(1 for i in items if i["site_code"] == s.code)))
            self._text(p, f"📋 *Pending: {render.n_items(len(items))}* — {per_site}." +
                          ("" if site_code else f"\nFor one site send *list {self.roster.site_name(items[0]['site_code']).lower()}*."))
        else:
            self._text(p, "✅ No open requirements" + (f" for {self.roster.site_name(site_code)}." if site_code else "."))
        if items:
            self._send_list_pdf(p, site_code)

    def _slip_input(self, p: Person, text: str) -> None:
        draft_id = store.draft_slip_id(self.db, p.phone)
        draft = store.load_slip(self.db, draft_id) if draft_id else None
        open_items = store.open_items(self.db)
        current = None
        if draft:
            current = [ParsedSlipLine(l.ref or "", l.site_code, l.name, l.item_key, l.qty, l.unit, l.vendor, l.rate,
                                      action=l.action, remark=l.remark, company=l.company)
                       for l in draft.lines + draft.notes]
            # items already on this draft are still "open" for the parser's purposes
            open_refs = {it["ref"] for it in open_items}
            for l in draft.lines + draft.notes:
                if l.ref and l.ref not in open_refs:
                    it = store.item_by_ref(self.db, l.ref)
                    if it:
                        open_items.append(it)
        if not open_items and not current and not re.search(r"\d", text):
            return self._text(p, "There are no open requirements right now, and that didn't look like a purchase line.\n"
                                 "Send *help* to see what I can do.")
        vendors = list(dict.fromkeys([v.name for v in self.roster.vendors] + store.recent_vendor_names(self.db)))
        kw = {"companies": self.roster.company_choices()} if self.roster.multi_company else {}
        parsed = self.parser.parse_slip(text, open_items, vendors, [(s.code, s.name) for s in self.roster.sites],
                                        store.known_item_keys(self.db), current, **kw)
        lines, notes, problems = self._validate_slip_lines(parsed.lines, draft_id)
        problems += [f"Not understood: \"{u}\"" for u in parsed.unclear[:5]]
        if not lines and not notes:
            msg = "I couldn't make a purchase list from that."
            if problems:
                msg += "\n\n" + "\n".join(f"• {x}" for x in problems)
            msg += ("\n\nSay for each item where to buy it, e.g.\n_N17 N18 Om Traders_\n_N19 to N22 Hira Metals_\n"
                    "_N23 not available_\n_N24 already sent by MV Campbell Bay_\n_N25 not needed_\n"
                    "A voice note works too. Prices are optional.")
            return self._text(p, msg)
        now = clock.now_iso()
        with self.db.transaction():
            if draft_id is None:
                no = store.slip_no(self.db.next_counter("slip"))
                draft_id = self.db.run(
                    "INSERT INTO slips(slip_no, status, prepared_by_phone, prepared_by_name, raw_text, created_at, updated_at) "
                    "VALUES (?,?,?,?,?,?,?)", (no, DRAFT, p.phone, p.name, text, now, now))
            else:
                self.db.run("UPDATE slips SET raw_text = raw_text || char(10) || '---' || char(10) || ?, updated_at = ? "
                            "WHERE id = ?", (text, now, draft_id))
                self.db.run("DELETE FROM slip_lines WHERE slip_id = ?", (draft_id,))
            # Purchase lines are numbered 1..n: the approver refers to them ("3 nahi"). Notes carry no number.
            for n, l in enumerate(lines + notes, start=1):
                self.db.run(
                    "INSERT INTO slip_lines(slip_id, line_no, site_code, req_item_id, name, item_key, qty, unit, vendor, rate, "
                    "amount, requested_qty, last_rate, last_rate_date, last_vendor, last_rate_name, flags, action, remark, "
                    "company) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (draft_id, n if l["action"] == BUY else 0, l["site_code"], l["req_item_id"], l["name"], l["item_key"],
                     l["qty"], l["unit"], l["vendor"], l["rate"], l["amount"], l["requested_qty"], l["last_rate"],
                     l["last_rate_date"], l["last_vendor"], l["last_rate_name"], l["flags"], l["action"], l["remark"],
                     l.get("company", "")),
                )
        slip = store.load_slip(self.db, draft_id)
        self.db.audit(p.phone, "slip_draft", slip.slip_no, lines=len(slip.lines), notes=len(slip.notes), est=slip.total)
        self._show_draft(p, slip, note=parsed.note, problems=problems)

    def _show_draft(self, p: Person, slip: Slip, note: str = "", problems: list[str] | None = None) -> None:
        """The draft list, then its buttons. With several companies, Send appears only once every line says
        which company it is for: the indent, and so the shop's GST bill, is in that company's name."""
        body = render.slip_text(slip, self.roster, "draft")
        if note:
            body = f"_{note}_\n\n" + body
        if problems:
            body += "\n\n❓ " + "\n❓ ".join(problems)
        self._text(p, body, kind="slip", entity=f"slip:{slip.id}:{slip.version}")
        missing = slip.missing_company() if self.roster.multi_company else []
        if missing:
            cos = self.roster.companies
            ask = (f"🏢 *Which company is this for?* {render.n_items(len(missing))} without a company.\n"
                   f"Tap one for {'all of them' if len(missing) == len(slip.lines) else 'those'}, or say it per item, "
                   f"e.g. _{missing[0].ref or missing[0].line_no} {cos[-1].code}_.")
            buttons = [(f"SL_CO:{slip.id}:{c.code}", c.label) for c in cos[:3]]
            if len(buttons) < 3:
                buttons.append((f"SL_X:{slip.id}", "🗑 Discard"))
            return self._buttons(p, render.slip_short(slip) + "\n\n" + ask, buttons, kind="slip",
                                 entity=f"slip:{slip.id}:{slip.version}")
        send = "📤 Send for approval" if slip.lines else "📤 Record"
        hint = ("Send more lines or changes, or send it for approval." if slip.lines else
                "Nothing here needs approval. Tap Record to update the sites, or send more lines.")
        self._buttons(p, render.slip_short(slip) + "\n\n" + hint,
                      [(f"SL_SEND:{slip.id}", send), (f"SL_EDIT:{slip.id}", "✏️ Change"),
                       (f"SL_X:{slip.id}", "🗑 Discard")], kind="slip", entity=f"slip:{slip.id}:{slip.version}")

    def _company_flag(self, site_code: str, company: str) -> Flag | None:
        """A line for a company other than the one its project belongs to (when the roster says so)."""
        site = self.roster.site(site_code)
        if not (self.roster.multi_company and site and site.company and company) or site.company == company:
            return None
        return Flag("OTHER_COMPANY", f"{site.name} is a {self.roster.company_of(site.company).core} project; "
                                     f"this is for {self.roster.company_of(company).core}")

    def _set_draft_company(self, p: Person, slip: Slip, code: str, only_missing: bool = True) -> None:
        co = self.roster.company_by_code(code)
        if co is None:
            return self._text(p, "I don't know that company.")
        changed = 0
        with self.db.transaction():
            for l in slip.lines:
                if only_missing and l.company:
                    continue
                flags = [f for f in l.flags if f.code != "OTHER_COMPANY"]
                if (f := self._company_flag(l.site_code, co.code)):
                    flags.append(f)
                self.db.run("UPDATE slip_lines SET company = ?, flags = ? WHERE id = ?",
                            (co.code, json.dumps([f.to_dict() for f in flags], ensure_ascii=False), l.id))
                changed += 1
            self._renumber_draft(slip.id)
            self.db.run("UPDATE slips SET updated_at = ? WHERE id = ?", (clock.now_iso(), slip.id))
        self.db.audit(p.phone, "slip_company", slip.slip_no, company=co.code, lines=changed)
        self._show_draft(p, store.load_slip(self.db, slip.id),
                         note=f"🏢 {render.n_items(changed)} set to {co.name}" if changed else "")

    def _renumber_draft(self, slip_id: int) -> None:
        """Keep each shop-and-company group together and numbered 1..n, as the approver will see it."""
        rows = self.db.q("SELECT id, vendor, company, site_code FROM slip_lines WHERE slip_id = ? AND action = ? "
                         "ORDER BY line_no, id", (slip_id, BUY))
        order = {s.code: i for i, s in enumerate(self.roster.sites)}
        shops: dict[str, int] = {}
        cos: dict[tuple[str, str], int] = {}
        for r in rows:
            shops.setdefault(r["vendor"].strip().lower(), len(shops))
            cos.setdefault((r["vendor"].strip().lower(), r["company"]), len(cos))
        rows = sorted(rows, key=lambda r: (shops[r["vendor"].strip().lower()],
                                           cos[(r["vendor"].strip().lower(), r["company"])],
                                           order.get(r["site_code"], 99)))
        for n, r in enumerate(rows, start=1):
            self.db.run("UPDATE slip_lines SET line_no = ? WHERE id = ?", (n, r["id"]))

    def _validate_slip_lines(self, parsed: list[ParsedSlipLine],
                             slip_id: int | None) -> tuple[list[dict], list[dict], list[str]]:
        """Check the plan. Returns (purchase lines, notes, problems)."""
        out: list[dict] = []
        notes: list[dict] = []
        problems: list[str] = []
        seen_refs: set[str] = set()
        known_vendors = store.known_vendor_names(self.db)
        for pl in parsed:
            item = None
            if pl.ref:
                item = store.item_by_ref(self.db, pl.ref)
                in_this_draft = item and slip_id and self.db.one(
                    "SELECT 1 FROM slip_lines WHERE slip_id = ? AND req_item_id = ?", (slip_id, item["id"]))
                if not item or item["req_status"] != "SUBMITTED" or (item["status"] != "OPEN" and not in_this_draft):
                    problems.append(f"{pl.ref} is not an open requirement (see *list*)")
                    continue
                if pl.ref in seen_refs:
                    problems.append(f"{pl.ref} appears twice — kept the first")
                    continue
                seen_refs.add(pl.ref)
            action = pl.action if pl.action in (BUY, PENDING_STOCK, SENT, DROP) else BUY
            if action != BUY:
                if not item:
                    problems.append(f"\"{pl.name}\" isn't an open requirement, so it can't be marked "
                                    f"{render.NOTE_WORDS[action]}")
                    continue
                notes.append({
                    "site_code": item["site_code"], "req_item_id": item["id"], "name": item["name"],
                    "item_key": item["item_key"], "qty": item["qty"], "unit": item["unit"], "vendor": "", "rate": 0,
                    "amount": 0, "requested_qty": item["qty"], "last_rate": None, "last_rate_date": None,
                    "last_vendor": None, "last_rate_name": None, "flags": "[]", "action": action,
                    "remark": pl.remark.strip(),
                })
                continue
            site_code = item["site_code"] if item else pl.site_code
            if not self.roster.site(site_code):
                problems.append(f"Which site is \"{pl.name}\" for? Add the site name, e.g. \"{pl.name} Nicobar ...\"")
                continue
            name = pl.name or (item["name"] if item else "")
            unit = norm_unit(pl.unit or (item["unit"] if item else "nos"))
            key = (item["item_key"] if item and (not pl.item_key or pl.item_key == item["item_key"]) else pl.item_key) or norm_key(name)
            q = pl.qty or (item["qty"] if item else 0)
            if q <= 0:
                problems.append(f"Quantity missing for \"{name}\"")
                continue
            if not pl.vendor.strip():
                problems.append(f"Which shop for \"{name}\"? e.g. \"{item['ref'] if item else name} Om Traders\"")
                continue
            rate = pl.rate if pl.rate > 0 else (pl.lump_sum / q if pl.lump_sum > 0 else 0)
            vendor_match = self.roster.match_vendor(pl.vendor)
            vendor = vendor_match.name if vendor_match else pl.vendor.strip()
            if self.roster.multi_company:
                co = self.roster.company_by_code(pl.company)
                company = co.code if co else ""  # asked for before the list can be sent
            else:
                company = self.roster.company.code
            out.append({
                "site_code": site_code, "req_item_id": item["id"] if item else None, "name": name, "item_key": key,
                "qty": q, "unit": unit, "vendor": vendor, "rate": round(rate, 2), "amount": round(q * rate, 2),
                "requested_qty": item["qty"] if item else None, "action": BUY, "remark": pl.remark.strip(),
                "company": company,
                "_item": item, "_known_vendor": bool(vendor_match) or vendor.lower() in known_vendors,
            })
        self._attach_last_rates(out, slip_id)
        for l in out:
            item = l.pop("_item")
            flags: list[Flag] = []
            if l["rate"] > 0 and l["last_rate"] and l["rate"] > l["last_rate"] * (1 + self.s.price_alert_pct / 100):
                pct = (l["rate"] / l["last_rate"] - 1) * 100
                flags.append(Flag("PRICE_UP", f"Rate {inr(l['rate'])} is {pct:.1f}% above last {inr(l['last_rate'])} "
                                              f"({l['last_vendor']}, {clock.fmt(l['last_rate_date'], with_time=False)})"))
            if item and l["unit"] == norm_unit(item["unit"]) and l["qty"] > item["qty"] + 1e-9:
                flags.append(Flag("QTY_OVER", f"Buying {qty(l['qty'])} {l['unit']}; site asked for {qty(item['qty'])}"))
            if not item:
                flags.append(Flag("NOT_REQUESTED", "Not requested by any site engineer"))
            if not l.pop("_known_vendor"):
                flags.append(Flag("NEW_VENDOR", f"New shop \"{l['vendor']}\" — not bought from before"))
            recent = store.recent_purchase(self.db, l["item_key"], l["site_code"], self.s.recent_purchase_days,
                                           exclude_slip=slip_id)
            if recent:
                flags.append(Flag("RECENT_PURCHASE", f"Already bought {qty(recent['qty'])} {recent['unit']} for "
                                                     f"{self.roster.site_name(l['site_code'])} on "
                                                     f"{clock.fmt(recent['decided_at'], with_time=False)} ({recent['slip_no']})"))
            if item and item["by_logistics"]:
                flags.append(Flag("ENTERED_BY_LOGISTICS", "Requirement was entered by logistics, not by the site engineer"))
            if (f := self._company_flag(l["site_code"], l["company"])):
                flags.append(f)
            l["flags"] = json.dumps([f.to_dict() for f in flags], ensure_ascii=False)
        # One purchase indent per shop and company: lines are grouped by shop (in the order he named them), then
        # by company, then by site, and numbered 1..n in that order so "3 nahi" points at what the approver sees.
        order = {s.code: i for i, s in enumerate(self.roster.sites)}
        shops: dict[str, int] = {}
        groups: dict[tuple[str, str], int] = {}
        for l in out:
            shops.setdefault(l["vendor"].strip().lower(), len(shops))
            groups.setdefault((l["vendor"].strip().lower(), l["company"]), len(groups))
        out.sort(key=lambda l: (shops[l["vendor"].strip().lower()], groups[(l["vendor"].strip().lower(), l["company"])],
                                order.get(l["site_code"], 99)))
        notes.sort(key=lambda l: order.get(l["site_code"], 99))
        return out, notes, problems

    def _attach_last_rates(self, lines: list[dict], slip_id: int | None) -> None:
        """Fill last_rate / last_vendor / last_rate_date / last_rate_name for each purchase line.

        Close name matches are taken directly. For the rest, the closest past items go to the parser to pick
        the same item (or none); its answer is remembered so the same item isn't asked about again."""
        book = RateBook(self.db, exclude_slip=slip_id)
        ask: list[tuple[dict, list]] = []
        for l in lines:
            past = book.last(l["item_key"], l["name"], l["unit"])
            if past is None:
                cache_key = f"ratematch:{l['item_key']}|{l['unit']}"
                cached = self.db.kv_get(cache_key)
                name, _, when = cached.partition("|")
                if cached and (name != "-" or when >= (clock.now() - timedelta(days=7)).date().isoformat()):
                    past = book.by_name(name, l["unit"]) if name != "-" else None
                else:
                    cands = book.candidates(l["item_key"], l["name"], l["unit"])
                    if cands:
                        ask.append((l, cands))
            l["_past"] = past
        if ask:
            try:
                chosen = self.parser.match_rates([
                    {"name": l["name"], "unit": l["unit"],
                     "candidates": [{"name": c.name, "unit": "", "score": c.score} for c in cands]}
                    for l, cands in ask])
            except ParseError as e:
                log.warning("Rate matching failed: %s", e)
                chosen = None
            if chosen is not None:
                today = clock.now().date().isoformat()
                for i, (l, cands) in enumerate(ask):
                    pick = cands[chosen[i]] if i in chosen else None
                    l["_past"] = pick
                    self.db.kv_set(f"ratematch:{l['item_key']}|{l['unit']}", f"{pick.name if pick else '-'}|{today}")
        for l in lines:
            past = l.pop("_past")
            l["last_rate"] = past.rate if past else None
            l["last_vendor"] = past.vendor if past else None
            l["last_rate_date"] = past.date if past else None
            l["last_rate_name"] = past.name if past else None

    def _slip_button(self, p: Person, action: str, slip_id: int, arg: str = "") -> None:
        slip = store.load_slip(self.db, slip_id)
        if slip is None or slip.prepared_by_phone != p.phone:
            return self._text(p, "That slip isn't yours.")
        if slip.status != DRAFT:
            return self._text(p, f"{slip.slip_no} is already {slip.status.lower()}.")
        if action == "SL_EDIT":
            return self._text(p, "Send the change, e.g. \"N17 Hira Metals\", \"N18 not available\", \"remove line 3\"" +
                              (", \"N17 KC\" (company)." if self.roster.multi_company else "."))
        if action == "SL_CO":
            return self._set_draft_company(p, slip, arg)
        if action == "SL_X":
            self.db.run("UPDATE slips SET status = 'CANCELLED', updated_at = ? WHERE id = ?", (clock.now_iso(), slip_id))
            self.db.audit(p.phone, "slip_discard", slip.slip_no)
            return self._text(p, f"🗑 {slip.slip_no} discarded.")
        self._submit_slip(p, slip)

    def _submit_slip(self, p: Person, slip: Slip) -> None:
        now = clock.now_iso()
        if not slip.lines:
            # Only notes (not available / already sent / not needed): nothing to approve, just record them.
            with self.db.transaction():
                self._apply_notes(slip)
                self.db.run("UPDATE slips SET status = 'CANCELLED', updated_at = ? WHERE id = ?", (now, slip.id))
            self._close_finished_requisitions(slip)
            self.db.audit(p.phone, "plan_recorded", slip.slip_no, notes=len(slip.notes))
            self._tell_sites_about_notes(p, slip)
            return self._text(p, f"📝 Recorded: {render.notes_summary(slip.notes)}. Nothing needed approval.")
        if self.roster.multi_company and slip.missing_company():
            return self._show_draft(p, slip, note="Choose the company first - each indent and its bill are in one "
                                                  "company's name.")
        version = slip.version + (1 if slip.submitted_at else 0)
        with self.db.transaction():
            self.db.run("UPDATE slips SET status = 'PENDING', version = ?, submitted_at = ?, updated_at = ?, "
                        "reminded_at = NULL, reminder_count = 0 WHERE id = ?", (version, now, now, slip.id))
            for l in slip.lines:
                if l.req_item_id:
                    self.db.run("UPDATE req_items SET status = 'IN_SLIP' WHERE id = ?", (l.req_item_id,))
            self._apply_notes(slip)
        self._close_finished_requisitions(slip)
        slip = store.load_slip(self.db, slip.id)
        path = Path(self.s.pdf_dir) / f"{slip.slip_no}_v{slip.version}_PENDING.pdf"
        render_slip_pdf(slip, self.roster, path)
        self.db.run("UPDATE slips SET pdf_path = ? WHERE id = ?", (str(path), slip.id))
        self.db.audit(p.phone, "slip_submit", slip.slip_no, version=slip.version, est=slip.total, notes=len(slip.notes))
        enqueue(self.db, "slip", slip.id)
        approvers = self.roster.by_role("approver")
        delivery = {a.name: self._send_approval_card(a, slip, str(path)) for a in approvers}
        self._tell_sites_about_notes(p, slip)
        shops = render.n_word(len(slip.shops()), "indent")
        msg = (f"📤 *{slip.slip_no}* ({render.n_items(len(slip.lines))}, {shops}, est. {inr(slip.total)}) sent to "
               f"{', '.join(a.name for a in approvers)} for approval." if approvers else
               f"⚠️ *{slip.slip_no}* is waiting for approval, but no approver is set up in the roster.")
        for name, how in delivery.items():
            if how == "template":
                msg += (f"\nℹ️ {name} hasn't messaged the Purchase Desk in the last 24 hours, so WhatsApp only allows a "
                        f"short notification. {name} sees the list after tapping *Show details* on it. Call if it's urgent.")
            elif how == "failed":
                msg += f"\n⚠️ WhatsApp could not reach {name}. Please call."
        self._text(p, msg)
        flags = sum(len(l.flags) for l in slip.lines)
        self._tell(self.roster.overseers(),
                   f"⏳ *{slip.slip_no}* — {shops} ({render.n_items(len(slip.lines))}, est. {inr(slip.total)}) sent by "
                   f"{p.name} to {', '.join(a.name for a in approvers)} for approval"
                   + (f" · ⚠️ {flags} alert{'s' if flags != 1 else ''}" if flags else "") + ".",
                   [(f"DOC:slip:{slip.id}", "📄 Purchase list"), (f"DOC:rec:{slip.slip_no}", "🔗 Records")],
                   skip=tuple(a.phone for a in approvers) + (p.phone,))

    def _apply_notes(self, slip: Slip) -> None:
        """Not available: stays open with the reason. Already sent / not needed: closed with the reason."""
        day = clock.fmt(clock.now_iso(), with_time=False)
        for n in slip.notes:
            if not n.req_item_id:
                continue
            if n.action == PENDING_STOCK:
                note = f"Not available ({day})" + (f": {n.remark}" if n.remark else "")
                self.db.run("UPDATE req_items SET status = 'OPEN', note = ? WHERE id = ?", (note, n.req_item_id))
            else:
                status = "SENT" if n.action == SENT else "DROPPED"
                self.db.run("UPDATE req_items SET status = ?, note = ? WHERE id = ?", (status, n.remark, n.req_item_id))

    def _tell_sites_about_notes(self, p: Person, slip: Slip) -> None:
        for site in dict.fromkeys(n.site_code for n in slip.notes):
            rows = [render.note_line(n) for n in slip.notes if n.site_code == site]
            text = f"📝 *{p.name}* on your requirements ({self.roster.site_name(site)}):\n" + "\n".join(rows)
            for e in self.roster.engineers_for(site):
                self._notify(e, f"Update on your requirements from {p.name}", lambda e=e, t=text: self._text(e, t))

    def _approval_summary(self, slip: Slip) -> str:
        return (f"Purchase list {slip.slip_no} ({render.n_word(len(slip.shops()), 'indent')}, "
                f"{render.n_items(len(slip.lines))}, est. {inr(slip.total)}) is waiting for your approval")

    def _send_approval_card(self, a: Person, slip: Slip, pdf_path: str, prefix: str = "") -> str:
        entity = f"slip:{slip.id}:{slip.version}"

        def send():
            # Two messages: the plan, shop by shop; then the buttons, with the printable PDF on the same message.
            self._text(a, (prefix + "\n\n" if prefix else "") + render.slip_text(slip, self.roster, "for your approval"),
                       kind="approval", entity=entity)
            self._buttons(a, render.approval_prompt(slip),
                          [(f"AP_YES:{slip.id}:{slip.version}", "✅ Approve all"),
                           (f"AP_NO:{slip.id}:{slip.version}", "❌ Reject"),
                           (f"AP_ASK:{slip.id}:{slip.version}", "❓ Ask logistics")],
                          kind="approval", entity=entity, header_path=pdf_path if Path(pdf_path).is_file() else "")

        return self._notify(a, self._approval_summary(slip), send, entity)

    def _withdraw_slip(self, p: Person, number: int) -> None:
        slip = store.slip_by_number(self.db, number)
        if slip is None:
            return self._text(p, f"No slip PS-{number:04d}.")
        if slip.status == DRAFT:
            return self._text(p, f"{slip.slip_no} is already a draft — send your changes.")
        if slip.status != PENDING:
            return self._text(p, f"{slip.slip_no} is {slip.status.lower()} and can't be changed. Make a new slip instead.")
        if store.draft_slip_id(self.db, p.phone):
            return self._text(p, "You already have a draft slip open. Send it or discard it first.")
        with self.db.transaction():
            self.db.run("UPDATE slips SET status = 'DRAFT', updated_at = ? WHERE id = ?", (clock.now_iso(), slip.id))
            for l in slip.lines:
                if l.req_item_id:
                    self.db.run("UPDATE req_items SET status = 'OPEN' WHERE id = ?", (l.req_item_id,))
            for n in slip.notes:  # applied again when the revised list is sent
                if n.req_item_id:
                    self.db.run("UPDATE req_items SET status = 'OPEN', note = '' WHERE id = ?", (n.req_item_id,))
                    self.db.run("UPDATE requisitions SET status = 'SUBMITTED' WHERE id = "
                                "(SELECT requisition_id FROM req_items WHERE id = ?)", (n.req_item_id,))
        self.db.audit(p.phone, "slip_withdraw", slip.slip_no)
        for a in self.roster.by_role("approver"):
            self._notify(a, f"{slip.slip_no} withdrawn by {p.name}",
                         lambda a=a: self._text(a, f"↩️ {p.name} pulled back *{slip.slip_no}* to make changes. "
                                                   "Ignore the earlier copy — a revised one will follow."))
        self._text(p, f"✏️ {slip.slip_no} is a draft again. Send your changes, then tap 📤 Send for approval.")

    def _slip_status(self, p: Person) -> None:
        rows = self.db.q("SELECT id FROM slips WHERE status != 'CANCELLED' ORDER BY id DESC LIMIT 10")
        if not rows:
            return self._text(p, "No slips yet.")
        icon = {DRAFT: "✏️", PENDING: "⏳", APPROVED: "✅", PARTIAL: "🟡", REJECTED: "❌"}
        lines = ["🧾 *Recent slips*"]
        for r in rows:
            s = store.load_slip(self.db, r["id"])
            recv = sum(1 for l in s.lines if l.received_qty is not None)
            appr = sum(1 for l in s.lines if l.status == "APPROVED")
            extra = f" · delivered {recv}/{appr}" if s.status in (APPROVED, PARTIAL) else ""
            lines.append(f"{icon.get(s.status, '')} {s.slip_no} {s.status.lower()} · {inr(s.total)}{extra}")
        self._text(p, "\n".join(lines))

    # ================================================================ shop bills

    def _recent(self, iso: str, minutes: int) -> bool:
        return clock.now() - clock.parse(iso) <= timedelta(minutes=minutes)

    def _ask_photo_kind(self, p: Person, content: Content, choices: list[tuple[str, str]] | None = None,
                        question: str = "") -> None:
        mime = content.attachments[0][1] if content.attachments else "image/jpeg"
        self.db.set_state(p.phone, "PHOTO_KIND", {"path": content.saved_path, "mime": mime, "caption": content.text})
        choices = choices or [("PH_BILL", "🧾 Shop bill"), ("PH_REQ", "📋 Requirement list")]
        if not question:
            names = {"PH_BILL": "a shop's bill", "PH_REQ": "a requirement list from a site", "PH_DSP": "a dispatch list",
                     "PH_SLIP": "the signed delivery slip"}
            question = "📷 Is this " + ", or ".join(names[c] for c, _ in choices) + "?"
        self._buttons(p, question, choices, kind="photo")

    def _photo_kind_chosen(self, p: Person, action: str) -> None:
        state, data = self.db.get_state(p.phone)
        if state != "PHOTO_KIND" or not Path(data.get("path", "")).exists():
            return self._text(p, "I don't have that photo any more — please send it again.")
        self.db.set_state(p.phone, "")
        content = Content(data["caption"], [(Path(data["path"]).read_bytes(), data["mime"])], "image",
                          saved_path=data["path"])
        if action == "PH_BILL":
            return self._bill_input(p, content)
        if action == "PH_DSP":
            return self._dispatch_report(p, content)
        if action == "PH_SLIP":
            return self._signed_slip(p, content)
        if p.role == "engineer":
            return self._requisition_input(p, None, p.site, p, content=content)
        self._group_requirement(p, content, forwarded=False)

    def _bill_input(self, p: Person, content: Content) -> None:
        images = list(content.attachments)
        media = [content.saved_path] if content.saved_path and images else []
        draft_id = store.draft_bill_id(self.db, p.phone)
        if draft_id:
            old = store.load_bill(self.db, draft_id)
            if images and self._recent(old.created_at, minutes=15) and not BILL_WORDS.search(content.text or ""):
                # another page of the bill on screen: read all pages together
                earlier = [Path(m) for m in old.media if Path(m).exists()]
                images = [(m.read_bytes(), _mime(m)) for m in earlier] + images
                media = [str(m) for m in earlier] + media
            self.db.run("UPDATE bills SET status = 'CANCELLED' WHERE id = ?", (draft_id,))
        challans = store.open_challans(self.db)
        listing = [{"id": l.id, "name": l.name, "qty": l.qty, "unit": l.unit, "vendor": c.vendor,
                    "challan_no": c.challan_no} for c in challans for l in c.lines]
        parsed = self.parser.parse_bill(content.text, images, listing)
        if not parsed.lines:
            why = ("\n\nNot readable: " + "; ".join(f"\"{u}\"" for u in parsed.unclear[:3])) if parsed.unclear else ""
            return self._text(p, "🧾 I couldn't read any items on that bill. Please send a clearer, straight photo in good "
                                 "light (one photo per page), or type it like:\n_Bill 4521_\n_Cement 50 bag 410_" + why)
        challan = self._challan_for_bill(parsed, challans)
        ch_lines = {l.id: l for l in challan.lines} if challan else {}
        now = clock.now_iso()
        with self.db.transaction():
            ref = f"BL-{self.db.next_counter('bill'):04d}"
            bill_id = self.db.run(
                "INSERT INTO bills(bill_ref, challan_id, vendor, printed_vendor, vendor_bill_no, bill_date, status, tax_total, "
                "grand_total, media, unclear, submitted_by, created_at, buyer, buyer_gstin) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (ref, challan.id if challan else None, challan.vendor if challan else parsed.vendor, parsed.vendor,
                 parsed.bill_no,
                 parsed.bill_date, "DRAFT", parsed.tax_total, parsed.grand_total, json.dumps(media),
                 json.dumps(parsed.unclear, ensure_ascii=False), p.phone, now, getattr(parsed, "buyer", ""),
                 getattr(parsed, "buyer_gstin", "")))
            claimed: dict[int, float] = {}
            for n, bl in enumerate(parsed.lines, start=1):
                line = ch_lines.get(bl.slip_line_id)
                flags = self._bill_line_flags(bl, line, challan, claimed)
                self.db.run(
                    "INSERT INTO bill_lines(bill_id, line_no, name, item_key, qty, unit, rate, amount, slip_line_id, flags) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (bill_id, n, bl.name, line.item_key if line else bl.item_key, bl.qty, bl.unit, bl.rate,
                     bl.amount or round(bl.qty * bl.rate, 2), line.id if line else None,
                     json.dumps([f.to_dict() for f in flags], ensure_ascii=False)))
        bill = store.load_bill(self.db, bill_id)
        self.db.audit(p.phone, "bill_draft", bill.bill_ref, challan=bill.challan_no, total=bill.grand_total)
        self._text(p, render.bill_text(bill, challan, self._bill_warnings(bill, challan), self.roster), kind="bill",
                   entity=f"bill:{bill.id}")
        self._buttons(p, "Is this bill read correctly? If not, send a clearer photo.",
                      [(f"BL_OK:{bill.id}", "✅ Record bill"), (f"BL_X:{bill.id}", "🗑 Discard")], kind="bill",
                      entity=f"bill:{bill.id}")

    def _challan_for_bill(self, parsed, challans: list[Challan]) -> Challan | None:
        """The indent most of the bill's lines belong to; else the only open indent of the shop named on it."""
        by_line = {l.id: c for c in challans for l in c.lines}
        votes: dict[int, int] = {}
        for bl in parsed.lines:
            c = by_line.get(bl.slip_line_id)
            if c:
                votes[c.id] = votes.get(c.id, 0) + 1
        if votes:
            best = max(votes, key=lambda cid: votes[cid])
            return next(c for c in challans if c.id == best)
        if parsed.vendor:
            same = [c for c in challans if _same_shop(parsed.vendor, c.vendor)]
            if len(same) > 1 and self.roster.multi_company:  # the shop has an indent for each company
                co = self._bill_company(getattr(parsed, "buyer", ""), getattr(parsed, "buyer_gstin", ""))
                same = [c for c in same if co and c.company == co.code] or same
            if len(same) == 1:
                return same[0]
        return None

    def _bill_company(self, buyer: str, gstin: str):
        """Which of our companies a bill is made out to: by GSTIN, else by name. None if it can't be told."""
        g = re.sub(r"\s", "", gstin or "").upper()
        if g:
            hit = next((c for c in self.roster.companies if c.gstin and c.gstin == g), None)
            if hit:
                return hit
        names = {c.code for c, _, _ in self.roster.companies_in(buyer or "")}
        return self.roster.company_by_code(names.pop()) if len(names) == 1 else None

    def _bill_line_flags(self, bl, line, challan: Challan | None, claimed: dict[int, float]) -> list[Flag]:
        if line is None:
            where = f"indent {challan.challan_no}" if challan else "any approved indent"
            return [Flag("NOT_APPROVED", f"Not on {where} — was not approved")]
        flags: list[Flag] = []
        already = store.billed_qty(self.db, line.id) + claimed.get(line.id, 0)
        claimed[line.id] = claimed.get(line.id, 0) + bl.qty
        if norm_unit(bl.unit) == norm_unit(line.unit) and bl.qty > line.qty - already + 1e-9:
            extra = f", {qty(already)} already billed" if already else ""
            flags.append(Flag("QTY_OVER", f"Billed {qty(bl.qty)} {bl.unit}; approved {qty(line.qty)} {line.unit}{extra}"))
        limit = 1 + self.s.price_alert_pct / 100
        if line.rate > 0 and bl.rate > line.rate * limit:
            flags.append(Flag("PRICE_UP", f"Rate {inr(bl.rate)} is above the quoted {inr(line.rate)}"))
        elif line.last_rate and bl.rate > line.last_rate * limit:
            pct = (bl.rate / line.last_rate - 1) * 100
            when = clock.fmt(line.last_rate_date, with_time=False) if line.last_rate_date else "Zoho"
            flags.append(Flag("PRICE_UP", f"Rate {inr(bl.rate)} is {pct:.0f}% above last {inr(line.last_rate)} "
                                          f"({line.last_vendor or '-'}, {when})"))
        return flags

    def _bill_warnings(self, bill, challan: Challan | None) -> list[str]:
        out: list[str] = []
        if challan is None:
            out.append("No approved purchase indent matches this bill — this purchase was not approved")
        else:
            if bill.printed_vendor and not _same_shop(bill.printed_vendor, challan.vendor):
                out.append(f"Bill is from \"{bill.printed_vendor}\" but {challan.challan_no} is for {challan.vendor}")
            want = self.roster.company_of(challan.company)
            got = self._bill_company(bill.buyer, bill.buyer_gstin)
            wrong_gstin = bool(bill.buyer_gstin and want.gstin and bill.buyer_gstin != want.gstin)
            if wrong_gstin or (got and got.code != want.code and self.roster.multi_company):
                printed = bill.buyer or ""
                if bill.buyer_gstin:
                    printed += f" (GSTIN {bill.buyer_gstin})"
                out.append(f"Bill is made out to {printed.strip()}, but {challan.challan_no} is for {want.name}"
                           + (f" (GSTIN {want.gstin})" if want.gstin else "")
                           + " — get the shop to correct it before it goes into Tally")
            if challan.valid_until and (challan.decided_at or "") and bill.created_at > challan.valid_until:
                out.append(f"{challan.challan_no} expired on {clock.fmt(challan.valid_until, with_time=False)}")
        if bill.grand_total:
            expect = bill.lines_total + bill.tax_total
            if abs(bill.grand_total - expect) > max(2.0, 0.01 * bill.grand_total):
                out.append(f"Bill total {inr(bill.grand_total)} doesn't match the lines ({inr(bill.lines_total)}"
                           + (f" + tax {inr(bill.tax_total)}" if bill.tax_total else "") + ")")
        out += [f"Couldn't read: \"{u}\"" for u in bill.unclear[:3]]
        return out

    def _bill_button(self, p: Person, action: str, bill_id: int) -> None:
        bill = store.load_bill(self.db, bill_id)
        if bill is None or bill.submitted_by != p.phone:
            return self._text(p, "That bill isn't yours.")
        if bill.status != "DRAFT":
            return self._text(p, f"{bill.bill_ref} is already {bill.status.lower()}.")
        if action == "BL_X":
            self.db.run("UPDATE bills SET status = 'CANCELLED' WHERE id = ?", (bill.id,))
            return self._text(p, f"🗑 {bill.bill_ref} discarded. Send the photo again when ready.")
        self._record_bill(p, bill)

    def _record_bill(self, p: Person, bill) -> None:
        now = clock.now_iso()
        challan = store.load_challan(self.db, bill.challan_id) if bill.challan_id else None
        with self.db.transaction():
            self.db.run("UPDATE bills SET status = 'RECORDED', recorded_at = ? WHERE id = ?", (now, bill.id))
            if challan:
                done = all(store.billed_qty(self.db, l.id) >= l.qty - 1e-9 for l in challan.lines)
                self.db.run("UPDATE challans SET status = ?, billed_at = ? WHERE id = ?",
                            (BILLED if done else PART_BILLED, now, challan.id))
        ch_lines = {l.id: l for l in challan.lines} if challan else {}
        day = bill.bill_date or clock.now().date().isoformat()
        for bl in bill.lines:
            if bl.rate > 0:
                line = ch_lines.get(bl.slip_line_id)
                record_rate(self.db, "bill", f"{bill.bill_ref}#{bl.line_no}", line.name if line else bl.name,
                            bl.item_key, bl.unit, bl.rate, challan.vendor if challan else bill.vendor, day)
        bill = store.load_bill(self.db, bill.id)
        challan = store.load_challan(self.db, challan.id) if challan else None
        self.db.audit(p.phone, "bill_recorded", bill.bill_ref, challan=bill.challan_no, total=bill.grand_total)
        enqueue(self.db, "bill", bill.id)
        warnings = self._bill_warnings(bill, challan)
        n_flags = sum(len(l.flags) for l in bill.lines) + len([w for w in warnings if not w.startswith("Couldn't read")])
        total = inr(bill.grand_total or bill.lines_total + bill.tax_total)
        against = f"indent {challan.challan_no}" if challan else "no indent"
        if challan and self.roster.multi_company:
            against += f" ({self.roster.company_of(challan.company).label})"
        buttons = [(f"DOC:bill:{bill.id}", "📄 Bill photo"), (f"DOC:rec:{bill.bill_ref}", "🔗 Records")]
        problems = f"{n_flags} problem{'s' if n_flags != 1 else ''}"
        if n_flags:
            # A mismatch is something to decide on: the approver and logistics see the full check; the people
            # watching the process get one line.
            text = render.bill_text(bill, challan, warnings, self.roster, recorded_by=p.name)
            deciders = self.roster.by_role("approver", "logistics")
            self._tell(deciders, f"⚠️ *Bill {bill.bill_ref} has {problems}*\n\n{text}", buttons,
                       skip=(p.phone,), kind="bill", entity=f"bill:{bill.id}")
            self._tell(self.roster.overseers(), f"⚠️ Purchase records updated: *{bill.bill_ref}* {bill.vendor} {total} "
                                                f"against {against} has {problems} — sent to "
                                                f"{', '.join(x.name for x in deciders)}.", buttons,
                       skip=(p.phone,) + tuple(x.phone for x in deciders), kind="bill", entity=f"bill:{bill.id}")
        else:
            self._tell(self.roster.overseers(), f"🧾 Purchase records updated: *{bill.bill_ref}* {bill.vendor} {total} "
                                                f"matches {against} ✅ (recorded by {p.name})", buttons,
                       skip=(p.phone,), kind="bill", entity=f"bill:{bill.id}")
        msg = f"✅ *{bill.bill_ref}* recorded ({bill.vendor}, {total}, {against})."
        if n_flags:
            msg += f"\n⚠️ {n_flags} problem{'s' if n_flags != 1 else ''} sent to " + \
                   ", ".join(x.name for x in self.roster.by_role("approver", "logistics")) + "."
        if challan and challan.status == PART_BILLED:
            open_ = [l for l in challan.lines if store.billed_qty(self.db, l.id) < l.qty - 1e-9]
            msg += f"\n\nStill open on {challan.challan_no}: " + ", ".join(f"{l.name} {qty(l.qty)} {l.unit}" for l in open_)
        if p.role == "accounts":
            books = (f" under *{self.roster.company_of(challan.company).name}*"
                     if challan and self.roster.multi_company else "")
            msg += f"\n\n📒 When it's entered in Tally{books}, reply to this message with the voucher number."
            self.db.set_state(p.phone, "AWAIT_TALLY", {"bill_id": bill.id})
        self._text(p, msg, kind="bill_recorded", entity=f"bill:{bill.id}")

    # ================================================================ approver

    def _as_approver(self, p: Person, msg: Incoming) -> None:
        state, data = self.db.get_state(p.phone)
        voice = msg.kind == "audio"
        if voice:
            text = self._content(msg).heard
        elif msg.kind == "text":
            text = msg.text.strip()
        else:
            return self._text(p, "I can read your text and voice replies. Please reply in text, or tap a button.")
        t = text.lower()
        if state == "QUERY":
            self.db.set_state(p.phone, "")
            slip = store.load_slip(self.db, data["slip_id"])
            d = approval.read_decision(text, len(slip.lines))
            if d.kind in (approval.APPROVE_ALL, approval.REJECT_ALL, approval.PARTIAL):
                return self._approver_text(p, slip.id, data["version"], text, msg.wamid, voice)
            return self._relay_query(p, data["slip_id"], data["version"], text)
        if state in ("PARTIAL_CONFIRM", "VOICE_CONFIRM"):
            d = approval.read_decision(text, 1)
            if d.kind in (approval.APPROVE_ALL, approval.REJECT_ALL):
                return self._confirm_pending_decision(p, d.kind == approval.APPROVE_ALL, msg.wamid)
            self.db.set_state(p.phone, "")
        if re.fullmatch(r"(pending|slips|baki|baaki)", t):
            return self._show_pending(p)
        if re.fullmatch(r"(report|summary|hisab|hisaab|spend)", t):
            return self._text(p, self._report())
        if not voice and re.fullmatch(r"(status|progress|stock|list|records?|dashboard|(?:find|search|records?) .+)", t):
            if self._common_command(p, text):
                return
        number = approval.find_slip_number(text)
        if number is not None:
            slip = store.slip_by_number(self.db, number)
            if slip is None:
                return self._text(p, f"There's no slip PS-{number:04d}.")
            return self._approver_text(p, slip.id, slip.version, approval.strip_slip_ref(text), msg.wamid, voice)
        pending = store.pending_slips(self.db)
        if len(pending) == 1:
            return self._approver_text(p, pending[0].id, pending[0].version, text, msg.wamid, voice)
        if not pending:
            return self._text(p, "Nothing is waiting for your approval right now. Send *report* for this month's spend.")
        listing = "\n".join(f"• {s.slip_no} — {inr(s.total)}" for s in pending)
        self._text(p, f"{len(pending)} slips are waiting:\n{listing}\n\n"
                      "Please *reply on the slip's message* (swipe right on it), or include the number, e.g. *yes PS-42*.")

    def _approver_text(self, p: Person, slip_id: int, version: int, text: str, ref: str, voice: bool = False) -> None:
        slip = store.load_slip(self.db, slip_id)
        decision = approval.read_decision(text, len(slip.lines))
        if decision.kind == approval.QUERY:
            return self._relay_query(p, slip_id, version, text)
        if voice:
            # Speech-to-text can mishear "haan"/"nahi"; voice decisions always get a confirm tap.
            return self._ask_confirm(p, slip, version, decision, text, ref, voice=True)
        self._approver_decides(p, slip_id, version, decision, text, ref)

    def _approver_decides(self, p: Person, slip_id: int, version: int, d: Decision, text: str, ref: str) -> None:
        slip = store.load_slip(self.db, slip_id)
        if slip is None:
            return self._text(p, "I can't find that slip.")
        if slip.status == DRAFT:
            return self._text(p, f"{slip.slip_no} was pulled back by logistics for changes. "
                                 "Nothing was approved; a revised slip will come to you.")
        if slip.status != PENDING:
            when = f" on {clock.fmt(slip.decided_at)}" if slip.decided_at else ""
            by = f" by {slip.decided_by_name}" if slip.decided_by_name else ""
            return self._text(p, f"{slip.slip_no} is already *{slip.status.lower()}*{by}{when}. Nothing changed.")
        if version != slip.version:
            self._text(p, f"⚠️ {slip.slip_no} was changed after that message. Here is the latest version:")
            return self._send_approval_card(p, slip, slip.pdf_path or "")
        if d.kind == approval.AMBIGUOUS:
            return self._text(p, f"I couldn't read that safely for {slip.slip_no}. Please reply *yes*, *no*, "
                                 "or e.g. *3 nahi* / *only 1 2*.")
        if d.kind == approval.PARTIAL:
            return self._ask_confirm(p, slip, version, d, text, ref)
        approve = set(range(1, len(slip.lines) + 1)) if d.kind == approval.APPROVE_ALL else set()
        self._finalize(p, slip, approve, text, ref)

    def _ask_confirm(self, p: Person, slip: Slip, version: int, d: Decision, text: str, ref: str, voice: bool = False) -> None:
        if d.kind == approval.AMBIGUOUS:
            return self._text(p, f"🎙 I heard: \"{text}\"\nI couldn't read that as a decision. Please reply yes / no.")
        lines = set(range(1, len(slip.lines) + 1))
        approve = lines if d.kind == approval.APPROVE_ALL else (set() if d.kind == approval.REJECT_ALL else d.approve)
        reject = lines - approve
        self.db.set_state(p.phone, "VOICE_CONFIRM" if voice else "PARTIAL_CONFIRM",
                          {"slip_id": slip.id, "version": version, "approve": sorted(approve), "text": text, "ref": ref})
        amt_ok = sum(l.est_amount for l in slip.lines if l.line_no in approve)
        amt_no = sum(l.est_amount for l in slip.lines if l.line_no in reject)
        body = (f"🎙 I heard: \"{text}\"\n\n" if voice else "") + f"*{slip.slip_no}* — please confirm:\n"
        if approve:
            body += f"✅ Approve line {', '.join(map(str, sorted(approve)))}" + (f" (est. {inr(amt_ok)})" if amt_ok else "") + "\n"
        if reject:
            body += f"❌ Reject line {', '.join(map(str, sorted(reject)))}" + (f" (est. {inr(amt_no)})" if amt_no else "") + "\n"
        self._buttons(p, body, [(f"AP_PYES:{slip.id}:{version}", "✅ Confirm"), (f"AP_PNO:{slip.id}:{version}", "↩️ Cancel")],
                      kind="confirm")

    def _confirm_pending_decision(self, p: Person, yes: bool, wamid: str) -> None:
        state, data = self.db.get_state(p.phone)
        self.db.set_state(p.phone, "")
        if state not in ("PARTIAL_CONFIRM", "VOICE_CONFIRM"):
            return self._text(p, "There's nothing waiting for confirmation.")
        if not yes:
            slip = store.load_slip(self.db, data["slip_id"])
            return self._text(p, f"↩️ Cancelled. {slip.slip_no} is still waiting — reply on it when ready.")
        slip = store.load_slip(self.db, data["slip_id"])
        if slip.status != PENDING or slip.version != data["version"]:
            return self._text(p, f"{slip.slip_no} changed in the meantime; nothing was done. Reply on the latest copy.")
        self._finalize(p, slip, set(data["approve"]), data["text"], data["ref"] or wamid)

    def _finalize(self, p: Person, slip: Slip, approve: set[int], text: str, ref: str) -> None:
        if self.roster.multi_company and any(l.line_no in approve and not l.company for l in slip.lines):
            # Sent before the company was chosen (e.g. while the second company was being set up): an indent
            # without a company would be billed in the wrong name, so it goes back to logistics first.
            for x in self.roster.by_role("logistics"):
                self._text(x, f"🏢 {p.name} tried to approve *{slip.slip_no}*, but some items don't say which company "
                              f"they are for. Send *edit {slip.slip_no}*, choose the company, and send it again.")
            return self._text(p, f"{slip.slip_no} doesn't say which company some items are for, so no indent can be "
                                 "made yet. I've asked logistics to add it and send the list again. Nothing approved.")
        now = clock.now_iso()
        all_lines = {l.line_no for l in slip.lines}
        status = APPROVED if approve == all_lines else (REJECTED if not approve else PARTIAL)
        with self.db.transaction():
            for l in slip.lines:
                ok = l.line_no in approve
                self.db.run("UPDATE slip_lines SET status = ? WHERE id = ?", ("APPROVED" if ok else "REJECTED", l.id))
                if l.req_item_id:
                    self.db.run("UPDATE req_items SET status = ? WHERE id = ?", ("ORDERED" if ok else "REJECTED", l.req_item_id))
            self.db.run("UPDATE slips SET status = ?, decided_at = ?, decided_by_phone = ?, decided_by_name = ?, "
                        "decision_ref = ?, decision_text = ?, updated_at = ? WHERE id = ?",
                        (status, now, p.phone, p.name, ref, text, now, slip.id))
        slip = store.load_slip(self.db, slip.id)
        if status != REJECTED:
            sig = self.signer.sign(canonical(self.signed_payload(slip)))
            self.db.run("UPDATE slips SET signature = ?, verify_code = ? WHERE id = ?", (sig, verify_code(sig), slip.id))
            slip = store.load_slip(self.db, slip.id)
        path = Path(self.s.pdf_dir) / f"{slip.slip_no}_{status}.pdf"
        render_slip_pdf(slip, self.roster, path, verify_url=self.verify_url(slip) if slip.verify_code else "")
        self.db.run("UPDATE slips SET pdf_path = ? WHERE id = ?", (str(path), slip.id))
        challans = self._make_challans(slip) if status != REJECTED else []
        self._close_finished_requisitions(slip)
        self.db.audit(p.phone, f"slip_{status.lower()}", slip.slip_no, approved_lines=sorted(approve),
                      approved_est=slip.approved_total, challans=[c.challan_no for c in challans], reply=text, wamid=ref)
        enqueue(self.db, "slip", slip.id)
        self._announce_decision(p, slip, str(path), challans)

    def _make_challans(self, slip: Slip) -> list[Challan]:
        """One signed purchase indent per shop and company, listing only those approved items: the shop makes
        one bill per indent, in that company's name."""
        groups: dict[tuple[str, str], list] = {}
        for l in slip.lines:
            if l.status == "APPROVED":
                groups.setdefault((l.vendor.strip().lower(), l.company), []).append(l)
        now = clock.now()
        valid_until = (now + timedelta(days=self.s.challan_valid_days)).isoformat(timespec="seconds")
        buyer = self._buyer_names()
        out: list[Challan] = []
        for n, lines in enumerate(groups.values(), start=1):
            no = f"{slip.slip_no}-{n}"
            with self.db.transaction():
                cid = self.db.run("INSERT INTO challans(challan_no, slip_id, vendor, company, status, valid_until, "
                                  "created_at) VALUES (?,?,?,?,?,?,?)",
                                  (no, slip.id, lines[0].vendor, lines[0].company, "OPEN", valid_until,
                                   now.isoformat(timespec="seconds")))
                for l in lines:
                    self.db.run("UPDATE slip_lines SET challan_id = ? WHERE id = ?", (cid, l.id))
            ch = store.load_challan(self.db, cid)
            sig = self.signer.sign(canonical(self.challan_payload(ch)))
            self.db.run("UPDATE challans SET signature = ?, verify_code = ? WHERE id = ?", (sig, verify_code(sig), cid))
            ch = store.load_challan(self.db, cid)
            path = Path(self.s.pdf_dir) / f"{no}.pdf"
            render_challan_pdf(ch, self.roster, path, verify_url=self.verify_url(ch), buyer=buyer)
            self.db.run("UPDATE challans SET pdf_path = ? WHERE id = ?", (str(path), cid))
            if self.gsync:
                enqueue(self.db, "file", f"{path}|Indents/{now.strftime('%Y')}/{now.strftime('%m-%B')}")
            out.append(store.load_challan(self.db, cid))
        return out

    def challan_payload(self, ch: Challan) -> dict:
        # The company the shop bills. Indents from before companies were recorded carry the primary company.
        return {
            "company": self.roster.company_of(ch.company).name,
            "challan_no": ch.challan_no,
            "slip_no": ch.slip_no,
            "vendor": ch.vendor,
            "approved_by": ch.decided_by_name,
            "approved_by_phone": ch.decided_by_phone,
            "approved_at": ch.decided_at,
            "valid_until": ch.valid_until,
            "lines": [{"item": l.name, "qty": l.qty, "unit": l.unit, "site": l.site_code} for l in ch.lines],
        }

    def signed_payload(self, slip: Slip) -> dict:
        return {
            "company": self.roster.company.name,
            "slip_no": slip.slip_no,
            "version": slip.version,
            "prepared_by": slip.prepared_by_name,
            "decided_by": slip.decided_by_name,
            "decided_by_phone": slip.decided_by_phone,
            "decided_at": slip.decided_at,
            "decision_ref": slip.decision_ref,
            "lines": [{"n": l.line_no, "site": l.site_code, "item": l.name, "qty": l.qty, "unit": l.unit,
                       "vendor": l.vendor, "rate": l.rate, "amount": l.amount, "status": l.status,
                       **({"company": l.company} if l.company else {})} for l in slip.lines],
            "approved_total": round(sum(l.amount for l in slip.lines if l.status == "APPROVED"), 2),
        }

    def verify_url(self, doc: Slip | Challan | Dispatch) -> str:
        number = (doc.challan_no if isinstance(doc, Challan) else
                  doc.dispatch_no if isinstance(doc, Dispatch) else doc.slip_no)
        return f"{self.s.public_base_url.rstrip('/')}/verify/{number}?c={doc.verify_code}"

    def _close_finished_requisitions(self, slip: Slip) -> None:
        req_ids = {r["requisition_id"] for r in self.db.q(
            "SELECT DISTINCT ri.requisition_id FROM slip_lines sl JOIN req_items ri ON ri.id = sl.req_item_id WHERE sl.slip_id = ?",
            (slip.id,))}
        for rid in req_ids:
            open_left = self.db.one("SELECT COUNT(*) AS n FROM req_items WHERE requisition_id = ? AND status IN ('OPEN','IN_SLIP')", (rid,))
            # SENT / DROPPED / ORDERED / REJECTED items are finished; the requisition closes when nothing is left.
            if open_left["n"] == 0:
                self.db.run("UPDATE requisitions SET status = 'CLOSED', updated_at = ? WHERE id = ?", (clock.now_iso(), rid))
            enqueue(self.db, "req", rid)

    def _announce_decision(self, p: Person, slip: Slip, pdf_path: str, challans: list[Challan] | None = None) -> None:
        """Short updates with buttons; the signed list and the indents (one PDF, a shop per page) come on tap."""
        challans = challans or []
        rejected = [l for l in slip.lines if l.status == "REJECTED"]
        est = f" — est. {inr(slip.approved_total)}" if slip.approved_total else ""
        if slip.status == REJECTED:
            headline = f"❌ *{slip.slip_no} REJECTED* by {p.name}"
        elif slip.status == PARTIAL:
            headline = f"🟡 *{slip.slip_no} PARTLY APPROVED* by {p.name}{est}"
        else:
            headline = f"✅ *{slip.slip_no} APPROVED* by {p.name}{est}"
        n_ind = render.n_word(len(challans), "purchase indent")
        indents_btn = (f"DOC:ind:{slip.id}", f"🖨 Indents ({len(challans)})")
        list_btn = (f"DOC:slip:{slip.id}", "📄 Signed list" if slip.verify_code else "📄 List")
        rec_btn = (f"DOC:rec:{slip.slip_no}", "🔗 Records")
        dont_buy = ("\n\nNot approved — do *not* buy:\n" + "\n".join(f"❌ {l.line_no}. {l.name} ({l.vendor})" for l in rejected)
                    if rejected and slip.status == PARTIAL else "")
        reply = (f"\nReply: \"{slip.decision_text}\"" if slip.decision_text and "(button)" not in slip.decision_text else "")
        printers = [x for x in self.roster.printers() if x.phone != p.phone]

        if challans:
            who_prints = " / ".join(x.name for x in printers) or "the office"
            self._buttons(p, f"Done. {headline}\n{n_ind.capitalize()} issued; {who_prints} will print "
                          f"{'it' if len(challans) == 1 else 'them'}.",
                          [list_btn, indents_btn], kind="decision")
        else:
            self._buttons(p, f"Done. {headline}\nLogistics has been told.", [list_btn], kind="decision")

        shops = "\n".join(f"🏪 *{c.challan_no}* {c.vendor}{render.company_tag(c.company, self.roster)} — "
                          f"{render.n_items(len(c.lines))}" for c in challans)
        code = f"\nVerification code: *{slip.verify_code}*" if slip.verify_code else ""
        to_logistics = headline + reply + dont_buy + code
        if challans:
            per = "one per shop per company" if self.roster.multi_company else "one per shop"
            to_logistics += (f"\n\n*Purchase indents* ({per}):\n{shops}\n\n"
                             f"Buy only what is on each indent. Hand the shops' bills to "
                             f"{' / '.join(x.name for x in self.roster.bill_recorders())}.")
        self._tell(self.roster.by_role("logistics"), to_logistics, [indents_btn, list_btn] if challans else [list_btn],
                   kind="decision", entity=f"slip:{slip.id}:{slip.version}")
        done = {p.phone} | {x.phone for x in self.roster.by_role("logistics")}
        if challans:
            collect = " or ".join(x.name for x in self.roster.buyers()) or "logistics"
            self._tell(printers, f"🖨 {headline}\n{n_ind.capitalize()} ready to print (one shop per page). "
                                 f"{collect} will collect {'it' if len(challans) == 1 else 'them'}." + dont_buy,
                       [indents_btn, list_btn], skip=tuple(done), kind="decision")
            done |= {x.phone for x in printers}
            buyers = [x for x in self.roster.by_role("buyer")]
            self._tell(buyers, f"🖨 {headline}\n{n_ind.capitalize()} {'is' if len(challans) == 1 else 'are'} being printed "
                               "at the office for you to collect.\n" + shops, [indents_btn], skip=tuple(done), kind="decision")
            done |= {x.phone for x in buyers}
        others = self.roster.overseers() + self.roster.by_role(*READERS) + self.roster.by_role("approver")
        self._tell(others, headline + (f" · {n_ind}" if challans else "") + dont_buy,
                   [list_btn, indents_btn, rec_btn] if challans else [list_btn, rec_btn], skip=tuple(done), kind="decision")
        for site in slip.sites():
            lines = slip.lines_for_site(site)
            ok = [l for l in lines if l.status == "APPROVED"]
            no = [l for l in lines if l.status == "REJECTED" and l.req_item_id]
            if not ok and not no:
                continue
            parts = [f"🧾 *{slip.slip_no}* update for {self.roster.site_name(site)}:"]
            parts += [f"✅ {l.ref or ''} {l.name} {qty(l.qty)} {l.unit} — approved for purchase" for l in ok]
            parts += [f"❌ {l.ref or ''} {l.name} — not approved" for l in no]
            for e in self.roster.engineers_for(site):
                self._notify(e, f"Update on your requirements ({slip.slip_no})", lambda e=e, t="\n".join(parts): self._text(e, t))

    def _relay_query(self, p: Person, slip_id: int, version: int, text: str) -> None:
        slip = store.load_slip(self.db, slip_id)
        entity = f"slip:{slip.id}:{slip.version}"
        logistics = self.roster.by_role("logistics")
        for l in logistics:
            self._notify(l, f"{p.name} has a question about {slip.slip_no}", lambda l=l: self._text(
                l, f"❓ *{p.name} asks about {slip.slip_no}:*\n{text}\n\n_Reply to this message to answer. "
                   f"To change the slip, send *edit {slip.slip_no}*._", kind="query", entity=entity))
        self.db.audit(p.phone, "query", slip.slip_no, text=text)
        sent = f"📨 Sent to {', '.join(l.name for l in logistics) or 'logistics'}: \"{text}\""
        if slip.status == PENDING:
            sent += f"\n{slip.slip_no} is still waiting for your decision."
        self._text(p, sent)

    def _show_missed(self, p: Person) -> None:
        """The template's Show details button: send what WhatsApp didn't deliver in the last week."""
        since = (clock.now() - timedelta(days=7)).isoformat(timespec="seconds")
        rows = self.db.q("SELECT * FROM outbound WHERE to_phone = ? AND failed_at IS NOT NULL AND replayed_at IS NULL "
                         "AND payload != '' AND created_at >= ? ORDER BY rowid", (p.phone, since))
        self.db.run("UPDATE outbound SET replayed_at = ? WHERE to_phone = ? AND failed_at IS NOT NULL "
                    "AND replayed_at IS NULL", (clock.now_iso(), p.phone))
        # Approval cards are sent fresh below, so a list decided or changed since isn't shown stale.
        rows = [r for r in rows if r["kind"] != "approval"]
        if rows:
            self._text(p, "📬 Messages that didn't reach you earlier:")
        for r in rows:
            m = json.loads(r["payload"])
            if m["t"] == "text":
                self._text(p, m["body"], r["kind"], r["entity"])
            elif m["t"] == "buttons":
                header = m.get("header_path", "")
                self._buttons(p, m["body"], [tuple(b) for b in m["buttons"]], r["kind"], r["entity"],
                              header_path=header if header and Path(header).is_file() else "")
            elif m["t"] == "link":
                self.wa_link(p, m["body"], m["button"], m["url"])
            elif m["t"] == "doc" and m["path"] and Path(m["path"]).is_file():
                self._doc(p, m["path"], m["caption"], r["kind"], r["entity"])
        if p.role == "approver" or not rows:
            self._show_pending(p)

    def _show_pending(self, p: Person) -> None:
        if p.role in ("approver", "observer", "accounts", "buyer"):
            pending = store.pending_slips(self.db)
            if not pending:
                return self._text(p, "✅ Nothing is waiting for approval.")
            if p.role in READERS:
                return self._text(p, "⏳ Waiting for approval:\n" + "\n".join(f"• {s.slip_no} — {inr(s.total)}" for s in pending))
            for s in pending:
                self._send_approval_card(p, s, s.pdf_path or "")
            return
        if p.role == "office":
            return self._open_list(p)
        if p.role == "logistics":
            draft_id = store.draft_slip_id(self.db, p.phone)
            if draft_id:
                self._text(p, render.slip_text(store.load_slip(self.db, draft_id), self.roster, "draft (not sent yet)"))
            return self._open_list(p)
        draft_id = store.draft_requisition_id(self.db, p.phone, p.phone)
        if draft_id:
            req = store.load_requisition(self.db, draft_id)
            self._text(p, render.req_card(req, self.roster))
            self._buttons(p, "This list hasn't been sent yet.", [(f"RQ_OK:{draft_id}", "✅ Confirm"), (f"RQ_X:{draft_id}", "❌ Cancel")],
                          kind="req", entity=f"req:{draft_id}")
        self._deliveries_due(p, quiet=bool(draft_id))

    def _as_observer(self, p: Person, msg: Incoming) -> None:
        t = msg.text.strip().lower()
        if msg.kind == "text" and p.role != "buyer" and self._common_command(p, msg.text):
            return
        if re.fullmatch(r"(pending|slips)", t):
            return self._show_pending(p)
        self._text(p, render.help_text(p, self.roster))

    def _recent_decided(self, p: Person) -> None:
        rows = self.db.q("SELECT slip_no, status, decided_at FROM slips WHERE status IN (?, ?, ?) "
                         "ORDER BY decided_at DESC LIMIT 10", (APPROVED, PARTIAL, REJECTED))
        if not rows:
            return self._text(p, "No purchase list has been decided yet.")
        lines = [f"• {r['slip_no']} — {r['status'].lower()} {clock.fmt(r['decided_at'], with_time=False)}" for r in rows]
        self._text(p, "🧾 Latest purchase lists:\n" + "\n".join(lines) + "\n\nSend a number, e.g. *PS-6*, to get its PDF"
                      + (" and indents." if p.role in ("accounts", "office", "logistics") else "."))

    def _send_slip_copy(self, p: Person, number: int) -> None:
        slip = store.slip_by_number(self.db, number)
        if slip is None or slip.status in (DRAFT, CANCELLED):
            return self._text(p, f"There's no sent purchase list PS-{number:04d}.")
        head = f"🧾 *{slip.slip_no}* — {slip.status.lower()}"
        if slip.decided_by_name:
            head += f" by {slip.decided_by_name} on {clock.fmt(slip.decided_at, with_time=False)}"
        if slip.verify_code:
            head += f"\nVerification code: *{slip.verify_code}*"
        self._text(p, head)
        if slip.pdf_path and Path(slip.pdf_path).is_file():
            self._doc(p, slip.pdf_path, f"{slip.slip_no} — {slip.status.lower()}")
        challans = store.challans_for_slip(self.db, slip.id)
        if challans and p.role in ("accounts", "office", "logistics"):  # the people who print or check indents
            path = self._indents_pdf(slip, challans)
            self._doc(p, str(path), f"{slip.slip_no} · {render.n_word(len(challans), 'purchase indent')}, "
                                    "one shop per page")

    # ================================================================ dispatch & delivery slips

    def _dispatch_command(self, p: Person, text: str) -> None:
        """'dispatch PS-42 Nicobar MV Campbell Bay AN01F3868': a draft delivery slip of a list's approved lines."""
        number = approval.find_slip_number(text)
        if number is None:
            return self._text(p, "Which list? e.g. *dispatch PS-42 Nicobar MV Campbell Bay AN01F3868* — or send your "
                                 "dispatch photo with its caption.")
        slip = store.slip_by_number(self.db, number)
        if slip is None or slip.status not in (APPROVED, PARTIAL):
            return self._text(p, f"PS-{number:04d} is not an approved list.")
        rest = re.sub(r"^\s*\w+\s*", "", approval.strip_slip_ref(text))
        vno = vehicle_no(rest)
        rest = VEHICLE_RE.sub(" ", rest).strip() if vno else rest
        words = rest.split()
        site = self.roster.find_site(words[0]) if words else None
        carrier = " ".join(words[1:] if site else words)
        made = []
        for sc in ([site.code] if site else slip.sites()):
            lines = store.undispatched_lines(self.db, sc, slip.id)
            if lines:
                items = [ParsedDispatchItem(l["name"], l["item_key"], l["qty"], l["unit"], l["id"]) for l in lines]
                made.append(self._create_dispatch(p, sc, carrier, "", text, items, "", vno))
        if not made:
            return self._text(p, f"Nothing left to dispatch on {slip.slip_no}" + (f" for {site.name}" if site else "") + ".")

    def _dispatch_report(self, p: Person, content: Content, site_code: str | None = None) -> None:
        """His usual report: photo of the handwritten list (or parcel/vehicle) + caption with carrier and vehicle."""
        site = self.roster.site(site_code) if site_code else self.roster.find_site_in_text(content.text)
        if site is None:
            return self._ask_site(p, "dispatch", content, "Which site is this dispatch for?")
        open_lines = store.undispatched_lines(self.db, site.code)
        parsed = self.parser.parse_dispatch(content.text, open_lines, content.attachments)
        if not parsed.items:
            return self._text(p, "I couldn't find the items in that dispatch report. Add them to the caption "
                                 "(e.g. \"cement 30 bag, gitti 4 brass\") or send a clearer photo of the list.")
        valid = {l["id"] for l in open_lines}
        used: set[int] = set()
        for it in parsed.items:
            if it.slip_line_id not in valid or it.slip_line_id in used:
                it.slip_line_id = 0
            used.add(it.slip_line_id)
        vno = vehicle_no(content.text) or vehicle_no(parsed.carrier)
        self._create_dispatch(p, site.code, parsed.carrier, parsed.note, content.text, parsed.items, content.saved_path,
                              vno, unclear=parsed.unclear)

    def _create_dispatch(self, p: Person, site_code: str, carrier: str, note: str, raw: str,
                         items: list[ParsedDispatchItem], media: str, vehicle: str = "",
                         unclear: list[str] | None = None) -> Dispatch:
        """A draft delivery slip, checked against the approved indents and the recorded bills. Nothing is sent to
        the site until logistics taps Issue."""
        now = clock.now_iso()
        with self.db.transaction():
            # A new draft for the same site replaces an earlier one that was never issued.
            self.db.run("UPDATE dispatches SET status = 'CANCELLED' WHERE created_by = ? AND site_code = ? AND status = 'DRAFT'",
                        (p.phone, site_code))
            did = self.db.run(
                "INSERT INTO dispatches(dispatch_no, site_code, carrier, note, raw_text, media_link, created_by, created_at, "
                "status, vehicle_no) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (None, site_code, carrier, note, raw, media, p.phone, now, DISPATCH_DRAFT, vehicle))
            for n, it in enumerate(items, start=1):
                unit = norm_unit(it.unit)
                flags = self._dispatch_flags(it.slip_line_id, it.qty, unit, it.stock_item)
                self.db.run(
                    "INSERT INTO dispatch_items(dispatch_id, line_no, name, item_key, qty, unit, slip_line_id, stock_item, flags) "
                    "VALUES (?,?,?,?,?,?,?,?,?)",
                    (did, n, it.name, it.item_key or norm_key(it.name), it.qty, unit, it.slip_line_id or None,
                     int(it.stock_item), json.dumps([f.to_dict() for f in flags], ensure_ascii=False)))
        d = store.load_dispatch(self.db, did)
        self.db.audit(p.phone, "dispatch_draft", f"dsp:{did}", site=site_code, carrier=carrier, vehicle=vehicle,
                      items=len(items), flags=sum(len(i.flags) for i in d.items))
        self._show_dispatch_draft(p, d, unclear or [])
        return d

    def _dispatch_flags(self, slip_line_id: int | None, q: float, unit: str, stock_item: bool) -> list[Flag]:
        """What the delivery slip says about each item: is it on an approved indent, and has the shop billed it."""
        if not slip_line_id:
            return [Flag("NOT_PURCHASED", "Not on any approved indent")] if stock_item else []
        line = self.db.one("SELECT sl.qty, sl.unit, c.challan_no FROM slip_lines sl LEFT JOIN challans c "
                           "ON c.id = sl.challan_id WHERE sl.id = ?", (slip_line_id,))
        flags: list[Flag] = []
        same_unit = norm_unit(line["unit"]) == unit
        if same_unit and q > line["qty"] + 1e-9:
            flags.append(Flag("QTY_OVER", f"Sending {qty(q)} {unit}; indent approved {qty(line['qty'])}"))
        billed = store.billed_qty(self.db, slip_line_id)
        if billed <= 0:
            flags.append(Flag("NOT_BILLED", f"No shop bill recorded yet for indent {line['challan_no'] or '-'}"))
        elif same_unit and q > billed + 1e-9:
            flags.append(Flag("OVER_BILL", f"Sending {qty(q)} {unit}; only {qty(billed)} billed so far"))
        return flags

    def _show_dispatch_draft(self, p: Person, d: Dispatch, unclear: list[str] | None = None) -> None:
        body = render.dispatch_draft(d, self.roster)
        if unclear:
            body += "\n\n❓ Couldn't read: " + "; ".join(unclear[:5])
        self._text(p, body, kind="dispatch", entity=f"dsp:{d.id}")
        site = ", ".join(e.name for e in self.roster.engineers_for(d.site_code)) or "the site"
        copies = ", ".join(dict.fromkeys(x.name for x in self.roster.bill_recorders() + self.roster.overseers()
                                         if x.phone != p.phone))
        hint = "" if d.vehicle_no else "\n🚛 No vehicle number yet — send it (e.g. *AN01F3868*), or issue without it."
        self._buttons(p, f"Issue this delivery slip? It goes to {site}" + (f"; {copies} get a copy" if copies else "")
                      + f".{hint}",
                      [(f"DS_OK:{d.id}", "✅ Issue slip"), (f"DS_X:{d.id}", "🗑 Discard")], kind="dispatch",
                      entity=f"dsp:{d.id}")

    def _set_vehicle(self, p: Person, d: Dispatch, vno: str) -> None:
        self.db.run("UPDATE dispatches SET vehicle_no = ? WHERE id = ?", (vno, d.id))
        self.db.audit(p.phone, "dispatch_vehicle", f"dsp:{d.id}", vehicle=vno)
        self._show_dispatch_draft(p, store.load_dispatch(self.db, d.id))

    def _dispatch_button(self, p: Person, action: str, dispatch_id: int) -> None:
        d = store.load_dispatch(self.db, dispatch_id)
        if d is None or d.created_by != p.phone:
            return self._text(p, "That delivery slip isn't yours.")
        if d.status != DISPATCH_DRAFT:
            return self._text(p, f"{d.dispatch_no or 'That draft'} is already {d.status.lower()}.")
        if action == "DS_X":
            self.db.run("UPDATE dispatches SET status = 'CANCELLED' WHERE id = ?", (d.id,))
            self.db.audit(p.phone, "dispatch_discard", f"dsp:{d.id}")
            return self._text(p, "🗑 Draft delivery slip discarded. Send the dispatch details again when ready.")
        self._issue_dispatch(p, d)

    def _issue_dispatch(self, p: Person, d: Dispatch) -> None:
        now = clock.now_iso()
        with self.db.transaction():
            # Numbered only when issued, so the series has no gaps from discarded drafts.
            no = f"DS-{self.db.next_counter('dispatch'):04d}"
            self.db.run("UPDATE dispatches SET dispatch_no = ?, status = ?, issued_at = ? WHERE id = ?",
                        (no, IN_TRANSIT, now, d.id))
            for it in d.items:
                if it.slip_line_id:
                    self.db.run("UPDATE slip_lines SET dispatched_at = ?, dispatch_note = ? WHERE id = ?",
                                (now, d.carrier or d.vehicle_no, it.slip_line_id))
        d = store.load_dispatch(self.db, d.id)
        sig = self.signer.sign(canonical(self.dispatch_payload(d)))
        self.db.run("UPDATE dispatches SET signature = ?, verify_code = ? WHERE id = ?", (sig, verify_code(sig), d.id))
        d = store.load_dispatch(self.db, d.id)
        path = Path(self.s.pdf_dir) / "delivery" / f"{d.dispatch_no}.pdf"
        render_delivery_slip_pdf(d, self.roster, path, verify_url=self.verify_url(d))
        self.db.run("UPDATE dispatches SET pdf_path = ? WHERE id = ?", (str(path), d.id))
        d = store.load_dispatch(self.db, d.id)
        self.db.audit(p.phone, "dispatch", d.dispatch_no, site=d.site_code, carrier=d.carrier, vehicle=d.vehicle_no,
                      items=len(d.items), flags=[f"{i.line_no}:{f.code}" for i in d.items for f in i.flags])
        enqueue(self.db, "dispatch", d.id)
        if self.gsync:
            month = clock.now().strftime("%Y-%m")
            enqueue(self.db, "file", f"{path}|Delivery Slips/{month}")
            media = self.db.one("SELECT media_link FROM dispatches WHERE id = ?", (d.id,))["media_link"]
            if media and not media.startswith("http"):
                enqueue(self.db, "file", f"{media}|Dispatches/{month}")
        self._send_receipt_card(d)
        site = self.roster.site_name(d.site_code)
        flags = len(d.flagged)
        head = (f"🚚 *Delivery slip {d.dispatch_no}* → {site} · {render.n_items(len(d.items))}"
                + (f" · vehicle {d.vehicle_no}" if d.vehicle_no else "") + (f" · via {d.carrier}" if d.carrier else ""))
        warn = f"\n⚠️ {flags} item{'s' if flags != 1 else ''} not matched to a recorded bill/indent — see the slip." if flags else ""
        ds_btn = (f"DOC:ds:{d.id}", "📄 Delivery slip")
        self._tell(self.roster.bill_recorders() + self.roster.overseers(), f"{head}\nSent by {p.name}.{warn}",
                   [ds_btn, (f"DOC:rec:{d.dispatch_no}", "🔗 Records")], skip=(p.phone,), kind="dispatch")
        self._buttons(p, f"✅ *{d.dispatch_no}* issued → {site}. Print two copies: one travels with the goods for "
                         f"{', '.join(e.name for e in self.roster.engineers_for(d.site_code)) or 'the site'} to tick and "
                         "sign.", [ds_btn], kind="dispatch")

    def dispatch_payload(self, d: Dispatch) -> dict:
        return {
            "company": self.roster.company.name,
            "dispatch_no": d.dispatch_no,
            "site": d.site_code,
            "vehicle": d.vehicle_no,
            "carrier": d.carrier,
            "issued_by": d.created_by,
            "issued_at": d.issued_at,
            "lines": [{"n": i.line_no, "item": i.name, "qty": i.qty, "unit": i.unit, "indent": i.indent_no or ""}
                      for i in d.items],
        }

    def _send_receipt_card(self, d: Dispatch, to: list[Person] | None = None) -> None:
        entity = f"dsp:{d.id}"
        buttons = ([(f"DOC:ds:{d.id}", "📄 Delivery slip")] if d.pdf_path else []) + \
                  [(f"GR_ALL:{d.id}", "✅ All received"), (f"GR_SHORT:{d.id}", "⚠️ Short/damaged")]
        for e in to if to is not None else self.roster.engineers_for(d.site_code):
            def send(e=e):
                self._text(e, render.dispatch_text(d, self.roster), kind="grn", entity=entity)
                self._buttons(e, f"{d.dispatch_no}: did everything arrive? Best: tick and sign the printed slip and "
                                 "send me a 📷 photo of it.", buttons, kind="grn", entity=entity)
            self._notify(e, f"Material dispatched to your site ({d.dispatch_no})", send)

    def _deliveries_due(self, p: Person, quiet: bool = False) -> None:
        open_d = store.open_dispatches(self.db, p.site)
        waiting = store.undispatched_lines(self.db, p.site)
        if not open_d and not waiting:
            if not quiet:
                self._text(p, "No deliveries due for your site.")
            return
        for d in open_d:
            self._send_receipt_card(d, to=[p])
        if waiting:
            listing = "\n".join(f"• {l['name']} — {qty(l['qty'])} {l['unit']} ({l['slip_no']})" for l in waiting[:15])
            self._text(p, f"🧾 Approved but not dispatched yet:\n{listing}")

    # ---- the signed delivery slip coming back from site ----

    def _slip_candidates(self, p: Person) -> list[Dispatch]:
        since = (clock.now() - timedelta(days=14)).isoformat(timespec="seconds")
        return store.open_dispatches(self.db, p.site) + store.unsigned_receipts(self.db, p.site, since)

    def _engineer_photo(self, p: Person, content: Content) -> None:
        if RECEIPT_WORDS.search(content.text or ""):
            return self._signed_slip(p, content)
        self._ask_photo_kind(p, content, choices=[("PH_SLIP", "📦 Signed slip"), ("PH_REQ", "📋 New requirement")],
                             question="📷 Is this the signed delivery slip, or a new requirement list?")

    def _signed_slip(self, p: Person, content: Content) -> None:
        cands = self._slip_candidates(p)
        if not cands:
            return self._text(p, "There's no delivery slip waiting for your site, so I didn't use that photo. "
                                 "To send a requirement list, send the photo again.")
        listing = [{"dispatch_no": d.dispatch_no, "lines": [{"line_no": i.line_no, "name": i.name, "qty": i.qty,
                                                             "unit": i.unit} for i in d.items]} for d in cands]
        try:
            parsed = self.parser.parse_signed_slip(content.attachments, listing)
        except ParseError as e:
            log.warning("Could not read signed slip from %s: %s", p.name, e)
            parsed = None
        said = re.search(r"\bDSP?-?\s*(\d+)\b", (parsed.dispatch_no if parsed and parsed.dispatch_no else "") + " " +
                         (content.text or ""), re.IGNORECASE)
        d = next((x for x in cands if said and x.dispatch_no and int(re.sub(r"\D", "", x.dispatch_no)) == int(said.group(1))),
                 None) or (cands[0] if len(cands) == 1 else None)
        if d is None:
            mime = content.attachments[0][1] if content.attachments else "image/jpeg"
            self.db.set_state(p.phone, "SIGNED_PICK", {"path": content.saved_path, "mime": mime,
                                                       "parsed": _parsed_dict(parsed)})
            return self._buttons(p, "📷 Which delivery slip is this?",
                                 [(f"DS_PICK:{x.id}", x.dispatch_no) for x in cands[:3]], kind="grn")
        self._attach_signed(p, d, content.saved_path)
        self._signed_result(p, store.load_dispatch(self.db, d.id), _parsed_dict(parsed))

    def _attach_signed(self, p: Person, d: Dispatch, path: str) -> None:
        if not path:
            return
        media = d.signed_media + [path]
        self.db.run("UPDATE dispatches SET signed_media = ? WHERE id = ?", (json.dumps(media), d.id))
        self.db.audit(p.phone, "delivery_slip_signed_copy", d.dispatch_no, photo=path)
        enqueue(self.db, "dispatch", d.id)
        if self.gsync:
            enqueue(self.db, "file", f"{path}|Delivery Slips/Signed/{clock.now().strftime('%Y-%m')}")

    def _signed_result(self, p: Person, d: Dispatch, parsed: dict | None) -> None:
        read = {int(k): v for k, v in (parsed or {}).get("lines", {}).items()}
        if d.status == "RECEIVED":
            diffs = [f"{i.line_no}. {i.name}: slip shows {qty(read[i.line_no]['qty'])}, recorded {qty(i.received_qty or 0)} {i.unit}"
                     for i in d.items if i.line_no in read and abs(read[i.line_no]["qty"] - (i.received_qty or 0)) > 1e-9]
            msg = f"📎 Signed copy of *{d.dispatch_no}* saved with the records. Thank you."
            if diffs:
                alert = (f"⚠️ *{d.dispatch_no}* ({self.roster.site_name(d.site_code)}): the signed slip differs from the "
                         f"receipt {p.name} confirmed:\n" + "\n".join(diffs))
                self._tell(self.roster.by_role("logistics") + self.roster.overseers(), alert,
                           [(f"DOC:sds:{d.id}", "📄 Signed slip")], kind="grn")
                msg += "\n\n⚠️ The slip shows different quantities from what you confirmed:\n" + "\n".join(diffs) + \
                       "\nLogistics has been told."
            return self._text(p, msg)
        if not read:
            why = (parsed or {}).get("unclear") or []
            return self._buttons(
                p, f"📎 Saved the photo of the signed slip for *{d.dispatch_no}*. I couldn't read the ticks "
                   "automatically" + (f" ({why[0]})" if why else "") + ". Please tap one:",
                [(f"GR_ALL:{d.id}", "✅ All received"), (f"GR_SHORT:{d.id}", "⚠️ Short/damaged")], kind="grn",
                entity=f"dsp:{d.id}")
        got: dict[int, float] = {}
        remarks: dict[int, str] = {}
        rows = []
        for i in d.items:
            r = read.get(i.line_no)
            if r is None:
                got[i.line_no] = i.qty
                rows.append(f"❔ {i.line_no}. {i.name} — couldn't read; counted as {qty(i.qty)} {i.unit}")
                continue
            got[i.line_no] = r["qty"]
            if r.get("remark"):
                remarks[i.line_no] = r["remark"]
            note = f" _({r['remark']})_" if r.get("remark") else ""
            if r["qty"] + 1e-9 >= i.qty:
                rows.append(f"✅ {i.line_no}. {i.name} — {qty(i.qty)} {i.unit}{note}")
            elif r["qty"] > 0:
                rows.append(f"⚠️ {i.line_no}. {i.name} — {qty(r['qty'])} of {qty(i.qty)} {i.unit}{note}")
            else:
                rows.append(f"❌ {i.line_no}. {i.name} — not received{note}")
        signed = (parsed or {}).get("signed")
        who = (parsed or {}).get("receiver") or ""
        sig = f"✍️ Signed{' by ' + who if who else ''}" if signed else "⚠️ I can't see a signature on the slip."
        self.db.set_state(p.phone, "SLIP_CONFIRM", {"dispatch_id": d.id, "got": got, "remarks": remarks})
        self._text(p, f"📦 *{d.dispatch_no}* — from your signed slip I read:\n" + "\n".join(rows) + f"\n\n{sig}",
                   kind="grn", entity=f"dsp:{d.id}")
        self._buttons(p, "Is that right?", [("SG_OK", "✅ Correct, record"), ("SG_FIX", "✏️ Correct it")], kind="grn",
                      entity=f"dsp:{d.id}")

    def _signed_slip_button(self, p: Person, action: str, args: list[str]) -> None:
        state, data = self.db.get_state(p.phone)
        if action == "DS_PICK":
            if state != "SIGNED_PICK":
                return self._text(p, "I don't have that photo any more — please send it again.")
            self.db.set_state(p.phone, "")
            d = store.load_dispatch(self.db, int(args[0]))
            if d is None or d.site_code != p.site:
                return self._text(p, "That delivery is for another site.")
            self._attach_signed(p, d, data.get("path", ""))
            return self._signed_result(p, store.load_dispatch(self.db, d.id), data.get("parsed"))
        if state != "SLIP_CONFIRM":
            return self._text(p, "There's nothing waiting for confirmation. Send the photo of the signed slip again.")
        self.db.set_state(p.phone, "")
        d = store.load_dispatch(self.db, data["dispatch_id"])
        if d is None or d.status != IN_TRANSIT:
            return self._text(p, "That delivery is already recorded.")
        if action == "SG_FIX":
            self.db.set_state(p.phone, "GRN_DETAIL", {"dispatch_id": d.id})
            listing = "\n".join(f"{i.line_no}. {i.name} — {qty(i.qty)} {i.unit}" for i in d.items)
            return self._text(p, f"Tell me what actually came for {d.dispatch_no}:\n{listing}\n\n"
                                 "Reply like *1-45, 3-0* (line – qty received), or in words.\n"
                                 "_Lines you don't mention are counted as fully received._")
        got = {int(k): float(v) for k, v in data["got"].items()}
        self._record_receipt(p, d, got, "from the signed delivery slip",
                             remarks={int(k): v for k, v in data.get("remarks", {}).items()})

    def _grn_button(self, p: Person, action: str, dispatch_id: int) -> None:
        d = store.load_dispatch(self.db, dispatch_id)
        if d is None or d.site_code != p.site:
            return self._text(p, "That delivery is for another site.")
        if d.status == "CLOSED":
            return self._text(p, f"{d.dispatch_no} is from before the new system started and was closed, "
                                 "so nothing more is needed for it. Thank you.")
        if d.status != IN_TRANSIT:
            who = self.roster.person(d.received_by or "")
            return self._text(p, f"{d.dispatch_no} is already recorded" + (f" by {who.name}" if who else "") + ". Thank you.")
        if action == "GR_ALL":
            return self._record_receipt(p, d, {i.line_no: i.qty for i in d.items}, "all received")
        self.db.set_state(p.phone, "GRN_DETAIL", {"dispatch_id": dispatch_id})
        listing = "\n".join(f"{i.line_no}. {i.name} — {qty(i.qty)} {i.unit}" for i in d.items)
        self._text(p, f"Tell me what actually came for {d.dispatch_no}:\n{listing}\n\n"
                      "Reply like *1-45, 3-0* (line – qty received), or in words: \"cement 45 bag aaya, sand nahi aaya\".\n"
                      "_Lines you don't mention are counted as fully received._")

    def _grn_detail(self, p: Person, msg: Incoming, data: dict) -> None:
        self.db.set_state(p.phone, "")
        d = store.load_dispatch(self.db, data["dispatch_id"])
        if d is None or d.status != IN_TRANSIT:
            return self._text(p, "That delivery is already recorded.")
        if msg.kind in ("image", "document"):
            return self._signed_slip(p, self._content(msg))
        text = self._content(msg).text if msg.kind != "text" else msg.text
        local = [{"line_no": i.line_no, "name": i.name, "qty": i.qty, "unit": i.unit} for i in d.items]
        reported = self.parser.parse_receipt(text, local)
        if not reported:
            return self._text(p, "I couldn't match that to the lines, so nothing was recorded. Tap *Short/damaged* again "
                                 "and reply like *1-45, 3-0* (line – qty received), or tap *All received*.")
        got = {i.line_no: i.qty for i in d.items}
        for r in reported:
            if r.line_no in got:
                got[r.line_no] = r.qty
        self._record_receipt(p, d, got, text)

    def _record_receipt(self, p: Person, d: Dispatch, got: dict[int, float], text: str,
                        remarks: dict[int, str] | None = None) -> None:
        remarks = remarks or {}
        now = clock.now_iso()
        short = []
        ledger_ids = []
        slip_ids = set()
        with self.db.transaction():
            for it in d.items:
                q = got.get(it.line_no, it.qty)
                self.db.run("UPDATE dispatch_items SET received_qty = ?, remark = ? WHERE id = ?",
                            (q, remarks.get(it.line_no, ""), it.id))
                if it.slip_line_id:
                    self.db.run(
                        "UPDATE slip_lines SET received_qty = (SELECT SUM(received_qty) FROM dispatch_items WHERE slip_line_id = ?), "
                        "received_at = ?, received_by = ? WHERE id = ?", (it.slip_line_id, now, p.phone, it.slip_line_id))
                    slip_ids.add(self.db.one("SELECT slip_id FROM slip_lines WHERE id = ?", (it.slip_line_id,))["slip_id"])
                if q > 0 and it.stock_item:
                    ledger_ids.append(self.db.run(
                        "INSERT INTO stock_ledger(site_code, item_key, name, unit, qty, kind, ref, by_phone, note, created_at) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (d.site_code, it.item_key, it.name, it.unit, q, "RECEIVED",
                         f"{d.dispatch_no}" + (f" / {it.slip_no}" if it.slip_no else ""), p.phone,
                         d.carrier or d.vehicle_no, now)))
                if q + 1e-9 < it.qty:
                    short.append((it, q))
            self.db.run("UPDATE dispatches SET status = 'RECEIVED', received_at = ?, received_by = ?, receipt_note = ? "
                        "WHERE id = ?", (now, p.phone, text[:300], d.id))
        self.db.audit(p.phone, "receipt", d.dispatch_no, received=got, remarks=remarks, text=text)
        enqueue(self.db, "dispatch", d.id)
        for sid in slip_ids:
            enqueue(self.db, "slip", sid)
        for lid in ledger_ids:
            enqueue(self.db, "ledger", lid)
        d = store.load_dispatch(self.db, d.id)
        site_name = self.roster.site_name(d.site_code)
        doc_btn = (f"DOC:sds:{d.id}", "📄 Signed slip") if d.signed_media else (f"DOC:ds:{d.id}", "📄 Delivery slip")
        buttons = [doc_btn, (f"DOC:rec:{d.dispatch_no}", "🔗 Records")]
        signed = " · signed slip received" if d.signed_media else " · ⚠️ no signed slip yet"
        if short:
            lines = "\n".join(f"• {it.name}: got {qty(q)} of {qty(it.qty)} {it.unit}"
                              + (f" ({it.indent_no or it.slip_no})" if it.indent_no or it.slip_no else "")
                              + (f" — {remarks[it.line_no]}" if remarks.get(it.line_no) else "") for it, q in short)
            via = f" (sent via {d.carrier or d.vehicle_no})" if d.carrier or d.vehicle_no else ""
            alert = f"⚠️ *Short delivery at {site_name}* — {d.dispatch_no}{via}\n{lines}\nReported by {p.name}{signed}."
            self._tell(self.roster.by_role("logistics", "approver") + self.roster.bill_recorders() + self.roster.overseers(),
                       alert, buttons, skip=(p.phone,), kind="grn")
            reply = f"Recorded. Shortage reported to logistics and the approver.\n{lines}"
        else:
            head = ("✅ *Delivery received and verified:*" if d.signed_media
                    else "✅ *Delivery received* (signed slip awaited):")
            self._tell(self.roster.by_role("logistics") + self.roster.bill_recorders() + self.roster.overseers(),
                       f"{head} {d.dispatch_no} at {site_name} — {render.n_items(len(d.items))}, by {p.name}"
                       + (" · signed slip received." if d.signed_media else "."),
                       buttons, skip=(p.phone,), kind="grn")
            reply = f"✅ Recorded. Stock for {site_name} updated."
        if not d.signed_media and d.issued_at:
            reply += "\n\n📷 Please also send a photo of the *signed delivery slip* — it is kept with the records."
        self._text(p, reply)

    def _usage(self, p: Person, text: str) -> None:
        stock = store.stock_summary(self.db, p.site)
        used = self.parser.parse_usage(text, stock)
        if not used:
            return self._text(p, "Tell me what was used, e.g. *used 10 bag cement, 2 brass sand*.")
        now = clock.now_iso()
        report = []
        for u in used:
            if u.qty <= 0:
                continue
            lid = self.db.run(
                "INSERT INTO stock_ledger(site_code, item_key, name, unit, qty, kind, ref, by_phone, note, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)", (p.site, u.item_key, u.name, u.unit, -u.qty, "USED", "", p.phone, text[:200], now))
            enqueue(self.db, "ledger", lid)
            left = self.db.one("SELECT ROUND(SUM(qty), 3) AS q FROM stock_ledger WHERE site_code = ? AND item_key = ? AND unit = ?",
                               (p.site, u.item_key, u.unit))["q"]
            warn = " ⚠️ below zero — please check" if left < 0 else ""
            report.append(f"{u.name}: used {qty(u.qty)} {u.unit}, left {qty(left)}{warn}")
        self.db.audit(p.phone, "usage", p.site, text=text)
        self._text(p, "📝 Recorded:\n" + "\n".join(report))

    # ================================================================ reports & schedule

    def _report(self) -> str:
        now = clock.now()
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat(timespec="seconds")
        # Value: what the shop billed when a bill is recorded, else the estimate (quoted or last rate).
        est = "CASE WHEN sl.rate > 0 THEN sl.amount ELSE sl.qty * COALESCE(sl.last_rate, 0) END"
        billed = ("(SELECT SUM(bl.amount) FROM bill_lines bl JOIN bills b ON b.id = bl.bill_id "
                  "WHERE bl.slip_line_id = sl.id AND b.status = 'RECORDED')")
        approved = self.db.q(
            f"SELECT sl.site_code, sl.vendor, sl.company, COALESCE({billed}, {est}) AS amount FROM slip_lines sl "
            "JOIN slips s ON s.id = sl.slip_id WHERE sl.status = 'APPROVED' AND sl.action = 'BUY' AND s.decided_at >= ?",
            (start,))
        rejected = self.db.one(
            f"SELECT COUNT(*) AS n, COALESCE(SUM({est}), 0) AS a FROM slip_lines sl JOIN slips s ON s.id = sl.slip_id "
            "WHERE sl.status = 'REJECTED' AND sl.action = 'BUY' AND s.decided_at >= ?", (start,))
        n_slips = self.db.one("SELECT COUNT(*) AS n FROM slips WHERE status IN ('APPROVED','PARTIAL') AND decided_at >= ?", (start,))["n"]
        total = sum(r["amount"] for r in approved)
        by_site: dict[str, float] = {}
        by_vendor: dict[str, float] = {}
        by_company: dict[str, float] = {}
        for r in approved:
            by_site[r["site_code"]] = by_site.get(r["site_code"], 0) + r["amount"]
            by_vendor[r["vendor"]] = by_vendor.get(r["vendor"], 0) + r["amount"]
            co = self.roster.company_of(r["company"]).label
            by_company[co] = by_company.get(co, 0) + r["amount"]
        pending = store.pending_slips(self.db)
        undelivered = self.db.one("SELECT COUNT(*) AS n FROM slip_lines WHERE status = 'APPROVED' AND action = 'BUY' "
                                  "AND received_qty IS NULL AND closed_at IS NULL")["n"]
        shorts = self.db.one(
            "SELECT COUNT(*) AS n FROM slip_lines WHERE received_qty IS NOT NULL AND received_qty < qty AND received_at >= ?", (start,))["n"]
        lines = [f"📊 *{now.strftime('%B %Y')} so far*", f"Approved: *{lakh(total)}* across {n_slips} list(s)"
                 + (" _(billed where bills are in, else estimated)_" if total else "")]
        if by_company and self.roster.multi_company:
            lines.append("By company: " + " · ".join(f"{k} {lakh(v)}" for k, v in sorted(by_company.items(), key=lambda x: -x[1])))
        if by_site:
            lines.append("By site: " + " · ".join(f"{self.roster.site_name(k)} {lakh(v)}" for k, v in sorted(by_site.items(), key=lambda x: -x[1])))
        if by_vendor:
            top = sorted(by_vendor.items(), key=lambda x: -x[1])[:5]
            lines.append("Top vendors: " + " · ".join(f"{k} {lakh(v)}" for k, v in top))
        credit = store.credit_by_vendor(self.db, start)
        if credit:
            lines.append("On credit (shop bills recorded): " + " · ".join(f"{v} {lakh(t)} ({n})" for v, t, n in credit[:6]))
        unbilled = [c for c in store.open_challans(self.db) if c.status == "OPEN"]
        if unbilled:
            lines.append(f"Indents not billed yet: {len(unbilled)} (" + ", ".join(c.challan_no for c in unbilled[:5]) + ")")
        if rejected["n"]:
            lines.append(f"Rejected: {lakh(rejected['a'])} ({rejected['n']} line{'s' if rejected['n'] != 1 else ''})")
        est_pending = sum(s.total for s in pending)
        lines.append(f"Waiting for approval: {len(pending)}" + (f" (est. {lakh(est_pending)})" if est_pending else ""))
        lines.append(f"Approved but not yet delivered: {undelivered} line(s)")
        in_transit = self.db.one("SELECT COUNT(*) AS n FROM dispatches WHERE status = 'OPEN'")["n"]
        if in_transit:
            lines.append(f"Dispatches not yet confirmed by site: {in_transit}")
        if shorts:
            lines.append(f"⚠️ Short deliveries this month: {shorts}")
        return "\n".join(lines)

    def tick(self) -> None:
        """Periodic jobs: reminders, daily digest, backup, Google sync. Safe to call often."""
        with self.lock:
            now = clock.now()
            self._approval_reminders(now)
            self._draft_reminders(now)
            self._receipt_reminders(now)
            self._daily(now)
            for row in self.db.q("SELECT k FROM kv WHERE k LIKE 'batch:%'"):  # in case a timer was lost in a restart
                self._flush_batch(row["k"].split(":", 1)[1])
        if self.gsync is not None:
            with self._sync_lock:
                process_queue(self.db, self.gsync, self.roster)
        self._zoho_daily(clock.now())

    def _zoho_daily(self, now) -> None:
        """Refresh past rates from Zoho Books once a day, in the background (the first run can take minutes)."""
        from .zoho import from_settings

        today = now.date().isoformat()
        if not (0 <= self.s.zoho_sync_hour <= now.hour) or self.db.kv_get("last_zoho_sync") == today:
            return
        zb = from_settings(self.s)
        if zb is None or not self._zoho_lock.acquire(blocking=False):
            return
        self.db.kv_set("last_zoho_sync", today)

        def run():
            from .zoho import ZohoError, sync_rates

            try:
                stats = sync_rates(self.db, zb, self.s.zoho_sync_days, self.s.zoho_max_calls)
                log.info("Zoho Books rates synced: %s", stats)  # bills left over are fetched in tomorrow's run
            except (ZohoError, httpx.HTTPError) as e:
                log.warning("Zoho Books sync failed: %s", e)
            finally:
                self._zoho_lock.release()

        threading.Thread(target=run, daemon=True).start()

    def _approval_reminders(self, now) -> None:
        due = now - timedelta(hours=self.s.approval_reminder_hours)
        for row in self.db.q("SELECT id, reminder_count FROM slips WHERE status = 'PENDING' AND reminder_count < ? AND COALESCE(reminded_at, submitted_at) <= ?",
                             (self.s.max_approval_reminders, due.isoformat(timespec="seconds"))):
            slip = store.load_slip(self.db, row["id"])
            hours = int((now - clock.parse(slip.submitted_at)).total_seconds() // 3600)
            for a in self.roster.by_role("approver"):
                self._send_approval_card(a, slip, slip.pdf_path or "", prefix=f"⏰ *Reminder:* waiting {hours}h for your approval")
            self.db.run("UPDATE slips SET reminded_at = ?, reminder_count = reminder_count + 1 WHERE id = ?",
                        (now.isoformat(timespec="seconds"), slip.id))
            if row["reminder_count"] + 1 >= self.s.max_approval_reminders:
                for l in self.roster.by_role("logistics"):
                    self._notify(l, f"{slip.slip_no} still waiting for approval",
                                 lambda l=l: self._text(l, f"⏳ {slip.slip_no} has waited {hours}h for approval. "
                                                           "You may want to call."))

    def _draft_reminders(self, now) -> None:
        due = (now - timedelta(minutes=self.s.draft_reminder_minutes)).isoformat(timespec="seconds")
        for r in self.db.q("SELECT id, entered_by_phone FROM requisitions WHERE status = 'DRAFT' AND reminded_at IS NULL AND updated_at <= ?", (due,)):
            person = self.roster.person(r["entered_by_phone"])
            self.db.run("UPDATE requisitions SET reminded_at = ? WHERE id = ?", (now.isoformat(timespec="seconds"), r["id"]))
            if person is None:
                continue
            req = store.load_requisition(self.db, r["id"])

            def send(person=person, req=req):
                self._text(person, "⏰ This list was *not sent* yet:\n\n" + render.req_card(req, self.roster), kind="req", entity=f"req:{req.id}")
                self._buttons(person, "Send it to logistics?", [(f"RQ_OK:{req.id}", "✅ Confirm"), (f"RQ_X:{req.id}", "❌ Cancel")],
                              kind="req", entity=f"req:{req.id}")
            self._notify(person, "Your material list has not been sent yet", send)

    def _daily(self, now) -> None:
        today = now.date().isoformat()
        if self.db.kv_get("last_backup") != today:
            dest = Path(self.s.backup_dir) / f"purchasebot-{today}.db"
            self.db.backup_to(dest)
            self.db.kv_set("last_backup", today)
            if self.gsync:
                enqueue(self.db, "file", f"{dest}|Backups")
            for old in sorted(Path(self.s.backup_dir).glob("purchasebot-*.db"))[:-30]:
                old.unlink(missing_ok=True)
        if 0 <= self.s.logistics_todo_hour <= now.hour and self.db.kv_get("last_todo") != today:
            self.db.kv_set("last_todo", today)
            todo = self._todo_text(now)
            if todo:
                for l in self.roster.by_role("logistics"):
                    self._notify(l, "Today's purchase to-do list", lambda l=l: self._text(l, todo))
            from .records import exceptions_text

            stuck = exceptions_text(self.db, self.roster, now, self.s)
            if stuck:
                for who in self.roster.overseers():
                    self._notify(who, "Items stuck in the purchase process", lambda who=who: (
                        self._text(who, stuck), self.wa_link(who, "Open the records page to see each one.",
                                                             "🔗 Open records", self.records_url(who))))
        if 0 <= self.s.daily_digest_hour <= now.hour and self.db.kv_get("last_digest") != today:
            self.db.kv_set("last_digest", today)
            sites = self._site_status(now)
            decided_today = self.db.one("SELECT COUNT(*) AS n FROM slips WHERE decided_at >= ?", (today,))["n"]
            if decided_today or store.pending_slips(self.db) or sites:
                from .records import pipeline_text

                body = ("🌙 *Daily summary*\n" + (sites + "\n\n" if sites else "") + self._report() + "\n\n"
                        + pipeline_text(self.db, self.roster, now))
                audience = self.roster.by_role("approver", "observer", "accounts") + self.roster.overseers()
                seen: set[str] = set()
                for who in audience:
                    if who.phone in seen:
                        continue
                    seen.add(who.phone)
                    self._notify(who, "Daily purchase summary", lambda who=who: (
                        self._text(who, body), self.wa_link(who, "Every record, searchable:", "🔗 Open records",
                                                            self.records_url(who))))

    def _site_status(self, now) -> str:
        """Per site: what's waiting and for how long. Empty when nothing is open."""
        out = []
        for site in self.roster.sites:
            items = [i for i in store.open_items(self.db) if i["site_code"] == site.code]
            waiting = store.undispatched_lines(self.db, site.code)
            in_transit = store.open_dispatches(self.db, site.code)
            if not (items or waiting or in_transit):
                continue
            parts = []
            if items:
                oldest = max((now - clock.parse(i["submitted_at"])).days for i in items)
                parts.append(f"{len(items)} requested, no slip yet" + (f" (oldest {oldest}d)" if oldest else ""))
            if waiting:
                parts.append(f"{len(waiting)} approved, not sent")
            if in_transit:
                parts.append(f"{len(in_transit)} dispatch{'es' if len(in_transit) != 1 else ''} not confirmed")
            out.append(f"📍 {site.name}: " + " · ".join(parts))
        return ("*Sites*\n" + "\n".join(out)) if out else ""

    def _todo_text(self, now) -> str:
        lines = []
        stale = timedelta(days=self.s.stale_requirement_days)
        for site in self.roster.sites:
            items = [i for i in store.open_items(self.db) if i["site_code"] == site.code]
            if items:
                lines += ["", f"📍 *{site.name.upper()}* — {len(items)} to buy"]
                for i in items[:12]:
                    age = now - clock.parse(i["submitted_at"])
                    tag = f" ⏰ {age.days}d" if age >= stale else ""
                    tag += " 🔴" if i["urgent"] else ""
                    tag += f" · ⏳ _{i['note']}_" if i.get("note") else ""
                    lines.append(f"{i['ref']} {i['name']} — {qty(i['qty'])} {i['unit']}{tag}")
        waiting = [l for s in self.roster.sites for l in store.undispatched_lines(self.db, s.code)]
        if waiting:
            lines += ["", f"🧾 *Approved, not dispatched:* {len(waiting)} line(s) — " +
                      ", ".join(sorted({l['slip_no'] for l in waiting}))]
        unconfirmed = [d for s in self.roster.sites for d in store.open_dispatches(self.db, s.code)]
        if unconfirmed:
            lines += ["", "🚚 *Sent, site hasn't confirmed:* " + ", ".join(
                f"{d.dispatch_no} {self.roster.site_name(d.site_code)} ({(now - clock.parse(d.created_at)).days}d)" for d in unconfirmed)]
        pending = store.pending_slips(self.db)
        if pending:
            lines += ["", "⏳ *Waiting for approval:* " + ", ".join(s.slip_no for s in pending)]
        unbilled = store.open_challans(self.db)
        if unbilled:
            lines += ["", "🧾 *Challans without a bill yet:* " + ", ".join(f"{c.challan_no} {c.vendor}" for c in unbilled)]
        return ("☀️ *Today's list*" + "\n".join([""] + lines)) if lines else ""

    def _receipt_reminders(self, now) -> None:
        due = (now - timedelta(hours=self.s.receipt_reminder_hours)).isoformat(timespec="seconds")
        for row in self.db.q("SELECT id FROM dispatches WHERE status = 'OPEN' AND reminded_at IS NULL "
                             "AND COALESCE(issued_at, created_at) <= ?", (due,)):
            self.db.run("UPDATE dispatches SET reminded_at = ? WHERE id = ?", (now.isoformat(timespec="seconds"), row["id"]))
            self._send_receipt_card(store.load_dispatch(self.db, row["id"]))
        # Received by a tap, but the signed slip never came back: ask once.
        for row in self.db.q("SELECT id FROM dispatches WHERE status = 'RECEIVED' AND signed_media = '[]' "
                             "AND issued_at IS NOT NULL AND received_at <= ?", (due,)):
            key = f"signrem:{row['id']}"
            if self.db.kv_get(key):
                continue
            self.db.kv_set(key, now.date().isoformat())
            d = store.load_dispatch(self.db, row["id"])
            for e in self.roster.engineers_for(d.site_code):
                self._notify(e, f"Signed delivery slip {d.dispatch_no} still missing", lambda e=e: self._text(
                    e, f"📷 Please send a photo of the *signed delivery slip {d.dispatch_no}* "
                       f"(received {clock.fmt(d.received_at, with_time=False)}). It is kept with the records."))

def _parsed_dict(parsed) -> dict | None:
    """A signed-slip reading in a form that can wait in the conversation state."""
    if parsed is None:
        return None
    return {"dispatch_no": parsed.dispatch_no, "signed": parsed.signed, "receiver": parsed.receiver,
            "unclear": parsed.unclear,
            "lines": {str(l.line_no): {"qty": l.qty, "remark": l.remark} for l in parsed.lines}}


def _mime(path: Path) -> str:
    return {".png": "image/png", ".webp": "image/webp", ".pdf": "application/pdf"}.get(path.suffix.lower(), "image/jpeg")


def _same_shop(a: str, b: str) -> bool:
    """'Om Traders' / 'OM TRADERS, PORT BLAIR' / 'Ome Trader' are one shop."""
    from .rates import similarity

    na, nb = norm_key(a), norm_key(b)
    if not na or not nb:
        return False
    first_a, first_b = na.split()[0], nb.split()[0]
    return na in nb or nb in na or similarity(a, b) >= 0.5 or (len(first_a) >= 3 and first_a[:3] == first_b[:3])
