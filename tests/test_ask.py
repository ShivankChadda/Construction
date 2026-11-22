"""Abbas writes to the bot as he would to Sir. Questions that are not requirements, purchase lines or dispatches
go to the office, and the reply comes back to him. Nothing in that thread can approve a slip."""

from purchasebot import store
from purchasebot.whatsapp import FakeWhatsApp

from conftest import PHONES

# What Abbas actually sent on 22 Nov, when there were no open requirements.
ABBAS_BURST = [
    "Sir Bending wire need to be dispatched from PB, Hira metals which discussed",
    "Sir any plan of sending cement on Monday, we will load accordingly. If yes then  bending wire need to be shifted "
    "from Gurudwara line hira godown to truck.",
    "If not in Cement truck then pickup is available in Pb. We can load in pickup also.",
    "Bending wire bundle qty sir from Hira Metal ??",
    "Any Bending Wire purchase qty from Sarvana Hardware from where we took 2 bundle last time ???",
    "Please guide path forward.",
    "AI - is not able to understand",
    "I am confused",
]


def _pending_slip(chat):
    chat.requisition("chandra", "cement 50 bag")
    chat.slip("N1 Om Traders 400")
    return store.slip_by_number(chat.db, 1)


def test_abbas_questions_reach_the_office_as_one_message(make_chat):
    chat = make_chat(forward_batch_seconds=3600)
    for m in ABBAS_BURST:
        chat.say("abbas", m)
    abbas = chat.wa.to(PHONES["abbas"])
    assert len(abbas) == 1 and "Noted for Rajesh Chadda, Shivank" in abbas[0].body  # one ack while he types
    chat.bot.flush_batches()
    for who in ("boss", "shivank"):
        q = chat.last(who).body
        assert q.startswith("❓ *Abbas asks:*") and all(m.strip() in q for m in ABBAS_BURST)
    assert "Sent to Rajesh Chadda, Shivank (8 messages)" in chat.last("abbas").body
    assert "Which site" not in chat.texts("abbas")          # "need to be dispatched" is not a dispatch report
    assert not chat.db.q("SELECT 1 FROM dispatches") and not chat.db.q("SELECT 1 FROM requisitions")
    assert chat.wa.to(PHONES["krishna"]) == []              # accounts are not asked


def test_reply_on_the_question_goes_back_to_abbas_and_round_again(chat):
    chat.say("abbas", "Bending wire bundle qty sir from Hira Metal ??")
    chat.say("shivank", "Take 5 bundle. Cement goes Monday.", quote=chat.last("shivank"))
    answer = chat.last("abbas")
    assert answer.body.startswith("💬 *Shivank:* Take 5 bundle. Cement goes Monday.")
    assert "Shivank answered Abbas: Take 5 bundle" in chat.last("boss").body  # so Dad doesn't answer twice
    assert chat.last("shivank").body == "Sent to Abbas."
    chat.say("abbas", "Ok sir, pickup or truck?", quote=answer)
    assert chat.last("shivank").body.startswith("💬 *Abbas replied:*\nOk sir, pickup or truck?")
    assert chat.last("boss").body.startswith("💬 *Abbas replied:*")


def test_haan_on_the_question_never_approves_a_slip(chat):
    slip = _pending_slip(chat)
    chat.say("abbas", "Sir any plan of sending cement on Monday?")
    chat.say("boss", "haan", quote=chat.last("boss", "text"))
    assert store.slip_by_number(chat.db, 1).status == "PENDING"
    assert chat.last("abbas").body.startswith("💬 *Rajesh Chadda:* haan")
    assert slip.status == "PENDING"


def test_unquoted_haan_with_a_question_and_a_slip_open_asks_which(chat):
    _pending_slip(chat)
    chat.say("abbas", "Sir any plan of sending cement on Monday?")
    chat.say("boss", "haan")  # typed, not swiped: could be either
    assert store.slip_by_number(chat.db, 1).status == "PENDING"
    prompt = chat.last("boss", "buttons")
    assert [t for _, t in prompt.buttons] == ["💬 Answer Abbas", "🧾 Decide PS-0001"]
    chat.tap("boss", "💬 Answer Abbas")
    assert chat.last("abbas").body.startswith("💬 *Rajesh Chadda:* haan")
    assert store.slip_by_number(chat.db, 1).status == "PENDING"
    chat.tap("boss", "💬 Answer Abbas", msg=prompt)
    assert chat.last("boss").body == "Already done."


def test_unquoted_haan_can_still_decide_the_slip(chat):
    _pending_slip(chat)
    chat.say("abbas", "Sir any plan of sending cement on Monday?")
    chat.say("boss", "haan")
    chat.tap("boss", "🧾 Decide PS-0001")
    assert store.slip_by_number(chat.db, 1).status == "APPROVED"
    assert "Rajesh Chadda:" not in chat.texts("abbas")


def test_unquoted_free_text_answers_the_open_question(chat):
    _pending_slip(chat)
    chat.say("abbas", "Hira se binding wire kitna lena hai")
    chat.say("boss", "5 bundle le lo Hira se")  # not a decision on the slip, so it is the answer
    assert chat.last("abbas").body.startswith("💬 *Rajesh Chadda:* 5 bundle le lo Hira se")
    assert store.slip_by_number(chat.db, 1).status == "PENDING"
    chat.say("shivank", "random text")  # answered already: observers get help again
    assert "Namaste Shivank" in chat.last("shivank").body


def test_message_the_bot_cannot_place_gets_a_send_to_sir_button(chat):
    chat.say("abbas", "If not in Cement truck then pickup is available in Pb")
    offer = chat.last("abbas", "buttons")
    assert "no open requirements" in offer.body and [t for _, t in offer.buttons] == ["📨 Send to Sir"]
    assert chat.wa.to(PHONES["boss"]) == []
    chat.tap("abbas", "📨 Send to Sir")
    assert "If not in Cement truck" in chat.last("boss").body
    chat.tap("abbas", "📨 Send to Sir", msg=offer)
    assert chat.last("abbas").body == "Already sent."


def test_ok_sir_gets_no_reply(chat):
    chat.say("abbas", "Ok sir")
    chat.say("abbas", "thanks 👍")
    assert chat.wa.to(PHONES["abbas"]) == [] and chat.wa.to(PHONES["boss"]) == []


def test_purchase_lines_and_dispatch_reports_are_not_questions(chat):
    chat.requisition("chandra", "cement 50 bag")
    chat.say("abbas", "Sir N1 Om Traders")  # a plan, even when addressed to Sir
    assert store.slip_by_number(chat.db, 1).lines[0].vendor == "Om Traders"
    assert chat.wa.to(PHONES["boss"]) == []
    chat.say("abbas", "Car Nicobar Sector - items handed over to Prem in ship\ncement 10 bag")
    assert "Logged *DSP-0001*" in chat.texts("abbas")


def test_question_outside_24h_window_comes_back_on_the_template_button(make_chat):
    chat = make_chat(wa=FakeWhatsApp(closed_windows={PHONES["boss"]}))
    chat.say("abbas", "Sir any plan of sending cement on Monday?")
    tmpl = chat.last("boss")
    assert tmpl.kind == "template" and "Abbas has a question" in tmpl.body
    chat.press("boss", "SHOW_PENDING")
    q = [s for s in chat.wa.to(PHONES["boss"]) if s.body.startswith("❓")][-1]
    chat.say("boss", "Monday", quote=q)
    assert chat.last("abbas").body.startswith("💬 *Rajesh Chadda:* Monday")
