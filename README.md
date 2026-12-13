# Purchase Approval Bot (WhatsApp)

A WhatsApp bot that runs site purchases for a multi-site construction company, keeps a searchable record of every step, and makes leakage visible. Every item follows one traceable chain:

**Requisition → consolidated list → purchase decision → approved indent → purchase → bill + Tally voucher → Delivery Slip → signed receipt at site**

1. **Requisition.** Sites (Nicobar, Kamorta, Diglipur) keep posting in the *Kailash Material* group, as text, **voice notes in Hindi**, or **photos of handwritten lists**. **Himani or Sowmya (office)** forward each post to the bot. It logs a numbered requirement for the right site (REQ-NIC-0012, items N17, N18).
2. **Consolidated list.** The office gets one message, *"Consolidated list ready"*, with a button for an **A4 list of everything pending**, by site (or `list nicobar` for one site). They print it for **Abbas**.
3. **Decision.** Abbas and Sir decide shops, skips and prices, then Abbas tells the bot by voice or text: *"N17 N18 Om Traders 380, N19 nahi mila, N20 skip"*. The bot builds the purchase list **grouped by shop**, with the last rate paid and alerts.
4. **Approval.** Sir replies **"haan"**, **"no"** or **"3 nahi"**. The bot then issues **one signed purchase indent per shop**, carrying his name, stamp, verification code and QR, all in **one PDF with one page per shop**. Himani or Krishna prints it.
5. **Purchase.** Abbas or Vijay buys against the indents and hands the shop's bill or challan to **Krishna (accounts)**. Krishna sends a photo; the bot checks it line by line against the indent. He then replies with the **Tally voucher number**.
6. **Dispatch.** Abbas sends the site, vehicle number and items. The bot drafts the **Delivery Slip**, reconciling every item against the approved indent and the recorded bill and printing a ⚠️ on anything it can't trace. Abbas taps **Issue**, and the slip gets its number (DS-0012) and goes to the engineer, Krishna and the office.
7. **Receipt.** The engineer ticks and signs the printed slip and sends a photo. The bot reads it, the engineer confirms, and shortages go straight to Abbas and Sir. **Site stock** updates from what actually arrived.
8. **Records.** Everything is stored in one database and mirrored to **Google Sheets and Drive**. A private **records page** shows where everything stands, what's stuck, and the full trail of any item, searchable by item, site, shop, vehicle, date, or PS / BL / DS number.

```mermaid
flowchart LR
  G[Group post] -->|office forwards| R[REQ-NIC-0012<br/>N17, N18]
  R --> L[🖨 Consolidated list<br/>A4, by site]
  L --> A[Abbas + Sir decide<br/>'N17 Om 380, N18 skip']
  A --> S[PS-0042<br/>by shop + last rate]
  S --> F{Sir<br/>haan · 3 nahi}
  F -->|approved| I[Indent per shop<br/>PS-0042-1, -2]
  I --> B[Bill photo → Krishna<br/>checked vs indent<br/>+ Tally voucher]
  B --> D[Delivery Slip DS-0012<br/>vehicle · traced to bills]
  D --> E[Engineer: tick, sign,<br/>photo]
  E --> K[Records page<br/>+ Sheets + stock]
```

See [`docs/samples/`](docs/samples) for real output from the scripted demo: the A4 requirement list, the pending and signed purchase lists, the indents (one per shop per company; `PS-0002-2_indent_KC.png` is a Kailash Construction one), a Delivery Slip, the records page, and the full WhatsApp conversation.

## What stops leakage

