# Purchase Approval Bot (WhatsApp)

A WhatsApp bot that runs site purchases for a multi-site construction company and makes leakage visible:

1. **Site requirements** (Nicobar: Chandramohan, Kamorta: Tambi Uncle, Diglipur: Sidhu) keep coming into the *Kailash Material* group as text, **voice notes in Hindi**, or **photos of handwritten lists**. Abbas forwards each one to the bot (KEC Purchase Desk). The bot logs it under the right site with item refs (N17, K4, D9).
2. **`update`**: anyone in the office types it and the day's messages become **one requisition slip per site**. Four messages (Nicobar 9:00, Kamorta 9:30, Diglipur 9:35, Nicobar 11:00) become three slips. Refs stay the same. An item a site asked for twice is flagged, never silently added up.
3. **Purchase slip.** Abbas says (usually by voice) **which shop** each item comes from, with no prices: *"N17 N18 Om Traders, N19 nahi mila, N20 already sent"*.
4. **Approval.** Dad gets the slip on WhatsApp as a PDF plus a summary: per site, each item's shop and the **last rate paid** (from recorded bills and Zoho Books), an estimate, and alerts. He replies **"haan"**, **"no"**, **"3 nahi"**, or **"haan, cement ka rate check karna"**. The last one approves with his note printed on the indents, after one confirm tap.
5. **Indents.** On approval the bot issues **one signed indent per shop** (no prices), with his name, initials stamp, note, verification code and QR code. Abbas gets them, and **Krishna (accounts) gets one print file**. She prints it, hands it to Abbas and taps **🖨 Printed**; Abbas is told.
6. **Shop's challan or bill.** After buying, Abbas gives the shop's paper to Krishna, who sends a photo. Abbas can also send it from the shop. The bot reads it and checks it against the indent: items not approved, more than approved, rate above last time, total not adding up. A **challan** (no rates) and the shop's later **bill** match the same indent without counting twice. The same bill can't be recorded twice.
7. **Delivery slip.** Abbas says how each item goes: *"dispatch N17 N18 MV Campbell Bay / K4 Anand bus"*. One delivery slip (PDF) per site and carrier goes to the site engineer, Dad and Krishna. The engineer taps **All received** or reports a shortage, which goes to Abbas, Dad and Krishna. **Site stock** updates from what actually arrived.
8. **Bill vs delivery.** For each shop's indent the bot compares the bill, the delivery slip and what the site received, and sends ✅ / ⚠️ to Dad, Krishna and Abbas without being asked. `match PS-42` shows it any time.
9. Everything is filed in **Google Drive** and logged in a **Google Sheet** (Purchase Register, Bills, Requisitions, Dispatches, Stock Ledger, Stock Summary, Audit Log).

```mermaid
flowchart LR
  E[Engineer posts<br/>in the group] -->|Abbas forwards| R[REQ per message]
  R -->|update| RS[One requisition<br/>slip per site]
  RS --> A[Abbas: shop per item]
  A --> S[Purchase slip PS-0042<br/>shop + last rate + alerts]
  S --> F{Dad<br/>haan · 3 nahi · haan + note}
  F -->|question| A
  F -->|approved| P[One signed indent per shop]
  P --> K[Krishna prints<br/>→ Abbas buys]
  K --> B[Shop challan / bill<br/>checked vs indent]
  K --> D[Delivery slip<br/>per site + carrier]
  D --> G[Engineer: All received / short]
  B --> C[Bill vs delivery<br/>per shop → Dad, Krishna]
  D --> C
  G --> C
  G --> ST[Site stock]
```

See [`docs/samples/`](docs/samples) for real output from the scripted demo: a requisition slip, a pending purchase slip, the signed slip, a shop's indent and the print file of all indents, a delivery slip, and the full WhatsApp conversation. **[`docs/TRIAL_RUN.md`](docs/TRIAL_RUN.md)** is the script for a five-person trial on real phones before the sites start.

## What stops leakage

