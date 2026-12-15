"""The records: where everything stands, and the full trail of any item.

Every material has one journey, and every step leaves a record in the database:

    requisition -> purchase list -> approved indent -> shop bill (+ Tally voucher) -> delivery slip -> signed receipt

`pipeline` counts what is at each step. `search` finds items by name, site, date, shop, vehicle or any document
number. `trace` gathers every record of one item, so a claim like "it never reached the site" can be answered
months later with the requisition, the indent, the bill, the delivery slip and the signed copy.

The web pages here are read-only. Nothing on them changes a record.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from html import escape
from pathlib import Path
from urllib.parse import urlencode

from . import clock
from .db import DB
from .fmt import inr, qty
from .roster import Person, Roster

# ------------------------------------------------------------------ the pipeline


@dataclass
class Stage:
    key: str
    label: str
    count: int
    who: str
    note: str = ""


def pipeline(db: DB, roster: Roster, now: datetime | None = None) -> list[Stage]:
    now = now or clock.now()
    month = (now - timedelta(days=30)).isoformat(timespec="seconds")
    one = lambda sql, *a: db.one(sql, a)["n"]  # noqa: E731
    logistics = ", ".join(p.name for p in roster.by_role("logistics")) or "logistics"
    approver = ", ".join(p.name for p in roster.by_role("approver")) or "the approver"
    accounts = ", ".join(p.name for p in roster.bill_recorders()) or "accounts"
    return [
        Stage("received", "Requisitions received (30 days)", one(
            "SELECT COUNT(*) AS n FROM requisitions WHERE status IN ('SUBMITTED','CLOSED') AND submitted_at >= ?",
            month), "sites → office"),
        Stage("open", "Items waiting for a purchase decision", one(
            "SELECT COUNT(*) AS n FROM req_items ri JOIN requisitions r ON r.id = ri.requisition_id "
            "WHERE ri.status = 'OPEN' AND r.status = 'SUBMITTED'"), logistics),
        Stage("approval", "Purchase lists waiting for approval", one(
            "SELECT COUNT(*) AS n FROM slips WHERE status = 'PENDING'"), approver),
        Stage("indents", "Approved indents not yet billed", one(
            "SELECT COUNT(*) AS n FROM challans WHERE status IN ('OPEN','PART_BILLED')"), logistics),
        Stage("tally", "Bills recorded, Tally voucher missing", one(
            "SELECT COUNT(*) AS n FROM bills WHERE status = 'RECORDED' AND tally_ref = ''"), accounts),
        Stage("dispatch", "Bought, not dispatched yet", one(
            "SELECT COUNT(*) AS n FROM slip_lines sl WHERE sl.status = 'APPROVED' AND sl.action = 'BUY' "
            "AND sl.received_qty IS NULL AND sl.closed_at IS NULL AND EXISTS (SELECT 1 FROM bill_lines bl "
            "JOIN bills b ON b.id = bl.bill_id WHERE bl.slip_line_id = sl.id AND b.status = 'RECORDED') "
            "AND NOT EXISTS (SELECT 1 FROM dispatch_items di JOIN dispatches d ON d.id = di.dispatch_id "
            "WHERE di.slip_line_id = sl.id AND d.status IN ('OPEN','RECEIVED','CLOSED'))"),
            logistics),
        Stage("transit", "Delivery slips in transit", one(
            "SELECT COUNT(*) AS n FROM dispatches WHERE status = 'OPEN'"), "site engineers"),
        Stage("done", "Deliveries received (30 days)", one(
            "SELECT COUNT(*) AS n FROM dispatches WHERE status = 'RECEIVED' AND received_at >= ?", month),
            "site engineers", note=_received_note(db, month)),
    ]


def _received_note(db: DB, since: str) -> str:
    short = db.one("SELECT COUNT(DISTINCT d.id) AS n FROM dispatches d JOIN dispatch_items di ON di.dispatch_id = d.id "
                   "WHERE d.status = 'RECEIVED' AND d.received_at >= ? AND di.received_qty < di.qty - 1e-9",
                   (since,))["n"]
    unsigned = db.one("SELECT COUNT(*) AS n FROM dispatches WHERE status = 'RECEIVED' AND received_at >= ? "
                      "AND issued_at IS NOT NULL AND signed_media = '[]'", (since,))["n"]
    parts = [f"{short} short" if short else "", f"{unsigned} without signed slip" if unsigned else ""]
    return ", ".join(p for p in parts if p)


def pipeline_text(db: DB, roster: Roster, now: datetime | None = None) -> str:
    out = ["📊 *Where everything stands*"]
    for s in pipeline(db, roster, now):
        icon = "▫️" if not s.count else "🔸"
        if s.key in ("received", "done"):
            icon = "▪️"
        out.append(f"{icon} {s.label}: *{s.count}*" + (f" ({s.note})" if s.note else ""))
    return "\n".join(out)


def exceptions(db: DB, roster: Roster, now: datetime, settings=None) -> list[str]:
    """What is stuck, oldest first within each kind. Each line names who should act."""
    days = lambda n: (now - timedelta(days=n)).isoformat(timespec="seconds")  # noqa: E731
    unbilled_days = getattr(settings, "unbilled_alert_days", 3) if settings else 3
    out: list[str] = []
    rows = db.q("SELECT r.site_code, COUNT(*) AS n, MIN(r.submitted_at) AS oldest FROM req_items ri "
                "JOIN requisitions r ON r.id = ri.requisition_id WHERE ri.status = 'OPEN' AND r.status = 'SUBMITTED' "
                "AND r.submitted_at < ? GROUP BY r.site_code", (days(3),))
    for r in rows:
        out.append(f"📋 {roster.site_name(r['site_code'])}: {r['n']} item(s) requested "
                   f"{_age(now, r['oldest'])} ago, no purchase decision yet")
    for r in db.q("SELECT slip_no, submitted_at FROM slips WHERE status = 'PENDING' AND submitted_at < ? ORDER BY id",
                  (days(1),)):
        out.append(f"⏳ {r['slip_no']} waiting for approval for {_age(now, r['submitted_at'])}")
    for r in db.q("SELECT c.challan_no, c.vendor, s.decided_at FROM challans c JOIN slips s ON s.id = c.slip_id "
                  "WHERE c.status IN ('OPEN','PART_BILLED') AND s.decided_at < ? ORDER BY c.id", (days(unbilled_days),)):
        out.append(f"🧾 Indent {r['challan_no']} ({r['vendor']}) approved {_age(now, r['decided_at'])} ago, "
                   "no bill recorded")
    for r in db.q("SELECT bill_ref, vendor, recorded_at FROM bills WHERE status = 'RECORDED' AND tally_ref = '' "
                  "AND recorded_at < ? ORDER BY id", (days(1),)):
        out.append(f"📒 Bill {r['bill_ref']} ({r['vendor']}) not linked to a Tally voucher")
    for r in db.q("SELECT dispatch_no, site_code, COALESCE(issued_at, created_at) AS at FROM dispatches "
                  "WHERE status = 'OPEN' AND COALESCE(issued_at, created_at) < ? ORDER BY id", (days(3),)):
        out.append(f"🚚 {r['dispatch_no']} to {roster.site_name(r['site_code'])} sent {_age(now, r['at'])} ago, "
                   "not confirmed by site")
    for r in db.q("SELECT d.dispatch_no, d.site_code FROM dispatches d WHERE d.status = 'RECEIVED' AND d.received_at >= ? "
                  "AND EXISTS (SELECT 1 FROM dispatch_items di WHERE di.dispatch_id = d.id AND di.received_qty < di.qty - 1e-9) "
                  "ORDER BY d.id", (days(7),)):
        out.append(f"⚠️ {r['dispatch_no']} at {roster.site_name(r['site_code'])} received short")
    for r in db.q("SELECT dispatch_no, site_code FROM dispatches WHERE status = 'RECEIVED' AND issued_at IS NOT NULL "
                  "AND signed_media = '[]' AND received_at < ? AND received_at >= ? ORDER BY id", (days(1), days(30))):
        out.append(f"✍️ {r['dispatch_no']} at {roster.site_name(r['site_code'])}: no photo of the signed slip")
    return out


def exceptions_text(db: DB, roster: Roster, now: datetime, settings=None) -> str:
    items = exceptions(db, roster, now, settings)
    if not items:
        return ""
    shown = items[:15]
    more = f"\n…and {len(items) - len(shown)} more on the records page." if len(items) > len(shown) else ""
    return "🔎 *Needs attention today*\n" + "\n".join(shown) + more


def _age(now: datetime, iso: str | None) -> str:
    if not iso:
        return "?"
    d = now - clock.parse(iso)
    if d.days >= 1:
        return f"{d.days}d"
    return f"{max(1, d.seconds // 3600)}h"


# ------------------------------------------------------------------ search

_CHAIN_SQL = """
SELECT 'line' AS kind, sl.id AS line_id, ri.id AS req_item_id, NULL AS ditem_id,
  COALESCE(r.submitted_at, s.submitted_at, s.created_at) AS date, sl.site_code, sl.name, sl.qty, sl.unit,
  ri.ref, r.req_no, r.engineer_name, s.slip_no, s.status AS slip_status, sl.status AS line_status, sl.action,
  sl.remark, c.challan_no, sl.vendor, sl.received_qty,
  (SELECT group_concat(b.bill_ref, ' ') FROM bill_lines bl JOIN bills b ON b.id = bl.bill_id
     WHERE bl.slip_line_id = sl.id AND b.status = 'RECORDED') AS bills,
  (SELECT group_concat(b.vendor_bill_no || ' ' || b.tally_ref, ' ') FROM bill_lines bl JOIN bills b ON b.id = bl.bill_id
     WHERE bl.slip_line_id = sl.id AND b.status = 'RECORDED') AS bill_nos,
  (SELECT group_concat(d.dispatch_no, ' ') FROM dispatch_items di JOIN dispatches d ON d.id = di.dispatch_id
     WHERE di.slip_line_id = sl.id AND d.status IN ('OPEN','RECEIVED','CLOSED')) AS dispatches,
  (SELECT group_concat(d.vehicle_no || ' ' || d.carrier, ' ') FROM dispatch_items di JOIN dispatches d ON d.id = di.dispatch_id
     WHERE di.slip_line_id = sl.id AND d.status IN ('OPEN','RECEIVED','CLOSED')) AS vehicles,
  (SELECT MAX(d.status) FROM dispatch_items di JOIN dispatches d ON d.id = di.dispatch_id
     WHERE di.slip_line_id = sl.id AND d.status IN ('OPEN','RECEIVED','CLOSED')) AS dispatch_status,
  COALESCE(NULLIF(c.company, ''), sl.company) AS company, sl.closed_at
