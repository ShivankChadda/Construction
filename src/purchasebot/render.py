"""WhatsApp message text. WhatsApp formatting: *bold*, _italic_, ~strike~."""

from __future__ import annotations

from . import clock
from .fmt import inr, qty
from .models import DROP, PENDING_STOCK, SENT, Requisition, Slip, SlipLine
from .roster import Person, Roster

NOTE_WORDS = {PENDING_STOCK: "not available", SENT: "already sent", DROP: "not needed"}
NOTE_ICONS = {PENDING_STOCK: "⏳", SENT: "📦", DROP: "✖️"}


def _n(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def n_items(n: int) -> str:
    return _n(n, "item")


def n_word(n: int, word: str) -> str:
    """'1 indent', '3 indents'."""
    return _n(n, word)


def note_line(n: SlipLine) -> str:
    """'⏳ N2 PPR metal bend — not available: dispatch pending (stays pending)'."""
    ref = f"{n.ref} " if n.ref else ""
    tail = {PENDING_STOCK: " _(stays pending)_", SENT: "", DROP: ""}[n.action]
    remark = f": {n.remark}" if n.remark else ""
    return f"{NOTE_ICONS[n.action]} {ref}{n.name} — {NOTE_WORDS[n.action]}{remark}{tail}"


def notes_summary(notes: list[SlipLine]) -> str:
    counts = {a: sum(1 for n in notes if n.action == a) for a in (PENDING_STOCK, SENT, DROP)}
    return ", ".join(f"{c} {NOTE_WORDS[a]}" for a, c in counts.items() if c) or "nothing"


def last_rate_text(l: SlipLine) -> str:
    if not l.last_rate:
        return "no past rate"
    when = clock.fmt(l.last_rate_date, with_time=False) if l.last_rate_date else "Zoho item rate"
    shop = f"{l.last_vendor}, " if l.last_vendor else ""
    same = l.last_rate_name and l.last_rate_name.lower() not in (l.name.lower(), l.item_key)
    return f"last {inr(l.last_rate)} ({shop}{when})" + (f" for \"{l.last_rate_name}\"" if same else "")


def req_card(req: Requisition, roster: Roster, heard: str = "", unclear: list[str] | None = None, note: str = "") -> str:
    site = roster.site_name(req.site_code)
    head = f"📋 *Requirement – {site}*"
    head += f" ({req.req_no})" if req.req_no else " (draft, not sent yet)"
    lines = [head]
    if req.source == "group":
        lines.append("_From the group, forwarded by logistics_")
    elif req.entered_by_logistics:
        lines.append(f"_Entered by logistics for {req.engineer_name}_")
    if note:
        lines.append(f"_{note}_")
    lines.append("")
    missing = 0
    for it in req.items:
        q = f"{qty(it.qty)} {it.unit}" if it.qty else "*qty ?*"
        missing += 0 if it.qty else 1
        ref = f"{it.ref} " if it.ref else f"{it.line_no}. "
        spec = f" ({it.spec})" if it.spec else ""
        lines.append(f"{ref}{it.name}{spec} — {q}")
    extra = []
    if req.urgent:
        extra.append("🔴 *URGENT*")
    if req.needed_by:
        extra.append(f"🗓 Needed: {req.needed_by}")
    if extra:
        lines += ["", "  ".join(extra)]
    if missing:
        lines += ["", f"⚠️ {missing} item(s) have no quantity. Send e.g. \"{req.items[0].name} 20 bag\" to fix."]
    if unclear:
        lines += ["", "❓ Not understood: " + "; ".join(f"\"{u}\"" for u in unclear[:5])]
    if heard:
        lines += ["", f"🎙 _I heard:_ \"{heard[:300]}\""]
    return "\n".join(lines)


def _line_text(l: SlipLine, roster: Roster, show_status: bool = False, by_shop: bool = False) -> list[str]:
    status = ""
    if show_status and l.status == "REJECTED":
        status = " ❌"
    elif show_status and l.status == "APPROVED":
        status = " ✅"
    name = f"~{l.name}~" if show_status and l.status == "REJECTED" else l.name
    ref = f" ({l.ref})" if l.ref else ""
    out = [f"*{l.line_no}.* {name}{ref} — {qty(l.qty)} {l.unit}{status}"]
    meta = [f"📍 {roster.site_name(l.site_code)}" if by_shop else f"🏪 {l.vendor}"]
    if l.rate > 0:
        meta.append(f"quoted {inr(l.rate)} = {inr(l.amount)}")
    if "PRICE_UP" not in l.flag_codes():
        meta.append(last_rate_text(l))
    out.append("    " + " · ".join(meta))
    if l.remark:
        out.append(f"    _{l.remark}_")
    for f in l.flags:
        out.append(f"    ⚠️ {f.text}")
    return out


def _estimate(slip: Slip, approved_only: bool = False) -> str:
    lines = [l for l in slip.lines if l.status == "APPROVED"] if approved_only else slip.lines
    total = sum(l.est_amount for l in lines)
    missing = sum(1 for l in lines if l.est_rate <= 0)
    if not total:
        return "_No past rates for these items yet — prices come from the shop bills._"
    text = f"*Est. value: {inr(total)}*"
    if missing:
        text += f" _(+{n_items(missing)} with no past rate)_"
    return text


def slip_text(slip: Slip, roster: Roster, title: str, show_status: bool = False) -> str:
    """The purchase list grouped by shop, because each shop becomes one purchase indent. Every line still says
    which site it is for; items not being bought are listed by site at the end."""
    sites = list(dict.fromkeys(slip.sites() + [n.site_code for n in slip.notes]))
    groups = slip.shops()
    head = f"🧾 *{slip.slip_no}* — {title}"
    sub = (f"_{n_items(len(slip.lines))} to buy · {indent_count(slip)} · "
           f"{_n(len(sites), 'site')} · by {slip.prepared_by_name}_")
    lines = [head, sub]
    for i, (shop, co) in enumerate(groups, start=1):
        lines += ["", f"🏪 *{i}. {shop.upper()}*" + company_tag(co, roster)]
        for l in slip.lines_for_shop(shop, co):
            lines += _line_text(l, roster, show_status, by_shop=True)
    if slip.notes:
        lines += ["", "*Not buying now*"]
        for site in sites:
            notes = [n for n in slip.notes if n.site_code == site]
            if notes:
                lines.append(f"📍 {roster.site_name(site)}")
                lines += [note_line(n) for n in notes]
    if slip.lines:
        approved_only = show_status and slip.status in ("APPROVED", "PARTIAL")
        st = slip.site_totals(approved_only=approved_only)
        if len(st) > 1:
            lines += ["", "*By site:* " + " · ".join(f"{roster.site_name(s)} ({n})" for s, n, _ in st)]
        if roster.multi_company:
            per = [(c, sum(1 for l in slip.lines if l.company == c.code)) for c in roster.companies]
            per = [(c, n) for c, n in per if n]
            if len(per) > 1:
                lines.append("*By company:* " + " · ".join(f"{c.label} ({n})" for c, n in per))
            missing = len(slip.missing_company())
            if missing:
                lines.append(f"⚠️ *Company not chosen* for {n_items(missing)} — every indent must be for one company "
                             "(its GST bill is made out to it).")
        lines.append(_estimate(slip, approved_only))
    if slip.notes:
        lines.append(f"_Not buying now: {notes_summary(slip.notes)}_")
    return "\n".join(lines)


def company_tag(code: str, roster: Roster) -> str:
    """' · 🏢 Kailash Construction' after a shop's heading, when more than one company buys."""
    if not roster.multi_company:
        return ""
    c = roster.company_by_code(code)
    return f" · 🏢 {c.label}" if c else " · ⚠️ _company?_"


def indent_count(slip: Slip) -> str:
    """'3 shops = 3 indents', or '2 shops, 3 indents' when a shop supplies both companies."""
    groups = slip.shops()
    shops = len({v for v, _ in groups})
    if shops == len(groups):
        return f"{_n(shops, 'shop')} = {_n(len(groups), 'indent')}"
    return f"{_n(shops, 'shop')}, {_n(len(groups), 'indent')} (one per shop per company)"


def slip_short(slip: Slip) -> str:
    n_flags = sum(len(l.flags) for l in slip.lines)
    s = f"*{slip.slip_no}* · {n_items(len(slip.lines))}"
    if slip.total:
        s += f" · est. {inr(slip.total)}"
    if slip.notes:
        s += f" · {notes_summary(slip.notes)}"
    if n_flags:
        s += f"\n⚠️ {n_flags} alert{'s' if n_flags != 1 else ''} — see the list above"
    return s


def bill_text(bill, challan, warnings: list[str], roster: Roster, recorded_by: str = "") -> str:
    """A shop bill (or the shop's own challan) checked against the purchase indent it was bought on."""
    head = f"🧾 *Bill {bill.bill_ref}* — {bill.vendor or 'shop'}"
    meta = [x for x in (f"bill no {bill.vendor_bill_no}" if bill.vendor_bill_no else "",
                        clock.fmt(bill.bill_date, with_time=False) if bill.bill_date else "") if x]
    lines = [head + (f" ({', '.join(meta)})" if meta else "")]
    if challan:
        lines.append(f"Against indent *{challan.challan_no}* ({challan.vendor}, approved by "
                     f"{challan.decided_by_name or '-'} on {clock.fmt(challan.decided_at, with_time=False)})")
        if roster.multi_company or getattr(bill, "buyer", ""):
            lines.append(f"🏢 For *{roster.company_of(challan.company).name}*"
                         + (f" · bill made out to: {bill.buyer or bill.buyer_gstin}" if getattr(bill, "buyer", "")
                            or getattr(bill, "buyer_gstin", "") else ""))
    if recorded_by:
        lines.append(f"_Recorded by {recorded_by}_")
    if getattr(bill, "tally_ref", ""):
        lines.append(f"_Tally voucher {bill.tally_ref}_")
    lines.append("")
    for l in bill.lines:
        ok = " ✅" if l.slip_line_id and not l.flags else ""
        lines.append(f"{l.line_no}. {l.name} — {qty(l.qty)} {l.unit} × {inr(l.rate)} = *{inr(l.amount)}*{ok}")
        lines += [f"    ⚠️ {f.text}" for f in l.flags]
    tot = [f"Lines {inr(bill.lines_total)}"]
    if bill.tax_total:
        tot.append(f"GST {inr(bill.tax_total)}")
    tot.append(f"*Total {inr(bill.grand_total or bill.lines_total + bill.tax_total)}*")
    lines += ["", " · ".join(tot)]
    if challan:
        billed = {l.slip_line_id for l in bill.lines if l.slip_line_id}
        missing = [l for l in challan.lines if l.id not in billed]
        if missing:
            lines.append("_Not on this bill: " + ", ".join(f"{l.name} {qty(l.qty)} {l.unit}" for l in missing) + "_")
    n_flags = sum(len(l.flags) for l in bill.lines) + len(warnings)
    lines += [""] + [f"⚠️ {w}" for w in warnings]
    if not n_flags:
        lines.append("✔ Matches the approved indent.")
    return "\n".join(lines).rstrip()


def approval_prompt(slip: Slip) -> str:
    return (
        f"{slip_short(slip)}\n\n"
        "Reply *yes* / *haan* to approve all, *no* to reject.\n"
        "To drop a line: *3 nahi*. To approve some: *only 1 2*.\n"
        f"Once approved, each shop gets its own signed purchase indent ({_n(len(slip.shops()), 'indent')}); "
        "the shop's bill is checked against it.\n"
        "Anything else you type goes to logistics as a question."
    )


def open_list(items: list[dict], roster: Roster, site_code: str | None = None) -> str:
    if site_code:
        items = [it for it in items if it["site_code"] == site_code]
    where = f" – {roster.site_name(site_code)}" if site_code else " – all sites"
    if not items:
        return f"✅ No open requirements{where}. Everything requested has been put on a purchase list."
    lines = [f"📋 *Open requirements{where}* ({len(items)} items)"]
    by_site: dict[str, list[dict]] = {}
    for it in items:
        by_site.setdefault(it["site_code"], []).append(it)
    for site in roster.sites:
        rows = by_site.get(site.code)
        if not rows:
            continue
        eng = ", ".join(p.name for p in roster.engineers_for(site.code))
        lines += ["", f"📍 *{site.name.upper()}*" + (f" — {eng}" if eng else "")]
        for it in rows:
            age = (clock.now() - clock.parse(it["submitted_at"])).days if it["submitted_at"] else 0
            tag = " 🔴" if it["urgent"] else ""
            tag += " _(entered by you)_" if it.get("by_logistics") else ""
            lines.append(f"*{it['ref']}* {it['name']} — {qty(it['qty'])} {it['unit']}{tag}" + (f" · {age}d" if age else ""))
            if it.get("note"):
                lines.append(f"    ⏳ _{it['note']}_")
    first = items[0]["ref"]
    lines += ["", "Say where to buy each item (voice note is fine, prices optional):", f"_{first} Om Traders_",
              "_N2 to N5 Hira Metals_", "_N6 not available_ · _N7 already sent by MV Campbell Bay_ · _N8 not needed_"]
    return "\n".join(lines)


def _dispatch_meta(d) -> str:
    meta = [x for x in (f"🚛 {d.vehicle_no}" if d.vehicle_no else "", f"via {d.carrier}" if d.carrier else "", d.note)
            if x]
    return "_" + " · ".join(meta) + "_" if meta else ""


def dispatch_text(d, roster: Roster) -> str:
    """What the site engineer gets: the delivery slip in brief."""
    out = [f"🚚 *Delivery slip {d.dispatch_no} → {roster.site_name(d.site_code)}*"]
    meta = _dispatch_meta(d)
    if meta:
        out.append(meta)
    out.append("")
    for i in d.items:
        q = f"{qty(i.qty)} {i.unit}" if i.qty else "qty ?"
        out.append(f"{i.line_no}. {i.name} — {q}" + (f" ({i.indent_no})" if i.indent_no else ""))
    out += ["", "When it reaches site: check each item against the printed slip, tick it, sign, and send me a "
                "📷 photo of the signed slip. Note anything short or damaged on the slip."]
    return "\n".join(out)


def dispatch_draft(d, roster: Roster) -> str:
    """What logistics checks before issuing: each item traced to its indent and shop bill."""
    out = [f"🚚 *Draft delivery slip → {roster.site_name(d.site_code)}* (not issued yet)"]
    meta = _dispatch_meta(d)
    if meta:
        out.append(meta)
    out.append("")
    for i in d.items:
        q = f"{qty(i.qty)} {i.unit}" if i.qty else "*qty ?*"
        out.append(f"{i.line_no}. {i.name} — {q}")
        trace = [x for x in (f"indent {i.indent_no}" if i.indent_no else "", i.vendor or "",
                             "bill " + ", ".join(i.bill_refs) if i.bill_refs else "") if x]
        if trace:
            out.append("    " + " · ".join(trace))
        elif not i.stock_item:
            out.append("    _from site stock / not on an indent_")
        out += [f"    ⚠️ {f.text}" for f in i.flags]
    flagged = sum(1 for i in d.items if i.flags)
    out.append("")
    out.append(f"⚠️ {_n(flagged, 'item')} can't be traced to an approved indent and a recorded bill. Issue only if "
               "you're sure; the alerts print on the slip." if flagged else "✔ Every item traces to an approved indent "
               "and a recorded bill.")
    return "\n".join(out)


def stock_text(rows: list[dict], roster: Roster, site_code: str | None = None) -> str:
    title = f"📦 *Stock – {roster.site_name(site_code)}*" if site_code else "📦 *Stock – all sites*"
    if not rows:
        return title + "\nNo stock recorded yet. Stock is added when deliveries are confirmed."
    out = [title]
    current = None
    for r in rows:
        if not site_code and r["site_code"] != current:
            current = r["site_code"]
            out += ["", f"📍 *{roster.site_name(current)}*"]
        warn = " ⚠️ negative" if r["qty"] < 0 else ""
        out.append(f"{r['name']} — {qty(r['qty'])} {r['unit']}{warn}")
    return "\n".join(out)


ROLE_LABELS = {"engineer": "Site engineer", "logistics": "Logistics head", "approver": "Approver",
               "observer": "Observer", "accounts": "Accounts", "office": "Office", "buyer": "Buyer"}
ROLE_ABOUT = {
    "engineer": "you tell me what your site needs, and confirm what reaches the site",
    "logistics": "you decide the shops with Sir, buy against the approved indents, and send material to the sites",
    "approver": "only your *yes* turns a purchase list into signed purchase indents",
    "observer": "you see every step and every record; you don't approve anything",
    "accounts": "you record each shop's bill against its indent, with its Tally voucher",
    "office": "you forward the group's requirements to me, and print the lists and indents",
    "buyer": "you take the printed indents to the shops and bring the bills back",
}


def role_intro(p: Person, roster: Roster) -> str:
    """Who the bot is and who this person is set up as, in plain words: the first thing a new person needs."""
    label = ROLE_LABELS.get(p.role, p.role.title())
    if p.role == "engineer" and p.site:
        label += f" — {roster.site_name(p.site)}"
    if p.monitor:
        label += " (oversees the process)"
    return (f"🙏 Namaste {p.name}! I'm the *Purchase Desk*, the purchase assistant of {roster.company.name}.\n"
            f"You're set up as *{label}*: {ROLE_ABOUT.get(p.role, 'you get updates at each step')}.\n\n"
            "*What you can do:*\n")


def help_footer(p: Person, roster: Roster) -> str:
    office = [x.name for x in roster.people if x.monitor and x.phone != p.phone] or \
             [x.name for x in roster.by_role("office") if x.phone != p.phone]
    ask = f"ask {' or '.join(office[:2])} at the office" if office else "ask the office"
    return f"\n\n_Send *hi* any time to see this again. Something wrong, like your role or site? Please {ask}._"


def help_text(p: Person, roster: Roster) -> str:
    return role_intro(p, roster) + _help_body(p, roster) + help_footer(p, roster)


def _help_body(p: Person, roster: Roster) -> str:
    if p.role == "engineer":
        return (
            "• Keep posting your material list in the group as now — the office forwards it to me. You can also "
            "send it here: type it, send a 🎙 *voice note*, or a 📷 *photo* of the list.\n"
            "  _Saaman ki list group mein bhejiye — office mujhe aage bhej dega._\n"
            "• Material comes with a printed *Delivery Slip*. Check each item, ✔ tick it, sign, and send me a "
            "📷 *photo of the signed slip*. Write anything short or damaged on it.\n"
            "• No printout? Tap *All received* or *Short/damaged* on the delivery message.\n"
            "• *stock* — site stock   • *used 10 bag cement* — record usage\n"
            "• *status* — your open requirements   • *received* — deliveries due"
        )
    if p.role == "logistics":
        return (
            "• *list* — open requirements from all sites (A4 PDF to print) · *list nicobar* — one site\n"
            "• After deciding with Sir, say which shop for each item, by voice or text: _N17 N18 Om Traders 380_, "
            "_N19 nahi mila_, _N20 already sent_, _N21 not needed_. Prices and specs are optional.\n"
            + (f"• 🏢 Always say the *company*: _{roster.companies[-1].core} ke liye: N17 N18 Om Traders_, or per item "
               f"_N19 Hira {roster.companies[0].code}_. Codes: "
               + ", ".join(f"{c.code} = {c.name}" for c in roster.companies) + ". The indent and the shop's bill are in "
               "that company's name.\n" if roster.multi_company else "") +
            "• Tap 📤 *Send for approval*. Once approved, one signed purchase indent per shop is ready to print.\n"
            "• Give the shops' bills/challans to Krishna — he records them against the indents.\n"
            "• *dispatch Nicobar AN01F3868* + the items (or a 📷 photo of the loading list) — I draft the "
            "*Delivery Slip*, check it against indents and bills, and you tap ✅ *Issue slip*. Print two copies.\n"
            "• *edit PS-42* — pull back a list to change it   • *status* — where everything stands\n"
            "• *Nicobar: cement 50 bag* — enter a requirement for a site   • *find cement* — search the records"
        )
    if p.role == "office":
        return (
            "• Watch the *Kailash Material* group. When a site posts a requirement, *forward* it to me "
            "(text, photo or voice). Forward several at once if you like.\n"
            "• I log it by site and tell you when the consolidated list is ready. Tap 🖨 *Full list* to print it "
            "for Abbas. *list nicobar* prints one site.\n"
            "• When indents are approved you get 🖨 *Indents* — one PDF, one page per shop, to print.\n"
            "• *status* — where everything stands   • *records* — the records page   • *find cement* — search\n"
            "• *Nicobar: cement 50 bag* — type a requirement for a site yourself"
            + ("\n\n👁 You also get the morning list of anything stuck." if p.monitor else "")
        )
    if p.role == "approver":
        return (
            "Purchase lists come to you here, grouped by shop, with the PDF on top. Reply to the list:\n"
            "• *yes* / *haan* / 👍 — approve everything\n"
            "• *no* / *nahi* — reject\n"
            "• *3 nahi* — approve all except line 3\n"
            "• *only 1 2* — approve only lines 1 and 2\n"
            "• anything else — sent to logistics as your question\n\n"
            "• *pending* — lists waiting for you   • *report* — this month's spend   • *status* — the pipeline\n"
            "• *records* — open the records page"
        )
    if p.role == "accounts":
        return (
            "• When Abbas or Vijay hand you a shop's bill or challan, send me a 📷 *photo* of it. I match it to the "
            "approved indent and flag any price, quantity or item that doesn't match.\n"
            "• Then reply to my message with the *Tally voucher number* (or send *tally BL-12 P-345*).\n"
            + ("• 🏢 Each indent is for one company — enter the bill in that company's Tally, and I flag a bill made "
               "out to the wrong company or GSTIN.\n" if roster.multi_company else "") +
            "• When indents are approved you get 🖨 *Indents* to print.\n"
            "• *report* — spend and credit by shop   • *status* — the pipeline   • *find Om Traders* — search\n"
            "• *lists* — latest decided lists   • *PS-6* — that list's PDF and indents again"
        )
    if p.role == "buyer":
        return ("• Approved purchase indents are printed at the office. Take each indent to its shop, buy only what "
                "is on it, and bring the shop's bill or challan back to "
                + (" / ".join(x.name for x in roster.bill_recorders()) or "accounts") + ".\n"
                "• You get a short message when indents are ready to collect.")
    return ("• You get one short update at each step, with buttons to open the documents.\n"
            "• *status* — where everything stands   • *records* — the records page\n"
            "• *find cement* — search   • *report* — this month's spend   • *pending* — lists waiting for approval\n"
            "• *lists* — latest decided lists   • *PS-6* — that list's PDF again")


def split_text(text: str, limit: int = 3800) -> list[str]:
    if len(text) <= limit:
        return [text]
    parts, cur = [], ""
    for line in text.split("\n"):
        if len(cur) + len(line) + 1 > limit:
            parts.append(cur)
            cur = ""
        cur += line + "\n"
    if cur.strip():
        parts.append(cur)
    return parts
