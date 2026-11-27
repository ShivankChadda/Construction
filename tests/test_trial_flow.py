"""The workflow as Dad, Abbas and Krishna run it: group posts → "update" → purchase slip → approval (with a note)
→ indents printed by accounts → shop bill or challan uploaded by accounts → delivery slip → bill vs delivery check.
Plus the live watcher who sees every message."""

import fitz  # pymupdf

from purchasebot import clock, store
from purchasebot.recon import check_slip
from purchasebot.signing import canonical

from conftest import PHONES, TRIAL_ROSTER


def _pdf_text(path) -> str:
    with fitz.open(path) as doc:
        return "\n".join(page.get_text() for page in doc)


def _at(h, m=0):
    base = clock.now().replace(hour=h, minute=m)
    clock.freeze(base)


def test_update_makes_one_requisition_slip_per_site(chat):
    _at(9)
    chat.say("abbas", "Nicobar requirement\ncement 50 bag\nsand 3 truck", forwarded=True)
    _at(9, 30)
    chat.say("abbas", "Kamorta requirement\nbinding wire 25 kg", forwarded=True)
    _at(9, 35)
    chat.say("abbas", "Diglipur requirement\nwelding goggles 10 nos", forwarded=True)
    _at(11)
    chat.say("abbas", "Nicobar requirement\ncement 20 bag\nbricks 2000 nos", forwarded=True)
    assert "Send *update* to make one slip per site" in chat.last("abbas").body
    assert chat.db.one("SELECT COUNT(*) AS n FROM requisitions WHERE status = 'SUBMITTED'")["n"] == 4

    chat.say("abbas", "update")
    reqs = chat.db.q("SELECT req_no, status, merged_into FROM requisitions ORDER BY id")
    assert [(r["req_no"], r["status"]) for r in reqs] == [
        ("REQ-NIC-0001", "SUBMITTED"), ("REQ-KAM-0001", "SUBMITTED"), ("REQ-DIG-0001", "SUBMITTED"),
        ("REQ-NIC-0002", "MERGED")]
    nic = store.load_requisition(chat.db, 1)
    assert [i.ref for i in nic.items] == ["N1", "N2", "N3", "N4"]  # refs unchanged
    assert [i.asked_in for i in nic.items] == ["REQ-NIC-0001"] * 2 + ["REQ-NIC-0002"] * 2
    sent = [s for s in chat.wa.to(PHONES["abbas"])][-4:]
    assert [s.kind for s in sent] == ["text", "document", "document", "document"]
    body = sent[0].body
    assert "4 messages → 3 slips" in body
    assert "📍 *NICOBAR* — REQ-NIC-0001" in body and "2 messages" in body
    assert "N3* Cement — 20 bag" in body and "Asked before as N1 50 bag at 9:00 AM. Repeat or extra? If repeat: remove N3" in body  # flagged, not added up
    assert [s.body.split(" · ")[0] for s in sent[1:]] == ["REQ-NIC-0001", "REQ-KAM-0001", "REQ-DIG-0001"]
    # the 11:00 items keep their own time: they are not made to look older
    assert {i["ref"]: i["submitted_at"][11:16] for i in store.open_items(chat.db) if i["site_code"] == "NIC"} == {
        "N1": "09:00", "N2": "09:00", "N3": "11:00", "N4": "11:00"}

    chat.say("abbas", "update")
    assert "Already one slip per site" in chat.wa.to(PHONES["abbas"])[-4].body


def test_anyone_in_the_office_can_ask_for_the_update(chat):
    chat.say("abbas", "Nicobar - cement 50 bag", forwarded=True)
    chat.say("abbas", "Nicobar - sand 3 truck", forwarded=True)
    chat.say("boss", "update")
    assert "2 messages → 1 slip" in chat.texts("boss")
    assert "Rajesh Chadda asked for an update" in chat.texts("abbas")
    assert store.pending_slips(chat.db) == []  # "update" is never read as an approval or a question


def test_items_already_on_a_slip_are_not_merged(chat):
    chat.say("abbas", "Nicobar - cement 50 bag", forwarded=True)
    chat.slip("N1 Om Traders")
    chat.say("abbas", "Nicobar - sand 3 truck", forwarded=True)
    chat.say("abbas", "Nicobar - bricks 2000 nos", forwarded=True)
    chat.say("abbas", "update")
    rows = chat.db.q("SELECT req_no, status FROM requisitions ORDER BY id")
    assert [(r["req_no"], r["status"]) for r in rows] == [
        ("REQ-NIC-0001", "SUBMITTED"), ("REQ-NIC-0002", "SUBMITTED"), ("REQ-NIC-0003", "MERGED")]



# ---------------------------------------------------------------- the whole trial, start to finish


def _docs(chat, who):
    return [s for s in chat.wa.to(PHONES[who]) if s.kind == "document"]


