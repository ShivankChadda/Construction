"""Queries that turn database rows into model objects."""

from __future__ import annotations

import json
import re
from datetime import timedelta

from . import clock
from .db import DB
from .models import (BUY, Bill, BillLine, Challan, Dispatch, DispatchItem, Flag, ReqItem, Requisition, Slip,
                     SlipLine)


def load_requisition(db: DB, req_id: int) -> Requisition | None:
    r = db.one("SELECT * FROM requisitions WHERE id = ?", (req_id,))
    if not r:
        return None
    items = [
        ReqItem(
            id=i["id"], line_no=i["line_no"], ref=i["ref"], name=i["name"], item_key=i["item_key"],
            qty=i["qty"], unit=i["unit"], spec=i["spec"], status=i["status"], note=i["note"],
        )
        for i in db.q("SELECT * FROM req_items WHERE requisition_id = ? ORDER BY line_no", (req_id,))
    ]
    return Requisition(
        id=r["id"], req_no=r["req_no"], site_code=r["site_code"], engineer_name=r["engineer_name"],
        engineer_phone=r["engineer_phone"], entered_by_phone=r["entered_by_phone"], status=r["status"],
        source=r["source"], raw_text=r["raw_text"], needed_by=r["needed_by"], urgent=bool(r["urgent"]),
        created_at=r["created_at"], submitted_at=r["submitted_at"], items=items,
    )


def draft_requisition_id(db: DB, engineer_phone: str, entered_by: str) -> int | None:
    row = db.one(
        "SELECT id FROM requisitions WHERE engineer_phone = ? AND entered_by_phone = ? AND status = 'DRAFT' "
        "ORDER BY id DESC LIMIT 1",
        (engineer_phone, entered_by),
    )
    return row["id"] if row else None


def load_slip(db: DB, slip_id: int) -> Slip | None:
    s = db.one("SELECT * FROM slips WHERE id = ?", (slip_id,))
    if not s:
        return None
    rows = db.q(
        "SELECT sl.*, ri.ref AS ref, r.req_no AS req_no FROM slip_lines sl "
        "LEFT JOIN req_items ri ON ri.id = sl.req_item_id "
        "LEFT JOIN requisitions r ON r.id = ri.requisition_id "
        "WHERE sl.slip_id = ? ORDER BY sl.line_no",
        (slip_id,),
    )
    lines = [_slip_line(l) for l in rows]
    return Slip(
        id=s["id"], slip_no=s["slip_no"], version=s["version"], status=s["status"],
        prepared_by_name=s["prepared_by_name"], prepared_by_phone=s["prepared_by_phone"],
        created_at=s["created_at"], submitted_at=s["submitted_at"], decided_at=s["decided_at"],
        decided_by_name=s["decided_by_name"], decided_by_phone=s["decided_by_phone"],
        decision_ref=s["decision_ref"], decision_text=s["decision_text"], signature=s["signature"],
        verify_code=s["verify_code"], pdf_path=s["pdf_path"], drive_link=s["drive_link"],
        lines=[l for l in lines if l.action == BUY], notes=[l for l in lines if l.action != BUY],
    )


def _slip_line(l) -> SlipLine:
    return SlipLine(
        id=l["id"], line_no=l["line_no"], site_code=l["site_code"], req_item_id=l["req_item_id"],
        ref=l["ref"], req_no=l["req_no"], name=l["name"], item_key=l["item_key"], qty=l["qty"],
        unit=l["unit"], vendor=l["vendor"], rate=l["rate"], amount=l["amount"],
        requested_qty=l["requested_qty"], last_rate=l["last_rate"], last_rate_date=l["last_rate_date"],
        last_vendor=l["last_vendor"], flags=[Flag(**f) for f in json.loads(l["flags"])],
        status=l["status"], dispatched_at=l["dispatched_at"], dispatch_note=l["dispatch_note"],
        received_qty=l["received_qty"], received_at=l["received_at"], action=l["action"], remark=l["remark"],
        last_rate_name=l["last_rate_name"], challan_id=l["challan_id"], company=l["company"] or "",
    )


def slip_by_number(db: DB, number: int) -> Slip | None:
    row = db.one("SELECT id FROM slips WHERE slip_no = ?", (slip_no(number),))
    return load_slip(db, row["id"]) if row else None


def slip_no(number: int) -> str:
    return f"PS-{number:04d}"


def draft_slip_id(db: DB, phone: str) -> int | None:
    row = db.one(
        "SELECT id FROM slips WHERE prepared_by_phone = ? AND status = 'DRAFT' ORDER BY id DESC LIMIT 1", (phone,)
    )
    return row["id"] if row else None


def pending_slips(db: DB) -> list[Slip]:
    return [load_slip(db, r["id"]) for r in db.q("SELECT id FROM slips WHERE status = 'PENDING' ORDER BY id")]


