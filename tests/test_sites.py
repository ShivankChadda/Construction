"""A fourth site (Campbell Bay): one-tap site choice past WhatsApp's 3-button limit, and site names
that overlap ("Great Nicobar" / "Nicobar") or double as ship names ("MV Campbell Bay")."""

import pytest

import conftest
from conftest import ROSTER, Chat, ScriptedSpeech, make_settings
from purchasebot import store
from purchasebot.db import DB
from purchasebot.llm import RuleParser
from purchasebot.roster import roster_from_dict
from purchasebot.signing import Signer
from purchasebot.whatsapp import FakeWhatsApp
from purchasebot.workflow import Bot

FOUR_SITES = {
    **ROSTER,
    "sites": [{"code": "NIC", "name": "Nicobar", "letter": "N", "aliases": ["car nicobar", "c/n"]}]
    + ROSTER["sites"][1:]
    + [{"code": "CBY", "name": "Campbell Bay", "letter": "C", "aliases": ["campbell", "great nicobar"]}],
    "people": ROSTER["people"] + [
        {"name": "Campbell Bay Engineer", "phone": "9000000009", "role": "engineer", "site": "CBY"},
    ],
}


@pytest.fixture
def roster():
    return roster_from_dict(FOUR_SITES)


@pytest.fixture
def chat4(tmp_path, roster, monkeypatch):
    monkeypatch.setitem(conftest.PHONES, "cby", "919000000009")
    settings = make_settings(tmp_path)
    wa = FakeWhatsApp()
    bot = Bot(settings, DB(settings.database_path), roster, wa, RuleParser(), ScriptedSpeech(),
              Signer(settings.signing_key), None)
    return Chat(bot, wa)


@pytest.mark.parametrize("text, code", [
    ("Campbell Bay site requirements --\n1). Cement 30 bag", "CBY"),
    ("Great Nicobar - binding wire 25 kg", "CBY"),              # not also "Nicobar"
    ("Car Nicobar Sector - items loaded in MV Campbell Bay", "NIC"),  # the ship, not the site
    ("Car Nicobar Sector - handed over in M.V. Campbell Bay", "NIC"),
    ("Campbell Bay - cement loaded in MV Swaraj Dweep", "CBY"),
    ("Nicobar and Campbell Bay both need cement", None),        # two sites: ask
    ("loaded in MV Campbell Bay", None),                         # only a ship: ask
])
def test_site_in_text(roster, text, code):
    site = roster.find_site_in_text(text)
    assert (site.code if site else None) == code


def test_site_at_start_of_a_command(roster):
    assert roster.site_at_start("Campbell Bay MV Swaraj Dweep".split()) == (roster.site("CBY"), 2)
    assert roster.site_at_start("Car Nicobar MV Campbell Bay".split()) == (roster.site("NIC"), 2)
    assert roster.site_at_start("Nicobar MV Campbell Bay".split()) == (roster.site("NIC"), 1)
    assert roster.site_at_start("Anand Bus".split()) == (None, 0)
    assert roster.find_site("campbell bay").code == "CBY" and roster.find_site("campbel").code == "CBY"


def test_four_sites_are_offered_as_a_list(chat4):
    chat4.say("abbas", "binding wire 25 kg", forwarded=True)  # names no site
    pick = chat4.last("abbas")
    assert pick.kind == "list"
    assert [t for _, t in pick.buttons] == ["Nicobar", "Kamorta", "Diglipur", "Campbell Bay"]
    chat4.tap("abbas", "Campbell Bay", msg=pick)
    req = store.load_requisition(chat4.db, 1)
    assert req.site_code == "CBY" and req.req_no == "REQ-CBY-0001" and req.items[0].ref == "C1"
    assert "logged these requirements for Campbell Bay" in chat4.texts("cby")


def test_dispatch_on_the_ship_asks_which_site(chat4):
    chat4.say("abbas", "Sector - cement loaded in MV Campbell Bay", forwarded=True)
    pick = chat4.last("abbas")
    assert pick.kind == "list" and "Which site is this dispatch for?" in pick.body


def test_campbell_bay_end_to_end(chat4):
    chat4.say("abbas", "Great Nicobar site requirements --\n1). Cement 30 bag", forwarded=True)
    assert store.load_requisition(chat4.db, 1).site_code == "CBY"
    chat4.slip("C1 Om Traders")
    chat4.say("boss", "yes")
    chat4.say("abbas", "dispatch PS-1 Campbell Bay MV Swaraj Dweep")
    assert "PS-0001 dispatched: DSP-0001 → Campbell Bay" in chat4.last("abbas").body
    received = chat4.texts("cby")
    assert "MV Swaraj Dweep" in received and "Bay MV" not in received
    chat4.tap("cby", "✅ All received")
    assert store.stock_summary(chat4.db, "CBY")[0]["qty"] == 30


def test_three_sites_still_get_buttons(chat):
    chat.say("abbas", "binding wire 25 kg", forwarded=True)
    assert chat.last("abbas").kind == "buttons"


def test_list_message_payload():
    import json

    import httpx

    from purchasebot.whatsapp import CloudWhatsApp

    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"messages": [{"id": "wamid.x"}]})

    wa = CloudWhatsApp("1234", "tok")
    wa.http = httpx.Client(transport=httpx.MockTransport(handler))
    rows = [(f"SITE:S{i}", f"Site number {i} with a very long name") for i in range(12)]
    assert wa.send_list("91900", "Which site?", "Choose site", rows) == "wamid.x"
    inter = seen[0]["interactive"]
    assert inter["type"] == "list" and inter["action"]["button"] == "Choose site"
    sent_rows = inter["action"]["sections"][0]["rows"]
    assert len(sent_rows) == 10 and all(len(r["title"]) <= 24 for r in sent_rows)
