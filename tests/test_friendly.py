"""New people say hello and ask what the bot is before they do anything: they get a friendly answer that says who
they are set up as, never an error about materials."""

from purchasebot import store
from purchasebot.whatsapp import Incoming

from conftest import PHONES


def _intro_ok(body: str, name: str, role: str) -> None:
    assert f"Namaste {name}!" in body and "Purchase Desk" in body and f"You're set up as *{role}" in body
    assert "couldn't find any materials" not in body and "didn't find any materials" not in body


def test_engineer_greeting_with_typos_gets_the_welcome(chat):
    chat.say("chandra", "helllo!")
    _intro_ok(chat.last("chandra").body, "Chandramohan", "Site engineer — Nicobar")
    assert store.draft_requisition_id(chat.db, PHONES["chandra"], PHONES["chandra"]) is None  # nothing logged


def test_what_is_my_role_for_every_role(chat):
    for who, name, role in [("chandra", "Chandramohan", "Site engineer — Nicobar"), ("abbas", "Abbas", "Logistics head"),
                            ("boss", "Rajesh Chadda", "Approver"), ("shivank", "Shivank", "Observer"),
                            ("krishna", "Krishna", "Accounts"), ("himani", "Himani", "Office (oversees the process)"),
                            ("vijay", "Vijay", "Buyer")]:
        chat.say(who, "What is my role?")
        _intro_ok(chat.last(who).body, name, role)


def test_approver_question_about_the_bot_is_not_sent_to_logistics(chat):
    chat.requisition("chandra", "cement 50 bags")
    chat.slip("N1 Om Traders 420")
    n = len(chat.wa.to(PHONES["abbas"]))
    chat.say("boss", "how does this work?")
    _intro_ok(chat.last("boss").body, "Rajesh Chadda", "Approver")
    assert len(chat.wa.to(PHONES["abbas"])) == n
    assert store.load_slip(chat.db, 1).status == "PENDING"


def test_hindi_and_polite_greetings(chat):
    for text in ("Good morning sir", "Namaste ji 🙏", "mujhe kya karna hai?", "aap kaun ho"):
        chat.say("siddhu", text)
        _intro_ok(chat.last("siddhu").body, "Siddhu", "Site engineer — Diglipur")


def test_greeting_with_a_requirement_is_still_a_requirement(chat):
    chat.say("chandra", "hello cement 50 bag")
    assert "Is this list correct?" in chat.last("chandra").body and "Namaste" not in chat.texts("chandra")
    assert store.draft_requisition_id(chat.db, PHONES["chandra"], PHONES["chandra"]) is not None


def test_engineer_question_gets_help_not_an_error(chat):
    chat.say("chandra", "kya kal gaadi jayegi?")
    body = chat.last("chandra").body
    assert "I can't answer that one" in body and "You're set up as" in body


def test_engineer_chatter_gets_a_gentle_example(chat):
    chat.say("chandra", "theek hai bhai dekhte hain")
    body = chat.last("chandra").body
    assert "didn't find any materials" in body and "_Cement 50 bag_" in body and "Send *hi*" in body
    assert "Not understood" not in body


def test_unknown_number_is_told_who_to_ask(chat):
    chat.bot.handle(Incoming(wamid="w-unknown", phone="919999999999", kind="text", text="hello"))
    body = chat.wa.last("919999999999").body
    assert "*Purchase Desk* of Test Constructions" in body and "ask Himani" in body


def test_approver_ok_still_approves(chat):
    chat.requisition("chandra", "cement 50 bags")
    chat.slip("N1 Om Traders 420")
    chat.say("boss", "ok")
    assert store.load_slip(chat.db, 1).status == "APPROVED"