def open_items(db: DB) -> list[dict]:
    """Requisition items still waiting to be bought, oldest first."""
    return [
        dict(r)
        for r in db.q(
            "SELECT ri.id, ri.ref, ri.name, ri.item_key, ri.qty, ri.unit, ri.spec, ri.note, r.site_code, r.req_no, "
            "r.engineer_name, r.urgent, r.needed_by, r.submitted_at, "
            "CASE WHEN r.entered_by_phone != r.engineer_phone AND r.source != 'group' THEN 1 ELSE 0 END AS by_logistics "
            "FROM req_items ri JOIN requisitions r ON r.id = ri.requisition_id "
            "WHERE ri.status = 'OPEN' AND r.status = 'SUBMITTED' ORDER BY r.site_code, ri.id"
        )
    ]


def item_by_ref(db: DB, ref: str) -> dict | None:
    r = db.one(
        "SELECT ri.*, r.site_code, r.req_no, r.status AS req_status, "
        "CASE WHEN r.entered_by_phone != r.engineer_phone AND r.source != 'group' THEN 1 ELSE 0 END AS by_logistics "
        "FROM req_items ri JOIN requisitions r ON r.id = ri.requisition_id WHERE UPPER(ri.ref) = UPPER(?)",
        (ref,),
    )
    return dict(r) if r else None


def known_item_keys(db: DB, limit: int = 150) -> list[str]:
    rows = db.q(
        "SELECT item_key, COUNT(*) AS n FROM (SELECT item_key FROM req_items UNION ALL SELECT item_key FROM slip_lines) "
        "GROUP BY item_key ORDER BY n DESC LIMIT ?",
        (limit,),
    )
    return [r["item_key"] for r in rows]


def known_vendor_names(db: DB) -> set[str]:
    """Shops already bought from: on an approved slip, or on a past bill (ours or Zoho's)."""
    names = {r["vendor"].lower() for r in db.q(
        "SELECT DISTINCT vendor FROM slip_lines sl JOIN slips s ON s.id = sl.slip_id "
        "WHERE s.status IN ('APPROVED','PARTIAL') AND sl.action = 'BUY'")}
    names |= {r["vendor"].lower() for r in db.q("SELECT DISTINCT vendor FROM rate_history WHERE vendor != ''")}
    return names


def recent_vendor_names(db: DB, limit: int = 60) -> list[str]:
    """Shop names as last written, most used first, so the parser can reuse their exact spelling."""
    rows = db.q(
        "SELECT vendor, COUNT(*) AS n FROM (SELECT vendor FROM slip_lines WHERE action = 'BUY' AND vendor != '' "
        "UNION ALL SELECT vendor FROM rate_history WHERE vendor != '') GROUP BY LOWER(vendor) ORDER BY n DESC LIMIT ?",
        (limit,))
    return [r["vendor"] for r in rows]


def recent_purchase(db: DB, item_key: str, site_code: str, days: int, exclude_slip: int | None = None) -> dict | None:
    since = (clock.now() - timedelta(days=days)).isoformat(timespec="seconds")
    r = db.one(
        "SELECT sl.qty, sl.unit, s.slip_no, s.decided_at FROM slip_lines sl JOIN slips s ON s.id = sl.slip_id "
        "WHERE sl.item_key = ? AND sl.site_code = ? AND sl.status = 'APPROVED' AND sl.action = 'BUY' "
        "AND s.decided_at >= ? AND s.id != ? "
        "ORDER BY s.decided_at DESC LIMIT 1",
        (item_key, site_code, since, exclude_slip or -1),
    )
    return dict(r) if r else None


def load_dispatch(db: DB, dispatch_id: int) -> Dispatch | None:
    d = db.one("SELECT * FROM dispatches WHERE id = ?", (dispatch_id,))
    if not d:
        return None
    items = []
    for i in db.q(
            "SELECT di.*, s.slip_no, c.challan_no, c.vendor FROM dispatch_items di "
            "LEFT JOIN slip_lines sl ON sl.id = di.slip_line_id LEFT JOIN slips s ON s.id = sl.slip_id "
            "LEFT JOIN challans c ON c.id = sl.challan_id WHERE di.dispatch_id = ? ORDER BY di.line_no", (dispatch_id,)):
        items.append(DispatchItem(
            id=i["id"], line_no=i["line_no"], name=i["name"], item_key=i["item_key"], qty=i["qty"], unit=i["unit"],
            slip_line_id=i["slip_line_id"], slip_no=i["slip_no"], stock_item=bool(i["stock_item"]),
            received_qty=i["received_qty"], flags=[Flag(**f) for f in json.loads(i["flags"] or "[]")],
            remark=i["remark"] or "", indent_no=i["challan_no"], vendor=i["vendor"],
            bill_refs=bill_refs_for_line(db, i["slip_line_id"]) if i["slip_line_id"] else []))
    return Dispatch(id=d["id"], dispatch_no=d["dispatch_no"], site_code=d["site_code"], carrier=d["carrier"],
                    note=d["note"], created_by=d["created_by"], created_at=d["created_at"], status=d["status"],
                    received_at=d["received_at"], received_by=d["received_by"], items=items,
                    vehicle_no=d["vehicle_no"] or "", issued_at=d["issued_at"], signature=d["signature"],
                    verify_code=d["verify_code"], pdf_path=d["pdf_path"],
                    signed_media=json.loads(d["signed_media"] or "[]"), receipt_note=d["receipt_note"] or "")