| Leak | Control in the bot |
|---|---|
| Buying things no site asked for | Lines without a site requirement are flagged **"Not requested by any site engineer"** |
| Buying more than asked | **"Buying 60 bag; site asked for 50"** |
| Inflated rates | The approver sees the last rate paid for every item (bills + Zoho Books), and each shop bill is checked: **"Rate ₹450 is 12% above last ₹400 (Om Traders, 01 Sep)"** |
| Billing for things not approved | Each shop bill is matched to its signed indent: **"Not on indent PS-0042-1 — was not approved"**, **"Billed 60 bag; approved 50 bag"** |
| Supplying against an old or copied approval | Indents are per shop and company, signed, valid 7 days, and show **"already billed"** on the QR page once billed |
| New or friendly vendors | Vendors not on the approved list are flagged **"New vendor"** |
| Buying the same thing twice | **"Already bought 40 bag for Nicobar on 10 Oct (PS-0001)"** |
| Requirements invented at the office | Every requirement keeps the original group message and who forwarded it; the site engineer gets a copy of what was logged in their name |
| Edited or forged slips | Ed25519 signature over the exact approved contents. The QR code opens a page that shows **INVALID** if anything was changed |
| Material that never reaches site | The engineer confirms receipt. Shortages are sent to logistics **and the approver** at once |
| "He said yes on the phone" | Only the approver's WhatsApp number can approve. Every reply is stored with its message ID in the audit log |
| Approving an outdated version | Each slip has a version. Approving an old message after Abbas changed the slip does nothing |
| Dispatching what was never bought | Every Delivery Slip line is traced to an approved indent and a recorded bill: **"No shop bill recorded yet for indent PS-0042-2"**, **"Sending 60 bag; indent approved 50"**, **"Not on any approved indent"**. Alerts print on the slip itself |
| "It never reached site" | Numbered Delivery Slip with vehicle number, signed and ticked at site; the photo is kept with the record. The records page shows the full trail from the original group message |
| A bill in the wrong company's name (lost GST credit, mixed-up books) | Every item is for one company (Kailash Engineering or Kailash Construction); nothing goes for approval until it is chosen. Each indent is for one shop **and one company** and prints *Bill to* with its GSTIN. Krishna's bill is checked against it: **"Bill is made out to Kailash Engineering Company, but PS-0042-2 is for Kailash Construction"**. The Tally prompt names the company |
| The buyer approving his own bills | Bills are recorded by accounts (Krishna), not by the person who bought. Each bill gets its Tally voucher number; a reused voucher is flagged |
| Things quietly stuck | `status` and the morning list show items waiting for a decision, indents not billed, bills without a Tally voucher, goods bought but not sent, and slips not confirmed |

**Approvals are never decided by AI.** Claude only reads messy lists and notes. Approval replies are read by fixed rules ([`approval.py`](src/purchasebot/approval.py)), and anything unclear is asked again or forwarded to Abbas as a question. Voice-note approvals and 👍 reactions always need a confirm tap.

## The "Kailash Material" group stays as it is

The group keeps running the company exactly as it does now. The AI works alongside it as a **silent clerk**: it never posts in the group, reads what it is given, keeps the register, and messages only the people who need to act.

| Who | What they do |
|---|---|
| Engineers, supervisors | **Nothing new for requirements.** They keep posting in the group. Deliveries now come with a printed **Delivery Slip**: tick, sign, and send a photo of it. |
| Himani, Sowmya (office) | Forward requirement posts from the group to the Purchase Desk (select several, forward once). Print the consolidated list for Abbas, and the approved indents. **Himani** (`monitor`) also gets the morning list of anything stuck. |
| Abbas | Decides with Sir, then sends the decision by voice/text, **always naming the company** (*"Kailash Construction ke liye: …"*, or taps it). Buys against indents, hands bills to Krishna, and issues a Delivery Slip for each consignment. |
| Sir | Approves purchase lists in his chat ("haan", "3 nahi"). Hears about bills only when they don't match, and about short deliveries. |
| Krishna | Records each bill against its indent (the bot checks it is made out to the right company) and links its Tally voucher in that company's books. Receives every Delivery Slip. |
| Vijay | Collects printed indents, buys, returns bills to Krishna. |
| Shivank | One line per stage, the evening summary, `status`, and the records page. |

Each notification is a single short message with buttons that open the document (📄 list, 🖨 indents, 📄 delivery slip, 🔗 records). Ten indents arrive as **one PDF**, not ten messages.

What the AI does with it:
- reads messy posts, Hindi voice notes and handwritten-list photos into clean items for the right site
- checks every price against past purchases and flags new vendors, extra quantities and repeat buys
- matches dispatches to approved items, counts what actually arrived, and keeps site stock
- reconciles each dispatch against indents and bills before the Delivery Slip is issued
- keeps the records page, Google Sheet and Drive folder up to date
- tells each person only what they need to act on

**Why can't the bot just sit in the group?** The official WhatsApp API can't join an existing group:
- Meta's Groups API only covers groups the business number itself creates, up to 8 people, joined by invite link, and only for Official Business Accounts.
- Business-app "coexistence" numbers don't pass group messages to the API either.

A bot inside the group would have to be an unofficial "WhatsApp Web" client on a spare number. That breaks WhatsApp's terms, so the number can be banned without warning. It would also log every member's messages and phone number, so everyone in the group should be told first. It is not built. If you want it, it can be added later as a read-only extra that removes the office's forwarding; nothing else in this design would change.

