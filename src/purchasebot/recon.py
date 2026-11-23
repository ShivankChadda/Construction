"""Bill vs delivery: for each approved line of a purchase slip, compare what the indent allowed, what the shop
billed (or put on its delivery challan), what logistics sent on a delivery slip, and what the site received.

    approved 50 bag · billed 50 (BL-0003, ₹420) · sent 50 (DSP-0004, MV Campbell Bay) · received 50   ✅
    approved 2 mt   · billed 2                   · sent 1.5                               → 0.5 mt billed, not sent ⚠️
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .db import DB
from .fmt import inr, qty
from .llm import norm_unit
from .models import Slip, SlipLine
from .roster import Roster

OK, ISSUE, WAITING = "OK", "ISSUE", "WAITING"
_EPS = 1e-9


@dataclass
class LineCheck:
    line: SlipLine
    billed: float = 0.0          # on the shop's bills, in the line's unit
    on_challan: float = 0.0      # on the shop's delivery challans (no rates)
    rate: float = 0.0            # billed rate
    bills: list[str] = field(default_factory=list)
    sent: float = 0.0
    dispatches: list[str] = field(default_factory=list)
    received: float | None = None  # None until every delivery slip with this line is confirmed by the site
    issues: list[str] = field(default_factory=list)
    waiting: list[str] = field(default_factory=list)  # not bought or not sent yet: nothing to compare
    to_come: list[str] = field(default_factory=list)  # matched so far; the site's confirmation or the bill still to come

    @property
    def bought(self) -> float:
        return max(self.billed, self.on_challan)

    @property
    def status(self) -> str:
        return ISSUE if self.issues else (WAITING if self.waiting else OK)


def check_slip(db: DB, slip: Slip) -> list[LineCheck]:
    out = []
    for l in slip.lines:
        if l.status != "APPROVED":
            continue
        c = LineCheck(l)
        unit = norm_unit(l.unit)
        other_units: set[str] = set()
        kinds: dict[str, str] = {}
        for b in db.q("SELECT b.bill_ref, b.doc_type, bl.qty, bl.unit, bl.rate FROM bill_lines bl "
                      "JOIN bills b ON b.id = bl.bill_id WHERE bl.slip_line_id = ? AND b.status = 'RECORDED' "
                      "ORDER BY b.id", (l.id,)):
            kinds.setdefault(b["bill_ref"], b["doc_type"])
            if norm_unit(b["unit"]) != unit:
                other_units.add(b["unit"])
                continue
            if b["doc_type"] == "CHALLAN":
                c.on_challan += b["qty"]
            else:
                c.billed += b["qty"]
                c.rate = b["rate"] or c.rate
        mixed = len(set(kinds.values())) > 1  # the shop's challan and later its bill: say which is which
        c.bills = [f"{'challan' if k == 'CHALLAN' else 'bill'} {ref}" if mixed else ref for ref, k in kinds.items()]
        rows = db.q("SELECT d.dispatch_no, d.carrier, d.status, di.qty, di.unit, di.received_qty FROM dispatch_items di "
                    "JOIN dispatches d ON d.id = di.dispatch_id WHERE di.slip_line_id = ? ORDER BY d.id", (l.id,))
        for d in rows:
            c.dispatches.append(d["dispatch_no"] + (f" {d['carrier']}" if d["carrier"] else ""))
            if norm_unit(d["unit"]) == unit:
                c.sent += d["qty"]
            else:
                other_units.add(d["unit"])
        if rows and all(d["status"] == "RECEIVED" for d in rows):
            c.received = sum(d["received_qty"] or 0 for d in rows if norm_unit(d["unit"]) == unit)
        _judge(c, other_units)
        out.append(c)
    return out


def _judge(c: LineCheck, other_units: set[str]) -> None:
    l, u = c.line, c.line.unit
    if other_units:
        c.issues.append(f"Bill or delivery slip is in {', '.join(sorted(other_units))}, the indent in {u} — check by hand")
        return
    if c.bought > l.qty + _EPS:
        c.issues.append(f"Bought {qty(c.bought)} {u}; approved {qty(l.qty)}")
    if c.sent and not c.bought:
        c.issues.append(f"Sent {qty(c.sent)} {u} with no shop bill or challan recorded")
    elif c.bought and c.sent and c.sent + _EPS < c.bought:
        c.issues.append(f"{qty(c.bought - c.sent)} {u} bought but not on a delivery slip")
    elif c.bought and c.sent > c.bought + _EPS:
        c.issues.append(f"Sent {qty(c.sent)} {u} but the shop's papers show {qty(c.bought)}")
    if c.received is not None and c.received + _EPS < c.sent:
        c.issues.append(f"Site received {qty(c.received)} of {qty(c.sent)} {u}")
    if not c.bought:
        c.waiting.append("no shop bill or challan yet")
    elif not c.billed:
        c.to_come.append("shop's bill with rates")
    if not c.sent:
        c.waiting.append("not on a delivery slip yet")
    elif c.received is None:
        c.to_come.append("site's confirmation")


def is_complete(checks: list[LineCheck]) -> bool:
    """Every approved line has been bought and sent: the bill can be compared with the delivery."""
    return bool(checks) and all(c.bought > 0 and c.sent > 0 for c in checks)


def all_received(checks: list[LineCheck]) -> bool:
    return bool(checks) and all(c.received is not None for c in checks)


def stage(checks: list[LineCheck]) -> str:
    """'' until it can be compared; then changes as the site confirms and the shops' bills come in."""
    if not is_complete(checks):
        return ""
    return f"sent{'+received' if all_received(checks) else ''}{'+billed' if all(c.billed for c in checks) else ''}"