def test_the_whole_trial_with_five_people(make_chat):
    chat = make_chat(roster=TRIAL_ROSTER)
    # 1. Vijay (all three sites) posts in the group; Abbas forwards each post as it comes
    _at(9)
    chat.say("abbas", "Nicobar requirement\ncement 50 bag\nsand 3 truck", forwarded=True)
    assert "logged these requirements for Nicobar" in chat.texts("vijay")
    _at(9, 30)
    chat.say("abbas", "Kamorta requirement\nbinding wire 25 kg", forwarded=True)
    _at(9, 35)
    chat.say("abbas", "Diglipur requirement\nwelding goggles 10 nos", forwarded=True)
    _at(11)
    chat.say("abbas", "Nicobar requirement\nbricks 2000 nos", forwarded=True)

    # 2. update: four messages, three slips
    chat.say("abbas", "update")
    assert "4 messages → 3 slips" in chat.texts("abbas")

    # 3. Abbas says the shops; the purchase slip goes to Dad
    chat.slip("N1 N3 Om Traders\nN2 Hira Metals\nK1 Hira Metals\nD1 Om Traders")
    slip = store.slip_by_number(chat.db, 1)
    assert slip.status == "PENDING" and len(slip.lines) == 5

    # 4. Dad approves with a note: one tap to confirm it
    chat.say("boss", "haan, cement ka rate check karna")
    confirm = chat.last("boss", "buttons")
    assert "with this note" in confirm.body and [t for _, t in confirm.buttons] == ["✅ Approve + note", "💬 Only ask"]
    assert store.slip_by_number(chat.db, 1).status == "PENDING"
    chat.tap("boss", "✅ Approve + note")
    slip = store.slip_by_number(chat.db, 1)
    assert slip.status == "APPROVED" and slip.decision_remark == "haan, cement ka rate check karna"
    indents = store.challans_for_slip(chat.db, slip.id)
    assert [(c.challan_no, c.vendor) for c in indents] == [("IND-0001-1", "Om Traders"), ("IND-0001-2", "Hira Metals")]
    assert "Note from Rajesh Chadda" in chat.texts("abbas") and "cement ka rate check karna" in chat.texts("abbas")
    assert "Indents (one per shop) have gone to Abbas, and to Krishna to print." in chat.texts("boss")
    assert chat.bot.signer.verify(canonical(chat.bot.challan_payload(indents[0])), indents[0].signature)

    # 5. Krishna gets one print file with both indents, prints, taps Printed; Abbas is told
    pdf = _docs(chat, "krishna")[-1]
    assert pdf.path.endswith("IND-0001_print.pdf") and "Print and hand to Abbas" in pdf.body
    text = _pdf_text(pdf.path)
    assert text.count("PURCHASE INDENT") == 2 and "NOTE FROM RAJESH CHADDA" in text
    chat.tap("krishna", "🖨 Printed")
    assert "Krishna has printed the indents for *PS-0001*" in chat.last("abbas").body
    assert store.challan_by_number(chat.db, "IND-0001-1").printed_at
    chat.tap("krishna", "🖨 Printed")
    assert "Already marked printed by Krishna" in chat.last("krishna").body

    # 6. Om Traders gives a delivery challan first (no rates); Krishna uploads it
    _at(15)
    chat.say("krishna", "Challan 77\nCement 50 bag\nBricks 2000 nos\nWelding goggles 10 nos")
    shown = chat.last("krishna", "text").body
    assert "Shop challan BL-0001" in shown and "Against indent *IND-0001-1*" in shown and "×" not in shown
    chat.tap("krishna", "✅ Record challan")
    assert "Shop challan BL-0001" in chat.texts("abbas") and "Shop challan BL-0001" in chat.texts("boss")
    assert store.challan_by_number(chat.db, "IND-0001-1").status == "OPEN"  # still waiting for the bill
    # the same challan again (Abbas also sent it from the shop): refused
    chat.say("abbas", "Challan 77\nCement 50 bag\nBricks 2000 nos\nWelding goggles 10 nos")
    assert "already recorded as *BL-0001* by Krishna" in chat.last("abbas").body

    # Hira Metals bills at once
    chat.say("krishna", "Bill 9001\nSand 3 truck 9500\nBinding wire 25 kg 95")
    chat.tap("krishna", "✅ Record bill")
    assert store.challan_by_number(chat.db, "IND-0001-2").status == "BILLED"

    # 7. Abbas sends the delivery slips: how each item goes
    _at(17)
    chat.say("abbas", "dispatch\nN1 N2 N3 MV Campbell Bay\nK1 by Anand bus\nD1 MV Swaraj Dweep")
    summary = chat.last("abbas", "text").body
    assert "DSP-0001* → Nicobar via MV Campbell Bay" in summary and "DSP-0002* → Kamorta via Anand bus" in summary
    for who in ("boss", "krishna", "vijay"):
        assert any(d.body.startswith("DSP-0001 delivery slip") for d in _docs(chat, who)), who
    assert "DELIVERY SLIP" in _pdf_text(store.load_dispatch(chat.db, 1).pdf_path)
    # papers and delivery slips are in: the comparison goes out by itself, one per shop, with what's still to come
    got = sorted(s.body for s in chat.wa.to(PHONES["krishna"]) if "bill vs delivery" in s.body)
    assert [b.splitlines()[0] for b in got] == ["🔎 *IND-0001-1 Om Traders — bill vs delivery* (PS-0001)",
                                                "🔎 *IND-0001-2 Hira Metals — bill vs delivery* (PS-0001)"]
    assert "✅ 3 match" in got[0] and "Still to come: site confirmation for 3 · shop's bill with rates for 3." in got[0]
    assert "Still to come: site confirmation for 2." in got[1]
    assert chat.texts("boss").count("bill vs delivery") == 2

    # 8. Vijay confirms Nicobar in full, Kamorta short, Diglipur in full
    _at(17, 30)
    chat.tap("vijay", "✅ All received", msg=[s for s in chat.wa.to(PHONES["vijay"]) if s.kind == "buttons"
                                              and "DSP-0001" in s.body][-1])
    chat.tap("vijay", "⚠️ Short", msg=[s for s in chat.wa.to(PHONES["vijay"]) if s.kind == "buttons"
                                       and "DSP-0002" in s.body][-1])
    chat.say("vijay", "1-20")
    assert "Short delivery at Kamorta" in chat.texts("krishna")  # accounts hears of shortages too
    chat.tap("vijay", "✅ All received", msg=[s for s in chat.wa.to(PHONES["vijay"]) if s.kind == "buttons"
                                              and "DSP-0003" in s.body][-1])
    hira = [s.body for s in chat.wa.to(PHONES["boss"]) if s.body.startswith("🔎 *IND-0001-2")][-1]
    assert "Site received 20 of 25 kg" in hira and "⚠️ 1 to check" in hira
    checks = {c.line.ref: c for c in check_slip(chat.db, store.slip_by_number(chat.db, 1))}
    assert checks["K1"].status == "ISSUE" and checks["N2"].status == "OK"
    chat.say("krishna", "match PS-1")
    assert "PS-0001 — bill vs delivery" in chat.last("krishna").body
    # Om Traders' bill with rates arrives at the end of the month: matched to the same indent, checked once more
    n = chat.texts("boss").count("bill vs delivery")
    assert n == 4  # each shop: once sent, once received
    chat.say("krishna", "Bill 4521\nCement 50 bag 410\nBricks 2000 nos 9\nWelding goggles 10 nos 120")
    assert "Against indent *IND-0001-1*" in chat.last("krishna", "text").body
    assert "Billed" not in chat.last("krishna", "text").body  # no "more than approved": the challan isn't counted twice
    chat.tap("krishna", "✅ Record bill")
    assert store.challan_by_number(chat.db, "IND-0001-1").status == "BILLED"
    assert chat.texts("boss").count("bill vs delivery") == n + 1
    final = chat.last("boss", "text").body
    assert final.startswith("🔎 *IND-0001-1 Om Traders") and "billed 50 × ₹410 (challan BL-0001, bill BL-0003)" in final
    assert "✔ Everything approved was billed, sent and received." in final