def dispatch_by_number(db: DB, dispatch_no: str) -> Dispatch | None:
    row = db.one("SELECT id FROM dispatches WHERE UPPER(dispatch_no) = UPPER(?)", (dispatch_no,))
    return load_dispatch(db, row["id"]) if row else None


def bill_refs_for_line(db: DB, slip_line_id: int) -> list[str]:
    """Recorded shop bills that billed this approved line."""
    return [r["bill_ref"] for r in db.q(
        "SELECT DISTINCT b.bill_ref FROM bill_lines bl JOIN bills b ON b.id = bl.bill_id "
        "WHERE bl.slip_line_id = ? AND b.status = 'RECORDED' ORDER BY b.id", (slip_line_id,))]


def draft_dispatches(db: DB, phone: str) -> list[Dispatch]:
    return [load_dispatch(db, r["id"]) for r in db.q(
        "SELECT id FROM dispatches WHERE created_by = ? AND status = 'DRAFT' ORDER BY id", (phone,))]


def unsigned_receipts(db: DB, site_code: str, since: str) -> list[Dispatch]:
    """Deliveries the site confirmed without sending a photo of the signed slip."""
    return [load_dispatch(db, r["id"]) for r in db.q(
        "SELECT id FROM dispatches WHERE site_code = ? AND status = 'RECEIVED' AND signed_media = '[]' "
        "AND received_at >= ? AND issued_at IS NOT NULL ORDER BY id", (site_code, since))]


def open_dispatches(db: DB, site_code: str) -> list[Dispatch]:
    return [load_dispatch(db, r["id"]) for r in
            db.q("SELECT id FROM dispatches WHERE site_code = ? AND status = 'OPEN' ORDER BY id", (site_code,))]


def undispatched_lines(db: DB, site_code: str, slip_id: int | None = None) -> list[dict]:
    """Approved slip lines for a site that haven't been sent yet."""
    sql = ("SELECT sl.id, sl.name, sl.item_key, sl.qty, sl.unit, sl.vendor, s.slip_no FROM slip_lines sl "
           "JOIN slips s ON s.id = sl.slip_id WHERE sl.site_code = ? AND sl.status = 'APPROVED' AND sl.action = 'BUY' "
           "AND sl.received_qty IS NULL AND sl.closed_at IS NULL AND NOT EXISTS (SELECT 1 FROM dispatch_items di "
           "JOIN dispatches d ON d.id = di.dispatch_id WHERE di.slip_line_id = sl.id "
           "AND d.status IN ('OPEN','RECEIVED','CLOSED'))")
    params: list = [site_code]
    if slip_id is not None:
        sql += " AND s.id = ?"
        params.append(slip_id)
    return [dict(r) for r in db.q(sql + " ORDER BY sl.id", params)]


def stock_summary(db: DB, site_code: str | None = None) -> list[dict]:
    sql = (
        "SELECT site_code, item_key, MAX(name) AS name, unit, ROUND(SUM(qty), 3) AS qty, MAX(created_at) AS last_at "
        "FROM stock_ledger {where} GROUP BY site_code, item_key, unit HAVING ABS(SUM(qty)) > 0.0001 "
        "ORDER BY site_code, name"
    )
    if site_code:
        return [dict(r) for r in db.q(sql.format(where="WHERE site_code = ?"), (site_code,))]
    return [dict(r) for r in db.q(sql.format(where=""))]


# ---- challans ----

def _challan_query(where: str) -> str:
    return ("SELECT c.*, s.slip_no, s.decided_by_name, s.decided_by_phone, s.decided_at FROM challans c "
            f"JOIN slips s ON s.id = c.slip_id WHERE {where}")


