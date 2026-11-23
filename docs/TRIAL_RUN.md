# Trial run: five people, one morning

Run the whole workflow once on real phones before the sites use it. Five people play every part. Allow about 90 minutes.

| Person | Plays | Does in the trial |
|---|---|---|
| **Vijay** | site engineer of all three sites (Chandramohan, Tambi Uncle, Sidhu) | posts requirements in the test group, confirms deliveries |
| **Abbas** | logistics | forwards posts to the Purchase Desk, types `update`, says the shops, sends delivery slips |
| **Dad** | approver | approves the purchase slip, with a note |
| **Krishna** | accounts | prints the indents, uploads the shop's challan and bills |
| **Shivank** | observer and live watcher | gets a copy of every message to and from the bot, and ticks the checklist below |

## Before the day

1. **Roster.** Copy `config/roster.trial.yaml` to `config/roster.trial.local.yaml` (git ignores `*.local.yaml`, so the numbers stay off GitHub). Fill in the five WhatsApp numbers and Dad's full name.
2. **Separate database.** Add these two lines to `.env` on the server and restart the bot:
   ```
   ROSTER_PATH=config/roster.trial.local.yaml
   DATABASE_PATH=data/trial.db
   ```
   Trial slips then start at PS-0001 and never mix with real ones. Remove both lines after the trial and restart.
3. **Keys.** Voice notes need `SARVAM_API_KEY`. Photos of handwritten lists and bills need `ANTHROPIC_API_KEY`. Without them, only typed text is read. Run `purchasebot check` on the server.
4. **A test group, not the real one.** Make a WhatsApp group "Kailash Material TEST" with Vijay, Abbas and Shivank. Don't use the real group: the site engineers would see trial requirements.
5. **Everyone:** save the Purchase Desk number and send it **hi**. This opens WhatsApp's 24-hour window, so the bot can message each person freely. Shivank's live copies need this too: if he hasn't written to the bot in 24 hours, he gets one "Live watch is paused" message instead.
6. **Shop papers.** Prepare two dummy papers on plain sheets:
   - **Om Traders delivery challan**, no rates: "Challan 77 — Cement 50 bag, Bricks 2000 nos, Welding goggles 10 nos"
   - **Hira Metals bill**, with rates and one deliberate mistake: "Bill 9001 — Sand 3 truck @ 9500, Binding wire **30** kg @ 95" (25 kg will be approved)
   - Later, an **Om Traders bill** with rates for the same items as its challan: "Bill 4521 — Cement 50 bag @ 410, Bricks 2000 @ 9, Welding goggles 10 @ 120"
7. **Optional rehearsal** on a laptop, no phones: `purchasebot simulate --roster config/roster.trial.yaml`, then type the steps below as `@vijay …`, `@abbas fwd: …`, `@dad …`, `@krishna …`.

## The script

Each step: who does what, then what should happen. Shivank ticks each line in the checklist as it happens.

**1. Requirements come in (Vijay → group → Abbas → bot)**
- 9:00 Vijay posts in the test group: *"Nicobar requirement — cement 50 bag, sand 3 truck"*. Abbas long-presses it → Forward → Purchase Desk.
- 9:30 Vijay posts a 🎙 **voice note**: *"Kamorta ke liye binding wire 25 kilo aur shuttering ply 20 sheet"*. Abbas forwards it.
- 9:35 Vijay posts a 📷 **photo** of a handwritten list headed "Diglipur": welding goggles 10, gitti 20mm 4 brass. Abbas forwards it.
- 11:00 Vijay posts *"Nicobar — bricks 2000 nos, cement 20 bag"*. Abbas forwards it.
- ✅ Abbas gets one "Logged from the group" summary per forward. The last one says *"Nicobar now has more than one requisition. Send update."* Vijay gets "Abbas logged these requirements…" for each site.

**2. One slip per site (Abbas, or anyone in the office)**
- Abbas types **update**.
- ✅ *"4 messages → 3 slips"*, then three PDFs: one requisition slip each for Nicobar, Kamorta and Diglipur. Nicobar lists both messages (9:00, 11:00). The second cement is marked *"Asked before as N1 50 bag at 9:00. Repeat or extra?"*. The bot never adds the two together.
- Abbas decides: if it's a repeat, **remove N4** (use the ref shown).

**3. Purchase slip (Abbas → Dad)**
- Abbas sends a 🎙 voice note or text: *"N1 N3 Om Traders, N2 Hira Metals, K1 Hira Metals, K2 nahi mila, D1 Om Traders, D2 not needed"* (use the refs the bot showed).
- ✅ Abbas sees the purchase slip, with the last rate per item and alerts. He taps **📤 Send for approval**.
- ✅ Dad gets the PDF, the summary and three buttons. Vijay is told K2 "not available" and D2 "not needed".

