"""The purchase workflow, driven by WhatsApp messages.

    Engineer ──list/voice/photo──▶ draft requisition ──✅──▶ REQ-NIC-0012 (items N17, N18…)
    Abbas ──"N17 N18 Om se, N19 nahi mila, N20 already sent"──▶ draft purchase list PS-0042
          (shop per item, last rates, checks; not-available / already-sent items noted) ──📤──▶
    Approver ──"yes" / "3 nahi" / button──▶ signed list + one signed challan per shop ──▶ Abbas
    Abbas ──photo of the shop's bill──▶ checked against the challan ──✅──▶ approver, accounts, rates
    Abbas ──"dispatch PS-42"──▶ engineer ──"All received" / shortage──▶ site stock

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

import httpx

from . import approval, clock, render, store
from .approval import Decision
from .config import Settings
from .db import DB
from .fmt import inr, lakh, qty
from .google_sync import GoogleSync, enqueue, process_queue
from .llm import (DISPATCH_WORDS, UNITS, ParsedDispatchItem, ParsedItem, ParsedSlipLine, ParseError, Parser, ReqParse,
                  norm_key, norm_unit)
from .models import (APPROVED, BILLED, BUY, CANCELLED, DRAFT, DROP, PART_BILLED, PARTIAL, PENDING, PENDING_STOCK,
                     REJECTED, SENT, Challan, Flag, Slip)
from .pdf import render_challan_pdf, render_requirements_pdf, render_slip_pdf
from .rates import RateBook
from .rates import record as record_rate
from .roster import READERS, Person, Roster
from .signing import Signer, canonical, verify_code
from .speech import Speech, SpeechError
from .whatsapp import REENGAGEMENT_ERROR, Incoming, WhatsApp, WhatsAppError

log = logging.getLogger(__name__)

HELP_WORDS = {"help", "menu", "start", "hi", "hello", "namaste", "madad", "?"}
# A photo or message from logistics that is a shop's bill rather than a requirement list.
BILL_WORDS = re.compile(r"\b(bill|invoice|cash ?memo|challan|receipt|parchi|purchi)\b", re.IGNORECASE)
# Logistics writing to the office, not to the purchase flow: "Sir any plan of sending cement on Monday?",
# "Bending wire bundle qty sir from Hira Metal ??", "Please guide path forward."
ASK_WORDS = re.compile(
    r"\?|\b(sir|sirji|please guide|guide (?:me|us)|path forward|any plan|kindly (?:advise|confirm|guide)|advi[sc]e|"
    r"let (?:me|us) know|please (?:tell|confirm|suggest|reply)|what to do|how (?:many|much)|should (?:we|i)|"
    r"shall (?:we|i)|can (?:we|i)|confused|kya|kitna|kitne|kitni|kab|kaise|kaun|batao|bataiye|bata do)\b",
    re.IGNORECASE)
# "need to be dispatched", "to be loaded", "not sent yet", or a question: a plan, not a report of a dispatch.
NOT_DISPATCHED = re.compile(
    r"\b(?:need(?:s|ed)? to be|to be|will be|should be|has to be|have to be|must be|yet to be|not)\s+"
    r"(?:dispatch(?:ed)?|loaded|shipped|sent|handed over)\b|\?", re.IGNORECASE)
CHITCHAT = re.compile(r"(?:(?:ok+|okay|thanks?|thank you|thx|noted|ji|sir|👍|🙏|👌)[\s.!,]*)+", re.IGNORECASE)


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
        self.lock = threading.RLock()
        self._sync_lock = threading.Lock()
        self._zoho_lock = threading.Lock()
        self._timers: dict[str, threading.Timer] = {}
        clock.set_timezone(settings.timezone)

    # ================================================================ entry

    def handle(self, msg: Incoming) -> None:
        with self.lock:
            if not msg.wamid or not self.db.mark_processed(msg.wamid):
                return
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
        if text.lower() in HELP_WORDS and msg.kind == "text":
            self._db_state_clear_if(p, ("QUERY", "PARTIAL_CONFIRM", "VOICE_CONFIRM", "GRN_DETAIL"))
            return self._text(p, render.help_text(p, self.roster))
        if msg.context_id:
            ob = self.db.outbound(msg.context_id)
            if ob and self._on_quote(p, msg, ob):
                return
        handler = {"engineer": self._as_engineer, "logistics": self._as_logistics, "approver": self._as_approver,
                   "observer": self._as_observer, "accounts": self._as_observer}[p.role]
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
            self.wa.send_text(msg.phone, "This number is not registered with the purchase system. "
                                         "Please ask the office to add you.")

    # ================================================================ sending

    def _text(self, to: Person | str, text: str, kind: str = "info", entity: str = "", reply_to: str = "") -> str:
        phone = to.phone if isinstance(to, Person) else to
        wamid = ""
        for part in render.split_text(text):
            wamid = self.wa.send_text(phone, part, reply_to=reply_to)
            self.db.record_outbound(wamid, phone, kind, entity)
        return wamid

    def _buttons(self, to: Person, body: str, buttons: list[tuple[str, str]], kind: str = "info", entity: str = "") -> str:
        wamid = self.wa.send_buttons(to.phone, body, buttons)
        self.db.record_outbound(wamid, to.phone, kind, entity)
        return wamid

    def _doc(self, to: Person, path: str, caption: str, kind: str = "info", entity: str = "") -> str:
        wamid = self.wa.send_document(to.phone, path, caption=caption)
        self.db.record_outbound(wamid, to.phone, kind, entity)
        return wamid

    def _notify(self, to: Person, summary: str, send) -> bool:
        """Run `send()`; if the person is outside WhatsApp's 24h window, send the
        approved template instead. Tapping its button re-sends what's pending."""
        try:
            send()
            return True
        except WhatsAppError as e:
            if e.code != REENGAGEMENT_ERROR:
                log.error("WhatsApp send to %s failed: %s", to.name, e)
                return False
            try:
                wamid = self.wa.send_template(to.phone, self.s.wa_template_name, self.s.wa_template_lang,
                                              [summary], button_payload="SHOW_PENDING")
                self.db.record_outbound(wamid, to.phone, "template")
            except WhatsAppError as e2:
                log.error("Template to %s failed: %s", to.name, e2)
            return False

    # ================================================================ buttons & quotes

    def _button(self, p: Person, msg: Incoming) -> None:
        action, *args = msg.button_id.split(":")
        if action == "SHOW_PENDING":
            return self._show_pending(p)
        role_actions = {
            "engineer": {"RQ_OK", "RQ_EDIT", "RQ_X", "GR_ALL", "GR_SHORT"},
            "logistics": {"RQ_OK", "RQ_EDIT", "RQ_X", "SL_SEND", "SL_EDIT", "SL_X", "SITE", "PH_BILL", "PH_REQ",
                          "BL_OK", "BL_X", "ASK_SEND"},
            "approver": {"AP_YES", "AP_NO", "AP_ASK", "AP_PYES", "AP_PNO", "AK_ANS", "AK_SLIP"},
        }.get(p.role, set())
        if action not in role_actions:
            return self._text(p, "That button isn't for you.")
        if p.role == "logistics" and action != "SITE":
            self._flush_batch(p.phone)
            self._flush_asks(p.phone)
        if action == "ASK_SEND":
            return self._ask_sent(p, args[0])
        if action in ("AK_ANS", "AK_SLIP"):
            return self._ask_or_slip_chosen(p, action, args[0])
        if action.startswith("RQ_"):
            return self._req_button(p, action, int(args[0]))
        if action.startswith("SL_"):
            return self._slip_button(p, action, int(args[0]))
        if action.startswith("GR_"):
            return self._grn_button(p, action, int(args[0]))
        if action == "SITE":
            return self._site_chosen(p, args[0], args[1] if len(args) > 1 else None)
        if action in ("PH_BILL", "PH_REQ"):
            return self._photo_kind_chosen(p, action == "PH_BILL")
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
        if entity.startswith("ask:") and msg.kind in ("text", "audio"):
            # A reply on logistics' question is an answer for him, never a decision on a slip.
            text = ("🎙 " + self._content(msg).heard) if msg.kind == "audio" else msg.text.strip()
            qid = int(entity.split(":")[1])
            if p.role in ("approver", "observer"):
                self._answer_ask(p, qid, text)
                return True
            if p.role == "logistics" and ob["kind"] == "answer":
                self._flush_asks(p.phone)
                self._send_ask(p, [text], qid=qid)
                return True
        if entity.startswith("bill:") and p.role in ("approver", "accounts"):
            # A reply on a shop bill is a comment for logistics, never a decision on a pending list.
            bill = store.load_bill(self.db, int(entity.split(":")[1]))
            text = self._content(msg).text if msg.kind == "audio" else msg.text
            for l in self.roster.by_role("logistics"):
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
        t = msg.text.strip().lower()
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
            hint = ("\n\nNot understood: " + "; ".join(f"\"{u}\"" for u in parsed.unclear[:3])) if parsed.unclear else ""
            return self._text(sender, "I couldn't find any materials in that message.\n"
                                      "Send like:\n_Cement 50 bag_\n_Sariya 12mm 2 ton_\n_Balu 3 truck_"
                                      "\nOr send a voice note / photo of the list." + hint)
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
        if msg.forwarded or msg.kind not in ("text", "audio"):
            self._flush_asks(p.phone)
        state, data = self.db.get_state(p.phone)
        content = self._content(msg) if msg.kind != "text" else Content(msg.text, [], "text")
        text = content.text.strip()
        t = text.lower()
        if state == "AWAIT_SITE":
            site = self.roster.find_site(t)
            if site:
                return self._site_chosen(p, site.code)
            self.db.set_state(p.phone, "")
        if msg.kind in ("image", "document") and not msg.forwarded:
            if BILL_WORDS.search(text):
                return self._bill_input(p, content)
            draft_bill = store.draft_bill_id(self.db, p.phone)
            if draft_bill and not text and self._recent(store.load_bill(self.db, draft_bill).created_at, minutes=15):
                return self._bill_input(p, content)  # the next page of the same bill
            if store.open_challans(self.db) and not store.draft_slip_id(self.db, p.phone):
                return self._ask_photo_kind(p, content)
        if msg.kind == "text" and not msg.forwarded and "\n" in text and re.match(r"^\s*(bill|invoice|cash ?memo)\b", t):
            return self._bill_input(p, content)  # a typed bill: "Bill 4521\nCement 50 bag 410 ..."
        if msg.kind == "text" and not msg.forwarded:
            if re.fullmatch(r"(list|open|pending|items|requirements?)( pdf)?", t):
                return self._open_list(p)
            if re.match(r"^(dispatch|dispatched|shipped|sent|loaded)\b", t) and approval.find_slip_number(t):
                return self._dispatch_command(p, text)
            if re.match(r"^(edit|change|revise|withdraw)\b", t) and approval.find_slip_number(t):
                return self._withdraw_slip(p, approval.find_slip_number(t))
            if re.fullmatch(r"(slips|status)", t):
                return self._slip_status(p)
            if re.fullmatch(r"(stock|stok)", t):
                return self._text(p, render.stock_text(store.stock_summary(self.db), self.roster))
            if self._edit_open_item(p, text):
                return
        m = re.match(r"^\s*([a-z ]{3,20})\s*:\s*(.+)$", text, re.IGNORECASE | re.DOTALL)
        site = self.roster.find_site(m.group(1)) if m else None
        if site:  # "Nicobar: cement 50 bag"
            body = Content(m.group(2), content.attachments, content.source, content.heard, content.saved_path)
            return self._group_requirement(p, body, site.code, forwarded=msg.forwarded)
        letters = "".join(s.letter for s in self.roster.sites)
        has_refs = bool(re.search(rf"\b[{letters}]\d{{1,5}}\b", text, re.IGNORECASE))
        # His dispatch posts from the group: "Car Nicobar Sector - items handed over to Prem…"
        if DISPATCH_WORDS.search(text) and not has_refs and not NOT_DISPATCHED.search(text):
            return self._dispatch_report(p, content)
        if not msg.forwarded and msg.kind in ("text", "audio"):
            if self._is_ask(p, text):
                return self._add_ask(p, content)
            self._flush_asks(p.phone)
        # Anything forwarded from the group, and photos of lists, are site requirements.
        if msg.forwarded or (content.source == "image" and not store.draft_slip_id(self.db, p.phone)):
            return self._group_requirement(p, content, forwarded=msg.forwarded)
        self._slip_input(p, text)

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

    def _arm_flush(self, phone: str, kind: str = "batch") -> None:
        """Flush `kind` ("batch": forwards, "askbatch": questions for the office) once he stops sending."""
        flush = self._flush_asks if kind == "askbatch" else self._flush_batch
        if self.s.forward_batch_seconds <= 0:
            return flush(phone)
        old = self._timers.pop(f"{kind}:{phone}", None)
        if old:
            old.cancel()

        def fire():
            with self.lock:
                flush(phone)
            self.sync_soon()

        t = threading.Timer(self.s.forward_batch_seconds, fire)
        t.daemon = True
        self._timers[f"{kind}:{phone}"] = t
        t.start()

    def flush_batches(self) -> None:
        with self.lock:
            self._flush_all_batches()

    def _flush_all_batches(self) -> None:
        for row in self.db.q("SELECT k FROM kv WHERE k LIKE 'batch:%'"):
            self._flush_batch(row["k"].split(":", 1)[1])
        for row in self.db.q("SELECT k FROM kv WHERE k LIKE 'askbatch:%'"):
            self._flush_asks(row["k"].split(":", 1)[1])

    def _flush_batch(self, phone: str) -> None:
        t = self._timers.pop(f"batch:{phone}", None)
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
        if reqs or batch["skipped"]:
            self._text(p, "\n".join(lines))
        for token in batch["unassigned"]:
            stash = json.loads(self.db.kv_get(f"stash:{token}") or "{}")
            self._ask_site_for(p, token, stash.get("preview", ""))
        # The site's own people see what was logged for them — the check on logistics.
        for site_code, rs in by_site.items():
            items = "\n".join(f"{it.ref} {it.name} — {qty(it.qty)} {it.unit}" for r in rs for it in r.items)
            for e in self.roster.engineers_for(site_code):
                self._notify(e, f"Requirements logged for {self.roster.site_name(site_code)}", lambda e=e, items=items: self._text(
                    e, f"ℹ️ {p.name} logged these requirements for {self.roster.site_name(site_code)} from the group:\n\n"
                       f"{items}\n\nIf anything is wrong, tell him."))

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

    def _open_list(self, p: Person) -> None:
        items = store.open_items(self.db)
        self._text(p, render.open_list(items, self.roster))
        if items:
            path = Path(self.s.pdf_dir) / "lists" / f"requirements-{clock.now().strftime('%Y%m%d-%H%M')}.pdf"
            render_requirements_pdf(items, self.roster, path)
            self._doc(p, str(path), "Open requirements by site — for the market")

    def _slip_input(self, p: Person, text: str) -> None:
        draft_id = store.draft_slip_id(self.db, p.phone)
        draft = store.load_slip(self.db, draft_id) if draft_id else None
        open_items = store.open_items(self.db)
        current = None
        if draft:
            current = [ParsedSlipLine(l.ref or "", l.site_code, l.name, l.item_key, l.qty, l.unit, l.vendor, l.rate,
                                      action=l.action, remark=l.remark) for l in draft.lines + draft.notes]
            # items already on this draft are still "open" for the parser's purposes
            open_refs = {it["ref"] for it in open_items}
            for l in draft.lines + draft.notes:
                if l.ref and l.ref not in open_refs:
                    it = store.item_by_ref(self.db, l.ref)
                    if it:
                        open_items.append(it)
        if CHITCHAT.fullmatch(text.strip()):
            return  # "ok", "thanks sir": nothing to do, and nothing to say
        if not open_items and not current and not re.search(r"\d", text):
            return self._offer_ask(p, text, "There are no open requirements right now, so that can't go on a purchase list.")
        vendors = list(dict.fromkeys([v.name for v in self.roster.vendors] + store.recent_vendor_names(self.db)))
        parsed = self.parser.parse_slip(text, open_items, vendors, [(s.code, s.name) for s in self.roster.sites],
                                        store.known_item_keys(self.db), current)
        lines, notes, problems = self._validate_slip_lines(parsed.lines, draft_id)
        problems += [f"Not understood: \"{u}\"" for u in parsed.unclear[:5]]
        if not lines and not notes:
            msg = "I couldn't make a purchase list from that."
            if problems:
                msg += "\n\n" + "\n".join(f"• {x}" for x in problems)
            msg += ("\n\nSay for each item where to buy it, e.g.\n_N17 N18 Om Traders_\n_N19 to N22 Hira Metals_\n"
                    "_N23 not available_\n_N24 already sent by MV Campbell Bay_\n_N25 not needed_\n"
                    "A voice note works too. Prices are optional.")
            self._text(p, msg)
            letters = "".join(s.letter for s in self.roster.sites)
            if not re.search(rf"\b[{letters}]\s?\d{{1,5}}\b", text, re.IGNORECASE):
                self._offer_ask(p, text, "")
            return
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
                    "amount, requested_qty, last_rate, last_rate_date, last_vendor, last_rate_name, flags, action, remark) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (draft_id, n if l["action"] == BUY else 0, l["site_code"], l["req_item_id"], l["name"], l["item_key"],
                     l["qty"], l["unit"], l["vendor"], l["rate"], l["amount"], l["requested_qty"], l["last_rate"],
                     l["last_rate_date"], l["last_vendor"], l["last_rate_name"], l["flags"], l["action"], l["remark"]),
                )
        slip = store.load_slip(self.db, draft_id)
        self.db.audit(p.phone, "slip_draft", slip.slip_no, lines=len(slip.lines), notes=len(slip.notes), est=slip.total)
        body = render.slip_text(slip, self.roster, "draft")
        if parsed.note:
            body = f"_{parsed.note}_\n\n" + body
        if problems:
            body += "\n\n❓ " + "\n❓ ".join(problems)
        self._text(p, body, kind="slip", entity=f"slip:{slip.id}:{slip.version}")
        send = "📤 Send for approval" if slip.lines else "📤 Record"
        hint = ("Send more lines or changes, or send it for approval." if slip.lines else
                "Nothing here needs approval. Tap Record to update the sites, or send more lines.")
        self._buttons(p, render.slip_short(slip) + "\n\n" + hint,
                      [(f"SL_SEND:{slip.id}", send), (f"SL_EDIT:{slip.id}", "✏️ Change"),
                       (f"SL_X:{slip.id}", "🗑 Discard")], kind="slip", entity=f"slip:{slip.id}:{slip.version}")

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
            out.append({
                "site_code": site_code, "req_item_id": item["id"] if item else None, "name": name, "item_key": key,
                "qty": q, "unit": unit, "vendor": vendor, "rate": round(rate, 2), "amount": round(q * rate, 2),
                "requested_qty": item["qty"] if item else None, "action": BUY, "remark": pl.remark.strip(),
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
            l["flags"] = json.dumps([f.to_dict() for f in flags], ensure_ascii=False)
        # group lines by site so the list reads site by site
        order = {s.code: i for i, s in enumerate(self.roster.sites)}
        out.sort(key=lambda l: order.get(l["site_code"], 99))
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

    def _slip_button(self, p: Person, action: str, slip_id: int) -> None:
        slip = store.load_slip(self.db, slip_id)
        if slip is None or slip.prepared_by_phone != p.phone:
            return self._text(p, "That slip isn't yours.")
        if slip.status != DRAFT:
            return self._text(p, f"{slip.slip_no} is already {slip.status.lower()}.")
        if action == "SL_EDIT":
            return self._text(p, "Send the change, e.g. \"N17 Hira Metals\", \"N18 not available\", \"remove line 3\".")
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
        for a in approvers:
            self._send_approval_card(a, slip, str(path))
        self._tell_sites_about_notes(p, slip)
        self._text(p, f"📤 *{slip.slip_no}* ({render.n_items(len(slip.lines))}, est. {inr(slip.total)}) sent to "
                      f"{', '.join(a.name for a in approvers)} for approval.")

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

    def _send_approval_card(self, a: Person, slip: Slip, pdf_path: str, prefix: str = "") -> None:
        entity = f"slip:{slip.id}:{slip.version}"

        def send():
            self._doc(a, pdf_path, f"{slip.slip_no} — for your approval", kind="approval", entity=entity)
            self._text(a, (prefix + "\n\n" if prefix else "") + render.slip_text(slip, self.roster, "for your approval"),
                       kind="approval", entity=entity)
            self._buttons(a, render.approval_prompt(slip),
                          [(f"AP_YES:{slip.id}:{slip.version}", "✅ Approve all"),
                           (f"AP_NO:{slip.id}:{slip.version}", "❌ Reject"),
                           (f"AP_ASK:{slip.id}:{slip.version}", "❓ Ask logistics")],
                          kind="approval", entity=entity)

        self._notify(a, f"Purchase list {slip.slip_no} ({render.n_items(len(slip.lines))}, est. {inr(slip.total)}) "
                        "is waiting for your approval", send)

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

    # ================================================================ questions for the office
    #
    # Abbas writes to the bot as he would to Sir: "Sir any plan of sending cement on Monday?",
    # "Bending wire bundle qty from Hira Metal??". None of it is a requirement, a purchase line or a
    # dispatch, so it goes to the approver and observers. A reply on it comes back to him, and his reply
    # on that answer goes back to them. Nothing in this thread can approve a slip.

    def _office(self) -> list[Person]:
        return self.roster.by_role("approver", "observer")

    def _is_ask(self, p: Person, text: str) -> bool:
        t = text.strip()
        if not t or CHITCHAT.fullmatch(t):
            return False
        letters = "".join(s.letter for s in self.roster.sites)
        # "N17 Om Traders", "N 17 kitna?" (voice transcripts put a space in refs), "PS-42": the purchase flow
        if re.search(rf"\b[{letters}]\s?\d{{1,5}}\b", t, re.IGNORECASE) or approval.find_slip_number(t) is not None:
            return False
        # While he is still typing to Sir, the next lines belong to the same message.
        return bool(ASK_WORDS.search(t)) or bool(self.db.kv_get(f"askbatch:{p.phone}"))

    def _add_ask(self, p: Person, content: Content) -> None:
        key = f"askbatch:{p.phone}"
        raw = self.db.kv_get(key)
        texts = json.loads(raw) if raw else []
        texts.append(("🎙 " if content.source == "voice" else "") + content.text.strip())
        self.db.kv_set(key, json.dumps(texts, ensure_ascii=False))
        if not raw and self.s.forward_batch_seconds > 0:
            self._text(p, f"📝 Noted for {', '.join(o.name for o in self._office())}. Send anything else to add — "
                          "it all goes to them in one message.")
        self._arm_flush(p.phone, "askbatch")

    def _flush_asks(self, phone: str) -> None:
        t = self._timers.pop(f"askbatch:{phone}", None)
        if t:
            t.cancel()
        raw = self.db.kv_get(f"askbatch:{phone}")
        if not raw:
            return
        self.db.run("DELETE FROM kv WHERE k = ?", (f"askbatch:{phone}",))
        p = self.roster.person(phone)
        if p is not None:
            self._send_ask(p, json.loads(raw))

    def _send_ask(self, p: Person, texts: list[str], qid: int | None = None) -> None:
        """A new question (qid None), or his reply to an answer on question `qid`."""
        office = self._office()
        if qid is not None and not self.db.kv_get(f"ask:{qid}"):
            qid = None
        if qid is None:
            qid = self.db.next_counter("ask")
            ask = {"from": p.phone, "to": [o.phone for o in office], "at": clock.now_iso(), "texts": [], "answered": ""}
        else:
            ask = json.loads(self.db.kv_get(f"ask:{qid}"))
            ask.update(at=clock.now_iso(), answered="")
        ask["texts"] += texts
        self.db.kv_set(f"ask:{qid}", json.dumps(ask, ensure_ascii=False))
        body = self._ask_body(p, texts, follow_up=len(ask["texts"]) > len(texts))
        for o in office:
            self.db.kv_set(f"askopen:{o.phone}", str(qid))
            self._notify(o, f"{p.name} has a question for you",
                         lambda o=o: self._text(o, body, kind="ask", entity=f"ask:{qid}"))
        self.db.audit(p.phone, "ask", f"ask:{qid}", text="\n".join(texts))
        n = f" ({len(texts)} messages)" if len(texts) > 1 else ""
        self._text(p, f"📨 Sent to {', '.join(o.name for o in office)}{n}. Their reply will come to you here.")

    def _ask_body(self, p: Person, texts: list[str], follow_up: bool = False) -> str:
        lines = texts[0] if len(texts) == 1 else "\n".join(f"• {t}" for t in texts)
        head = f"💬 *{p.name} replied:*" if follow_up else f"❓ *{p.name} asks:*"
        return f"{head}\n{lines}\n\n_Reply to this message (swipe right on it) to answer {p.name}._"

    def _open_ask(self, p: Person) -> tuple[int, dict] | None:
        """The latest question sent to `p` that nobody has answered, if it came in the last 24 hours."""
        qid = self.db.kv_get(f"askopen:{p.phone}")
        raw = self.db.kv_get(f"ask:{qid}") if qid else ""
        if not raw:
            return None
        ask = json.loads(raw)
        if ask["answered"] or clock.now() - clock.parse(ask["at"]) > timedelta(hours=24):
            return None
        return int(qid), ask

    def _answer_ask(self, p: Person, qid: int, text: str) -> None:
        raw = self.db.kv_get(f"ask:{qid}")
        asker = self.roster.person(json.loads(raw)["from"]) if raw else None
        if asker is None:
            return self._text(p, "I can't find that question any more.")
        ask = json.loads(raw)
        ask["answered"] = p.phone
        self.db.kv_set(f"ask:{qid}", json.dumps(ask, ensure_ascii=False))
        for phone in ask["to"]:
            if self.db.kv_get(f"askopen:{phone}") == str(qid):
                self.db.run("DELETE FROM kv WHERE k = ?", (f"askopen:{phone}",))
        reply = f"💬 *{p.name}:* {text}\n\n_Reply to this message to answer {p.name}._"
        if not self._notify(asker, f"{p.name} replied to your question",
                            lambda: self._text(asker, reply, kind="answer", entity=f"ask:{qid}")):
            # Outside his 24h window he gets the template; its button shows this reply.
            self.db.kv_set(f"askreply:{asker.phone}", json.dumps({"qid": qid, "text": reply}, ensure_ascii=False))
        for phone in ask["to"]:
            o = self.roster.person(phone)
            if o and o.phone != p.phone:  # so nobody answers twice
                self._notify(o, f"{p.name} answered {asker.name}", lambda o=o: self._text(
                    o, f"💬 {p.name} answered {asker.name}: {text}", kind="ask", entity=f"ask:{qid}"))
        self.db.audit(p.phone, "ask_answer", f"ask:{qid}", text=text)
        self._text(p, f"Sent to {asker.name}.")

    def _offer_ask(self, p: Person, text: str, why: str) -> None:
        """For a message the purchase flow can't use: one tap sends it to the office instead of a dead end."""
        token = f"{self.db.next_counter('askstash'):x}"
        self.db.kv_set(f"askstash:{token}", json.dumps({"text": text}, ensure_ascii=False))
        names = ", ".join(o.name for o in self._office())
        body = (f"{why}\n\n" if why else "") + f"If it's a message for Sir, tap below and I'll send it to {names}."
        if why:
            body += "\n_Send *help* to see what else I can do._"
        self._buttons(p, body, [(f"ASK_SEND:{token}", "📨 Send to Sir")])

    def _ask_sent(self, p: Person, token: str) -> None:
        raw = self.db.kv_get(f"askstash:{token}")
        if not raw:
            return self._text(p, "Already sent.")
        self.db.run("DELETE FROM kv WHERE k = ?", (f"askstash:{token}",))
        self._send_ask(p, [json.loads(raw)["text"]])

    def _ask_or_slip(self, p: Person, qid: int, ask: dict, pending: list[Slip], text: str, ref: str, voice: bool) -> None:
        """'haan' typed (not swiped) while both a question from logistics and a slip are waiting: never guess."""
        asker = self.roster.person(ask["from"])
        who = asker.name if asker else "logistics"
        token = f"{self.db.next_counter('askstash'):x}"
        stash = {"qid": qid, "text": text, "ref": ref, "voice": voice}
        buttons = [(f"AK_ANS:{token}", f"💬 Answer {who}")]
        if len(pending) == 1:
            stash.update(slip_id=pending[0].id, version=pending[0].version)
            buttons.append((f"AK_SLIP:{token}", f"🧾 Decide {pending[0].slip_no}"))
            body = f"\"{text}\" — is this your answer to {who}'s question, or your decision on {pending[0].slip_no}?"
        else:
            body = (f"\"{text}\" — is this your answer to {who}'s question?\n"
                    "To decide a slip instead, reply on the slip's own message.")
        self.db.kv_set(f"askstash:{token}", json.dumps(stash, ensure_ascii=False))
        self._buttons(p, body, buttons, kind="confirm")

    def _ask_or_slip_chosen(self, p: Person, action: str, token: str) -> None:
        raw = self.db.kv_get(f"askstash:{token}")
        if not raw:
            return self._text(p, "Already done.")
        self.db.run("DELETE FROM kv WHERE k = ?", (f"askstash:{token}",))
        data = json.loads(raw)
        if action == "AK_ANS":
            return self._answer_ask(p, data["qid"], ("🎙 " if data["voice"] else "") + data["text"])
        self._approver_text(p, data["slip_id"], data["version"], data["text"], data["ref"], data["voice"])

    def _resend_open_ask(self, p: Person) -> None:
        """After the 24h template: show the question it was about."""
        if p.role == "logistics":
            raw = self.db.kv_get(f"askreply:{p.phone}")
            if raw:
                self.db.run("DELETE FROM kv WHERE k = ?", (f"askreply:{p.phone}",))
                r = json.loads(raw)
                self._text(p, r["text"], kind="answer", entity=f"ask:{r['qid']}")
            return
        open_ask = self._open_ask(p)
        asker = self.roster.person(open_ask[1]["from"]) if open_ask else None
        if asker:
            self._text(p, self._ask_body(asker, open_ask[1]["texts"]), kind="ask", entity=f"ask:{open_ask[0]}")

    # ================================================================ shop bills

    def _recent(self, iso: str, minutes: int) -> bool:
        return clock.now() - clock.parse(iso) <= timedelta(minutes=minutes)

    def _ask_photo_kind(self, p: Person, content: Content) -> None:
        mime = content.attachments[0][1] if content.attachments else "image/jpeg"
        self.db.set_state(p.phone, "PHOTO_KIND", {"path": content.saved_path, "mime": mime, "caption": content.text})
        self._buttons(p, "📷 Is this a shop's bill, or a requirement list from a site?",
                      [("PH_BILL", "🧾 Shop bill"), ("PH_REQ", "📋 Requirement list")], kind="photo")

    def _photo_kind_chosen(self, p: Person, is_bill: bool) -> None:
        state, data = self.db.get_state(p.phone)
        if state != "PHOTO_KIND" or not Path(data.get("path", "")).exists():
            return self._text(p, "I don't have that photo any more — please send it again.")
        self.db.set_state(p.phone, "")
        content = Content(data["caption"], [(Path(data["path"]).read_bytes(), data["mime"])], "image",
                          saved_path=data["path"])
        if is_bill:
            return self._bill_input(p, content)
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
                "grand_total, media, unclear, submitted_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (ref, challan.id if challan else None, challan.vendor if challan else parsed.vendor, parsed.vendor,
                 parsed.bill_no,
                 parsed.bill_date, "DRAFT", parsed.tax_total, parsed.grand_total, json.dumps(media),
                 json.dumps(parsed.unclear, ensure_ascii=False), p.phone, now))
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
        """The challan most of the bill's lines belong to; else the only open challan of the shop named on it."""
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
            if len(same) == 1:
                return same[0]
        return None

    def _bill_line_flags(self, bl, line, challan: Challan | None, claimed: dict[int, float]) -> list[Flag]:
        if line is None:
            where = f"challan {challan.challan_no}" if challan else "any approved challan"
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
            out.append("No approved challan matches this bill — this purchase was not approved")
        else:
            if bill.printed_vendor and not _same_shop(bill.printed_vendor, challan.vendor):
                out.append(f"Bill is from \"{bill.printed_vendor}\" but {challan.challan_no} is for {challan.vendor}")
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
        text = render.bill_text(bill, challan, self._bill_warnings(bill, challan), self.roster, recorded_by=p.name)
        office = self.roster.by_role("approver", "accounts")
        for o in office:
            def send(o=o):
                self._text(o, text, kind="bill", entity=f"bill:{bill.id}")
                for i, m in enumerate(bill.media, start=1):
                    if Path(m).exists():
                        page = f" (page {i})" if len(bill.media) > 1 else ""
                        self._doc(o, m, f"{bill.bill_ref} · {bill.vendor or 'shop'} bill{page}")
            self._notify(o, f"Shop bill {bill.bill_ref} recorded by {p.name}", send)
        msg = f"✅ *{bill.bill_ref}* recorded and sent to {', '.join(o.name for o in office) or 'the office'}."
        if challan and challan.status == PART_BILLED:
            open_ = [l for l in challan.lines if store.billed_qty(self.db, l.id) < l.qty - 1e-9]
            msg += f"\n\nStill open on {challan.challan_no}: " + ", ".join(f"{l.name} {qty(l.qty)} {l.unit}" for l in open_)
        if challan:
            msg += f"\n\nWhen loaded, send *dispatch {challan.slip_no} <site> <vessel/vehicle>*."
        self._text(p, msg)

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
        number = approval.find_slip_number(text)
        if number is not None:
            slip = store.slip_by_number(self.db, number)
            if slip is None:
                return self._text(p, f"There's no slip PS-{number:04d}.")
            return self._approver_text(p, slip.id, slip.version, approval.strip_slip_ref(text), msg.wamid, voice)
        pending = store.pending_slips(self.db)
        open_ask = self._open_ask(p)
        if open_ask:
            qid, ask = open_ask
            n = max((len(s.lines) for s in pending), default=1)
            if not pending or approval.read_decision(text, n).kind == approval.QUERY:
                return self._answer_ask(p, qid, ("🎙 " if voice else "") + text)
            return self._ask_or_slip(p, qid, ask, pending, text, msg.wamid, voice)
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
        """One signed challan per shop, listing only that shop's approved items."""
        groups: dict[str, list] = {}
        for l in slip.lines:
            if l.status == "APPROVED":
                groups.setdefault(l.vendor.strip().lower(), []).append(l)
        now = clock.now()
        valid_until = (now + timedelta(days=self.s.challan_valid_days)).isoformat(timespec="seconds")
        buyer = ", ".join(x.name for x in self.roster.by_role("logistics"))
        out: list[Challan] = []
        for n, lines in enumerate(groups.values(), start=1):
            no = f"{slip.slip_no}-{n}"
            with self.db.transaction():
                cid = self.db.run("INSERT INTO challans(challan_no, slip_id, vendor, status, valid_until, created_at) "
                                  "VALUES (?,?,?,?,?,?)", (no, slip.id, lines[0].vendor, "OPEN", valid_until,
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
                enqueue(self.db, "file", f"{path}|Challans/{now.strftime('%Y')}/{now.strftime('%m-%B')}")
            out.append(store.load_challan(self.db, cid))
        return out

    def challan_payload(self, ch: Challan) -> dict:
        return {
            "company": self.roster.company.name,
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
                       "vendor": l.vendor, "rate": l.rate, "amount": l.amount, "status": l.status} for l in slip.lines],
            "approved_total": round(sum(l.amount for l in slip.lines if l.status == "APPROVED"), 2),
        }

    def verify_url(self, doc: Slip | Challan) -> str:
        number = doc.challan_no if isinstance(doc, Challan) else doc.slip_no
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
        challans = challans or []
        rejected = [l for l in slip.lines if l.status == "REJECTED"]
        est = f" — est. {inr(slip.approved_total)}" if slip.approved_total else ""
        if slip.status == REJECTED:
            headline = f"❌ *{slip.slip_no} REJECTED* by {p.name}"
        elif slip.status == PARTIAL:
            headline = f"🟡 *{slip.slip_no} PARTLY APPROVED* by {p.name}{est}"
        else:
            headline = f"✅ *{slip.slip_no} APPROVED* by {p.name}{est}"
        detail = headline
        if slip.decision_text and "(button)" not in slip.decision_text:
            detail += f"\nReply: \"{slip.decision_text}\""
        if rejected and slip.status == PARTIAL:
            detail += "\n\nNot approved — do *not* buy:\n" + "\n".join(f"❌ {l.line_no}. {l.name} ({l.vendor})" for l in rejected)
        if slip.verify_code:
            detail += f"\n\nVerification code: *{slip.verify_code}*"
        caption = f"{slip.slip_no} — {slip.status.lower()}" + (f" · code {slip.verify_code}" if slip.verify_code else "")
        shops = "\n".join(f"🏪 *{c.challan_no}* {c.vendor} — {render.n_items(len(c.lines))}" for c in challans)

        self._text(p, f"Done. {headline}\n" + ("Signed challans have gone to logistics, one per shop." if challans
                                                 else "Logistics has been told."))
        self._doc(p, pdf_path, caption)
        for l in self.roster.by_role("logistics"):
            msg = detail
            if challans:
                msg += (f"\n\n*Challans* (show each at its shop):\n{shops}\n\nBuy only what is on each challan. "
                        "After buying, send a 📷 *photo of the shop's bill* — I'll check it against the challan. "
                        f"When loaded, send *dispatch {slip.slip_no} <site> <vessel/vehicle>*.")

            def send(l=l, msg=msg):
                self._text(l, msg, kind="decision", entity=f"slip:{slip.id}:{slip.version}")
                self._doc(l, pdf_path, caption)
                for c in challans:
                    self._doc(l, c.pdf_path or "", f"{c.challan_no} · {c.vendor} — show this at the shop")
            self._notify(l, f"{slip.slip_no} was {slip.status.lower()}", send)
        for o in self.roster.by_role(*READERS) + [a for a in self.roster.by_role("approver") if a.phone != p.phone]:
            self._notify(o, f"{slip.slip_no} was {slip.status.lower()}", lambda o=o: (
                self._text(o, detail), self._doc(o, pdf_path, caption)))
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

    def _show_pending(self, p: Person) -> None:
        self._resend_open_ask(p)
        if p.role in ("approver", *READERS):
            pending = store.pending_slips(self.db)
            if not pending:
                return self._text(p, "✅ Nothing is waiting for approval.")
            if p.role in READERS:
                return self._text(p, "⏳ Waiting for approval:\n" + "\n".join(f"• {s.slip_no} — {inr(s.total)}" for s in pending))
            for s in pending:
                self._send_approval_card(p, s, s.pdf_path or "")
            return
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
        if re.fullmatch(r"(report|summary|hisab|hisaab|spend)", t):
            return self._text(p, self._report())
        if re.fullmatch(r"(pending|slips)", t):
            return self._show_pending(p)
        if t == "stock":
            return self._text(p, render.stock_text(store.stock_summary(self.db), self.roster))
        open_ask = self._open_ask(p) if msg.kind in ("text", "audio") else None
        if open_ask:  # observers decide nothing, so anything else is the answer to logistics
            text = ("🎙 " + self._content(msg).heard) if msg.kind == "audio" else msg.text.strip()
            return self._answer_ask(p, open_ask[0], text)
        self._text(p, render.help_text(p, self.roster))

    # ================================================================ dispatch & delivery

    def _dispatch_command(self, p: Person, text: str) -> None:
        """'dispatch PS-42 Nicobar MV Campbell Bay': send a slip's approved lines."""
        number = approval.find_slip_number(text)
        if number is None:
            return self._text(p, "Which slip? e.g. *dispatch PS-42 Nicobar MV Campbell Bay* — or just forward your "
                                 "dispatch photo with its caption.")
        slip = store.slip_by_number(self.db, number)
        if slip is None or slip.status not in (APPROVED, PARTIAL):
            return self._text(p, f"PS-{number:04d} is not an approved slip.")
        rest = re.sub(r"^\s*\w+\s*", "", approval.strip_slip_ref(text))
        words = rest.split()
        site = self.roster.find_site(words[0]) if words else None
        carrier = " ".join(words[1:] if site else words)
        made = []
        for sc in ([site.code] if site else slip.sites()):
            lines = store.undispatched_lines(self.db, sc, slip.id)
            if lines:
                items = [ParsedDispatchItem(l["name"], l["item_key"], l["qty"], l["unit"], l["id"]) for l in lines]
                made.append(self._create_dispatch(p, sc, carrier, "", text, items, ""))
        if not made:
            return self._text(p, f"Nothing left to dispatch on {slip.slip_no}" + (f" for {site.name}" if site else "") + ".")
        names = ", ".join(f"{d.dispatch_no} → {self.roster.site_name(d.site_code)}" for d in made)
        self._text(p, f"🚚 {slip.slip_no} dispatched: {names}. The site will confirm delivery.")

    def _dispatch_report(self, p: Person, content: Content, site_code: str | None = None) -> None:
        """Abbas's usual report: photo of the handwritten list (or parcel/bus) + caption with carrier."""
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
        d = self._create_dispatch(p, site.code, parsed.carrier, parsed.note, content.text, parsed.items, content.saved_path)
        on_slip = [i for i in d.items if i.slip_line_id]
        summary = (f"🚚 Logged *{d.dispatch_no}* → {self.roster.site_name(site.code)}: {len(d.items)} item(s)"
                   + (f" via {d.carrier}" if d.carrier else "") + ".")
        if on_slip:
            summary += f"\n{len(on_slip)} matched to approved slips ({', '.join(sorted({i.slip_no for i in on_slip}))})."
        if parsed.unclear:
            summary += "\n❓ Couldn't read: " + "; ".join(parsed.unclear[:5])
        people = ", ".join(e.name for e in self.roster.engineers_for(site.code)) or "the site"
        self._text(p, summary + f"\n{people} will confirm what arrives.")

    def _create_dispatch(self, p: Person, site_code: str, carrier: str, note: str, raw: str,
                         items: list[ParsedDispatchItem], media: str):
        now = clock.now_iso()
        with self.db.transaction():
            no = f"DSP-{self.db.next_counter('dispatch'):04d}"
            did = self.db.run(
                "INSERT INTO dispatches(dispatch_no, site_code, carrier, note, raw_text, media_link, created_by, created_at) "
                "VALUES (?,?,?,?,?,?,?,?)", (no, site_code, carrier, note, raw, media, p.phone, now))
            for n, it in enumerate(items, start=1):
                self.db.run(
                    "INSERT INTO dispatch_items(dispatch_id, line_no, name, item_key, qty, unit, slip_line_id, stock_item) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    (did, n, it.name, it.item_key or norm_key(it.name), it.qty, norm_unit(it.unit),
                     it.slip_line_id or None, int(it.stock_item)))
                if it.slip_line_id:
                    self.db.run("UPDATE slip_lines SET dispatched_at = ?, dispatch_note = ? WHERE id = ?",
                                (now, carrier, it.slip_line_id))
        d = store.load_dispatch(self.db, did)
        self.db.audit(p.phone, "dispatch", no, site=site_code, carrier=carrier, items=len(items))
        enqueue(self.db, "dispatch", did)
        if media and self.gsync:
            enqueue(self.db, "file", f"{media}|Dispatches/{clock.now().strftime('%Y-%m')}")
        self._send_receipt_card(d)
        return d

    def _send_receipt_card(self, d, to: list[Person] | None = None) -> None:
        entity = f"dsp:{d.id}"
        for e in to if to is not None else self.roster.engineers_for(d.site_code):
            def send(e=e):
                self._text(e, render.dispatch_text(d, self.roster), kind="grn", entity=entity)
                self._buttons(e, f"{d.dispatch_no}: did everything arrive?",
                              [(f"GR_ALL:{d.id}", "✅ All received"), (f"GR_SHORT:{d.id}", "⚠️ Short/damaged")],
                              kind="grn", entity=entity)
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

    def _grn_button(self, p: Person, action: str, dispatch_id: int) -> None:
        d = store.load_dispatch(self.db, dispatch_id)
        if d is None or d.site_code != p.site:
            return self._text(p, "That delivery is for another site.")
        if d.status != "OPEN":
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
        if d is None or d.status != "OPEN":
            return self._text(p, "That delivery is already recorded.")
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

    def _record_receipt(self, p: Person, d, got: dict[int, float], text: str) -> None:
        now = clock.now_iso()
        short = []
        ledger_ids = []
        slip_ids = set()
        with self.db.transaction():
            for it in d.items:
                q = got.get(it.line_no, it.qty)
                self.db.run("UPDATE dispatch_items SET received_qty = ? WHERE id = ?", (q, it.id))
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
                         f"{d.dispatch_no}" + (f" / {it.slip_no}" if it.slip_no else ""), p.phone, d.carrier, now)))
                if q + 1e-9 < it.qty:
                    short.append((it, q))
            self.db.run("UPDATE dispatches SET status = 'RECEIVED', received_at = ?, received_by = ? WHERE id = ?",
                        (now, p.phone, d.id))
        self.db.audit(p.phone, "receipt", d.dispatch_no, received=got, text=text)
        enqueue(self.db, "dispatch", d.id)
        for sid in slip_ids:
            enqueue(self.db, "slip", sid)
        for lid in ledger_ids:
            enqueue(self.db, "ledger", lid)
        site_name = self.roster.site_name(d.site_code)
        if short:
            lines = "\n".join(f"• {it.name}: got {qty(q)} of {qty(it.qty)} {it.unit}" + (f" ({it.slip_no})" if it.slip_no else "")
                              for it, q in short)
            via = f" (sent via {d.carrier})" if d.carrier else ""
            alert = f"⚠️ *Short delivery at {site_name}* — {d.dispatch_no}{via}\n{lines}\nReported by {p.name}."
            for who in self.roster.by_role("logistics") + self.roster.by_role("approver"):
                self._notify(who, f"Short delivery at {site_name} ({d.dispatch_no})", lambda who=who: self._text(who, alert))
            self._text(p, f"Recorded. Shortage reported to logistics and the approver.\n{lines}")
        else:
            for l in self.roster.by_role("logistics"):
                self._notify(l, f"{site_name} received {d.dispatch_no}",
                             lambda l=l: self._text(l, f"✅ {site_name} confirmed delivery of {d.dispatch_no} ({p.name})."))
            self._text(p, f"✅ Recorded. Stock for {site_name} updated.")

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
            f"SELECT sl.site_code, sl.vendor, COALESCE({billed}, {est}) AS amount FROM slip_lines sl "
            "JOIN slips s ON s.id = sl.slip_id WHERE sl.status = 'APPROVED' AND sl.action = 'BUY' AND s.decided_at >= ?",
            (start,))
        rejected = self.db.one(
            f"SELECT COUNT(*) AS n, COALESCE(SUM({est}), 0) AS a FROM slip_lines sl JOIN slips s ON s.id = sl.slip_id "
            "WHERE sl.status = 'REJECTED' AND sl.action = 'BUY' AND s.decided_at >= ?", (start,))
        n_slips = self.db.one("SELECT COUNT(*) AS n FROM slips WHERE status IN ('APPROVED','PARTIAL') AND decided_at >= ?", (start,))["n"]
        total = sum(r["amount"] for r in approved)
        by_site: dict[str, float] = {}
        by_vendor: dict[str, float] = {}
        for r in approved:
            by_site[r["site_code"]] = by_site.get(r["site_code"], 0) + r["amount"]
            by_vendor[r["vendor"]] = by_vendor.get(r["vendor"], 0) + r["amount"]
        pending = store.pending_slips(self.db)
        undelivered = self.db.one("SELECT COUNT(*) AS n FROM slip_lines WHERE status = 'APPROVED' AND received_qty IS NULL")["n"]
        shorts = self.db.one(
            "SELECT COUNT(*) AS n FROM slip_lines WHERE received_qty IS NOT NULL AND received_qty < qty AND received_at >= ?", (start,))["n"]
        lines = [f"📊 *{now.strftime('%B %Y')} so far*", f"Approved: *{lakh(total)}* across {n_slips} list(s)"
                 + (" _(billed where bills are in, else estimated)_" if total else "")]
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
            lines.append(f"Challans not billed yet: {len(unbilled)} (" + ", ".join(c.challan_no for c in unbilled[:5]) + ")")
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
            self._flush_all_batches()  # in case a timer was lost in a restart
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
        if 0 <= self.s.daily_digest_hour <= now.hour and self.db.kv_get("last_digest") != today:
            self.db.kv_set("last_digest", today)
            sites = self._site_status(now)
            decided_today = self.db.one("SELECT COUNT(*) AS n FROM slips WHERE decided_at >= ?", (today,))["n"]
            if decided_today or store.pending_slips(self.db) or sites:
                body = "🌙 *Daily summary*\n" + (sites + "\n\n" if sites else "") + self._report()
                for who in self.roster.by_role("approver", *READERS):
                    self._notify(who, "Daily purchase summary", lambda who=who: self._text(who, body))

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
        for row in self.db.q("SELECT id FROM dispatches WHERE status = 'OPEN' AND reminded_at IS NULL AND created_at <= ?", (due,)):
            self.db.run("UPDATE dispatches SET reminded_at = ? WHERE id = ?", (now.isoformat(timespec="seconds"), row["id"]))
            self._send_receipt_card(store.load_dispatch(self.db, row["id"]))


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