def _load_challan_row(db: DB, c) -> Challan:
    rows = db.q(
        "SELECT sl.*, ri.ref AS ref, r.req_no AS req_no FROM slip_lines sl "
        "LEFT JOIN req_items ri ON ri.id = sl.req_item_id LEFT JOIN requisitions r ON r.id = ri.requisition_id "
        "WHERE sl.challan_id = ? ORDER BY sl.line_no", (c["id"],))
    return Challan(
        id=c["id"], challan_no=c["challan_no"], slip_id=c["slip_id"], slip_no=c["slip_no"], vendor=c["vendor"],
        status=c["status"], verify_code=c["verify_code"], signature=c["signature"], pdf_path=c["pdf_path"],
        valid_until=c["valid_until"], created_at=c["created_at"], billed_at=c["billed_at"],
        decided_by_name=c["decided_by_name"], decided_by_phone=c["decided_by_phone"], decided_at=c["decided_at"],
        lines=[_slip_line(l) for l in rows], company=c["company"] or "",
    )


def load_challan(db: DB, challan_id: int) -> Challan | None:
    c = db.one(_challan_query("c.id = ?"), (challan_id,))
    return _load_challan_row(db, c) if c else None


def challan_by_number(db: DB, challan_no: str) -> Challan | None:
    c = db.one(_challan_query("UPPER(c.challan_no) = UPPER(?)"), (challan_no,))
    return _load_challan_row(db, c) if c else None


def challans_for_slip(db: DB, slip_id: int) -> list[Challan]:
    return [_load_challan_row(db, c) for c in db.q(_challan_query("c.slip_id = ? ORDER BY c.id"), (slip_id,))]


def open_challans(db: DB) -> list[Challan]:
    """Approved challans not fully billed yet: what a shop bill can belong to."""
    return [_load_challan_row(db, c) for c in db.q(_challan_query("c.status IN ('OPEN','PART_BILLED') ORDER BY c.id"))]


def billed_qty(db: DB, slip_line_id: int) -> float:
    r = db.one("SELECT COALESCE(SUM(bl.qty), 0) AS q FROM bill_lines bl JOIN bills b ON b.id = bl.bill_id "
               "WHERE bl.slip_line_id = ? AND b.status = 'RECORDED'", (slip_line_id,))
    return r["q"]


# ---- bills ----

def load_bill(db: DB, bill_id: int) -> Bill | None:
    b = db.one("SELECT b.*, c.challan_no, c.company AS company FROM bills b LEFT JOIN challans c ON c.id = b.challan_id "
               "WHERE b.id = ?", (bill_id,))
    if not b:
        return None
    lines = [BillLine(id=l["id"], line_no=l["line_no"], name=l["name"], item_key=l["item_key"], qty=l["qty"],
                      unit=l["unit"], rate=l["rate"], amount=l["amount"], slip_line_id=l["slip_line_id"],
                      flags=[Flag(**f) for f in json.loads(l["flags"])])
             for l in db.q("SELECT * FROM bill_lines WHERE bill_id = ? ORDER BY line_no", (bill_id,))]
    return Bill(id=b["id"], bill_ref=b["bill_ref"], challan_id=b["challan_id"], challan_no=b["challan_no"],
                vendor=b["vendor"], printed_vendor=b["printed_vendor"], vendor_bill_no=b["vendor_bill_no"], bill_date=b["bill_date"], status=b["status"],
                tax_total=b["tax_total"], grand_total=b["grand_total"], media=json.loads(b["media"]),
                unclear=json.loads(b["unclear"]), submitted_by=b["submitted_by"], created_at=b["created_at"],
                recorded_at=b["recorded_at"], lines=lines, tally_ref=b["tally_ref"] or "", company=b["company"] or "",
                buyer=b["buyer"] or "", buyer_gstin=b["buyer_gstin"] or "")


def bill_by_ref(db: DB, ref: str) -> Bill | None:
    """'BL-0004', 'BL-4' or '4'."""
    m = re.search(r"(\d+)\s*$", ref)
    if not m:
        return None
    row = db.one("SELECT id FROM bills WHERE bill_ref = ?", (f"BL-{int(m.group(1)):04d}",))
    return load_bill(db, row["id"]) if row else None


def draft_bill_id(db: DB, phone: str) -> int | None:
    row = db.one("SELECT id FROM bills WHERE submitted_by = ? AND status = 'DRAFT' ORDER BY id DESC LIMIT 1", (phone,))
    return row["id"] if row else None


def credit_by_vendor(db: DB, since: str) -> list[tuple[str, float, int]]:
    """Recorded shop bills since a date: (vendor, total, number of bills), largest first."""
    # A typed bill has no grand total: its lines plus tax stand in for it.
    total = ("CASE WHEN b.grand_total > 0 THEN b.grand_total ELSE b.tax_total + "
             "(SELECT COALESCE(SUM(bl.amount), 0) FROM bill_lines bl WHERE bl.bill_id = b.id) END")
    rows = db.q(f"SELECT b.vendor, SUM({total}) AS t, COUNT(*) AS n FROM bills b WHERE b.status = 'RECORDED' "
                "AND b.recorded_at >= ? GROUP BY b.vendor ORDER BY t DESC", (since,))
    return [(r["vendor"], round(r["t"], 2), r["n"]) for r in rows]