FROM slip_lines sl JOIN slips s ON s.id = sl.slip_id
LEFT JOIN req_items ri ON ri.id = sl.req_item_id
LEFT JOIN requisitions r ON r.id = ri.requisition_id
LEFT JOIN challans c ON c.id = sl.challan_id
WHERE s.status NOT IN ('DRAFT','CANCELLED')
UNION ALL
SELECT 'req', NULL, ri.id, NULL, r.submitted_at, r.site_code, ri.name, ri.qty, ri.unit, ri.ref, r.req_no,
  r.engineer_name, NULL, NULL, ri.status, NULL, ri.note, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL
FROM req_items ri JOIN requisitions r ON r.id = ri.requisition_id
WHERE r.status IN ('SUBMITTED','CLOSED') AND NOT EXISTS (SELECT 1 FROM slip_lines sl JOIN slips s ON s.id = sl.slip_id
  WHERE sl.req_item_id = ri.id AND s.status NOT IN ('DRAFT','CANCELLED'))
UNION ALL
SELECT 'dsp', NULL, NULL, di.id, COALESCE(d.issued_at, d.created_at), d.site_code, di.name, di.qty, di.unit, NULL, NULL,
  NULL, NULL, NULL, NULL, NULL, di.remark, NULL, NULL, di.received_qty, NULL, NULL, d.dispatch_no,
  d.vehicle_no || ' ' || d.carrier, d.status, NULL, NULL
