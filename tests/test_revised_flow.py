"""The revised flow: the office forwards from the group, Krishna records bills with the Tally voucher, Abbas issues a
Delivery Slip that is traced to indents and bills, the site sends back the signed slip, and the records page holds
the whole trail."""

from urllib.parse import parse_qs, urlparse

import fitz  # pymupdf
from fastapi.testclient import TestClient

from purchasebot import records, store
from purchasebot.app import create_app
from purchasebot.llm import BillParse, ParsedBillLine, ReceivedLine, RuleParser, SignedSlipParse
from purchasebot.signing import canonical

from conftest import PHONES


def _pdf_text(path) -> str:
    with fitz.open(path) as doc:
        return "\n".join(page.get_text() for page in doc)


class Reader(RuleParser):
    """Stands in for Claude reading photos: bills and signed delivery slips."""

    def __init__(self):
        self.bill: BillParse | None = None
        self.signed: SignedSlipParse | None = None

    def parse_bill(self, text, images, challan_lines):
        return self.bill

    def parse_signed_slip(self, images, slips):
        self.slips_seen = slips
        return self.signed or SignedSlipParse(unclear=["blurred"])


def _bought(make_chat, reqs="cement 50 bags\nsand 3 truck", plan="N1 N2 Om Traders"):
    """Requested, approved, and the shop bill recorded by Krishna."""
    reader = Reader()
    chat = make_chat(parser=reader)
    chat.requisition("chandra", reqs)
    chat.say("abbas", plan)
    chat.tap("abbas", "📤")
    chat.say("boss", "yes")
    (ch,) = store.challans_for_slip(chat.db, 1)
    reader.bill = BillParse("Om Traders", "4521", "2026-10-19", [
        ParsedBillLine(l.name, l.item_key, l.qty, l.unit, 100, 100 * l.qty, l.id) for l in ch.lines])
    chat.photo("krishna", caption="bill")
    chat.tap("krishna", "✅ Record bill")
    return chat, reader, ch


# ---------------------------------------------------------------- office forwarding


def test_office_forward_is_logged_and_the_list_is_ready_to_print(chat):
    chat.say("himani", "Nicobar requirement\ncement 50 bags\nsand 3 truck", forwarded=True)
    req = store.load_requisition(chat.db, 1)
    assert req.status == "SUBMITTED" and req.site_code == "NIC" and req.source == "group"
    assert req.entered_by_phone == PHONES["himani"]
    msg = chat.last("himani")
    assert "Logged from the group" in msg.body and "N1 Cement — 50 bag" in msg.body
    assert "Consolidated list ready* — 2 items pending (Nicobar 2), 2 new from Himani" in msg.body
    assert "Consolidated list ready" in chat.last("abbas", "buttons").body  # logistics gets one line, not the list
    assert chat.wa.to(PHONES["sowmya"]) == []  # the other office person is not disturbed
    assert "Himani logged these requirements for Nicobar" in chat.texts("chandra")  # the site sees what was logged

    chat.tap("himani", "🖨 Full list")
    doc = chat.last("himani")
    assert doc.kind == "document" and "all sites, 2 items pending (A4)" in doc.body
    text = _pdf_text(doc.path)
    assert "MATERIAL REQUIREMENT LIST" in text and "Buy from (shop)" in text and "NICOBAR" in text


def test_list_for_one_site(chat):
    chat.requisition("chandra", "cement 50 bags")
    chat.requisition("siddhu", "gitti 4 brass")
    chat.say("abbas", "list diglipur")
    shown = chat.texts("abbas")
    assert "Open requirements – Diglipur* (1 items)" in shown
    doc = chat.last("abbas")
    assert doc.kind == "document" and "Diglipur" in doc.body
    text = _pdf_text(doc.path)
    assert "DIGLIPUR" in text and "NICOBAR" not in text


def test_office_bill_photo_is_sent_to_krishna(chat):
    chat.requisition("chandra", "cement 50 bags")
    chat.say("abbas", "N1 Om Traders")
    chat.tap("abbas", "📤")
    chat.say("boss", "yes")
    chat.photo("himani", caption="Om Traders bill")
    assert "go to *Krishna*" in chat.last("himani").body


# ---------------------------------------------------------------- Krishna and Tally