def recon_text(slip: Slip, checks: list[LineCheck], roster: Roster, title: str = "") -> str:
    """title: e.g. 'IND-0042-1 Om Traders' when checking one shop's indent; the whole slip otherwise."""
    n = {s: sum(1 for c in checks if c.status == s) for s in (OK, ISSUE, WAITING)}
    head = [f"🔎 *{title or slip.slip_no} — bill vs delivery*" + (f" ({slip.slip_no})" if title else ""),
            " · ".join(x for x in (f"✅ {n[OK]} match" if n[OK] else "", f"⚠️ {n[ISSUE]} to check" if n[ISSUE] else "",
                                   f"⏳ {n[WAITING]} waiting" if n[WAITING] else "") if x) or "nothing approved"]
    lines = head
    sites = list(dict.fromkeys(c.line.site_code for c in checks))
    icon = {OK: "✅", ISSUE: "⚠️", WAITING: "⏳"}
    for site in sites:
        lines += ["", f"📍 *{roster.site_name(site).upper()}*"]
        for c in (x for x in checks if x.line.site_code == site):
            l = c.line
            parts = [f"{icon[c.status]} {(l.ref + ' ') if l.ref else ''}{l.name} — {qty(l.qty)} {l.unit} ({l.vendor})"]
            facts = []
            papers = f" ({', '.join(c.bills)})" if c.bills else ""
            if c.billed:
                facts.append(f"billed {qty(c.billed)}" + (f" × {inr(c.rate)}" if c.rate else "") + papers)
            elif c.on_challan:
                facts.append(f"shop challan {qty(c.on_challan)}{papers}")
            if c.sent:
                facts.append(f"sent {qty(c.sent)} ({', '.join(c.dispatches)})")
            if c.received is not None:
                facts.append(f"received {qty(c.received)}")
            if facts:
                parts.append("    " + " · ".join(facts))
            parts += [f"    ⚠️ {i}" for i in c.issues]
            if c.waiting and not c.issues:
                parts.append("    ⏳ " + ", ".join(c.waiting))
            elif c.to_come:
                parts.append("    _still to come: " + ", ".join(c.to_come) + "_")
            lines += parts
    if n[ISSUE]:
        lines += ["", "Ask logistics about the ⚠️ lines before paying the shop."]
    elif is_complete(checks) and all_received(checks) and all(c.billed for c in checks):
        lines += ["", "✔ Everything approved was billed, sent and received."]
    else:
        confirm = sum(1 for c in checks if "site's confirmation" in c.to_come)
        rates = sum(1 for c in checks if "shop's bill with rates" in c.to_come)
        more = [x for x in (f"site confirmation for {confirm}" if confirm else "",
                            f"shop's bill with rates for {rates}" if rates else "") if x]
        if more:
            lines += ["", "Still to come: " + " · ".join(more) + "."]
    return "\n".join(lines)
