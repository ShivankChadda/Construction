"""Close everything left open from before the bot was in daily use ("go-live").

Nothing is deleted and no receipt is invented. Each open item gets a status and a note that says it was closed
at go-live, so the records page still shows what was asked, approved and billed, and the reminders, the morning
list and the "where everything stands" counts start from zero. Document numbers carry on, so a number on an old
paper indent or delivery slip never points at a new document.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time

from . import clock
from .db import DB
from .google_sync import enqueue

CLOSED = "CLOSED"


@dataclass
class Group:
    key: str
    label: str
    numbers: list[str] = field(default_factory=list)
    count: int = 0

    def line(self) -> str:
        shown = ", ".join(self.numbers[:8]) + (f" …and {len(self.numbers) - 8} more" if len(self.numbers) > 8 else "")
        return f"{self.label}: {self.count}" + (f" ({shown})" if shown else "")


def cutoff_for(day: str | None) -> str:
    """Start of the given day (YYYY-MM-DD), or of today, in the bot's time zone, as stored timestamps are written."""
    d = date.fromisoformat(day) if day else clock.now().date()
    return datetime.combine(d, time(0), tzinfo=clock.tz()).isoformat(timespec="seconds")


def note_for(now: datetime | None = None) -> str:
    now = now or clock.now()
    return f"Closed at go-live on {now.strftime('%d %b %Y')}: bought and sent before the bot was in use, not recorded here"


# Each query lists what would be closed: (id, number shown to the person).
_Q = {
    "req_items": (
        "Requested items with no purchase decision",
        ("SELECT ri.id, COALESCE(NULLIF(ri.ref, ''), r.req_no) AS no FROM req_items ri "
         "JOIN requisitions r ON r.id = ri.requisition_id WHERE r.status = 'SUBMITTED' "
         "AND ri.status IN ('OPEN','IN_SLIP') AND COALESCE(r.submitted_at, r.created_at) < ? ORDER BY ri.id")),
    "draft_reqs": (
        "Requisitions never sent (drafts)",
        ("SELECT id, COALESCE(req_no, 'draft') AS no FROM requisitions WHERE status = 'DRAFT' AND created_at < ? "
         "ORDER BY id")),
    "slips": (
        "Purchase lists not yet approved (drafts and waiting)",
        ("SELECT id, COALESCE(slip_no, 'draft') AS no FROM slips WHERE status IN ('DRAFT','PENDING') "
         "AND created_at < ? ORDER BY id")),
    "indents": (
        "Indents with no bill (will say 'closed, do not supply')",
        ("SELECT id, COALESCE(challan_no, '-') AS no FROM challans WHERE status IN ('OPEN','PART_BILLED') "
         "AND created_at < ? ORDER BY id")),
    "draft_bills": (
        "Bills read but never confirmed",
        ("SELECT id, COALESCE(bill_ref, 'draft') AS no FROM bills WHERE status = 'DRAFT' AND created_at < ? "
         "ORDER BY id")),
    "tally": (
        "Bills with no Tally voucher linked",
        ("SELECT id, bill_ref AS no FROM bills WHERE status = 'RECORDED' AND tally_ref = '' "
         "AND COALESCE(recorded_at, created_at) < ? ORDER BY id")),
    "draft_dispatches": (
        "Delivery slips never issued (drafts)",
        ("SELECT id, COALESCE(dispatch_no, 'draft') AS no FROM dispatches WHERE status = 'DRAFT' "
         "AND created_at < ? ORDER BY id")),
    "transit": (
        "Deliveries the site never confirmed",
        ("SELECT id, dispatch_no AS no FROM dispatches WHERE status = 'OPEN' "
         "AND COALESCE(issued_at, created_at) < ? ORDER BY id")),
    # A line on a delivery slip that stays open (issued from the cutoff on) or was received is not backlog.
    "lines": (
        "Approved items not dispatched or not confirmed at site",
        ("SELECT sl.id, s.slip_no || '#' || sl.line_no AS no FROM slip_lines sl JOIN slips s ON s.id = sl.slip_id "
         "WHERE s.status IN ('APPROVED','PARTIAL') AND sl.status = 'APPROVED' AND sl.action = 'BUY' "
         "AND sl.received_qty IS NULL AND sl.closed_at IS NULL AND COALESCE(s.decided_at, s.created_at) < ? "
         "AND NOT EXISTS (SELECT 1 FROM dispatch_items di JOIN dispatches d ON d.id = di.dispatch_id "
         "WHERE di.slip_line_id = sl.id AND (d.status = 'RECEIVED' OR (d.status = 'OPEN' "
         "AND COALESCE(d.issued_at, d.created_at) >= ?))) ORDER BY sl.id")),
}


