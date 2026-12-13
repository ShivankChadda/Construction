"""Two buying companies: every purchase line is for one of them, each indent is for one shop and one company, and
the shop's bill must be made out to that company (its GST credit depends on it)."""

import fitz  # pymupdf
import pytest

from purchasebot import records, render, store
from purchasebot.llm import BillParse, ParsedBillLine, RuleParser
from purchasebot.roster import roster_from_dict

from conftest import PHONES, ROSTER

KEC_GSTIN = "35AAAAA1111A1Z1"
KC_GSTIN = "35BBBBB2222B1Z2"

TWO = {
    **ROSTER,
    "company": {"name": "Kailash Engineering Company", "address": "Port Blair", "gstin": KEC_GSTIN},
    "companies": [{"name": "Kailash Construction", "address": "Port Blair", "gstin": KC_GSTIN}],
    "sites": [{**s, "company": "KC"} if s["code"] == "DIG" else s for s in ROSTER["sites"]],
    "vendors": ROSTER["vendors"] + [{"name": "Andaman Construction Stores"}],
}


def _pdf_text(path) -> str:
    with fitz.open(path) as doc:
        return "\n".join(page.get_text() for page in doc)


class Reader(RuleParser):
    def __init__(self):
        self.bill: BillParse | None = None

    def parse_bill(self, text, images, challan_lines):
        return self.bill


def _two(make_chat, parser=None):
    chat = make_chat(parser=parser, roster=TWO)
    chat.requisition("chandra", "cement 50 bags\nsand 3 truck")
    chat.requisition("siddhu", "gitti 4 brass")
    return chat


def _companies(chat, slip_id=1):
    return {l.ref: l.company for l in store.load_slip(chat.db, slip_id).lines}


def _bill(ch, buyer="", gstin=""):
    return BillParse("Om Traders", "4521", "2026-10-19",
                     [ParsedBillLine(l.name, l.item_key, l.qty, l.unit, 100, 100 * l.qty, l.id) for l in ch.lines],
                     buyer=buyer, buyer_gstin=gstin)


# ---------------------------------------------------------------- roster


def test_companies_get_codes_and_the_ways_people_say_them():
    r = roster_from_dict(TWO)
    assert r.multi_company and [c.code for c in r.companies] == ["KEC", "KC"]
    shops = [v.name for v in r.vendors]
    for said, code in [("Kailash Construction", "KC"), ("company KC", "KC"), ("sab KC ke liye", "KC"),
                       ("engg ke liye", "KEC"), ("Kailash Engineering", "KEC"), ("for KEC", "KEC")]:
        assert r.company_only(said, shops).code == code, said
    assert r.company_only("Andaman Construction Stores", shops) is None  # a shop's name is not the company
    assert r.company_only("KC and KEC", shops) is None
    assert r.company_of("").code == "KEC" and r.company_of("KC").gstin == KC_GSTIN
    assert all(len(c.label) <= 20 for c in r.companies)  # WhatsApp button titles


def test_roster_rejects_a_site_with_an_unknown_company():
    bad = {**TWO, "sites": [{**TWO["sites"][0], "company": "XYZ"}]}
    with pytest.raises(ValueError):
        roster_from_dict(bad)


def test_roster_rejects_two_companies_with_one_code():
    bad = {**TWO, "companies": [{"name": "Kailash Construction", "code": "KEC"}]}
    with pytest.raises(ValueError):
        roster_from_dict(bad)


# ---------------------------------------------------------------- the draft


def test_draft_asks_which_company_before_it_can_be_sent(make_chat):
    chat = _two(make_chat)
    chat.say("abbas", "N1 N2 Om Traders 380\nD1 Om Traders")
    msg = chat.last("abbas", "buttons")
    assert "Which company is this for?" in msg.body
    titles = [t for _, t in msg.buttons]
    assert titles == ["Kailash Engineering", "Kailash Construction", "🗑 Discard"]  # no Send yet
    assert "Company not chosen" in chat.texts("abbas")

    chat.press("abbas", "SL_SEND:1")  # an old Send button cannot skip the choice
    assert "Choose the company first" in chat.texts("abbas")
    assert store.load_slip(chat.db, 1).status == "DRAFT"

    chat.tap("abbas", "Kailash Construction")
    assert set(_companies(chat).values()) == {"KC"}
    assert "📤 Send for approval" in [t for _, t in chat.last("abbas", "buttons").buttons]


def test_naming_the_company_in_the_plan_sets_it(make_chat):
    chat = _two(make_chat)
    chat.say("abbas", "Kailash Construction ke liye:\nN1 N2 Om Traders 380\nD1 Hira Metals")
    assert set(_companies(chat).values()) == {"KC"}
    assert "Which company" not in chat.last("abbas", "buttons").body