FROM dispatch_items di JOIN dispatches d ON d.id = di.dispatch_id
WHERE di.slip_line_id IS NULL AND d.status IN ('OPEN','RECEIVED','CLOSED')
"""

_DOC_NO = re.compile(r"\b(PS|BL|DS|DSP)-?0*(\d+)(-\d+)?\b", re.IGNORECASE)


@dataclass
class Row:
    kind: str
    line_id: int | None
    req_item_id: int | None
    ditem_id: int | None
    date: str
    site_code: str
    name: str
    qty: float
    unit: str
    ref: str
    req_no: str
    engineer: str
    slip_no: str
    status: str
    indent_no: str
    vendor: str
    bills: str
    bill_nos: str
    dispatches: str
    vehicles: str
    received_qty: float | None
    remark: str = ""
    company: str = ""
    hay: str = field(default="", repr=False)

    @property
    def trace_key(self) -> str:
        if self.line_id:
            return f"line:{self.line_id}"
        if self.req_item_id:
            return f"req:{self.req_item_id}"
        return f"ditem:{self.ditem_id}"


def _status(r) -> str:
    if r["kind"] == "req":
        return {"OPEN": "Waiting for decision", "IN_SLIP": "On a draft list", "SENT": "Already sent (no purchase)",
                "DROPPED": "Not needed", "CANCELLED": "Cancelled",
                "CLOSED": "Closed at go-live"}.get(r["line_status"], r["line_status"] or "")
    if r["kind"] == "dsp":
        return {"RECEIVED": "Received", "CLOSED": "Closed at go-live"}.get(
            r["dispatch_status"], "In transit (not on an indent)")
    if r["action"] and r["action"] != "BUY":
        return {"PENDING": "Not available yet", "SENT": "Already sent", "DROP": "Not needed"}[r["action"]]
    if r["slip_status"] == "PENDING":
        return "Waiting for approval"
    if r["line_status"] == "REJECTED":
        return "Not approved"
    if r["received_qty"] is not None:
        return "Received" if r["received_qty"] + 1e-9 >= r["qty"] else "Received short"
    if r["dispatch_status"] == "OPEN":
        return "In transit"
    if r["closed_at"]:
        return "Closed at go-live"
    if r["bills"]:
        return "Bought, not dispatched"
    return "Approved, not billed"


def _norm_doc(text: str) -> str:
    """'ps-42' and 'PS 0042' both become 'PS-0042'; 'DSP-7' becomes 'DS-0007'."""
    def sub(m):
        kind = "DS" if m.group(1).upper() in ("DS", "DSP") else m.group(1).upper()
        return f"{kind}-{int(m.group(2)):04d}{m.group(3) or ''}"
    return _DOC_NO.sub(sub, text)


def _compact(s: str) -> str:
    return re.sub(r"[\s\-./]", "", s.lower())


def search(db: DB, roster: Roster, q: str = "", site: str = "", date_from: str = "", date_to: str = "",
           limit: int = 300, company: str = "") -> tuple[list[Row], int]:
    """Items along their journey, newest first. Every word of `q` must match the item, its site, shop, company,
    engineer, vehicle or any document number. Returns (rows shown, total matches)."""
    sql = f"SELECT * FROM ({_CHAIN_SQL}) WHERE 1 = 1"
    params: list = []
    if site:
        sql += " AND site_code = ?"
        params.append(site)
    if company:  # purchases from before there were two companies were all for the main one
        sql += " AND (company = ? OR (company = '' AND ? = ?))"
        params += [company, company, roster.company.code]
    if date_from:
        sql += " AND date >= ?"
        params.append(date_from)
    if date_to:
        sql += " AND date < ?"
        params.append((datetime.fromisoformat(date_to) + timedelta(days=1)).date().isoformat()
                      if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_to) else date_to)
    sql += " ORDER BY date DESC, line_id DESC"
    words = [w for w in re.split(r"\s+", _norm_doc(q).strip().lower()) if w]
    rows: list[Row] = []
    total = 0
    for r in db.q(sql, params):
        row = Row(
            kind=r["kind"], line_id=r["line_id"], req_item_id=r["req_item_id"], ditem_id=r["ditem_id"],
            date=r["date"] or "", site_code=r["site_code"], name=r["name"], qty=r["qty"], unit=r["unit"],
            ref=r["ref"] or "", req_no=r["req_no"] or "", engineer=r["engineer_name"] or "", slip_no=r["slip_no"] or "",
            status=_status(r), indent_no=r["challan_no"] or "", vendor=r["vendor"] or "", bills=r["bills"] or "",
            bill_nos=(r["bill_nos"] or "").strip(), dispatches=r["dispatches"] or "", vehicles=(r["vehicles"] or "").strip(),
            received_qty=r["received_qty"], remark=r["remark"] or "",
            company=roster.company.code if r["company"] == "" else (r["company"] or ""),
        )
        if words:
            hay = " ".join([row.name, row.ref, row.req_no, row.engineer, row.slip_no, row.indent_no, row.vendor,
                            row.company, roster.company_name(row.company) if row.company else "",
                            row.bills, row.bill_nos, row.dispatches, row.vehicles, row.status, row.remark,
                            roster.site_name(row.site_code), row.site_code]).lower()
            flat = _compact(hay)
            if not all(w in hay or (len(w) > 3 and _compact(w) in flat) for w in words):
                continue
        total += 1
        if len(rows) < limit:
            rows.append(row)
    return rows, total


# ------------------------------------------------------------------ one item's trail


@dataclass
class Step:
    title: str
    when: str
    who: str
    lines: list[str]
    docs: list[tuple[str, str]] = field(default_factory=list)  # (label, file key "kind/id/n")
    ok: bool | None = None


def trace(db: DB, roster: Roster, key: str) -> tuple[str, list[Step]] | None:
    kind, _, raw = key.partition(":")
    if not raw.isdigit():
        return None
    ident = int(raw)
    if kind == "line":
        sl = db.one("SELECT * FROM slip_lines WHERE id = ?", (ident,))
        if sl is None:
            return None
        title = f"{sl['name']} — {qty(sl['qty'])} {sl['unit']} for {roster.site_name(sl['site_code'])}"
        steps = _req_steps(db, roster, sl["req_item_id"]) + _slip_steps(db, roster, sl) + _bill_steps(db, roster, ident) + \
            _dispatch_steps(db, roster, "di.slip_line_id = ?", ident) + _closed_steps(db, sl)
        return title, steps
    if kind == "req":
        ri = db.one("SELECT ri.*, r.site_code FROM req_items ri JOIN requisitions r ON r.id = ri.requisition_id "
                    "WHERE ri.id = ?", (ident,))
        if ri is None:
            return None
        title = f"{ri['name']} — {qty(ri['qty'])} {ri['unit']} for {roster.site_name(ri['site_code'])}"
        steps = _req_steps(db, roster, ident)
        for sl in db.q("SELECT sl.* FROM slip_lines sl JOIN slips s ON s.id = sl.slip_id WHERE sl.req_item_id = ? "
                       "AND s.status NOT IN ('DRAFT','CANCELLED') ORDER BY sl.id", (ident,)):
            steps += _slip_steps(db, roster, sl) + _bill_steps(db, roster, sl["id"]) + \
                _dispatch_steps(db, roster, "di.slip_line_id = ?", sl["id"]) + _closed_steps(db, sl)
        return title, steps
    if kind == "ditem":
        di = db.one("SELECT di.*, d.site_code FROM dispatch_items di JOIN dispatches d ON d.id = di.dispatch_id "
                    "WHERE di.id = ?", (ident,))
        if di is None:
            return None
        title = f"{di['name']} — {qty(di['qty'])} {di['unit']} sent to {roster.site_name(di['site_code'])}"
        steps = [Step("No purchase record", "", "", ["This item was sent without being bought on an approved indent "
                                                     "(site stock, a returned machine, documents…)."], ok=None)]
        return title, steps + _dispatch_steps(db, roster, "di.id = ?", ident)
    return None


def _name(roster: Roster, phone: str | None) -> str:
    p = roster.person(phone or "")
    return p.name if p else (phone or "")


def _req_steps(db: DB, roster: Roster, req_item_id: int | None) -> list[Step]:
    if not req_item_id:
        return [Step("1. Requisition", "", "", ["Not requested by a site — added by logistics on the purchase list."],
                     ok=None)]
    r = db.one("SELECT ri.*, r.req_no, r.site_code, r.engineer_name, r.entered_by_phone, r.engineer_phone, r.source, "
               "r.raw_text, r.submitted_at, r.urgent, r.needed_by, r.media_link, r.id AS rid "
               "FROM req_items ri JOIN requisitions r ON r.id = ri.requisition_id WHERE ri.id = ?", (req_item_id,))
    lines = [f"<b>{escape(r['ref'] or '')}</b> {escape(r['name'])} — {qty(r['qty'])} {escape(r['unit'])}"
             + (f" ({escape(r['spec'])})" if r["spec"] else ""),
             f"{escape(r['req_no'] or 'draft')} · {escape(roster.site_name(r['site_code']))} · asked by "
             f"{escape(r['engineer_name'])}"]
    if r["entered_by_phone"] != r["engineer_phone"]:
        how = "forwarded from the group" if r["source"] == "group" else "entered"
        lines.append(f"{how} by {escape(_name(roster, r['entered_by_phone']))}")
    if r["urgent"] or r["needed_by"]:
        lines.append(" · ".join(x for x in ("URGENT" if r["urgent"] else "", f"needed {escape(r['needed_by'])}"
                                            if r["needed_by"] else "") if x))
    if r["raw_text"]:
        lines.append(f"<span class=quote>“{escape(r['raw_text'][:400])}”</span>")
    if r["note"]:
        lines.append(f"{'Closed' if r['status'] == 'CLOSED' else 'Logistics note'}: {escape(r['note'])}")
    docs = [("Original message photo", f"req/{r['rid']}/0")] if r["media_link"] and not r["media_link"].startswith("http") else []
    return [Step("1. Requisition", r["submitted_at"] or "", r["engineer_name"], lines, docs, ok=True)]


def _slip_steps(db: DB, roster: Roster, sl) -> list[Step]:
    s = db.one("SELECT * FROM slips WHERE id = ?", (sl["slip_id"],))
    flags = json.loads(sl["flags"] or "[]")
    lines = [f"{escape(s['slip_no'])} (v{s['version']}) prepared by {escape(s['prepared_by_name'])}",
             f"Shop: <b>{escape(sl['vendor'])}</b> · {qty(sl['qty'])} {escape(sl['unit'])}"
             + (f" · quoted {inr(sl['rate'])}" if sl["rate"] else "")
             + (f" · last paid {inr(sl['last_rate'])}" if sl["last_rate"] else "")]
    if sl["action"] != "BUY":
        lines.append(f"Decision: {escape({'PENDING': 'not available', 'SENT': 'already sent', 'DROP': 'not needed'}[sl['action']])}"
                     + (f" — {escape(sl['remark'])}" if sl["remark"] else ""))
    elif sl["remark"]:
        lines.append(escape(sl["remark"]))
    lines += [f"⚠ {escape(f['text'])}" for f in flags]
    steps = [Step("2. Purchase list", s["submitted_at"] or s["created_at"], s["prepared_by_name"], lines,
                  [("Purchase list PDF", f"slip/{s['id']}/0")] if s["pdf_path"] else [], ok=True)]
    if sl["action"] != "BUY":
        return steps
    if s["status"] == "PENDING":
        steps.append(Step("3. Approval", "", "", ["Waiting for approval."], ok=None))
        return steps
    ok = sl["status"] == "APPROVED"
    lines = [f"{'Approved' if ok else 'Not approved'} by {escape(s['decided_by_name'] or '-')}",
             f"Reply: “{escape((s['decision_text'] or '')[:120])}”"]
    docs = []
    if sl["challan_id"]:
        c = db.one("SELECT * FROM challans WHERE id = ?", (sl["challan_id"],))
        lines.append(f"Purchase indent <b>{escape(c['challan_no'])}</b> to {escape(c['vendor'])} · "
                     f"{escape(c['status'].replace('_', ' ').lower())}")
        lines.append(f"For <b>{escape(roster.company_of(c['company']).name)}</b> (the shop bills this company)")
        if c["pdf_path"]:
            docs.append((f"Indent {c['challan_no']}", f"ind/{c['id']}/0"))
    if s["verify_code"]:
        lines.append(f"Verification code {escape(s['verify_code'])}")
    steps.append(Step("3. Approval and indent", s["decided_at"] or "", s["decided_by_name"] or "", lines, docs, ok=ok))
    return steps


def _bill_steps(db: DB, roster: Roster, slip_line_id: int) -> list[Step]:
    rows = db.q("SELECT b.*, bl.qty AS lqty, bl.unit AS lunit, bl.rate AS lrate, bl.amount AS lamount, bl.flags AS lflags "
                "FROM bill_lines bl JOIN bills b ON b.id = bl.bill_id WHERE bl.slip_line_id = ? AND b.status = 'RECORDED' "
                "ORDER BY b.id", (slip_line_id,))
    sl = db.one("SELECT status, action, closed_at FROM slip_lines WHERE id = ?", (slip_line_id,))
    if not rows:
        if sl and sl["closed_at"]:
            return [Step("4. Shop bill", "", "", ["No shop bill recorded here: bought before the bot was in use."],
                         ok=None)]
        if sl and sl["status"] == "APPROVED" and sl["action"] == "BUY":
            return [Step("4. Shop bill", "", "", ["No shop bill recorded against this item yet."], ok=False)]
        return []
    out = []
    for b in rows:
        flags = json.loads(b["lflags"] or "[]")
        lines = [f"<b>{escape(b['bill_ref'])}</b> · {escape(b['vendor'])}"
                 + (f" · shop bill no. {escape(b['vendor_bill_no'])}" if b["vendor_bill_no"] else "")
                 + (f" · {escape(clock.fmt(b['bill_date'], with_time=False))}" if b["bill_date"] else ""),
                 f"{qty(b['lqty'])} {escape(b['lunit'])} × {inr(b['lrate'])} = <b>{inr(b['lamount'])}</b>",
                 f"Tally voucher: <b>{escape(b['tally_ref'])}</b>" if b["tally_ref"] else "Tally voucher: <i>not linked yet</i>"]
        if b["buyer"] or b["buyer_gstin"]:
            lines.append(f"Made out to: {escape(b['buyer'])} {escape(b['buyer_gstin'])}".rstrip())
        lines += [f"⚠ {escape(f['text'])}" for f in flags]
        docs = [(f"Bill photo {n + 1}" if n else "Bill photo", f"bill/{b['id']}/{n}")
                for n, _ in enumerate(json.loads(b["media"] or "[]"))]
        out.append(Step("4. Shop bill", b["recorded_at"] or b["created_at"], _name(roster, b["submitted_by"]), lines,
                        docs, ok=not flags))
    return out


def _dispatch_steps(db: DB, roster: Roster, where: str, ident: int) -> list[Step]:
    out = []
    for r in db.q("SELECT di.*, d.dispatch_no, d.site_code, d.vehicle_no, d.carrier, d.note AS dnote, d.created_by, "
                  "d.issued_at, d.created_at AS dcreated, d.status AS dstatus, d.received_at, d.received_by, d.pdf_path, "
                  "d.signed_media, d.verify_code, d.media_link, d.id AS did, d.receipt_note "
                  f"FROM dispatch_items di JOIN dispatches d ON d.id = di.dispatch_id WHERE {where} "
                  "AND d.status IN ('OPEN','RECEIVED','CLOSED') ORDER BY d.id", (ident,)):
        flags = json.loads(r["flags"] or "[]")
        lines = [f"Delivery slip <b>{escape(r['dispatch_no'] or '')}</b> → {escape(roster.site_name(r['site_code']))}",
                 f"Sent {qty(r['qty'])} {escape(r['unit'])}"
                 + (f" · vehicle <b>{escape(r['vehicle_no'])}</b>" if r["vehicle_no"] else "")
                 + (f" · via {escape(r['carrier'])}" if r["carrier"] else "")]
        if r["dnote"]:
            lines.append(escape(r["dnote"]))
        lines += [f"⚠ {escape(f['text'])}" for f in flags]
        docs = [("Delivery slip PDF", f"ds/{r['did']}/0")] if r["pdf_path"] else []
        if r["media_link"] and not r["media_link"].startswith("http"):
            docs.append(("Loading photo", f"dsp/{r['did']}/0"))
        out.append(Step("5. Dispatch", r["issued_at"] or r["dcreated"], _name(roster, r["created_by"]), lines, docs,
                        ok=not flags))
        signed = json.loads(r["signed_media"] or "[]")
        sdocs = [(f"Signed slip {n + 1}" if n else "Signed slip", f"sds/{r['did']}/{n}") for n in range(len(signed))]
        if r["dstatus"] == "RECEIVED":
            got = r["received_qty"] if r["received_qty"] is not None else r["qty"]
            short = got + 1e-9 < r["qty"]
            lines = [f"Received <b>{qty(got)}</b> of {qty(r['qty'])} {escape(r['unit'])}"
                     + (" — <b>SHORT</b>" if short else ""),
                     f"Confirmed by {escape(_name(roster, r['received_by']))}"]
            if r["remark"]:
                lines.append(f"Site remark: {escape(r['remark'])}")
            lines.append("Signed slip on record" if signed else "<b>No photo of the signed slip</b>")
            out.append(Step("6. Received at site", r["received_at"] or "", _name(roster, r["received_by"]), lines,
                            sdocs, ok=not short and bool(signed)))
        elif r["dstatus"] == "CLOSED":
            note = escape(r["receipt_note"] or "Closed at go-live.")
            out.append(Step("6. Received at site", "", "", [note, "The site did not confirm this delivery here."],
                            sdocs, ok=None))
        else:
            out.append(Step("6. Received at site", "", "", ["Not confirmed by the site yet."], sdocs, ok=None))
    return out


def _closed_steps(db: DB, sl) -> list[Step]:
    """A line closed at go-live, when no delivery slip already says so."""
    if not sl["closed_at"] or sl["received_qty"] is not None:
        return []
    if db.one("SELECT 1 AS x FROM dispatch_items di JOIN dispatches d ON d.id = di.dispatch_id "
              "WHERE di.slip_line_id = ? AND d.status = 'CLOSED'", (sl["id"],)):
        return []
    return [Step("Closed at go-live", sl["closed_at"], "", [escape(sl["closed_note"] or "")], ok=None)]


# ------------------------------------------------------------------ files


def file_path(db: DB, settings, key: str) -> Path | None:
    """The saved file behind a records link, only from the bot's own data folders."""
    m = re.fullmatch(r"(req|slip|ind|bill|ds|dsp|sds)/(\d+)/(\d+)", key)
    if not m:
        return None
    kind, ident, n = m.group(1), int(m.group(2)), int(m.group(3))
    one = {
        "req": ("SELECT media_link AS p FROM requisitions WHERE id = ?", False),
        "slip": ("SELECT pdf_path AS p FROM slips WHERE id = ?", False),
        "ind": ("SELECT pdf_path AS p FROM challans WHERE id = ?", False),
        "ds": ("SELECT pdf_path AS p FROM dispatches WHERE id = ?", False),
        "dsp": ("SELECT media_link AS p FROM dispatches WHERE id = ?", False),
        "bill": ("SELECT media AS p FROM bills WHERE id = ?", True),
        "sds": ("SELECT signed_media AS p FROM dispatches WHERE id = ?", True),
    }[kind]
    row = db.one(one[0], (ident,))
    if row is None or not row["p"]:
        return None
    if one[1]:
        paths = json.loads(row["p"])
        if n >= len(paths):
            return None
        raw = paths[n]
    else:
        raw = row["p"]
    if raw.startswith("http"):
        return None
    path = Path(raw).resolve()
    allowed = [Path(settings.pdf_dir).resolve(), (Path(settings.pdf_dir).parent / "media").resolve()]
    if not any(path.is_relative_to(a) for a in allowed) or not path.is_file():
        return None
    return path


