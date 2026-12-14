"""Who is who: sites, people (by WhatsApp number) and known vendors.

The roster is a small YAML file the office edits by hand. Phone numbers are
the identity: WhatsApp authenticates the sender, so a message from the
approver's number is treated as the approver.
"""

from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROLES = {"engineer", "logistics", "approver", "observer", "accounts", "office", "buyer"}
# Roles that read along: short updates on approved lists and the evening summary.
#   observer  the owner: sees every stage
#   accounts  Krishna: records shop bills (and their Tally voucher numbers), prints indents, gets delivery slips
#   office    Himani, Sowmya: forward requirements from the group, print the list and the indents
READERS = ("observer", "accounts", "office")
# Head-office roles that may open the records page.
RECORDS_ROLES = ("approver", "observer", "accounts", "office", "logistics")


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", str(raw))
    if len(digits) == 10:  # bare Indian mobile number
        digits = "91" + digits
    return digits


@dataclass(frozen=True)
class Site:
    code: str  # NIC
    name: str  # Nicobar
    letter: str  # N  (prefix for item refs like N17)
    aliases: tuple[str, ...] = ()
    company: str = ""  # code of the company this project belongs to, if always the same (a check, not a default)


@dataclass(frozen=True)
class Person:
    name: str
    phone: str
    role: str
    site: str = ""  # engineers only
    initials: str = ""
    title: str = ""
    monitor: bool = False  # oversees the whole process: gets the morning exceptions list and every stage update

    @property
    def short_phone(self) -> str:
        return f"+{self.phone[:2]} XXXXX X{self.phone[-4:]}" if len(self.phone) >= 6 else self.phone


@dataclass(frozen=True)
class Vendor:
    name: str
    aliases: tuple[str, ...] = ()
    phone: str = ""


# Words that don't tell two companies apart.
_GENERIC_WORDS = {"company", "co", "pvt", "private", "ltd", "limited", "llp", "and", "the", "ms", "firm", "india"}
# Short forms people use for a distinguishing word.
_ABBREVIATIONS = {"engineering": ("engg", "engineers"), "construction": ("constructions",)}
# Words that may surround a company name in "sab Kailash Construction ke liye" / "company: KC".
_COMPANY_FILLER = {"company", "co", "for", "ke", "ki", "ka", "liye", "lie", "hai", "he", "sab", "sabhi", "all", "everything",
                   "poora", "puri", "pura", "list", "the", "is", "this", "bill", "to", "in", "name", "naam", "par", "pe",
                   "mein", "me", "se", "under", "of", "indent", "indents", "account", "khata", "wala", "wali", "wale",
                   "ye", "yeh", "isko", "inko", "karo", "kar", "do", "dena", "banao", "please", "pls", "ok", "set"}


@dataclass
class Company:
    """A company that buys: the shop makes its bill out to it (name and GSTIN), so it decides the GST books."""
    name: str = "Your Company"
    address: str = ""
    gstin: str = ""
    code: str = ""      # KEC; derived from the name's initials when not given
    short: str = ""     # for buttons (20 characters at most); the name without "Company" when not given
    aliases: tuple[str, ...] = ()

    @property
    def core(self) -> str:
        """'Kailash Engineering Company' -> 'Kailash Engineering'."""
        return " ".join(w for w in re.findall(r"[A-Za-z0-9&]+", self.name) if w.lower() not in _GENERIC_WORDS)

    @property
    def label(self) -> str:
        return (self.short or self.core or self.name)[:20]


