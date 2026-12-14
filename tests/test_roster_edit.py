"""'purchasebot person': roster changes without opening an editor."""

from pathlib import Path

import pytest

from purchasebot.cli import main
from purchasebot.roster import load_roster

EXAMPLE = Path(__file__).resolve().parents[1] / "config" / "roster.example.yaml"


@pytest.fixture
def roster_file(tmp_path):
    path = tmp_path / "roster.yaml"
    path.write_text(EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    return path


def _person(path, name):
    return next(p for p in load_roster(path).people if p.name == name)


def test_change_role_and_monitor_keeps_everything_else(roster_file, capsys):
    before = roster_file.read_text()
    main(["person", "Krishna", "--role", "office", "--monitor", "--roster", str(roster_file)])
    p = _person(roster_file, "Krishna")
    assert (p.role, p.monitor) == ("office", True)
    after = roster_file.read_text()
    assert "    role: office\n    monitor: true\n" in after
    assert after.count("\n") == before.count("\n") + 1  # one line added, nothing else touched
    assert "# Known suppliers" in after
    assert (roster_file.parent / "roster.yaml.bak").read_text() == before
    assert "✔ Krishna: office (monitor)" in capsys.readouterr().out


def test_add_a_new_person_at_the_end_of_people(roster_file):
    main(["person", "Raseed", "--role", "engineer", "--site", "dig", "--phone", "9876500000",
          "--roster", str(roster_file)])
    p = _person(roster_file, "Raseed")
    assert (p.role, p.site, p.phone) == ("engineer", "DIG", "919876500000")
    text = roster_file.read_text()
    assert text.index('- name: "Raseed"') < text.index("vendors:")
    assert load_roster(roster_file).vendors  # vendors section intact


def test_change_phone_of_someone_with_a_comment_on_the_line(roster_file):
    main(["person", "ami", "--phone", "9811111111", "--roster", str(roster_file)])
    assert _person(roster_file, "Ami").phone == "919811111111"
    assert "# posts Diglipur requirements in the group" in roster_file.read_text()


@pytest.mark.parametrize("args, why", [
    (["Raseed", "--role", "engineer", "--phone", "9876500000"], "must have a site"),
    (["Ghost", "--role", "buyer"], "give --phone and --role"),
    (["Sowmya2", "--role", "office", "--phone", "9000000009"], "appears twice"),
])
def test_bad_changes_leave_the_file_untouched(roster_file, args, why):
    before = roster_file.read_text()
    with pytest.raises(SystemExit) as e:
        main(["person", *args, "--roster", str(roster_file)])
    assert why in str(e.value)
    assert roster_file.read_text() == before


# ---------------------------------------------------------------- 'purchasebot company'


def _one_company(roster_file):
    """The roster as it was before the second company: no 'companies:' section."""
    text = roster_file.read_text()
    start = text.index("\ncompanies:")
    roster_file.write_text(text[:start] + text[text.index("\nsites:"):])
    assert not load_roster(roster_file).multi_company


def test_add_a_second_company_with_its_sites(roster_file, capsys):
    _one_company(roster_file)
    before = roster_file.read_text()
    main(["company", "Kailash Construction", "--gstin", "35bbbbb2222b1z2", "--sites", "DIG,kam",
          "--roster", str(roster_file)])
    r = load_roster(roster_file)
    assert [(c.code, c.name) for c in r.companies] == [("KEC", "Kailash Engineering Company"),
                                                      ("KC", "Kailash Construction")]
    assert r.company_by_code("KC").gstin == "35BBBBB2222B1Z2"
    assert {s.code: s.company for s in r.sites} == {"NIC": "", "KAM": "KC", "DIG": "KC"}
    after = roster_file.read_text()
    assert "# printed on every purchase slip" in after and "# Known suppliers" in after
    assert (roster_file.parent / "roster.yaml.bak").read_text() == before
    out = capsys.readouterr().out
    assert "✔ Kailash Construction (KC) · GSTIN 35BBBBB2222B1Z2 · usual sites: Kamorta, Diglipur" in out
    assert "KEC = Kailash Engineering Company, KC = Kailash Construction" in out


def test_change_the_main_company_and_a_listed_one_by_code(roster_file):
    _one_company(roster_file)
    main(["company", "Kailash Construction", "--roster", str(roster_file)])
    main(["company", "KEC", "--gstin", "35AAAAA1111A1Z1", "--roster", str(roster_file)])
    main(["company", "kc", "--address", "Aberdeen Bazar", "--roster", str(roster_file)])
    r = load_roster(roster_file)
    assert r.company.gstin == "35AAAAA1111A1Z1" and r.company_by_code("KC").address == "Aberdeen Bazar"
    assert len(r.companies) == 2 and roster_file.read_text().count("companies:") == 1


def test_company_with_a_clashing_code_or_unknown_site_changes_nothing(roster_file, capsys):
    before = roster_file.read_text()
    with pytest.raises(SystemExit):
        main(["company", "Kailash Enterprises Company", "--roster", str(roster_file)])  # also KEC
    with pytest.raises(SystemExit):
        main(["company", "Kailash Construction", "--sites", "XYZ", "--roster", str(roster_file)])
    assert roster_file.read_text() == before
    main(["company", "Kailash Enterprises Company", "--code", "KENT", "--roster", str(roster_file)])
    assert load_roster(roster_file).company_by_code("KENT").name == "Kailash Enterprises Company"


# ---------------------------------------------------------------- the simulator never touches real data


def test_simulator_keeps_its_own_database_pdfs_and_key(tmp_path, monkeypatch, capsys):
    from purchasebot.config import get_settings
    from purchasebot.db import DB

    live = tmp_path / "data"
    (live / "pdfs").mkdir(parents=True)
    (live / "pdfs" / "PS-0001_APPROVED.pdf").write_text("REAL")
    db = DB(live / "purchasebot.db")
    db.run("INSERT INTO rate_history (source, ref, name, item_key, unit, rate, vendor, rate_date) "
           "VALUES ('zoho_bill', 'B1', 'Cement', 'cement', 'bag', 395, 'Om Traders', '2026-12-01')")
    monkeypatch.chdir(tmp_path)
    for k, v in {"ROSTER_PATH": str(EXAMPLE), "DATABASE_PATH": str(live / "purchasebot.db"),
                 "PDF_DIR": str(live / "pdfs"), "SIGNING_KEY_PATH": str(live / "signing.key"),
                 "ANTHROPIC_API_KEY": "", "SIGNING_KEY": ""}.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear() if hasattr(get_settings, "cache_clear") else None

    with pytest.raises(SystemExit):  # pointed at the real folder: refused
        main(["simulate", "--db", str(live / "play.db")])

    script = iter(["@abbas Nicobar: cement 50 bag", "@abbas #1", "@abbas N1 Om Traders 400 KEC", "@abbas #1",
                   "@father yes", "/quit"])
    monkeypatch.setattr("builtins.input", lambda _="": next(script))
    main(["simulate"])
    out = capsys.readouterr().out
    assert "PS-0001 APPROVED" in out and "last ₹395" in out
    sandbox = tmp_path / "data" / "sandbox"
    assert (sandbox / "pdfs" / "PS-0001_APPROVED.pdf").is_file() and (sandbox / "signing.key").is_file()
    assert (live / "pdfs" / "PS-0001_APPROVED.pdf").read_text() == "REAL"  # the real PDF is untouched
    assert not (live / "signing.key").exists()
    assert DB(live / "purchasebot.db").one("SELECT COUNT(*) AS n FROM slips")["n"] == 0


def test_engineer_made_observer_loses_the_site(roster_file, capsys):
    main(["person", "Shivank", "--role", "engineer", "--site", "NIC", "--roster", str(roster_file)])
    main(["person", "Shivank", "--role", "observer", "--roster", str(roster_file)])
    p = _person(roster_file, "Shivank")
    assert (p.role, p.site) == ("observer", "")
    assert capsys.readouterr().out.splitlines()[-2] == "✔ Shivank: observer · +91 XXXXX X0006"