# ------------------------------------------------------------------ pages

_CSS = """
*{box-sizing:border-box}body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;color:#1f2933;
background:#f6f6f4;font-size:15px}header{background:#1f2933;color:#fff;padding:12px 16px}header a{color:#fff}
h1{font-size:18px;margin:0}h2{font-size:16px;margin:22px 0 8px}main{max-width:1100px;margin:0 auto;padding:12px}
.muted{color:#6b7280;font-size:13px}.stages{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}
.stage{background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:10px}.stage b{font-size:22px;display:block}
.stage.hot{border-color:#b45309;background:#fffbeb}form{display:flex;flex-wrap:wrap;gap:6px;margin:14px 0}
input,select,button{font:inherit;padding:8px;border:1px solid #d1d5db;border-radius:6px}input[name=q]{flex:1;min-width:200px}
button{background:#1f2933;color:#fff;border-color:#1f2933}table{width:100%;border-collapse:collapse;background:#fff}
th,td{padding:6px 8px;border-bottom:1px solid #e5e7eb;text-align:left;vertical-align:top;font-size:13px}
th{background:#f3f4f6;position:sticky;top:0}tr:hover td{background:#fafaf9}.tag{display:inline-block;padding:1px 6px;
border-radius:10px;font-size:12px;background:#e5e7eb}.tag.ok{background:#dcfce7}.tag.warn{background:#fef3c7}
.tag.bad{background:#fee2e2}.alerts li{margin:4px 0}.step{background:#fff;border-left:4px solid #9ca3af;padding:10px 12px;
margin:8px 0;border-radius:4px}.step.ok{border-color:#15803d}.step.bad{border-color:#b91c1c}.step h3{margin:0 0 4px;
font-size:15px}.step p{margin:3px 0}.quote{color:#6b7280;font-style:italic}.docs a{margin-right:12px}
.wrap{overflow-x:auto}@media print{header,form{display:none}body{background:#fff}}
"""


