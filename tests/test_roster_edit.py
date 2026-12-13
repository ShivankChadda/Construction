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