def plan(db: DB, cutoff: str) -> list[Group]:
    out = []
    for key, (label, sql) in _Q.items():
        rows = db.q(sql, (cutoff,) * sql.count("?"))
        out.append(Group(key, label, [str(r["no"]) for r in rows], len(rows)))
    return out


def _ids(db: DB, key: str, cutoff: str) -> list[int]:
    sql = _Q[key][1]
    return [r["id"] for r in db.q(sql, (cutoff,) * sql.count("?"))]


def close(db: DB, cutoff: str, actor: str = "cli", note: str | None = None) -> list[Group]:
    """Close the backlog in one transaction. Returns what was closed (the same shape as plan)."""
    now = clock.now_iso()
    note = note or note_for()
    groups = plan(db, cutoff)
    if not any(g.count for g in groups):
        return groups
    ids = {g.key: _ids(db, g.key, cutoff) for g in groups}
    touched: dict[str, set] = {"req": set(), "slip": set(), "bill": set(), "dispatch": set()}
    with db.transaction():
        # Purchase lists first: items on a cancelled list are closed with the rest.
        for sid in ids["slips"]:
            db.run("UPDATE slips SET status = 'CANCELLED', decision_text = ?, decided_at = ?, updated_at = ? WHERE id = ?",
                   (note, now, now, sid))
            touched["slip"].add(sid)
        item_ids = set(ids["req_items"])
        if ids["slips"]:
            marks = ",".join("?" * len(ids["slips"]))
            item_ids |= {r["req_item_id"] for r in db.q(
                f"SELECT req_item_id FROM slip_lines WHERE slip_id IN ({marks}) AND req_item_id IS NOT NULL", ids["slips"])}
        for iid in sorted(item_ids):
            row = db.one("SELECT ri.status, ri.requisition_id, r.status AS rstatus FROM req_items ri "
                         "JOIN requisitions r ON r.id = ri.requisition_id WHERE ri.id = ?", (iid,))
            if row is None or row["status"] not in ("OPEN", "IN_SLIP") or row["rstatus"] != "SUBMITTED":
                continue
            db.run("UPDATE req_items SET status = ?, note = ? WHERE id = ?", (CLOSED, note, iid))
            touched["req"].add(row["requisition_id"])
        for rid in ids["draft_reqs"]:
            db.run("UPDATE requisitions SET status = 'CANCELLED', updated_at = ? WHERE id = ?", (now, rid))
            db.run("UPDATE req_items SET status = 'CANCELLED' WHERE requisition_id = ? AND status IN ('OPEN','IN_SLIP')",
                   (rid,))
            touched["req"].add(rid)
        for rid in touched["req"]:
            left = db.one("SELECT COUNT(*) AS n FROM req_items WHERE requisition_id = ? AND status IN ('OPEN','IN_SLIP')",
                          (rid,))["n"]
            if left == 0:
                db.run("UPDATE requisitions SET status = 'CLOSED', updated_at = ? WHERE id = ? AND status = 'SUBMITTED'",
                       (now, rid))
        for cid in ids["indents"]:
            db.run("UPDATE challans SET status = ? WHERE id = ?", (CLOSED, cid))
            touched["slip"].update(r["slip_id"] for r in db.q("SELECT slip_id FROM challans WHERE id = ?", (cid,)))
        for bid in ids["draft_bills"]:
            db.run("UPDATE bills SET status = 'CANCELLED' WHERE id = ?", (bid,))
        for bid in ids["tally"]:
            db.run("UPDATE bills SET tally_ref = ?, tally_at = ? WHERE id = ?", ("not linked (before go-live)", now, bid))
            touched["bill"].add(bid)
        for did in ids["draft_dispatches"]:
            db.run("UPDATE dispatches SET status = 'CANCELLED' WHERE id = ?", (did,))
        for did in ids["transit"]:
            db.run("UPDATE dispatches SET status = ?, receipt_note = ? WHERE id = ?", (CLOSED, note, did))
            touched["dispatch"].add(did)
        for lid in ids["lines"]:
            db.run("UPDATE slip_lines SET closed_at = ?, closed_note = ? WHERE id = ?", (now, note, lid))
            touched["slip"].update(r["slip_id"] for r in db.q("SELECT slip_id FROM slip_lines WHERE id = ?", (lid,)))
        # Half-finished conversations about old work would act on what was just closed.
        db.run("DELETE FROM conv_state WHERE updated_at < ?", (cutoff,))
        # "Show details" should not replay weeks of old messages.
        db.run("UPDATE outbound SET replayed_at = ? WHERE failed_at IS NOT NULL AND replayed_at IS NULL "
               "AND created_at < ?", (now, cutoff))
        db.audit(actor, "backlog_closed", "", cutoff=cutoff, note=note,
                 **{g.key: g.numbers for g in groups if g.count})
    for kind, keys in touched.items():
        for k in keys:
            enqueue(db, kind, k)
    return groups