| Leak | Control in the bot |
|---|---|
| Buying things no site asked for | Lines without a site requirement are flagged **"Not requested by any site engineer"** |
| Buying more than asked | **"Buying 60 bag; site asked for 50"** |
| Inflated rates | The approver sees the last rate paid for every item (bills + Zoho Books), and each shop bill is checked: **"Rate ₹450 is 12% above last ₹400 (Om Traders, 01 Sep)"** |
| Billing for things not approved | Each shop bill or challan is matched to its signed indent: **"Not on indent IND-0042-1 — was not approved"**, **"Billed 60 bag; approved 50 bag"** |
| Billing twice for the same goods | The shop's challan and its later bill count once; the same bill number from the same shop is refused the second time |
| Billed but not sent, or sent but never billed | Per shop, bill vs delivery slip vs site receipt: **"5 kg bought but not on a delivery slip"**, **"Sent 50 bag with no shop bill or challan recorded"** |
| Supplying against an old or copied approval | Indents are per shop, signed, valid 7 days, and show **"already supplied"** on the QR page once the shop's challan or bill is in |
| New or friendly vendors | Vendors not on the approved list are flagged **"New vendor"** |
| Buying the same thing twice | **"Already bought 40 bag for Nicobar on 10 Oct (PS-0001)"** |
| Requirements invented at the office | Requirements Abbas types on a site's behalf are marked and flagged |
| Edited or forged slips | Ed25519 signature over the exact approved contents. The QR code opens a page that shows **INVALID** if anything was changed |
| Material that never reaches site | The engineer confirms receipt. Shortages are sent to logistics **and the approver** at once |
| "He said yes on the phone" | Only the approver's WhatsApp number can approve. Every reply is stored with its message ID in the audit log |
| Approving an outdated version | Each slip has a version. Approving an old message after Abbas changed the slip does nothing |

**Approvals are never decided by AI.** Claude only reads messy lists and notes. Approval replies are read by fixed rules ([`approval.py`](src/purchasebot/approval.py)), and anything unclear is asked again or forwarded to Abbas as a question. Voice-note approvals and 👍 reactions always need a confirm tap.

## The "Kailash Material" group stays as it is

The group keeps running the company exactly as it does now. The AI works alongside it as a **silent clerk**: it never posts in the group, reads what it is given, keeps the register, and messages only the people who need to act.

| Who | What they do |
|---|---|
| Engineers, supervisors | **Nothing new.** They keep posting requirements in the group (text, photos, voice notes). When the delivery slip comes, they tap **✅ All received** (or report a shortage). If they forget, they get one reminder after 2 days. |
| Abbas | Forwards the requirement posts from the group as they come; the bot logs each under its site. **`update`** turns them into one requisition slip per site. He says the shop per item (`N12 Om Traders`), gets one indent per shop after approval, and sends the **delivery slip** (`dispatch N12 N13 MV Campbell Bay`). Each morning he gets **today's list**: what each site is waiting for, how long, and what's approved but not sent. |
| Dad | Purchase slips with last rates and alerts arrive in his chat with the Purchase Desk. He replies as he does in the group ("haan", "3 nahi", "haan, cement ka rate check karna"). He also gets the shop bills, delivery slips, shortages and the bill-vs-delivery check per shop. Each evening, a **site-by-site summary**. |
| Krishna (accounts) | Prints the indents (one file per approved slip) and taps **🖨 Printed**. Uploads the shop's challans and bills. Gets the delivery slips, shortages and the bill-vs-delivery check per shop: what to look at before paying a shop. |

What the AI does with it:
- reads messy posts, Hindi voice notes and handwritten-list photos into clean items for the right site
- checks every price against past purchases and flags new vendors, extra quantities and repeat buys
- matches dispatches to approved items, counts what actually arrived, and keeps site stock
- keeps the Google Sheet and Drive folder up to date
- tells each person only what they need to act on

**Why can't the bot just sit in the group?** The official WhatsApp API can't join an existing group:
- Meta's Groups API only covers groups the business number itself creates, up to 8 people, joined by invite link, and only for Official Business Accounts.
- Business-app "coexistence" numbers don't pass group messages to the API either.

A bot inside the group would have to be an unofficial "WhatsApp Web" client on a spare number. That breaks WhatsApp's terms, so the number can be banned without warning. It would also log every member's messages and phone number, so everyone in the group should be told first. It is not built. If you want it, it can be added later as a read-only extra that removes Abbas's forwarding; nothing else in this design would change.