def test_a_message_that_only_names_the_company_sets_the_whole_draft(make_chat):
    chat = _two(make_chat)
    chat.say("abbas", "N1 N2 Om Traders\nD1 Om Traders")
    chat.say("abbas", "sab KEC ke liye")
    assert set(_companies(chat).values()) == {"KEC"}
    assert "set to Kailash Engineering" in chat.texts("abbas")


def test_voice_message_with_the_company(make_chat):
    chat = _two(make_chat)
    chat.voice("abbas", "N1 N2 Om Traders 380 sab Kailash Construction ke liye")
    assert _companies(chat) == {"N1": "KC", "N2": "KC"}


def test_one_shop_two_companies_gives_two_indents_each_billed_to_its_company(make_chat):
    chat = _two(make_chat)
    chat.say("abbas", "N1 N2 Om Traders 380\nD1 Om Traders")
    chat.say("abbas", "N1 N2 KEC\nD1 KC")
    assert _companies(chat) == {"N1": "KEC", "N2": "KEC", "D1": "KC"}
    draft = chat.texts("abbas")
    assert "1 shop, 2 indents (one per shop per company)" in draft
    assert "*By company:* Kailash Engineering (2) · Kailash Construction (1)" in draft

    chat.tap("abbas", "📤")
    chat.say("boss", "yes")
    kec, kc = store.challans_for_slip(chat.db, 1)
    assert (kec.vendor, kec.company, len(kec.lines)) == ("Om Traders", "KEC", 2)
    assert (kc.vendor, kc.company, [l.name for l in kc.lines]) == ("Om Traders", "KC", ["Gitti"])
    assert "(one per shop per company)" in chat.texts("abbas")

    text = _pdf_text(kc.pdf_path)
    assert "BILL TO - MAKE YOUR BILL OUT TO" in text and "Kailash Construction" in text and KC_GSTIN in text
    assert "Kailash Engineering" not in text and KEC_GSTIN not in text
    assert f"Make the bill out to Kailash\nConstruction (GSTIN {KC_GSTIN})" in text or \
        f"Make the bill out to Kailash Construction (GSTIN {KC_GSTIN})" in text
    assert KEC_GSTIN in _pdf_text(kec.pdf_path)


def test_buying_for_the_other_company_of_a_site_is_flagged(make_chat):
    chat = _two(make_chat)
    chat.say("abbas", "D1 Om Traders KEC")
    (line,) = store.load_slip(chat.db, 1).lines
    assert line.company == "KEC"
    assert any(f.code == "OTHER_COMPANY" and "Kailash Construction" in f.text for f in line.flags)


def test_a_shop_name_with_construction_in_it_is_not_the_company(make_chat):
    chat = _two(make_chat)
    chat.say("abbas", "N1 Andaman Construction Stores")
    (line,) = store.load_slip(chat.db, 1).lines
    assert line.vendor == "Andaman Construction Stores" and line.company == ""


def test_approval_waits_for_a_company_on_every_line(make_chat):
    """A list sent before the second company was added has lines with no company: it cannot become an indent."""
    chat = _two(make_chat)
    chat.say("abbas", "N1 N2 Om Traders KEC")
    chat.tap("abbas", "📤")
    chat.db.run("UPDATE slip_lines SET company = '' WHERE slip_id = 1")
    chat.say("boss", "yes")
    assert store.challans_for_slip(chat.db, 1) == []
    assert "Nothing approved" in chat.last("boss").body
    assert "edit PS-0001" in chat.texts("abbas")


# ---------------------------------------------------------------- bills and Tally


def _approved(make_chat):
    reader = Reader()
    chat = _two(make_chat, parser=reader)
    chat.say("abbas", "N1 N2 Om Traders KEC\nD1 Om Traders KC")
    chat.tap("abbas", "📤")
    chat.say("boss", "yes")
    return chat, reader, store.challans_for_slip(chat.db, 1)


def test_bill_made_out_to_the_wrong_company_is_flagged(make_chat):
    chat, reader, (kec, kc) = _approved(make_chat)
    reader.bill = _bill(kc, buyer="Kailash Engineering Company", gstin=KEC_GSTIN)
    chat.photo("krishna", caption="bill PS-0001-2")
    body = chat.texts("krishna")
    assert "Bill is made out to Kailash Engineering Company" in body
    assert f"PS-0001-2 is for Kailash Construction (GSTIN {KC_GSTIN})" in body