def test_tally_voucher_by_command_and_duplicate_warning(make_chat):
    chat, reader, ch = _bought(make_chat)
    chat.say("krishna", "later")
    assert "tally BL-0001" in chat.last("krishna").body
    chat.say("krishna", "tally BL-1 PUR/2026/77")
    assert store.bill_by_ref(chat.db, "BL-0001").tally_ref == "PUR/2026/77"
    # a second bill entered under the same voucher by mistake is pointed out
    chat.requisition("chandra", "bricks 100 nos")
    chat.say("abbas", "N3 Hira Metals")
    chat.tap("abbas", "📤")
    chat.say("boss", "yes")
    (ch2,) = store.challans_for_slip(chat.db, 2)
    reader.bill = BillParse("Hira Metals", "9", "", [ParsedBillLine("Bricks", "bricks", 100, "nos", 9, 900, ch2.lines[0].id)])
    chat.photo("krishna", caption="bill")
    chat.tap("krishna", "✅ Record bill")
    chat.say("krishna", "PUR/2026/77")
    assert "already on BL-0001" in chat.last("krishna").body


# ---------------------------------------------------------------- delivery slip


def test_delivery_slip_is_traced_issued_signed_and_verifiable(make_chat):
    chat, reader, ch = _bought(make_chat)
    chat.say("abbas", "dispatch PS-1 Nicobar MV Campbell Bay")
    draft = chat.last("abbas", "text").body
    assert "Draft delivery slip → Nicobar" in draft and "indent PS-0001-1 · Om Traders · bill BL-0001" in draft
    assert "Every item traces to an approved indent and a recorded bill" in draft
    assert chat.texts("chandra").count("Delivery slip") == 0

    chat.say("abbas", "gaadi no AN 01 F 3868")  # the vehicle number, sent on its own
    assert "🚛 AN01F3868" in chat.last("abbas", "text").body
    chat.tap("abbas", "✅ Issue slip")
    d = store.dispatch_by_number(chat.db, "DS-0001")
    assert d.vehicle_no == "AN01F3868" and d.status == "OPEN" and d.issued_at
    assert chat.bot.signer.verify(canonical(chat.bot.dispatch_payload(d)), d.signature)
    text = _pdf_text(d.pdf_path)
    assert "DELIVERY SLIP" in text and "AN01F3868" in text and "PS-0001-1" in text and "BL-0001" in text
    assert "Received by (site engineer)" in text and "Remarks (short" in text
    assert "Print two copies" in chat.last("abbas").body
    for who in ("krishna", "himani"):
        assert "Delivery slip DS-0001* → Nicobar" in chat.texts(who)

    # the site gets the slip in brief, with the PDF one tap away
    assert "Delivery slip DS-0001 → Nicobar" in chat.texts("chandra")
    chat.tap("chandra", "📄 Delivery slip")
    assert chat.last("chandra").kind == "document" and chat.last("chandra").path == d.pdf_path

    # the QR code on the paper checks it against the record
    c = TestClient(create_app(bot=chat.bot, settings=chat.bot.s, run_scheduler=False))
    url = urlparse(chat.bot.verify_url(d))
    code = parse_qs(url.query)["c"][0]
    r = c.get(url.path, params={"c": code})
    assert r.status_code == 200 and "Genuine" in r.text and "AN01F3868" in r.text
    assert c.get(url.path, params={"c": "WRONG"}).status_code == 404
    chat.db.run("UPDATE dispatch_items SET qty = 500 WHERE dispatch_id = ?", (d.id,))
    assert "FAILED" in c.get(url.path, params={"c": code}).text


def test_dispatch_before_the_bill_is_flagged(chat):
    chat.requisition("chandra", "cement 50 bags")
    chat.say("abbas", "N1 Om Traders")
    chat.tap("abbas", "📤")
    chat.say("boss", "yes")
    chat.say("abbas", "dispatch PS-1 Nicobar truck")
    assert "No shop bill recorded yet for indent PS-0001-1" in chat.last("abbas", "text").body
    chat.tap("abbas", "✅ Issue slip")
    d = store.dispatch_by_number(chat.db, "DS-0001")
    assert [f.code for f in d.items[0].flags] == ["NOT_BILLED"]
    assert "not matched to a recorded bill/indent" in chat.texts("himani")
    assert "could not be traced" in _pdf_text(d.pdf_path)


def test_discarded_draft_takes_no_number(make_chat):
    chat, _, _ = _bought(make_chat)
    chat.say("abbas", "dispatch PS-1 Nicobar truck")
    chat.tap("abbas", "🗑 Discard")
    assert chat.db.one("SELECT status, dispatch_no FROM dispatches")["status"] == "CANCELLED"
    chat.say("abbas", "dispatch PS-1 Nicobar truck")
    chat.tap("abbas", "✅ Issue slip")
    assert store.dispatch_by_number(chat.db, "DS-0001") is not None  # no gap in the series