Two more WhatsApp rules:
- **The bot needs its own phone number** (a new SIM). Save it as "Purchase Desk" in everyone's phone.
- **24-hour rule:** if someone hasn't messaged the bot in 24 hours, Meta only allows a pre-approved template. The bot sends a short "needs your attention" template, and one tap brings up the full slip. You submit that template in Meta once ([setup step 2](docs/SETUP.md)).

**WhatsApp, not Slack.** The bot provides the structure (numbering, segregation, approval, filing), which is the only real advantage Slack would bring. Slack's free plan also hides messages older than 90 days, which is bad for an audit trail.

## Try it now (no WhatsApp needed)

Open [`docs/trial.html`](docs/trial.html) in a browser for a guided, clickable trial run: the group, Abbas's chat, Dad's chat and each engineer's chat side by side, with the register, slips, dispatches and stock updating live.

```bash
pip install -e '.[dev]'
purchasebot demo            # scripted run: 3 sites → slip → question → partial approval → delivery → stock
purchasebot simulate        # chat as anyone:  @abbas fwd: Diglipur site requirements -- welding goggles 10 nos   @father ^ yes
purchasebot simulate --roster config/roster.trial.yaml   # rehearse the five-person trial
pytest                      # 140 tests
```

Without `ANTHROPIC_API_KEY`, the demo and simulator use a simple offline parser that understands lines like *"cement 50 bags"*. With the key, Claude reads Hinglish, abbreviations, voice transcripts and photos.

## Going live

[`docs/SETUP.md`](docs/SETUP.md) walks through each step: the WhatsApp number and Meta app, the server (one small VPS with Docker; HTTPS is automatic), Google Drive/Sheets, and API keys. Allow about half a day, most of it waiting on Meta.

[`docs/USAGE_GUIDE.md`](docs/USAGE_GUIDE.md) is a one-page guide per person, in English and Hindi. Use it as the script for the training videos.

**Running cost (approximate):** server ₹500–800/month. WhatsApp: a few rupees a day at this volume, since only business-initiated templates are charged (check Meta's current India rate card). Claude: well under ₹1 per requirement or slip read. Sarvam: paise per voice note.

## Project layout

```
src/purchasebot/
  workflow.py     the whole flow: requirements, slips, approvals, dispatch, delivery, stock, reminders
  approval.py     rule-based reading of "yes / no / 3 nahi / only 1 2"
  llm.py          Claude extraction (structured JSON) + offline fallback parser
  speech.py       Sarvam speech-to-text for voice notes (splits long notes with ffmpeg)
  whatsapp.py     WhatsApp Cloud API client, webhook parsing, signature check
  pdf.py          purchase slip, per-shop indent (and print file), requisition slip, delivery slip, requirement list
  recon.py        bill vs delivery slip vs site receipt, per indent
  watch.py        live copies of every message for watchers (watch: true in the roster)
  rates.py        last-rate lookup (strict on sizes) over bills, Zoho Books and quoted rates
  zoho.py         read-only Zoho Books sync of bill and item rates
  signing.py      Ed25519 signature + verification code
  google_sync.py  Drive uploads and Sheets upserts through a retrying queue
  app.py          webhook endpoint, /verify page, health check, scheduler
  db.py store.py  SQLite (source of truth; Sheets is a mirror)
config/roster.example.yaml   sites, people, phone numbers, vendors
```

## Worth adding next

1. **Indents to shops on WhatsApp.** Send each shop its signed indent directly, so it arrives before Abbas does. Needs each shop's number and a second Meta template.
2. **Draft bills into Zoho Books.** Create the vendor bill in Zoho from the recorded photo, so accounts only check it instead of typing it.
3. **Weekly stock count.** Every Saturday the bot asks each engineer to count 5–10 key items. Differences from the ledger show consumption that was never reported, or theft.
4. **Approval limits.** Slips under, say, ₹5,000 could be approved by a deputy, so your father only sees the big ones. This is not built in because it invites splitting large purchases into small slips. Turn it on only with a daily cap.
5. **Accounting.** Past rates are read from Zoho Books (`bash scripts/configure.sh` connects it; choose the construction company's organisation).