@dataclass
class Roster:
    company: Company                     # the primary company: letterhead of internal documents
    sites: list[Site]
    people: list[Person]
    vendors: list[Vendor] = field(default_factory=list)
    companies: list[Company] = field(default_factory=list)  # every company that buys; the primary one first

    def __post_init__(self) -> None:
        if not self.companies:
            self.companies = [self.company]

    # ---- companies ----
    @property
    def multi_company(self) -> bool:
        """More than one company buys, so every purchase line must say which one."""
        return len(self.companies) > 1

    def company_by_code(self, code: str | None) -> Company | None:
        c = (code or "").strip().upper()
        return next((x for x in self.companies if x.code.upper() == c), None) if c else None

    def company_of(self, code: str | None) -> Company:
        """The company for a code; the primary company for old records that have none."""
        return self.company_by_code(code) or self.company

    def company_name(self, code: str | None) -> str:
        c = self.company_by_code(code)
        return c.name if c else ""

    def company_aliases(self, c: Company) -> list[str]:
        """How people say a company: its code, name, name without 'Company', its aliases, and (with several
        companies) the word that tells it apart ('construction', 'engineering' / 'engg')."""
        names = {c.code.lower(), c.name.lower(), c.core.lower(), *[a.lower() for a in c.aliases]}
        if self.multi_company:
            others = {w for o in self.companies if o is not c for w in o.core.lower().split()}
            for w in c.core.lower().split():
                if len(w) >= 4 and w not in others:
                    names.add(w)
                    names.update(_ABBREVIATIONS.get(w, ()))
        return sorted((n for n in names if n), key=len, reverse=True)

    def company_choices(self) -> list[tuple[str, str, tuple[str, ...]]]:
        """(code, name, ways to say it) for the parsers."""
        return [(c.code, c.name, tuple(self.company_aliases(c))) for c in self.companies]

    def companies_in(self, text: str, exclude: list[str] | tuple[str, ...] = ()) -> list[tuple[Company, int, int]]:
        """Each company mentioned in text, with its position. Shop names (exclude) are blanked out first, so
        'Andaman Construction Stores' is not read as Kailash Construction."""
        t = text.lower()
        for name in sorted({n.lower() for n in exclude if n}, key=len, reverse=True):
            t = re.sub(rf"(?<![a-z0-9]){re.escape(name)}(?![a-z0-9])", lambda m: " " * len(m.group(0)), t)
        found: list[tuple[Company, int, int]] = []
        taken: list[tuple[int, int]] = []
        pairs = sorted(((a, c) for c in self.companies for a in self.company_aliases(c)), key=lambda x: -len(x[0]))
        for alias, c in pairs:
            for m in re.finditer(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", t):
                if not any(m.start() < e and s < m.end() for s, e in taken):
                    taken.append((m.start(), m.end()))
                    found.append((c, m.start(), m.end()))
        return sorted(found, key=lambda x: x[1])

    def company_only(self, text: str, exclude: list[str] | tuple[str, ...] = ()) -> Company | None:
        """The company, if the message only names one ('Kailash Construction', 'company KC', 'sab KC ke liye')."""
        hits = self.companies_in(text, exclude)
        if not hits or len({c.code for c, _, _ in hits}) != 1:
            return None
        rest = text.lower()
        for _, s, e in sorted(hits, key=lambda h: -h[1]):
            rest = rest[:s] + " " + rest[e:]
        words = re.findall(r"[a-z0-9]+", rest)
        return hits[0][0] if all(w in _COMPANY_FILLER for w in words) else None

    # ---- lookups ----
    def person(self, phone: str) -> Person | None:
        p = normalize_phone(phone)
        return next((x for x in self.people if x.phone == p), None)

    def by_role(self, *roles: str) -> list[Person]:
        return [x for x in self.people if x.role in roles]

    def site(self, code: str) -> Site | None:
        return next((s for s in self.sites if s.code == code), None)

    def site_name(self, code: str) -> str:
        s = self.site(code)
        return s.name if s else code

    def overseers(self) -> list[Person]:
        """The owner (observers) and whoever is named to monitor the process."""
        return [x for x in self.people if x.role == "observer" or x.monitor]

    def printers(self) -> list[Person]:
        """Who prints the approved indents: the office monitor (or every office person if none is marked), and
        accounts."""
        office = self.by_role("office")
        return ([p for p in office if p.monitor] or office) + self.by_role("accounts")

    def bill_recorders(self) -> list[Person]:
        """Who records shop bills: accounts. Rosters without an accounts person fall back to logistics."""
        return self.by_role("accounts") or self.by_role("logistics")

    def buyers(self) -> list[Person]:
        """Who may collect goods against an indent: logistics and buyers."""
        return self.by_role("logistics", "buyer")

    def engineers_for(self, site_code: str) -> list[Person]:
        return [x for x in self.people if x.role == "engineer" and x.site == site_code]

    def find_site(self, text: str) -> Site | None:
        """Match 'Nicobar', 'nic', 'Kamorta', 'Komoota' (fuzzy) to a site."""
        t = text.strip().lower()
        if not t:
            return None
        for s in self.sites:
            names = {s.code.lower(), s.name.lower(), *[a.lower() for a in s.aliases]}
            if t in names:
                return s
        candidates = {n: s for s in self.sites for n in (s.name.lower(), *[a.lower() for a in s.aliases])}
        match = difflib.get_close_matches(t, list(candidates), n=1, cutoff=0.75)
        return candidates[match[0]] if match else None

    def find_site_in_text(self, text: str) -> Site | None:
        """The one site a message talks about ("Diglipur site requirements", "Car Nicobar Sector",
        "ship to C/N"). None if no site or more than one is mentioned."""
        t = text.lower()
        hits = set()
        for s in self.sites:
            for n in (s.name, *s.aliases):
                if re.search(rf"(?<![a-z0-9]){re.escape(n.lower())}(?![a-z0-9])", t):
                    hits.add(s.code)
        return self.site(hits.pop()) if len(hits) == 1 else None

    def site_by_letter(self, letter: str) -> Site | None:
        return next((s for s in self.sites if s.letter.upper() == letter.upper()), None)

    def match_vendor(self, raw: str) -> Vendor | None:
        t = re.sub(r"[^a-z0-9 ]", "", raw.lower()).strip()
        if not t:
            return None
        for v in self.vendors:
            names = [v.name.lower(), *[a.lower() for a in v.aliases]]
            if t in [re.sub(r"[^a-z0-9 ]", "", n) for n in names]:
                return v
        pool = {re.sub(r"[^a-z0-9 ]", "", n.lower()): v for v in self.vendors for n in (v.name, *v.aliases)}
        match = difflib.get_close_matches(t, list(pool), n=1, cutoff=0.8)
        return pool[match[0]] if match else None


def load_roster(path: str | Path) -> Roster:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return roster_from_dict(data)


def _company(d: dict | None) -> Company:
    d = dict(d or {})
    name = str(d.get("name") or "Your Company").strip()
    code = str(d.get("code") or "".join(w[0] for w in re.findall(r"[A-Za-z0-9]+", name))).upper()
    return Company(name=name, address=str(d.get("address") or ""), gstin=str(d.get("gstin") or "").strip().upper(),
                   code=code, short=str(d.get("short") or ""), aliases=tuple(str(a) for a in d.get("aliases") or ()))


def roster_from_dict(data: dict) -> Roster:
    company = _company(data.get("company"))
    companies = [company]
    for d in data.get("companies") or []:
        c = _company(d)
        if c.name.lower() == company.name.lower():
            continue  # the main company listed again
        companies.append(c)
    codes = [c.code for c in companies]
    if len(set(codes)) != len(codes):
        clash = sorted({x for x in codes if codes.count(x) > 1})
        raise ValueError(f"Two companies have the code {', '.join(clash)}; give one its own code "
                         f"('code: ...' in the roster, or --code with 'purchasebot company')")
    sites = [
        Site(
            code=str(s["code"]).upper(),
            name=s["name"],
            letter=str(s.get("letter") or s["code"][0]).upper(),
            aliases=tuple(s.get("aliases") or ()),
            company=str(s.get("company") or "").upper(),
        )
        for s in data.get("sites") or []
    ]
    for s in sites:
        if s.company and s.company not in codes:
            raise ValueError(f"Site {s.name}: company {s.company!r} is not one of {codes}")
    site_codes = {s.code for s in sites}
    letters = [s.letter for s in sites]
    if len(set(letters)) != len(letters):
        raise ValueError("Each site needs a unique 'letter' (used for item refs like N17).")

    people: list[Person] = []
    seen: set[str] = set()
    for p in data.get("people") or []:
        role = p["role"]
        if role not in ROLES:
            raise ValueError(f"Unknown role {role!r} for {p.get('name')}; use one of {sorted(ROLES)}")
        phone = normalize_phone(p["phone"])
        if phone in seen:
            raise ValueError(f"Phone {phone} appears twice in the roster")
        seen.add(phone)
        site = str(p.get("site") or "").upper()
        if role == "engineer" and site not in site_codes:
            raise ValueError(f"Engineer {p['name']} must have a site from {sorted(site_codes)}")
        people.append(
            Person(
                name=p["name"],
                phone=phone,
                role=role,
                site=site,
                initials=p.get("initials") or "".join(w[0] for w in p["name"].split()[:3]).upper(),
                title=p.get("title") or "",
                monitor=bool(p.get("monitor")),
            )
        )
    if not any(p.role == "approver" for p in people):
        raise ValueError("The roster needs at least one person with role: approver")

    vendors = [
        Vendor(name=v["name"], aliases=tuple(v.get("aliases") or ()), phone=normalize_phone(v.get("phone", "")))
        for v in data.get("vendors") or []
    ]
    return Roster(company=company, sites=sites, people=people, vendors=vendors, companies=companies)


def _yaml_value(line: str) -> object:
    """The value of a 'key: value  # comment' line."""
    try:
        return yaml.safe_load(line.split(":", 1)[1])
    except yaml.YAMLError:
        return None


def set_person(text: str, name: str, *, role: str | None = None, phone: str | None = None,
               site: str | None = None, monitor: bool | None = None) -> str:
    """Change one person in roster.yaml text, or add them at the end of 'people:', keeping every comment and
    every other line as it is. Used by 'purchasebot person' so nobody has to edit the file by hand."""
    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    start = next((i for i, l in enumerate(lines) if re.match(r"^people\s*:", l)), None)
    if start is None:
        raise ValueError("No 'people:' section in the roster")
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^[A-Za-z_]", lines[i])), len(lines))
    entries = [i for i in range(start + 1, end) if re.match(r"^\s*-\s+name\s*:", lines[i])]
    target = next((i for i in entries if str(_yaml_value(lines[i]) or "").strip().lower() == name.strip().lower()), None)
    if target is None and any(str((x or {}).get("name", "")).strip().lower() == name.strip().lower()
                              for x in (yaml.safe_load(text) or {}).get("people") or []):
        raise ValueError(f"{name} is in the roster in a form this command can't edit; change it by hand")
    values = {"phone": None if phone is None else json.dumps(str(phone)), "role": role,
              "site": None if site is None else site.upper(),
              "monitor": None if monitor is None else ("true" if monitor else "false")}

    if target is None:
        if not phone or not role:
            raise ValueError(f"{name} is not in the roster yet: give --phone and --role to add them")
        dash = re.match(r"^(\s*)-", lines[entries[0]]).group(1) if entries else "  "
        key = dash + "  "
        block = [f"{dash}- name: {json.dumps(name.strip())}\n"]
        block += [f"{key}{k}: {v}\n" for k, v in values.items() if v is not None and not (k == "monitor" and v == "false")]
        at = end
        while at > start + 1 and (not lines[at - 1].strip() or lines[at - 1].lstrip().startswith("#")):
            at -= 1  # before the blank lines / comments that introduce the next section
        lines[at:at] = ["\n"] + block
        return "".join(lines)

    stop = next((i for i in entries if i > target), end)
    if role is not None and role != "engineer" and site is None:
        # Only engineers belong to a site: drop the old one so the roster doesn't say "observer · Nicobar".
        for i in range(target + 1, _trim(lines, target, stop)):
            if re.match(r"^\s*site\s*:", lines[i]):
                del lines[i]
                stop -= 1
                break
    _set_keys(lines, target, stop, " " * lines[target].index("name"), values)
    return "".join(lines)


def _trim(lines: list[str], first: int, stop: int) -> int:
    """Move stop back over the blank lines and comments that introduce what follows."""
    while stop > first + 1 and (not lines[stop - 1].strip() or lines[stop - 1].lstrip().startswith("#")):
        stop -= 1
    return stop


def _set_keys(lines: list[str], first: int, stop: int, key: str, values: dict[str, str | None]) -> None:
    """Set 'k: v' in the entry lines[first:stop] (the entry's own line included), keeping comments; a key not
    there yet goes at the end of the entry. None = leave as is; 'false' is not added when the key is missing."""
    stop = _trim(lines, first, stop)
    for k, v in values.items():
        if v is None:
            continue
        found = next((i for i in range(first, stop)
                      if re.match(rf"^\s*(-\s+)?{k}\s*:", lines[i]) and (i > first or lines[i].lstrip().startswith("-"))),
                     None)
        if found is not None:
            m = re.match(r"^(\s*(?:-\s+)?\w+\s*:\s*)([^#\n]*?)(\s*#.*)?\n?$", lines[found])
            lines[found] = f"{m.group(1)}{v}{m.group(3) or ''}\n"
        elif v != "false":
            lines.insert(stop, f"{key}{k}: {v}\n")
            stop += 1


def _section(lines: list[str], name: str) -> tuple[int, int] | None:
    start = next((i for i, l in enumerate(lines) if re.match(rf"^{name}\s*:", l)), None)
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^[A-Za-z_]", lines[i])), len(lines))
    return start, end


def _entries(lines: list[str], start: int, end: int, key: str) -> list[int]:
    return [i for i in range(start + 1, end) if re.match(rf"^\s*-\s+{key}\s*:", lines[i])]


def set_company(text: str, name: str, *, code: str | None = None, gstin: str | None = None,
                address: str | None = None) -> str:
    """Change the company called `name` (or with that code) in roster.yaml text, or add it to 'companies:',
    keeping every comment and every other line. The main company is the 'company:' block."""
    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    data = yaml.safe_load(text) or {}
    want = name.strip().lower()
    values = {"code": None if code is None else json.dumps(code.strip().upper()),
              "gstin": None if gstin is None else json.dumps(gstin.strip().upper()),
              "address": None if address is None else json.dumps(address.strip())}

    def same(d) -> bool:
        c = _company(d)
        return want in (c.name.lower(), c.code.lower())

    main = _section(lines, "company")
    if main and same(data.get("company")):
        start, end = main
        first = next((i for i in range(start + 1, end) if lines[i].strip() and not lines[i].lstrip().startswith("#")),
                     start + 1)
        key = re.match(r"^(\s*)", lines[first]).group(1) or "  "
        _set_keys(lines, start, end, key, values)
        return "".join(lines)

    listed = [d for d in data.get("companies") or [] if isinstance(d, dict)]
    sec = _section(lines, "companies")
    if sec:
        start, end = sec
        entries = _entries(lines, start, end, "name")
        for i in entries:
            if same({"name": _yaml_value(lines[i]),
                     "code": next((d.get("code") for d in listed if str(d.get("name", "")).strip().lower()
                                   == str(_yaml_value(lines[i]) or "").strip().lower()), None)}):
                stop = next((j for j in entries if j > i), end)
                _set_keys(lines, i, stop, " " * lines[i].index("name"), values)
                return "".join(lines)
        if any(same(d) for d in listed):
            raise ValueError(f"{name} is in the roster in a form this command can't edit; change it by hand")

    def block(dash: str) -> list[str]:
        return [f"{dash}- name: {json.dumps(name.strip())}\n"] + [
            f"{dash}  {k}: {v}\n" for k, v in values.items() if v is not None]

    if sec:
        start, end = sec
        entries = _entries(lines, start, end, "name")
        at = _trim(lines, start, end)
        lines[at:at] = block(re.match(r"^(\s*)-", lines[entries[0]]).group(1) if entries else "  ")
    else:
        at = _trim(lines, main[0], main[1]) if main else 0
        lines[at:at] = ["\n", "companies:\n",
                        "  # Other companies that buy material. Each indent is for one company; the shop bills it.\n",
                        *block("  ")]
    return "".join(lines)


def set_site_company(text: str, site_code: str, company_code: str) -> str:
    """Set 'company:' on one site in roster.yaml text: the company that site's purchases are usually for."""
    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    sec = _section(lines, "sites")
    if sec is None:
        raise ValueError("No 'sites:' section in the roster")
    start, end = sec
    entries = _entries(lines, start, end, "code")
    target = next((i for i in entries if str(_yaml_value(lines[i]) or "").strip().upper() == site_code.strip().upper()),
                  None)
    if target is None:
        raise ValueError(f"No site with code {site_code.upper()} in the roster")
    stop = next((i for i in entries if i > target), end)
    _set_keys(lines, target, stop, " " * lines[target].index("code"), {"company": company_code.strip().upper()})
    return "".join(lines)