def test_bill_to_the_right_company_names_it_for_tally(make_chat):
    chat, reader, (kec, kc) = _approved(make_chat)
    reader.bill = _bill(kc, buyer="M/s Kailash Construction", gstin=KC_GSTIN)
    chat.photo("krishna", caption="bill")  # same shop, two indents: the buyer on the bill picks the indent
    body = chat.texts("krishna")
    assert "Bill is made out to" not in body
    assert "PS-0001-2" in body and "PS-0001-1" not in body
    chat.tap("krishna", "✅ Record bill")
    bill = store.bill_by_ref(chat.db, "BL-0001")
    assert bill.company == "KC" and bill.buyer_gstin == KC_GSTIN
    assert "Tally under *Kailash Construction*" in chat.texts("krishna")


# ---------------------------------------------------------------- records, Sheets, help


def test_records_filter_by_company(make_chat):
    chat, _, _ = _approved(make_chat)
    roster = chat.bot.roster
    kc_rows, n = records.search(chat.db, roster, company="KC")
    assert n == 1 and kc_rows[0].company == "KC"
    assert records.search(chat.db, roster, company="KEC")[1] == 2
    assert records.search(chat.db, roster, q="kailash construction")[1] >= 1
    html = records.dashboard_html(chat.db, roster, roster.person(PHONES["shivank"]), "t")
    assert "<select name=company>" in html and "Kailash Engineering Company / Kailash Construction" in html
    assert html.count("<tr>") == 4  # header + 3 lines
    kc_only = records.dashboard_html(chat.db, roster, roster.person(PHONES["shivank"]), "t", company="KC")
    assert kc_only.count("<tr>") == 2 and "<option value='KC' selected>" in kc_only


def test_sheets_mirror_has_the_company(make_chat):
    from purchasebot.google_sync import TABS, process_queue
    from test_integrations import FakeSync

    chat, reader, (kec, kc) = _approved(make_chat)
    reader.bill = _bill(kc, buyer="Kailash Construction", gstin=KC_GSTIN)
    chat.photo("krishna", caption="bill PS-0001-2")
    chat.tap("krishna", "✅ Record bill")
    sync = FakeSync()
    process_queue(chat.db, sync, chat.bot.roster)
    col = TABS["Purchase Register"].index("Company")
    reg = {r[0]: r[col] for t, rs in sync.upserts if t == "Purchase Register" for r in rs}
    assert set(reg.values()) == {"Kailash Engineering Company", "Kailash Construction"}
    bcols = TABS["Bills"]
    bills = [r for t, rs in sync.upserts if t == "Bills" for r in rs]
    assert bills and bills[-1][bcols.index("Company")] == "Kailash Construction"
    assert bills[-1][bcols.index("Made Out To")].startswith("Kailash Construction")


def test_help_tells_abbas_to_say_the_company():
    r = roster_from_dict(TWO)
    text = render.help_text(r.by_role("logistics")[0], r)
    assert "Always say the *company*" in text and "KC = Kailash Construction" in text


# ---------------------------------------------------------------- one company: nothing changes


def test_with_one_company_lines_take_it_without_asking(chat):
    chat.requisition("chandra", "cement 50 bags")
    chat.say("abbas", "N1 Om Traders")
    assert "Which company" not in chat.texts("abbas") and "By company" not in chat.texts("abbas")
    assert _companies(chat) == {"N1": chat.bot.roster.company.code}
    chat.tap("abbas", "📤")
    chat.say("boss", "yes")
    (ch,) = store.challans_for_slip(chat.db, 1)
    assert "Test Constructions" in _pdf_text(ch.pdf_path)
    help_text = render.help_text(chat.bot.roster.by_role("logistics")[0], chat.bot.roster)
    assert "Always say the *company*" not in help_text


def test_purchases_from_before_the_second_company_count_as_the_main_one(make_chat):
    """Lists approved while there was one company have no company stored: they were all for the main one."""
    chat = _two(make_chat)
    chat.say("abbas", "N1 N2 Om Traders KEC")
    chat.tap("abbas", "📤")
    chat.say("boss", "yes")
    chat.db.run("UPDATE slip_lines SET company = ''")
    chat.db.run("UPDATE challans SET company = ''")
    roster = chat.bot.roster
    rows, n = records.search(chat.db, roster, company="KEC")
    assert n == 2 and {r.company for r in rows} == {"KEC"}
    assert records.search(chat.db, roster, company="KC")[1] == 0
    (ch,) = store.challans_for_slip(chat.db, 1)
    assert roster.company_of(ch.company).name == "Kailash Engineering Company"