def test_vijay_covers_three_sites_when_writing_directly(make_chat):
    chat = make_chat(roster=TRIAL_ROSTER)
    chat.say("vijay", "cement 50 bag")
    assert [t for _, t in chat.last("vijay", "buttons").buttons] == ["Nicobar", "Kamorta", "Diglipur"]
    chat.tap("vijay", "Kamorta")
    chat.tap("vijay", "✅ Confirm")
    assert store.load_requisition(chat.db, 1).site_code == "KAM"
    chat.say("vijay", "Diglipur: sand 3 truck")
    chat.tap("vijay", "✅ Confirm")
    assert store.load_requisition(chat.db, 2).site_code == "DIG"


def test_shivank_sees_every_message_live(make_chat):
    chat = make_chat(roster=TRIAL_ROSTER)
    chat.say("abbas", "Nicobar requirement\ncement 50 bag", forwarded=True)
    live = chat.last("shivank", "text").body
    assert live.startswith("👁 *Live*")
    assert "▶ *Abbas* → bot\n↪ _forwarded from the group:_ Nicobar requirement" in live
    assert "◀ bot → *Abbas*\n📥 *Logged from the group*" in live and "◀ bot → *Vijay*" in live
    chat.slip("N1 Om Traders")
    live = "\n".join(s.body for s in chat.wa.to(PHONES["shivank"])[-4:])
    assert "👆 tapped [📤 Send for approval]" in live and "◀ bot → *Rajesh Chadda*" in live
    assert any(s.kind == "document" and s.body.startswith("👁 bot → Rajesh Chadda") for s in chat.wa.to(PHONES["shivank"]))
    # his own chat with the bot is not copied back to him
    n = len(chat.wa.to(PHONES["shivank"]))
    chat.say("shivank", "report")
    assert len(chat.wa.to(PHONES["shivank"])) == n + 1