def _page(title: str, body: str, who: Person) -> str:
    return (f"<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,"
            f"initial-scale=1'><meta name=robots content=noindex><title>{escape(title)}</title><style>{_CSS}</style>"
            f"</head><body><header><h1>{escape(title)}</h1><div class=muted style='color:#d1d5db'>Signed in as "
            f"{escape(who.name)} · read-only</div></header><main>{body}</main></body></html>")


def _tag(status: str) -> str:
    cls = {"Received": "ok", "Received short": "bad", "Not approved": "bad", "In transit": "warn",
           "Waiting for approval": "warn", "Approved, not billed": "warn", "Bought, not dispatched": "warn",
           "Waiting for decision": "warn", "In transit (not on an indent)": "bad"}.get(status, "")
    return f"<span class='tag {cls}'>{escape(status)}</span>"


def dashboard_html(db: DB, roster: Roster, who: Person, token: str, q: str = "", site: str = "",
                   date_from: str = "", date_to: str = "", settings=None, company: str = "") -> str:
    now = clock.now()
    title = roster.company.name if not roster.multi_company else " / ".join(c.name for c in roster.companies)
    stages = "".join(
        f"<div class='stage{' hot' if s.count and s.key not in ('received', 'done') else ''}'><b>{s.count}</b>"
        f"{escape(s.label)}<div class=muted>{escape(s.who)}{(' · ' + escape(s.note)) if s.note else ''}</div></div>"
        for s in pipeline(db, roster, now))
    alerts = exceptions(db, roster, now, settings)
    alert_html = ("<h2>Needs attention</h2><ul class=alerts>" + "".join(f"<li>{escape(a)}</li>" for a in alerts) + "</ul>"
                  if alerts else "<p class=muted>Nothing stuck right now.</p>")
    opts = "<option value=''>All sites</option>" + "".join(
        f"<option value='{escape(s.code)}'{' selected' if s.code == site else ''}>{escape(s.name)}</option>"
        for s in roster.sites)
    co_select = ("<select name=company><option value=''>All companies</option>" + "".join(
        f"<option value='{escape(c.code)}'{' selected' if c.code == company else ''}>{escape(c.label)}</option>"
        for c in roster.companies) + "</select>") if roster.multi_company else ""
    form = (f"<form method=get action='/records'><input type=hidden name=k value='{escape(token)}'>"
            f"<input name=q value='{escape(q)}' placeholder='Item, shop, vehicle, PS-0042, BL-0007, DS-0003, N17…'>"
            f"<select name=site>{opts}</select>{co_select}"
            f"<input type=date name=from value='{escape(date_from)}' title='From'>"
            f"<input type=date name=to value='{escape(date_to)}' title='To'><button>Search</button></form>")
    rows, total = search(db, roster, q, site, date_from, date_to, limit=300, company=company)
    head = ("<tr><th>Date</th><th>Site</th><th>Item</th><th>Qty</th><th>Req.</th><th>List / indent</th><th>Shop</th>"
            "<th>Bill</th><th>Delivery slip</th><th>Received</th><th>Status</th></tr>")
    body = []
    for r in rows:
        link = f"/records/trace?{urlencode({'k': token, 'id': r.trace_key})}"
        recv = "" if r.received_qty is None else f"{qty(r.received_qty)} {escape(r.unit)}"
        body.append(
            f"<tr><td>{escape(clock.fmt(r.date, with_time=False) if r.date else '')}</td>"
            f"<td>{escape(roster.site_name(r.site_code))}</td><td><a href='{escape(link)}'>{escape(r.name)}</a></td>"
            f"<td>{qty(r.qty)} {escape(r.unit)}</td><td>{escape(r.ref)}<div class=muted>{escape(r.req_no)}</div></td>"
            f"<td>{escape(r.indent_no or r.slip_no)}</td><td>{escape(r.vendor)}"
            + (f"<div class=muted>{escape(r.company)}</div>" if roster.multi_company and r.company else "") + "</td>"
            f"<td>{escape(r.bills)}<div class=muted>{escape(r.bill_nos)}</div></td>"
            f"<td>{escape(r.dispatches)}<div class=muted>{escape(r.vehicles)}</div></td><td>{recv}</td>"
            f"<td>{_tag(r.status)}</td></tr>")
    shown = f"Showing {len(rows)} of {total}" if total > len(rows) else f"{total} item{'s' if total != 1 else ''}"
    table = (f"<p class=muted>{shown}. Tap an item for its full record: requisition, indent, bill, delivery slip and "
             f"signed copy.</p><div class=wrap><table>{head}{''.join(body)}</table></div>" if rows else
             "<p>No records match.</p>")
    return _page(f"{title} — purchase records",
                 f"<h2>Where everything stands</h2><div class=stages>{stages}</div>{alert_html}<h2>Search</h2>"
                 f"{form}{table}", who)


def trace_html(db: DB, roster: Roster, who: Person, token: str, key: str) -> str | None:
    found = trace(db, roster, key)
    if found is None:
        return None
    title, steps = found
    parts = [f"<p><a href='/records?k={escape(token)}'>← All records</a></p><h2>{escape(title)}</h2>"]
    for s in steps:
        cls = "ok" if s.ok else ("bad" if s.ok is False else "")
        when = escape(clock.fmt(s.when)) if s.when else ""
        meta = " · ".join(x for x in (when, escape(s.who)) if x)
        docs = "".join(f"<a href='/records/file/{escape(d)}?k={escape(token)}' target=_blank>📄 {escape(label)}</a>"
                       for label, d in s.docs)
        parts.append(f"<div class='step {cls}'><h3>{escape(s.title)}</h3>"
                     + (f"<div class=muted>{meta}</div>" if meta else "")
                     + "".join(f"<p>{line}</p>" for line in s.lines)
                     + (f"<p class=docs>{docs}</p>" if docs else "") + "</div>")
    parts.append("<p class=muted>Every step above is a stored record. Approvals and delivery slips are digitally signed; "
                 "the QR code on each printed document checks it against this record.</p>")
    return _page(f"{roster.company.name} — item record", "".join(parts), who)
