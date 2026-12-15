"""Go-live: close what was left open from before the bot was in daily use, without deleting its history or
inventing receipts, so the counts, reminders and lists start clean and old paper can't be reused."""

from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from conftest import PHONES
from fastapi.testclient import TestClient

from purchasebot import backlog, cli, clock, records, store
from purchasebot.app import create_app
from purchasebot.llm import BillParse, ParsedBillLine, RuleParser


class Reader(RuleParser):
    def __init__(self):
        self.bill = None

    def parse_bill(self, text, images, challan_lines):
        return self.bill


def _old_backlog(make_chat):
    """On 18 Oct: a bought-and-sent order nobody confirmed, an indent never billed, a list never approved,
    a request never decided, and a draft delivery slip. Then on 20 Oct, a new request that must be kept."""
    reader = Reader()
    chat = make_chat(parser=reader)
    chat.requisition("chandra", "cement 50 bags\nsand 3 truck")
    chat.slip("N1 N2 Om Traders")
    chat.say("boss", "yes")                                   # PS-1
    (ch,) = store.challans_for_slip(chat.db, 1)
    reader.bill = BillParse("Om Traders", "4521", "2026-10-18", [
        ParsedBillLine(l.name, l.item_key, l.qty, l.unit, 100, 100 * l.qty, l.id) for l in ch.lines])
    chat.photo("krishna", caption="bill")
    chat.tap("krishna", "✅ Record bill")                     # BL-0001, no Tally voucher
    chat.say("abbas", "dispatch PS-1 Nicobar truck AN01F3868")
    chat.tap("abbas", "✅ Issue slip")                        # DS-0001, site never confirms

    chat.requisition("siddhu", "gitti 4 brass")
    chat.slip("D1 Om Traders")
    chat.say("boss", "yes")                                   # PS-2: indent never billed

    chat.requisition("kam", "steel 2 ton")                    # K1: never decided
    chat.requisition("chandra", "paint 5 bucket")
    chat.slip("N3 Om Traders")                                # PS-3: never approved
    chat.say("abbas", "dispatch PS-2 Diglipur truck")         # a draft delivery slip, never issued

    clock.freeze(datetime(2026, 10, 20, 9, 0, tzinfo=clock.tz()))
    chat.requisition("chandra", "bricks 1000 nos")            # today's: kept
    return chat


def _counts(chat):
    return {s.key: s.count for s in records.pipeline(chat.db, chat.bot.roster)}


def test_plan_lists_the_backlog_and_changes_nothing(make_chat):
    chat = _old_backlog(make_chat)
    before = chat.db.q("SELECT status FROM slips ORDER BY id")
    groups = {g.key: g for g in backlog.plan(chat.db, backlog.cutoff_for(None))}
    assert groups["slips"].numbers == ["PS-0003"]
    assert groups["indents"].numbers == ["PS-0002-1"]
    assert groups["tally"].numbers == ["BL-0001"]
    assert groups["transit"].numbers == ["DS-0001"]
    assert groups["draft_dispatches"].count == 1
    assert groups["lines"].numbers == ["PS-0001#1", "PS-0001#2", "PS-0002#1"]
    assert groups["req_items"].count == 2  # steel (undecided) and paint (on the list never approved)
    assert [r["status"] for r in chat.db.q("SELECT status FROM slips ORDER BY id")] == [r["status"] for r in before]
    assert _counts(chat)["approval"] == 1