**4. Approval with a note (Dad)**
- Dad first asks something, e.g. *"bricks kitne ka hai?"* → ✅ it goes to Abbas as a question. Abbas swipes right on it and replies → ✅ Dad gets the answer.
- Dad replies on the slip: **haan, cement ka rate check karna**.
- ✅ Dad gets *"approve all … with this note on the indents?"* with **✅ Approve + note** and **💬 Only ask**. He taps Approve + note.
- ✅ One signed **indent per shop**: IND-0001-1 Om Traders, IND-0001-2 Hira Metals. Each has Dad's name, stamp, QR code and his note. Abbas gets each indent. Krishna gets them all in **one print file**. Vijay gets "approved for purchase".

**5. Printing (Krishna)**
- Krishna prints the file and taps **🖨 Printed**.
- ✅ Abbas: *"Krishna has printed the indents for PS-0001 … Collect them from the office."* A second tap says "Already marked printed".
- Optional: scan an indent's QR with a phone. ✅ The page says "Genuine and valid".

**6. Shop papers (Abbas → Krishna → bot)**
- Abbas hands the two dummy papers to Krishna. Krishna sends a 📷 photo of each to the Purchase Desk.
- ✅ Om Traders' challan is read as a **shop challan**: quantities only, *"Rates are checked when the shop's bill comes"*. Krishna taps **✅ Record challan**.
- ✅ The Hira Metals bill shows ⚠️ *"Billed 30 kg; approved 25 kg"*. Krishna taps **✅ Record bill**. Dad and Abbas get it with the ⚠️.
- Abbas sends the **same** Hira photo himself. ✅ It is refused: *"already recorded as BL-0002 by Krishna"*.

**7. Delivery slip (Abbas)**
- Abbas types:
  ```
  dispatch
  N1 N2 N3 MV Campbell Bay
  K1 Anand bus
  D1 MV Swaraj Dweep
  ```
- ✅ Three delivery slips (DSP-0001/2/3), one per site and carrier. Vijay gets each one with **All received / Short** buttons. Dad and Krishna get each delivery slip PDF.
- ✅ As soon as a shop's items are all billed (or on its challan) and on a delivery slip, Dad, Krishna and Abbas get **"IND-0001-x — bill vs delivery"** for that shop. Hira Metals shows ⚠️ *"Bought 30 kg; approved 25"* and ⚠️ *"5 kg bought but not on a delivery slip"*.

**8. Site receipts (Vijay)**
- Nicobar: tap **✅ All received**. Kamorta: tap **⚠️ Short/damaged**, reply **1-20**. Diglipur: **✅ All received**.
- ✅ The short delivery goes to Abbas, Dad **and Krishna** at once. Each shop's check goes out again with what was received: Hira shows ⚠️ *"Site received 20 of 25 kg"*.

**9. Month-end bill (Krishna)**
- Krishna sends the photo of Om Traders' bill with rates.
- ✅ It matches the same indent IND-0001-1. The challan is not counted twice, so there is no "more than approved". It is not called "expired", because the goods came on the challan in time. Then the final Om Traders check: *"✔ Everything approved was billed, sent and received"*.

**10. Anyone**
- **match PS-1**: the whole slip, line by line. **report**: the month so far. **pending**: slips waiting.

## Checklist (Shivank)

| # | Check | ✓ |
|---|---|---|
| 1 | Each forward logged under the right site; voice and photo read correctly | |
| 2 | `update`: 4 messages → 3 slips, 3 PDFs, repeat flagged (not added) | |
| 3 | Purchase slip reached Dad with last rates and alerts; Vijay told about "not available / not needed" | |
| 4 | Dad's question reached Abbas and the answer came back | |
| 5 | "haan, …" asked for one confirm tap; the note is printed on the indents | |
| 6 | One indent per shop; Krishna got one print file; "Printed" reached Abbas | |
| 7 | Shop challan recorded without rates; the bill's extra 5 kg flagged | |
| 8 | Same bill sent twice was refused | |
| 9 | Delivery slips: one per site and carrier; Vijay, Dad, Krishna each got them | |
| 10 | Bill-vs-delivery check per shop, without anyone asking | |
| 11 | Shortage reached Abbas, Dad and Krishna | |
| 12 | Month-end bill matched the same indent, not "expired", final check ✔ | |
| 13 | Every message above also reached Shivank as a 👁 Live copy | |

Also note how long each person took per step, and any message someone didn't understand. Those are what to fix before the sites start.

## After the trial

Remove `ROSTER_PATH` and `DATABASE_PATH` from `.env` and restart. The bot goes back to the real roster and the real database, and the trial records stay in `data/trial.db`.