def test_signed_slip_photo_is_read_confirmed_and_kept(make_chat):
    chat, reader, ch = _bought(make_chat)
    chat.say("abbas", "dispatch PS-1 Nicobar MV Campbell Bay")
    chat.tap("abbas", "✅ Issue slip")
    reader.signed = SignedSlipParse("DS-0001", [ReceivedLine(1, 50), ReceivedLine(2, 2, "1 truck short")], True,
                                    "Chandramohan")
    chat.photo("chandra", caption="DS-1 received")
    assert reader.slips_seen[0]["dispatch_no"] == "DS-0001"
    shown = chat.texts("chandra")
    assert "from your signed slip I read" in shown and "⚠️ 2. Sand — 2 of 3 truck _(1 truck short)_" in shown
    assert "Signed by Chandramohan" in shown
    assert store.dispatch_by_number(chat.db, "DS-0001").status == "OPEN"  # nothing recorded until he confirms
    chat.tap("chandra", "✅ Correct, record")
    d = store.dispatch_by_number(chat.db, "DS-0001")
    assert d.status == "RECEIVED" and len(d.signed_media) == 1
    assert [(i.received_qty, i.remark) for i in d.items] == [(50, ""), (2, "1 truck short")]
    for who in ("abbas", "boss", "krishna", "himani"):
        assert "Short delivery at Nicobar" in chat.texts(who), who
    assert "signed slip received" in chat.texts("abbas")
    chat.tap("abbas", "📄 Signed slip")
    assert chat.last("abbas").kind == "document" and chat.last("abbas").path == d.signed_media[0]


def test_unreadable_signed_slip_falls_back_to_buttons(make_chat):
    chat, reader, _ = _bought(make_chat)
    chat.say("abbas", "dispatch PS-1 Nicobar truck")
    chat.tap("abbas", "✅ Issue slip")
    chat.photo("chandra")  # no caption: is it the signed slip or a new list?
    assert chat.last("chandra", "buttons").buttons == [("PH_SLIP", "📦 Signed slip"), ("PH_REQ", "📋 New requirement")]
    chat.tap("chandra", "📦 Signed slip")
    assert "couldn't read the ticks" in chat.last("chandra").body  # the photo is still kept
    assert len(store.dispatch_by_number(chat.db, "DS-0001").signed_media) == 1
    chat.tap("chandra", "✅ All received")
    assert store.dispatch_by_number(chat.db, "DS-0001").status == "RECEIVED"
    assert "signed slip received" in chat.texts("abbas")


def test_signed_copy_after_tapping_received_is_compared(make_chat):
    chat, reader, _ = _bought(make_chat)
    chat.say("abbas", "dispatch PS-1 Nicobar truck")
    chat.tap("abbas", "✅ Issue slip")
    chat.tap("chandra", "✅ All received")
    reader.signed = SignedSlipParse("DS-0001", [ReceivedLine(1, 45), ReceivedLine(2, 3)], True, "")
    chat.photo("chandra", caption="signed slip")
    assert "differs from the receipt" in chat.texts("abbas") and "slip shows 45" in chat.texts("abbas")
    assert "saved with the records" in chat.last("chandra").body


# ---------------------------------------------------------------- records