def test_live_watch_pauses_politely_outside_24h(make_chat):
    from purchasebot.whatsapp import FakeWhatsApp

    wa = FakeWhatsApp(closed_windows={PHONES["shivank"]})
    chat = make_chat(roster=TRIAL_ROSTER, wa=wa)
    chat.say("abbas", "Nicobar - cement 50 bag", forwarded=True)
    chat.say("abbas", "Nicobar - sand 3 truck", forwarded=True)
    templates = [s for s in wa.to(PHONES["shivank"]) if s.kind == "template"]
    assert len(templates) == 1 and "Live watch is paused" in templates[0].body


def test_approval_note_can_be_sent_as_a_question_instead(chat):
    chat.requisition("chandra", "cement 50 bags")
    chat.slip("N1 Om Traders")
    chat.say("boss", "ok but check the rate first")
    chat.tap("boss", "💬 Only ask")
    assert store.slip_by_number(chat.db, 1).status == "PENDING"
    assert "asks about PS-0001" in chat.last("abbas").body


def test_delivery_slip_refuses_items_not_approved(chat):
    chat.requisition("chandra", "cement 50 bags\nsand 3 truck")
    chat.slip("N1 Om Traders")
    chat.say("boss", "yes")
    chat.say("abbas", "dispatch N1 N2 MV Campbell Bay")
    msg = chat.last("abbas", "text").body
    assert "DSP-0001* → Nicobar via MV Campbell Bay: N1 Cement" in msg and "N2 is not on an approved slip" in msg
    chat.say("abbas", "dispatch N1 Anand bus")
    assert "N1 Cement was already sent on DSP-0001" in chat.last("abbas").body


def test_sent_without_a_bill_is_flagged(chat):
    chat.requisition("chandra", "cement 50 bags")
    chat.slip("N1 Om Traders")
    chat.say("boss", "yes")
    chat.say("abbas", "dispatch N1 MV Campbell Bay")
    assert "bill vs delivery" not in chat.texts("boss")  # not complete: nothing billed yet
    chat.say("abbas", "match PS-1")
    assert "Sent 50 bag with no shop bill or challan recorded" in chat.last("abbas").body


def test_a_burst_of_forwards_reaches_the_watcher_as_one_copy(make_chat):
    chat = make_chat(roster=TRIAL_ROSTER, forward_batch_seconds=3600)
    for site in ("Nicobar", "Kamorta", "Diglipur"):
        chat.say("abbas", f"{site} requirement\ncement 50 bag", forwarded=True)
    assert chat.wa.to(PHONES["shivank"]) == []  # still forwarding
    chat.bot.flush_batches()
    texts = [s for s in chat.wa.to(PHONES["shivank"]) if s.kind == "text"]
    assert len(texts) == 1
    assert texts[0].body.count("▶ *Abbas* → bot") == 3 and "Logged from the group" in texts[0].body


def test_an_old_confirm_button_does_not_act_on_another_slip(chat):
    chat.requisition("chandra", "cement 50 bags")
    chat.slip("N1 Om Traders")
    chat.say("boss", "haan, cement ka rate check karna", quote=chat.last("boss", "buttons"))
    old = chat.last("boss", "buttons")
    chat.requisition("chandra", "sand 3 truck")
    chat.slip("N2 Hira Metals")
    chat.say("boss", "haan, sand aaj hi bhejna PS-2")
    chat.tap("boss", "✅ Approve + note", msg=old)  # the PS-1 button, while PS-2's question is waiting
    assert "expired" in chat.last("boss").body
    assert [store.slip_by_number(chat.db, n).status for n in (1, 2)] == ["PENDING", "PENDING"]
    chat.tap("boss", "✅ Approve + note")
    assert store.slip_by_number(chat.db, 2).decision_remark == "haan, sand aaj hi bhejna"


def test_shop_names_ending_in_rs_are_not_cut(chat):
    """'Om Traders' / 'Sagar Hardware Stores': the trailing 'rs' is not read as Rs. (rupees)."""
    chat.requisition("chandra", "cement 50 bags\nsand 3 truck")
    chat.say("abbas", "N1 Sagar Hardware Stores\nN2 Om Traders rs 420")
    slip = store.slip_by_number(chat.db, 1)
    assert [(l.vendor, l.rate) for l in slip.lines] == [("Sagar Hardware Stores", 0), ("Om Traders", 420)]
