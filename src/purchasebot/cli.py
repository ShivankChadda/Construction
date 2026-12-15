"""Command line: serve, setup helpers, a terminal simulator and a scripted demo."""

from __future__ import annotations

import argparse
import itertools
import logging
import re
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

from . import clock
from .config import Settings, get_settings
from .roster import ROLES
from .signing import generate_seed_b64


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="purchasebot")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="run the webhook server")
    s.add_argument("--host", default="0.0.0.0")
    s.add_argument("--port", type=int, default=8000)
    sub.add_parser("gen-key", help="print a new SIGNING_KEY")
    sub.add_parser("check", help="check configuration")
    per = sub.add_parser("person", help="add a person to the roster, or change their role / phone / site / monitor")
    per.add_argument("name", help='e.g. Himani, or "Tambi Uncle"')
    per.add_argument("--role", choices=sorted(ROLES))
    per.add_argument("--phone", help="10-digit mobile number")
    per.add_argument("--site", help="site code for engineers, e.g. NIC")
    per.add_argument("--monitor", action=argparse.BooleanOptionalAction, default=None,
                     help="oversees the whole process (morning list of anything stuck)")
    per.add_argument("--roster", help="roster file (default ROSTER_PATH)")
    co = sub.add_parser("company", help="add a buying company to the roster, or change its GSTIN / address / sites")
    co.add_argument("name", help='e.g. "Kailash Construction", or a code such as KC')
    co.add_argument("--code", help="short code used in messages, e.g. KC (default: the initials)")
    co.add_argument("--gstin", help="GSTIN printed on its indents; the shop's bill must carry it")
    co.add_argument("--address", help="address printed on its indents")
    co.add_argument("--sites", help="site codes whose purchases are usually for this company, e.g. DIG,KAM "
                                    "(a check only: the bot flags an item bought for the other company)")
    co.add_argument("--roster", help="roster file (default ROSTER_PATH)")
    zs = sub.add_parser("zoho-sync", help="copy past purchase rates from Zoho Books now")
    zs.add_argument("--days", type=int, default=None, help="how far back to read bills (default ZOHO_SYNC_DAYS)")
    nums = sub.add_parser("wa-numbers", help="list the WhatsApp numbers the token can use, with their Phone number IDs")
    nums.add_argument("account_ids", nargs="*", help="messaging account IDs to look in (default: read from the token)")
    subs = sub.add_parser("wa-subscribe", help="one-time: send the messaging account's messages to this app's webhook")
    subs.add_argument("account_id", help="messaging account ID (asset_id in WhatsApp Manager's address bar)")
    reg = sub.add_parser("wa-register", help="one-time: register the Purchase Desk number for Cloud API")
    reg.add_argument("pin", help="6 digits; becomes the number's two-step verification PIN, so keep it")
    sub.add_parser("google-auth", help="one-time Google sign-in; prints GOOGLE_OAUTH_REFRESH_TOKEN")
    sub.add_parser("google-setup", help="create the Drive folder and Purchase Register sheet")
    sub.add_parser("tick", help="run reminders / digest / backup / sync once")
    bl = sub.add_parser("close-backlog", help="go-live: close everything still open from before a day (default today), "
                                              "keeping its history; shows what it would do unless given --yes")
    bl.add_argument("--before", help="YYYY-MM-DD; anything from this day on is kept (default: today)")
    bl.add_argument("--yes", action="store_true", help="really close them (a backup is saved first)")
    sim = sub.add_parser("simulate", help="chat with the bot in the terminal (no WhatsApp needed)")
    sim.add_argument("--db", default="data/sandbox/simulator.db",
                     help="the pretend database; its folder also gets the pretend PDFs (never the real ones)")
    sim.add_argument("--fresh", action="store_true", help="forget everything from earlier play and start again")
    d = sub.add_parser("demo", help="run a scripted end-to-end scenario and write sample PDFs")
    d.add_argument("--out", default="data/demo")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # httpx logs every request URL at INFO, and some URLs carry a token or a signed media link.
    for noisy in ("httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    if args.cmd == "serve":
        import uvicorn

        from .app import create_app

        uvicorn.run(create_app(), host=args.host, port=args.port)
    elif args.cmd == "gen-key":
        print(f"SIGNING_KEY={generate_seed_b64()}")
        print("# Keep this secret and backed up. Slips signed with it can only be verified with it.")
    elif args.cmd == "check":
        _check(get_settings())
    elif args.cmd == "person":
        _person(args.roster or get_settings().roster_path, args)
    elif args.cmd == "company":
        _company(args.roster or get_settings().roster_path, args)
    elif args.cmd == "zoho-sync":
        _zoho_sync(get_settings(), args.days)
    elif args.cmd == "wa-numbers":
        _wa_numbers(get_settings(), args.account_ids)
    elif args.cmd == "wa-subscribe":
        _wa_subscribe(get_settings(), args.account_id)
    elif args.cmd == "wa-register":
        _wa_register(get_settings(), args.pin)
    elif args.cmd == "google-auth":
        _google_auth(get_settings())
    elif args.cmd == "google-setup":
        _google_setup(get_settings())
    elif args.cmd == "tick":
        from .bootstrap import build_bot

        build_bot(get_settings()).tick()
    elif args.cmd == "close-backlog":
        _close_backlog(get_settings(), args.before, args.yes)
    elif args.cmd == "simulate":
        simulate(args.db, fresh=args.fresh)
    elif args.cmd == "demo":
        demo(Path(args.out))


def _check(settings: Settings) -> None:
    from .bootstrap import resolve_roster_path
    from .roster import load_roster

    ok = True
    try:
        r = load_roster(resolve_roster_path(settings))
        print(f"✔ roster: {len(r.sites)} sites, {len(r.people)} people, {len(r.vendors)} vendors")
        for c in r.companies:
            sites = ", ".join(s.code for s in r.sites if s.company == c.code)
            print(f"    company   {c.code:5} {c.name:30} GSTIN {c.gstin or '(none)'}{'  sites ' + sites if sites else ''}")
        for p in r.people:
            print(f"    {p.role:9} {p.name:22} {p.short_phone} {p.site}{'  (monitor)' if p.monitor else ''}")
    except Exception as e:
        ok = False
        print(f"✘ roster: {e}")
    for label, val in [("WA_PHONE_NUMBER_ID", settings.wa_phone_number_id), ("WA_ACCESS_TOKEN", settings.wa_access_token),
                       ("WA_APP_SECRET", settings.wa_app_secret), ("WA_VERIFY_TOKEN", settings.wa_verify_token),
                       ("ANTHROPIC_API_KEY", settings.anthropic_api_key), ("SARVAM_API_KEY", settings.sarvam_api_key),
                       ("SIGNING_KEY", settings.signing_key), ("PUBLIC_BASE_URL", settings.public_base_url),
                       ("ADMIN_TOKEN", settings.admin_token)]:
        print(f"{'✔' if val else '✘'} {label}")
        ok &= bool(val)
    print(f"{'✔' if settings.google_auth_mode != 'none' else '–'} Google sync: {settings.google_auth_mode}")
    zoho = settings.zoho_refresh_token and settings.zoho_org_id
    print(f"{'✔' if zoho else '–'} Zoho Books rates: {'on (' + settings.zoho_dc + ')' if zoho else 'not set up'}")
    sys.exit(0 if ok else 1)


def _edit_roster(path: str, change) -> object:
    """Edit config/roster.yaml in place (same file, same owner); nothing is written unless the result loads.
    change(text) returns the new text and may load it (via the function it is given) to look things up."""
    from .roster import load_roster

    target = Path(path)
    if not target.exists():
        sys.exit(f"✘ {target} not found")
    old = target.read_text(encoding="utf-8")

    def loads(text: str):
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as tmp:
            tmp.write(text)
        try:
            return load_roster(tmp.name)
        finally:
            Path(tmp.name).unlink(missing_ok=True)

    try:
        new = change(old, loads)
        roster = loads(new)
    except (ValueError, KeyError) as e:
        sys.exit(f"✘ Not changed: {e}")
    try:
        target.with_name(target.name + ".bak").write_text(old, encoding="utf-8")
    except OSError:
        pass
    with open(target, "w", encoding="utf-8") as f:  # in place, so the file keeps its owner
        f.write(new)
    return roster


def _person(path: str, args) -> None:
    from .roster import set_person

    roster = _edit_roster(path, lambda text, _: set_person(
        text, args.name, role=args.role, phone=args.phone, site=args.site, monitor=args.monitor))
    p = next(x for x in roster.people if x.name.lower() == args.name.strip().lower())
    extra = f" · site {p.site}" if p.site and p.role == "engineer" else ""
    print(f"✔ {p.name}: {p.role}{' (monitor)' if p.monitor else ''} · {p.short_phone}{extra}")
    print("  Restart the bot for it to take effect.")


def _company(path: str, args) -> None:
    from .roster import set_company, set_site_company

    want = args.name.strip().lower()

    def find(roster):
        return next(c for c in roster.companies if want in (c.name.lower(), c.code.lower())
                    or (args.code and c.code == args.code.strip().upper()))

    def change(text, loads):
        text = set_company(text, args.name, code=args.code, gstin=args.gstin, address=args.address)
        if args.sites:
            code = find(loads(text)).code
            for site in [x for x in re.split(r"[,\s]+", args.sites) if x]:
                text = set_site_company(text, site, code)
        return text

    roster = _edit_roster(path, change)
    c = find(roster)
    sites = ", ".join(s.name for s in roster.sites if s.company == c.code)
    print(f"✔ {c.name} ({c.code}) · GSTIN {c.gstin or 'not set'}" + (f" · usual sites: {sites}" if sites else ""))
    if not c.gstin:
        print("  Add its GSTIN with --gstin so the bot can check that each bill is made out to it.")
    print(f"  Companies: {', '.join(f'{x.code} = {x.name}' for x in roster.companies)}")
    print("  Restart the bot for it to take effect.")


def _close_backlog(settings: Settings, before: str | None, yes: bool) -> None:
    from .backlog import close, cutoff_for, plan
    from .db import DB

    clock.set_timezone(settings.timezone)
    path = Path(settings.database_path)
    if not path.exists():
        print(f"✘ No database at {path}. Run this inside ~/purchasebot, through docker compose.")
        sys.exit(1)
    try:
        cutoff = cutoff_for(before)
    except ValueError:
        print(f"✘ --before must be a date like 2026-12-15, not {before!r}. Nothing was changed.")
        sys.exit(1)
    db = DB(str(path))
    day = clock.fmt(cutoff, with_time=False)
    groups = [g for g in plan(db, cutoff) if g.count]
    if not groups:
        print(f"✔ Nothing is open from before {day}. Nothing to close.")
        return
    print(f"Still open from before {day} (anything from {day} on is kept):")
    for g in groups:
        print("  • " + g.line())
    if not yes:
        print("\nNothing was changed. To close all of these, run the same command again with --yes at the end.")
        return
    backup = Path(settings.backup_dir) / f"before-go-live-{clock.now().strftime('%Y%m%d-%H%M%S')}.db"
    db.backup_to(backup)
    print(f"\n✔ Backup saved first: {backup}")
    close(db, cutoff, actor="close-backlog")
    left = [g for g in plan(db, cutoff) if g.count]
    if left:
        print("✘ Some items are still open: " + "; ".join(g.line() for g in left))
        sys.exit(1)
    print("✔ Closed. Each one keeps its history, marked \"Closed at go-live\". Old indents now say "
          "\"closed, do not supply\" when a shop scans them. New numbers carry on from the old ones.")


def _zoho_sync(settings: Settings, days: int | None, client=None) -> None:
    from .db import DB
    from .zoho import ZohoError, from_settings, sync_rates

    zb = client or from_settings(settings)
    if zb is None:
        sys.exit("Zoho Books isn't set up. Run: bash scripts/configure.sh")
    db = DB(settings.database_path)
    print("Reading rates from Zoho Books (the first run can take several minutes)...")
    try:
        stats = sync_rates(db, zb, days or settings.zoho_sync_days, settings.zoho_max_calls)
    except ZohoError as e:
        sys.exit(f"✘ {e}")
    total = db.one("SELECT COUNT(*) AS n FROM rate_history")["n"]
    print(f"✔ {stats['items']} item rates, {stats['bills']} bills ({stats['lines']} lines) read; "
          f"{total} past rates on file.")
    if stats["remaining"]:
        print(f"  {stats['remaining']} older bills are left for the next run (Zoho's daily API limit).")


def _wa_numbers(settings: Settings, account_ids: list[str] | None = None, client=None) -> None:
    from .whatsapp import CloudWhatsApp, WhatsAppError

    if not settings.wa_access_token:
        sys.exit("Set WA_ACCESS_TOKEN in .env first.")
    wa = client or CloudWhatsApp(settings.wa_phone_number_id, settings.wa_access_token, settings.wa_graph_version)
    try:
        numbers, notes = wa.list_numbers(account_ids or None)
    except WhatsAppError as e:
        sys.exit(f"✘ Meta refused: {e}")
    for note in notes:
        print(f"  {note}")
    if not numbers:
        sys.exit("No numbers found. Pass the messaging account ID shown as asset_id in WhatsApp Manager's address bar, "
                 "e.g. purchasebot wa-numbers 123456789012345")
    for n in numbers:
        mark = "  ← in use" if n["id"] == settings.wa_phone_number_id else ""
        print(f"{n.get('display_phone_number', '?'):18} {n.get('verified_name', ''):30} {n.get('status', ''):10} "
              f"WA_PHONE_NUMBER_ID={n['id']}{mark}")


def _wa_subscribe(settings: Settings, account_id: str, client=None) -> None:
    from .whatsapp import CloudWhatsApp, WhatsAppError

    if not settings.wa_access_token:
        sys.exit("Set WA_ACCESS_TOKEN in .env first.")
    wa = client or CloudWhatsApp(settings.wa_phone_number_id, settings.wa_access_token, settings.wa_graph_version)
    try:
        apps = wa.subscribe_app(account_id)
    except WhatsAppError as e:
        sys.exit(f"✘ Meta refused the subscription: {e}")
    print(f"✔ Subscribed. Apps receiving this account's messages: {', '.join(apps) or 'none listed'}")


def _wa_register(settings: Settings, pin: str, client=None) -> None:
    from .whatsapp import CloudWhatsApp, WhatsAppError

    if not (pin.isdigit() and len(pin) == 6):
        sys.exit("The PIN must be exactly 6 digits.")
    if not (settings.wa_phone_number_id and settings.wa_access_token):
        sys.exit("Set WA_PHONE_NUMBER_ID and WA_ACCESS_TOKEN in .env first.")
    wa = client or CloudWhatsApp(settings.wa_phone_number_id, settings.wa_access_token, settings.wa_graph_version)
    try:
        wa.register(pin)
    except WhatsAppError as e:
        sys.exit(f"✘ Meta refused the registration: {e}")
    print("✔ Registered. Write the PIN down: Meta asks for it if the number is ever moved or re-registered.")


def _google_auth(settings: Settings) -> None:
    from google_auth_oauthlib.flow import InstalledAppFlow

    from .google_sync import SCOPES

    if not (settings.google_oauth_client_id and settings.google_oauth_client_secret):
        sys.exit("Set GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET first (see docs/SETUP.md).")
    flow = InstalledAppFlow.from_client_config(
        {"installed": {"client_id": settings.google_oauth_client_id, "client_secret": settings.google_oauth_client_secret,
                       "auth_uri": "https://accounts.google.com/o/oauth2/auth", "token_uri": "https://oauth2.googleapis.com/token",
                       "redirect_uris": ["http://localhost"]}},
        SCOPES,
    )
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    print(f"\nGOOGLE_AUTH_MODE=oauth\nGOOGLE_OAUTH_REFRESH_TOKEN={creds.refresh_token}")


def _google_setup(settings: Settings) -> None:
    from .bootstrap import resolve_roster_path
    from .google_sync import GoogleSync
    from .roster import load_roster

    company = load_roster(resolve_roster_path(settings)).company.name
    folder, sheet = GoogleSync.create_workspace(settings, company)
    print(f"GOOGLE_DRIVE_ROOT_FOLDER_ID={folder}\nGOOGLE_SHEET_ID={sheet}")
    print(f"Sheet: https://docs.google.com/spreadsheets/d/{sheet}")


# ---------------------------------------------------------------- simulator


class ScriptedSpeech:
    """Stands in for Sarvam: the 'audio' bytes are the transcript."""

    def transcribe(self, audio: bytes, mime: str) -> str:
        return audio.decode()


class Harness:
    """Drive a Bot with fake WhatsApp, printing the conversation."""

    def __init__(self, db_path: str, out_dir: Path | None = None, echo=print):
        from .bootstrap import build_bot, resolve_roster_path
        from .db import DB
        from .llm import ClaudeParser, RuleParser
        from .roster import load_roster
        from .whatsapp import FakeWhatsApp

        settings = get_settings()
        base = out_dir or Path(db_path).parent
        live = {Path(settings.database_path).resolve(), Path(settings.pdf_dir).resolve(), Path(settings.backup_dir).resolve(),
                Path(settings.signing_key_path).resolve()}
        if {Path(db_path).resolve(), (base / "pdfs").resolve(), (base / "backups").resolve(),
                (base / "signing.key").resolve()} & live:
            raise SystemExit(f"✘ {base} holds the real database, PDFs or signing key. Use another folder, "
                             "e.g. --db data/sandbox/simulator.db")
        # Pretend data only: its own database, PDFs and signing key (so nothing it prints verifies as genuine),
        # no Google Sheets, no Zoho.
        overrides = {"database_path": str(db_path), "pdf_dir": str(base / "pdfs"), "backup_dir": str(base / "backups"),
                     "signing_key": "", "signing_key_path": str(base / "signing.key"), "google_auth_mode": "none",
                     "zoho_refresh_token": "", "forward_batch_seconds": 0}
        live_db = Path(settings.database_path)
        settings = settings.model_copy(update=overrides)
        self.echo = echo
        self.wa = FakeWhatsApp()
        self.wa.listeners.append(self._print)
        self.roster = load_roster(resolve_roster_path(settings))
        parser = ClaudeParser(settings.claude_model, settings.claude_effort) if settings.anthropic_api_key else RuleParser()
        db = DB(db_path)
        if out_dir is None and live_db.is_file():
            _copy_rates(live_db, db)
        self.bot = build_bot(settings, wa=self.wa, parser=parser, speech=ScriptedSpeech(), roster=self.roster,
                             db=db, use_google=False)
        self._ids = itertools.count(1)

    def _print(self, s) -> None:
        p = self.roster.person(s.to)
        who = p.name if p else s.to
        if s.kind == "document":
            self.echo(f"\n  ⇢ {who}  📄 {Path(s.path).name}  — {s.body}")
            return
        body = s.body.replace("\n", "\n      ")
        quoted = "  (reply)" if s.reply_to else ""
        self.echo(f"\n  ⇢ {who}{quoted}\n      {body}")
        for i, (_, title) in enumerate(s.buttons, start=1):
            self.echo(f"      [{i}] {title}")

    def person(self, name: str):
        n = name.lower()
        matches = [p for p in self.roster.people if p.name.lower().startswith(n) or p.name.lower().replace(" ", "").startswith(n)]
        if not matches:
            raise SystemExit(f"Nobody called {name!r} in the roster")
        return matches[0]

    def _wamid(self) -> str:
        return f"wamid.in.{next(self._ids)}"

    def say(self, name: str, text: str, quote_last: bool = False, forwarded: bool = False):
        from .whatsapp import Incoming

        p = self.person(name)
        self.echo(f"\n{p.name} ▶ {'↪ forwarded from group: ' if forwarded else ''}{text}")
        ctx = ""
        if quote_last:
            ctx = next((s.wamid for s in reversed(self.wa.to(p.phone)) if s.kind in ("text", "buttons")), "")
        self.bot.handle(Incoming(wamid=self._wamid(), phone=p.phone, kind="text", text=text, context_id=ctx,
                                 forwarded=forwarded))

    def voice(self, name: str, transcript: str):
        from .whatsapp import Incoming

        p = self.person(name)
        media_id = f"media{next(self._ids)}"
        self.wa.media[media_id] = (transcript.encode(), "audio/ogg")
        self.echo(f"\n{p.name} ▶ 🎙 (voice note)")
        self.bot.handle(Incoming(wamid=self._wamid(), phone=p.phone, kind="audio", media_id=media_id, mime="audio/ogg"))

    def tap(self, name: str, index: int = 1):
        from .whatsapp import Incoming

        p = self.person(name)
        last = self.wa.last(p.phone, "buttons")
        bid, title = last.buttons[index - 1]
        self.echo(f"\n{p.name} ▶ [taps {title}]")
        self.bot.handle(Incoming(wamid=self._wamid(), phone=p.phone, kind="button", button_id=bid, text=title))


def _copy_rates(live: Path, db) -> None:
    """Past purchase rates from the real database (read only), so the pretend lists show real last rates."""
    import sqlite3

    if db.one("SELECT COUNT(*) AS n FROM rate_history")["n"]:
        return
    try:
        src = sqlite3.connect(f"file:{live}?mode=ro", uri=True)
        src.row_factory = sqlite3.Row
        rows = src.execute("SELECT * FROM rate_history").fetchall()
        src.close()
    except sqlite3.Error:
        return
    cols = [c for c in (rows[0].keys() if rows else []) if c != "id"]
    with db.transaction():
        for r in rows:
            db.run(f"INSERT INTO rate_history ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                   [r[c] for c in cols])


def simulate(db_path: str, fresh: bool = False) -> None:
    import shutil

    logging.getLogger("purchasebot.signing").setLevel(logging.ERROR)  # its pretend key needs no backing up
    for noisy in ("httpx", "anthropic", "httpcore"):  # one log line per AI call would bury the conversation
        logging.getLogger(noisy).setLevel(logging.WARNING)

    if fresh and Path(db_path).parent.is_dir():
        Harness(db_path)  # refuses a folder that holds real data before anything is deleted
        shutil.rmtree(Path(db_path).parent)
    h = Harness(db_path)
    print("Purchase bot SIMULATOR: pretend messages, a separate pretend database, nothing is sent on WhatsApp.\n"
          "  @name message        send a WhatsApp message as that person (e.g. @chandra cement 50 bags)\n"
          "  @name ^ message      same, but as a reply to the last message they got\n"
          "  @name #2             tap button 2 on the last button message they got\n"
          "  @name !voice text    send a voice note whose transcript is 'text'\n"
          "  @name fwd: text      forward a message from the group (e.g. @himani fwd: Diglipur site requirements ...)\n"
          "  \\n                   a new line inside a message (e.g. @krishna Bill 5120\\nCement 50 bag 420)\n"
          "  /who  /tick  /quit   (records links don't open from here)")
    for p in h.roster.people:
        print(f"    {p.role:9} {p.name}")
    while True:
        try:
            line = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not line:
            continue
        if line in ("/quit", "/exit"):
            break
        if line == "/who":
            for p in h.roster.people:
                print(f"    {p.role:9} {p.name}")
            continue
        if line == "/tick":
            h.bot.tick()
            continue
        if not line.startswith("@") or " " not in line:
            print("Start with @name")
            continue
        name, rest = line[1:].split(" ", 1)
        rest = rest.strip()
        try:
            if rest.startswith("#") and rest[1:].isdigit():
                h.tap(name, int(rest[1:]))
            elif rest.startswith("!voice "):
                h.voice(name, rest[7:].replace("\\n", "\n"))
            elif rest.startswith("^"):
                h.say(name, rest[1:].strip().replace("\\n", "\n"), quote_last=True)
            elif rest.lower().startswith("fwd:"):
                h.say(name, rest[4:].strip().replace("\\n", "\n"), forwarded=True)
            else:
                h.say(name, rest.replace("\\n", "\n"))
        except (SystemExit, AssertionError, IndexError) as e:
            print(f"  ! {e}")


# ---------------------------------------------------------------- demo


def demo(out: Path) -> None:
    """End-to-end scenario with the offline parser. Writes PDFs and a transcript to `out`."""
    import shutil

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    log: list[str] = []

    def echo(s: str) -> None:
        print(s)
        log.append(s)

    from datetime import datetime

    h = Harness(str(out / "demo.db"), out_dir=out, echo=echo)
    eng_n = h.roster.engineers_for("NIC")[0].name
    eng_k = h.roster.engineers_for("KAM")[0].name
    eng_d = h.roster.engineers_for("DIG")[0].name
    abbas = h.roster.by_role("logistics")[0].name
    boss = h.roster.by_role("approver")[0].name
    office = (h.roster.by_role("office") or h.roster.by_role("logistics"))[0].name
    accounts = (h.roster.by_role("accounts") or h.roster.by_role("logistics"))[0].name
    t0 = datetime(2026, 10, 10, 10, 0, tzinfo=clock.tz())

    echo("=== 10 Oct: an earlier purchase and its shop bill, so the bot has a last rate ===")
    clock.freeze(t0)
    h.say(office, "Nicobar requirement\nCement OPC 53 grade 40 bags", forwarded=True)
    h.say(abbas, "N1 Om Traders KEC")
    h.tap(abbas, 1)
    h.say(boss, "yes")
    h.say(accounts, "Bill 4410\nBill to: Kailash Engineering Company\nCement OPC 53 grade 40 bag 395")
    h.tap(accounts, 1)
    h.say(accounts, "TL-4410", quote_last=True)

    echo("\n\n=== 18 Oct: the sites post in the 'Kailash Material' group; the office forwards each one ===")
    clock.freeze(t0 + timedelta(days=8))
    h.say(office, "Car Nicobar site requirement\nCement OPC 53 grade 50 bags\nTMT 12mm 2 mt\nRiver sand 3 truck",
          forwarded=True)
    h.say(office, "Kamorta: binding wire 25 kg\nshuttering ply 20 sheet", forwarded=True)
    h.say(office, "Diglipur site requirements --\n1). Cement OPC 53 grade 30 bag\n2). Gitti 20mm 4 brass\n"
                  "3). Welding goggles 10 nos", forwarded=True)
    echo("\n(The office taps Full list and prints it for Abbas, who goes through it with the owner)")
    h.tap(office, 1)

    clock.freeze(t0 + timedelta(days=8, hours=2))
    echo("\n(Abbas tells the bot what was decided - usually a voice note - shops, skips, agreed prices, and which "
         "company each purchase is for)")
    h.say(abbas, "N2 N4 Om Traders\nN3 Hira Metals 61000\nK1 Hira Metals\nK2 Sagar Hardware\nD1 Om Traders\n"
                 "D2 nahi mila, next week\nD3 already sent MV Swaraj Dweep")
    echo("\n(He didn't say the company, so the bot won't let it go for approval. Diglipur's cement is for Kailash "
         "Construction; he says that, then taps Kailash Engineering for the rest)")
    h.say(abbas, "D1 Kailash Construction")
    h.tap(abbas, 1)
    h.tap(abbas, 1)

    clock.freeze(t0 + timedelta(days=8, hours=3))
    h.say(boss, "Sagar Hardware kaun hai? pehle kabhi nahi liya", quote_last=True)
    h.say(abbas, "Om aur Hira ke paas shuttering ply nahi tha", quote_last=True)
    h.say(boss, "6 nahi", quote_last=True)  # line 6: the shuttering ply from the new shop
    h.tap(boss, 1)

    echo("\n(The office prints the approved indents - one PDF, one shop per page)")
    h.tap(office, 1)

    clock.freeze(t0 + timedelta(days=8, hours=6))
    echo("\n(Abbas buys at Om Traders against its two indents - one per company - and hands both bills to Krishna)")
    h.say(accounts, "Bill 5120\nBill to: Kailash Engineering Company\nCement OPC 53 grade 50 bag 420\n"
                    "River sand 3 truck 9500")
    h.tap(accounts, 1)
    h.say(accounts, "TL-5120", quote_last=True)
    h.say(accounts, "Bill 5121\nBill to: Kailash Construction\nCement OPC 53 grade 30 bag 420")
    h.tap(accounts, 1)
    h.say(accounts, "TL-5121", quote_last=True)

    clock.freeze(t0 + timedelta(days=9))
    echo("\n(Abbas loads the Nicobar consignment and issues its Delivery Slip)")
    h.say(abbas, "dispatch PS-0002 Nicobar MV Campbell Bay")
    h.say(abbas, "AN01F3868")
    h.tap(abbas, 1)
    h.say(abbas, "dispatch PS-0002 Diglipur Anand Bus AN01F4410")
    h.tap(abbas, 1)
    clock.freeze(t0 + timedelta(days=11))
    echo("\n(Each site checks the goods against the printed slip; without the AI service it taps instead of "
         "sending the photo)")
    h.tap(eng_n, 3)
    h.say(eng_n, "2-1.5")
    h.tap(eng_d, 2)
    h.say(eng_n, "used 10 bag cement")
    h.say(eng_n, "stock")
    h.say(boss, "status")
    h.say(boss, "report")
    clock.freeze(None)
    _ = eng_k

    (out / "transcript.txt").write_text("\n".join(log), encoding="utf-8")
    pdfs = sorted((out / "pdfs").rglob("*.pdf"))
    print("\nPDFs written:")
    for p in pdfs:
        print(f"  {p}")
    print(f"Transcript: {out / 'transcript.txt'}")


if __name__ == "__main__":
    main()