Two more WhatsApp rules:
- **The bot needs its own phone number** (a new SIM). Save it as "Purchase Desk" in everyone's phone.
- **24-hour rule:** if someone hasn't messaged the bot in 24 hours, Meta only allows a pre-approved template. The bot sends a short "needs your attention" template, and one tap brings up the full slip. You submit that template in Meta once ([setup step 2](docs/SETUP.md)).

**WhatsApp, not Slack.** The bot provides the structure (numbering, segregation, approval, filing), which is the only real advantage Slack would bring. Slack's free plan also hides messages older than 90 days, which is bad for an audit trail.

## Try it now (no WhatsApp needed)

[`docs/trial.html`](docs/trial.html) is a clickable trial of the **earlier** flow (Abbas forwarding, bills by Abbas, no Delivery Slip). For the current flow, run the demo below and read [`docs/samples/whatsapp_conversation.txt`](docs/samples/whatsapp_conversation.txt).

```bash
pip install -e '.[dev]'
purchasebot demo            # office forwards → list → Abbas decides → partial approval → indents → bill + Tally → Delivery Slip → receipt
purchasebot simulate        # chat as anyone:  @himani fwd: Diglipur site requirements -- welding goggles 10 nos   @father ^ yes
pytest                      # 151 tests
```

Without `ANTHROPIC_API_KEY`, the demo and simulator use a simple offline parser that understands lines like *"cement 50 bags"*. With the key, Claude reads Hinglish, abbreviations, voice transcripts and photos.

## Going live

[`docs/SETUP.md`](docs/SETUP.md) walks through each step: the WhatsApp number and Meta app, the server (one small VPS with Docker; HTTPS is automatic), Google Drive/Sheets, and API keys. Allow about half a day, most of it waiting on Meta.

[`docs/USAGE_GUIDE.md`](docs/USAGE_GUIDE.md) is a one-page guide per person, in English and Hindi. Use it as the script for the training videos.

**Running cost (approximate):** server ₹500–800/month. WhatsApp: a few rupees a day at this volume, since only business-initiated templates are charged (check Meta's current India rate card). Claude: well under ₹1 per requirement or slip read. Sarvam: paise per voice note.

## Project layout

```
src/purchasebot/
  workflow.py     the whole flow: requirements, lists, approvals, indents, bills, Delivery Slips, receipt, stock, reminders
  records.py      pipeline counts, stuck items, search across the chain, per-item trace, the records page
  links.py        private per-person links to the records page
  approval.py     rule-based reading of "yes / no / 3 nahi / only 1 2"
  llm.py          Claude extraction (structured JSON) + offline fallback parser
  speech.py       Sarvam speech-to-text for voice notes (splits long notes with ffmpeg)
  whatsapp.py     WhatsApp Cloud API client, webhook parsing, signature check
  pdf.py          requirement list, purchase list, per-shop indents, Delivery Slip PDFs
  rates.py        last-rate lookup (strict on sizes) over bills, Zoho Books and quoted rates
  zoho.py         read-only Zoho Books sync of bill and item rates
  signing.py      Ed25519 signature + verification code
  google_sync.py  Drive uploads and Sheets upserts through a retrying queue
  app.py          webhook endpoint, /verify page, /records page, health check, scheduler
  db.py store.py  SQLite (source of truth; Sheets is a mirror)
config/roster.example.yaml   sites, people (roles: engineer, office, logistics, approver, accounts, buyer, observer), vendors
```

## Worth adding next

1. **Indents to shops on WhatsApp.** Send each shop its signed indent directly, so it arrives before Abbas does. Needs each shop's number and a second Meta template.
2. **Draft bills into Zoho Books.** Create the vendor bill in Zoho from the recorded photo, so accounts only check it instead of typing it.
3. **Weekly stock count.** Every Saturday the bot asks each engineer to count 5–10 key items. Differences from the ledger show consumption that was never reported, or theft.
4. **Approval limits.** Slips under, say, ₹5,000 could be approved by a deputy, so your father only sees the big ones. This is not built in because it invites splitting large purchases into small slips. Turn it on only with a daily cap.
5. **Accounting.** Past rates are read from Zoho Books (`bash scripts/configure.sh` connects it). Bills are now entered in Tally; if Tally is where the real rates live, the rate history should come from there instead (needs Tally's export or its XML port).
6. **Monthly shop statement check.** Each month, match every shop's statement of account against the bills recorded here. A bill on the statement that never reached Krishna is exactly the leak this catches.