def test_records_page_search_trace_and_files(make_chat):
    chat, reader, ch = _bought(make_chat)
    chat.say("abbas", "dispatch PS-1 Nicobar truck AN01F3868")
    chat.tap("abbas", "✅ Issue slip")
    reader.signed = SignedSlipParse("DS-0001", [ReceivedLine(1, 50), ReceivedLine(2, 3)], True, "")
    chat.photo("chandra", caption="DS-1 received")
    chat.tap("chandra", "✅ Correct, record")
    chat.say("krishna", "tally BL-1 P-55")

    chat.say("shivank", "find cement")
    link = chat.last("shivank")
    assert link.kind == "link" and "everything about *cement*" in link.body
    url = urlparse(link.buttons[0][0])
    k = parse_qs(url.query)["k"][0]
    c = TestClient(create_app(bot=chat.bot, settings=chat.bot.s, run_scheduler=False))

    page = c.get("/records", params={"k": k}).text
    assert "Where everything stands" in page and "Delivery slips in transit" in page and "Signed in as Shivank" in page
    for q in ("cement", "an01 f 3868", "PS-1", "ds-1", "BL-0001", "P-55", "Om Traders", "N1", "nicobar cement"):
        rows, total = records.search(chat.db, chat.bot.roster, q)
        assert total >= 1 and any(r.name == "Cement" for r in rows), q
    rows, _ = records.search(chat.db, chat.bot.roster, "cement")
    assert rows[0].status == "Received" and rows[0].dispatches == "DS-0001" and rows[0].bills == "BL-0001"
    assert records.search(chat.db, chat.bot.roster, "cement", site="DIG")[1] == 0
    assert records.search(chat.db, chat.bot.roster, "", date_from="2026-10-19")[1] == 0
    assert records.search(chat.db, chat.bot.roster, "", date_to="2026-10-18")[1] == 2

    trace = c.get("/records/trace", params={"k": k, "id": rows[0].trace_key}).text
    for step in ("1. Requisition", "2. Purchase list", "3. Approval and indent", "4. Shop bill", "5. Dispatch",
                 "6. Received at site"):
        assert step in trace, step
    assert "REQ-NIC-0001" in trace and "PS-0001-1" in trace and "P-55" in trace and "AN01F3868" in trace
    assert "Signed slip on record" in trace

    d = store.dispatch_by_number(chat.db, "DS-0001")
    r = c.get(f"/records/file/ds/{d.id}/0", params={"k": k})
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert c.get(f"/records/file/sds/{d.id}/0", params={"k": k}).status_code == 200
    assert c.get(f"/records/file/sds/{d.id}/5", params={"k": k}).status_code == 404

    # Only head-office people have a working link, and a wrong one reveals nothing.
    assert c.get("/records", params={"k": "nope"}).status_code == 404
    eng = chat.bot.links.token(PHONES["chandra"])
    assert c.get("/records", params={"k": eng}).status_code == 404
    chat.say("chandra", "records")
    assert chat.last("chandra").kind != "link"


def test_records_file_never_serves_outside_the_data_folder(make_chat, tmp_path):
    chat, _, _ = _bought(make_chat)
    outside = tmp_path.parent / "secret.txt"
    outside.write_text("x")
    chat.db.run("UPDATE slips SET pdf_path = ?", (str(outside),))
    assert records.file_path(chat.db, chat.bot.s, "slip/1/0") is None
    assert records.file_path(chat.db, chat.bot.s, "../../etc/passwd") is None


def test_status_command_shows_the_pipeline(make_chat):
    chat, _, _ = _bought(make_chat)
    chat.say("himani", "status")
    body = chat.last("himani", "text").body
    assert "Where everything stands" in body
    assert "Bills recorded, Tally voucher missing: *1*" in body and "Bought, not dispatched yet: *2*" in body


def test_help_for_each_new_role(chat):
    chat.say("himani", "help")
    assert "Kailash Material" in chat.last("himani").body and "morning list" in chat.last("himani").body
    chat.say("sowmya", "help")
    assert "morning list" not in chat.last("sowmya").body
    chat.say("krishna", "help")
    assert "Tally voucher number" in chat.last("krishna").body
    chat.say("vijay", "help")
    assert "bring the shop's bill or challan back to Krishna" in chat.last("vijay").body


def test_abbas_can_say_skip_in_english_or_hindi():
    items = [{"ref": f"N{i}", "site_code": "NIC", "name": f"Item {i}", "item_key": f"item {i}", "qty": 5, "unit": "nos"}
             for i in range(1, 5)]
    r = RuleParser().parse_slip("N1 skip\nN2 mat lo\nN3 nahi lena\nN4 Om Traders 380", items, ["Om Traders"], [], [])
    got = [(l.ref, l.action, l.vendor, l.rate) for l in r.lines]
    assert got == [("N1", "DROP", "", 0), ("N2", "DROP", "", 0), ("N3", "DROP", "", 0), ("N4", "BUY", "Om Traders", 380)]


def test_typed_dispatch_with_vehicle_and_items_but_no_list_number(make_chat):
    chat, _, ch = _bought(make_chat)
    chat.say("abbas", "dispatch Nicobar AN01F3868\ncement 50 bag")
    draft = store.draft_dispatches(chat.db, PHONES["abbas"])[-1]
    assert draft.vehicle_no == "AN01F3868"
    assert [(i.name.lower(), i.qty, i.indent_no) for i in draft.items] == [("cement", 50, ch.challan_no)]
    assert not draft.items[0].flags