def test_close_starts_every_count_from_zero_but_keeps_today_and_the_history(make_chat):
    chat = _old_backlog(make_chat)
    stock = chat.db.one("SELECT COUNT(*) AS n FROM stock_ledger")["n"]
    backlog.close(chat.db, backlog.cutoff_for(None), actor="test")

    assert not any(g.count for g in backlog.plan(chat.db, backlog.cutoff_for(None)))
    c = _counts(chat)
    assert c["open"] == 1 and [i["name"] for i in store.open_items(chat.db)] == ["Bricks"]  # today's is kept
    assert c["approval"] == c["indents"] == c["tally"] == c["dispatch"] == c["transit"] == 0
    assert records.exceptions(chat.db, chat.bot.roster, clock.now()) == []
    assert all(store.undispatched_lines(chat.db, s.code) == [] for s in chat.bot.roster.sites)
    assert store.open_challans(chat.db) == [] and store.pending_slips(chat.db) == []

    # nothing deleted, nothing received that wasn't
    assert chat.db.one("SELECT COUNT(*) AS n FROM stock_ledger")["n"] == stock
    assert chat.db.one("SELECT COUNT(*) AS n FROM slip_lines WHERE received_qty IS NOT NULL")["n"] == 0
    assert store.load_slip(chat.db, 3).status == "CANCELLED" and "go-live" in store.load_slip(chat.db, 3).decision_text
    assert store.load_slip(chat.db, 1).status == "APPROVED"
    assert store.bill_by_ref(chat.db, "BL-0001").tally_ref == "not linked (before go-live)"
    assert store.dispatch_by_number(chat.db, "DS-0001").status == "CLOSED"
    assert chat.db.one("SELECT COUNT(*) AS n FROM dispatches WHERE status = 'DRAFT'")["n"] == 0
    audit = chat.db.one("SELECT * FROM audit WHERE action = 'backlog_closed'")
    assert audit and "DS-0001" in audit["details"] and audit["actor"] == "test"

    # the records page still finds everything, marked as closed
    for q in ("cement", "gitti", "steel", "paint"):
        rows, _ = records.search(chat.db, chat.bot.roster, q)
        assert rows and rows[0].status == "Closed at go-live", q
    rows, _ = records.search(chat.db, chat.bot.roster, "AN01F3868")
    assert rows[0].dispatches == "DS-0001" and rows[0].bills == "BL-0001"
    _, steps = records.trace(chat.db, chat.bot.roster, rows[0].trace_key)
    names = [s.title for s in steps]
    assert "4. Shop bill" in names and "5. Dispatch" in names and "Closed at go-live" not in names
    assert "did not confirm" in " ".join(steps[-1].lines)
    _, steps = records.trace(chat.db, chat.bot.roster, records.search(chat.db, chat.bot.roster, "gitti")[0][0].trace_key)
    assert steps[-1].title == "Closed at go-live" and steps[-2].ok is None  # no bill, and that's not a fault

    # numbers carry on, so old paper never points at a new document
    chat.slip("N4 Om Traders")
    assert store.pending_slips(chat.db)[0].slip_no == "PS-0004"


def test_old_paper_is_refused_and_old_cards_do_nothing(make_chat):
    chat = _old_backlog(make_chat)
    backlog.close(chat.db, backlog.cutoff_for(None))
    c = TestClient(create_app(bot=chat.bot, settings=chat.bot.s, run_scheduler=False))
    for doc, says in ((store.challans_for_slip(chat.db, 2)[0], "closed — do not supply"),
                      (store.dispatch_by_number(chat.db, "DS-0001"), "closed when the new system started")):
        url = urlparse(chat.bot.verify_url(doc))
        assert says in c.get(url.path, params={"c": parse_qs(url.query)["c"][0]}).text

    card = next(m for m in chat.wa.to(PHONES["chandra"]) if any("All received" in t for _, t in m.buttons))
    chat.tap("chandra", "✅ All received", msg=card)  # the old delivery card, still on the engineer's phone
    assert "closed, so nothing more is needed" in chat.last("chandra").body
    assert store.dispatch_by_number(chat.db, "DS-0001").status == "CLOSED"


def test_command_shows_first_then_backs_up_and_closes(make_chat, capsys):
    chat = _old_backlog(make_chat)
    s = chat.bot.s
    cli._close_backlog(s, None, False)
    out = capsys.readouterr().out
    assert "Still open from before 20 Oct 2026" in out and "PS-0003" in out and "Nothing was changed" in out
    assert _counts(chat)["approval"] == 1

    cli._close_backlog(s, None, True)
    out = capsys.readouterr().out
    assert "✔ Backup saved first" in out and "✔ Closed" in out
    (backup,) = Path(s.backup_dir).glob("before-go-live-*.db")
    assert backup.stat().st_size > 0
    assert _counts(chat)["approval"] == 0

    cli._close_backlog(s, None, True)
    assert "Nothing is open from before 20 Oct 2026" in capsys.readouterr().out


def test_a_cutoff_in_the_past_keeps_what_came_after(make_chat):
    chat = _old_backlog(make_chat)
    assert not any(g.count for g in backlog.plan(chat.db, backlog.cutoff_for("2026-10-17")))
    with pytest.raises(SystemExit):
        cli._close_backlog(chat.bot.s, "20/10/2026", True)
    assert _counts(chat)["approval"] == 1
