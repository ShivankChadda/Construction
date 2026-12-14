# How to use the Purchase Desk — उपयोग गाइड

Save the bot's number as **Purchase Desk**. Send **hi** at any time to see your own help message.
बॉट का नंबर **Purchase Desk** नाम से सेव करें। कभी भी **hi** भेजें — आपकी मदद का मैसेज आ जाएगा।

**The chain every item follows — हर सामान का रास्ता:**
Requisition (REQ) → consolidated list → Abbas + Sir decide → purchase list PS-0042 → approval → one **purchase indent** per shop per company (PS-0042-1, -2 …) → shop bill (BL-…) + Tally voucher → **Delivery Slip** (DS-…) → signed copy back from site.
Every step has a number, a person, and a record you can search later.

**Two companies — दो कंपनियाँ:** every purchase is for **Kailash Engineering Company (KEC)** or **Kailash Construction (KC)**. The indent says *Bill to* that company with its GSTIN, and the shop's bill must be made out to it — that is what decides whose GST credit it is. The bot does not let a list go for approval until every item has a company.
हर ख़रीद या तो **KEC** या **KC** के लिए है। इंडेंट पर उसी कंपनी का नाम और GSTIN छपता है, और दुकान का बिल उसी नाम से बनना चाहिए। कंपनी बताए बिना लिस्ट मंज़ूरी के लिए नहीं जाएगी।

The bot never posts in the group. Each person gets **one short message per step** with buttons to open the documents (📄 list, 🖨 indents, 📄 delivery slip, 🔗 records).

**A short "Your KEC purchase order has an update" message? Tap _Show details_.** WhatsApp only lets the bot send full messages to people who have written to it in the last 24 hours. The bot keeps what it couldn't send, and the tap delivers it. छोटा मैसेज आए तो **Show details** दबाएँ — रुके हुए मैसेज आ जाएँगे।

---

## Site engineers — साइट इंजीनियर (Chandramohan, Sidhu, Tambi Uncle …)

**Keep posting in the Kailash Material group as you do now.** The office forwards your requirement to the Purchase Desk, and you get a copy of what was logged. If anything is wrong, tell the office.
**ग्रुप में पहले की तरह लिखते रहिए।** ऑफिस आपकी ज़रूरत Purchase Desk को भेज देगा।

**When material arrives — माल पहुँचने पर**
Every consignment comes with a printed **Delivery Slip** (DS-0012) listing each item, its indent and shop bill.
1. Check each item against the slip and **tick the box** — हर आइटम मिलाइए, ✔ लगाइए
2. Write the **quantity received** and anything short or damaged — कम या टूटा हो तो लिखिए
3. **Sign** the slip — साइन कीजिए
4. Send a 📷 **photo of the signed slip** to the Purchase Desk — साइन की हुई स्लिप की फोटो भेजिए

The bot reads your ticks and quantities and shows what it understood. Tap **✅ Correct, record** (or **✏️ Correct it** and type e.g. `2-45`).
The photo is kept forever as proof of what reached site.

No printout at site? Tap **✅ All received** or **⚠️ Short/damaged** on the delivery message, then send the signed-slip photo later.

Other commands: `stock` — site stock · `used 10 bag cement` — record usage · `received` — deliveries due · `status`

---

## Himani, Sowmya — office (ऑफिस)

**Your job: every requirement in the group reaches the bot, and the lists get printed.**

1. **Watch the Kailash Material group.** When a site posts a requirement, **long-press it → Forward → Purchase Desk**. Select several posts at once if you like (text, photo and voice notes all work).
   If a post doesn't say the site, type it first: `Kamorta: binding wire 25 kg`.
2. The bot logs each one under its site (REQ-NIC-0012, items N17, N18 …) and replies **once**: *"📋 Consolidated list ready"* with a **🖨 Full list (A4)** button.
   Tap it, print, and give it to Abbas. `list nicobar` prints one site only.
3. When Sir approves, you get **🖨 Indents** — **one PDF, one page per shop**. Print it; Abbas or Vijay collects the pages.
4. A shop bill reaches you by mistake? Send it on to Krishna — bills are recorded by accounts.

Commands: `status` — where everything stands · `records` — open the records page · `find cement` — search

**Himani (monitor):** each morning you get the list of anything stuck — a requirement nobody decided on, an indent not billed, a slip not confirmed. Chase the person named. That is the whole job of overseeing.

---

## Abbas — logistics

**Decide — तय करना**
- Take the printed consolidated list to Sir. Mark on it which shop, which to skip, and the agreed rates.
- Then tell the bot, by 🎙 voice note or text, in one go:
  ```
  N17 N18 Om Traders 380
  N19 se N22 Hira Metals
  N23 nahi mila            (not available — stays pending)
  N24 already sent MV Campbell Bay
  N25 skip                 (not buying — also "mat lo", "not needed")
  ```
  Rates and specs are optional; add them when you negotiated one.
- **Always say the company — कंपनी ज़रूर बताएँ.** For the whole message: start with *"Kailash Construction ke liye:"* (or *"sab KEC ke liye"*). For one item: add it at the end, *"N19 Hira Metals KC"*. Forgot? The bot shows two buttons — **Kailash Engineering** / **Kailash Construction** — tap one for the rest. *"N19 KEC"* changes one item later.
  ```
  Kailash Construction ke liye:
  N17 N18 Om Traders 380
  KEC:
  N19 se N22 Hira Metals
  ```
- The bot shows the purchase list **grouped by shop and company** (each = one indent) with the last rate paid and alerts. One shop for both companies = **two indents**, and the shop makes **two bills**. Tap **📤 Send for approval**.
- ⚠️ *"Diglipur is a Kailash Construction project; this is for Kailash Engineering"* — the bot noticed an item bought for the other company than usual. Check it; it is allowed if that is what you meant.
- When Sir asks something, **reply to that message** (swipe right). `edit PS-42` pulls a list back to change it.

**Buy — ख़रीदना**
- After approval, Himani or Krishna prints **one indent per shop per company**. Take each indent to its shop. Buy **only what is on it**, and ask the shop to **make the bill out to the company printed under *Bill to*** — one bill per indent.
- Bring every **bill / challan** back and give it to **Krishna**. You don't send bill photos any more.

**Dispatch — माल भेजना**
- When the consignment is loaded, send:
  `dispatch PS-42 Nicobar MV Campbell Bay AN01F3868`  (all approved items of that list for Nicobar), or
  `dispatch Nicobar AN01F3868` with the items on the next lines, or a 📷 photo of your loading list.
- The bot drafts the **Delivery Slip**: every item with its indent, shop and bill. Anything it can't trace (not on an approved indent, more than bought, no bill yet) is marked ⚠️.
- Send the vehicle number if you forgot it. Tap **✅ Issue slip**. The slip gets its number (DS-0012) and goes to the site engineer; Krishna and the office get a copy.
- **Print two copies.** One travels with the goods for the engineer to tick and sign.

Commands: `list` · `status` · `slips` · `stock` · `find cement` · `Nicobar: cement 50 bag` (type a requirement)

---

## Sir — approver (मंज़ूरी)

Each purchase list comes as **a PDF + a summary + buttons**, grouped **by shop**. Every line shows the site, the last rate paid, and ⚠️ alerts (new shop, more than the site asked for, bought recently, rate above last time).
हर लिस्ट दुकान के हिसाब से आएगी — हर आइटम की साइट और पिछला रेट। ⚠️ वाली लाइन ध्यान से देखें।

| You send — आप भेजें | Result — नतीजा |
|---|---|
| **haan** / **yes** / **ok** / tap ✅ | Everything approved — सब मंज़ूर |
| **nahi** / **no** / tap ❌ | Everything rejected — सब नामंज़ूर |
| **3 nahi** | All approved except line 3 — लाइन 3 छोड़ कर सब मंज़ूर |
| **only 1 2** / **sirf 1 2** | Only lines 1 and 2 — सिर्फ 1 और 2 |
| Anything else, e.g. *"cement 420 kyun?"* | Sent to Abbas as your question — अब्बास को सवाल चला जाएगा |

- A partial approval or a voice reply asks you to tap **Confirm** once.
- Each shop heading shows the company (🏢 Kailash Engineering / Kailash Construction); the summary has a *By company* line.
- On approval, **one purchase indent per shop per company** is issued with your name, stamp, date and a verification code + QR. Nothing carries your name without your "yes".
- You only hear about bills that **don't match** your approval (extra item, more quantity, higher rate) and about **short deliveries**. Clean bills don't disturb you.
- `pending` — lists waiting · `report` — this month's spend · `status` — the pipeline · `records` — the records page

---

## Krishna — accounts (हिसाब)

1. Abbas or Vijay hand you the shop's **bill / challan**. Send a 📷 **photo** of it to the Purchase Desk (or type it: `Bill 5120` and the lines).
2. The bot matches it to the approved indent and shows each line: ✅ matches, or ⚠️ not on the indent / more than approved / rate above last time / total doesn't add up. Tap **✅ Record bill**.
   Problems go to Abbas and Sir automatically.
   It also reads **who the bill is made out to** (name and GSTIN). ⚠️ *"Bill is made out to Kailash Engineering Company, but PS-42-2 is for Kailash Construction"* — **send it back to the shop for correction before it goes into Tally.** Same shop, two indents? The name on the bill tells the bot which one; write the indent number in the photo caption if it asks.
3. Enter it in Tally **under the company the bot names** (*"When it's entered in Tally under Kailash Construction…"*), then **reply to the bot's message with the Tally voucher number** (or send `tally BL-12 P-345`). The bot warns if the same voucher was used before.
4. You receive every **Delivery Slip** — check that what left matches what you recorded.

Commands: `report` — spend by company, site and shop · `status` · `find Om Traders` · `records` (filter by company) · `lists` — latest decided lists · `PS-6` — that list's PDF and indents again

---

## Vijay — buyer

Collect the printed indents at the office. At each shop, hand over its indent, buy **only what is on it**, and bring the shop's **bill or challan back to Krishna**. You get a short message when indents are ready.

---

## Shivank (and anyone overseeing) — records

- Each stage sends you **one line** with buttons: list sent for approval, approved, bill recorded, delivery slip issued, delivery received (and verified once the signed slip comes). New requisitions come in the evening summary and on the records page, not one message each.
- `status` — counts at every stage: waiting for decision, waiting for approval, indents not billed, bills without Tally voucher, bought not dispatched, in transit, received.
- `records` (or the **🔗 Records** button) opens the **records page**, a private link for you only:
  - **Where everything stands** — the same counts, plus **Needs attention** (anything stuck too long)
  - **Search** — item, site, shop, vehicle number, PS-0042, PS-0042-1, BL-0007, DS-0003, N17, with a date range
  - Tap an item → its **full record**: requisition (with the original message), purchase list, approval and indent, shop bill and Tally voucher, delivery slip and vehicle, and the **signed copy from site**. Every PDF and photo opens from there.
- Every evening: a summary with the pipeline and a records link.

**If someone says "it never reached site":** search the item or the DS number, open it, and show the six steps.

---

## Video script outline (Hindi, 2–3 minutes per person)

1. Everyone: save the Purchase Desk number and send "hi" (show the help reply).
2. Office: forward a group post → tap **Full list** → print. Later tap **Indents** → print.
3. Abbas: voice note with **company** / shops / skip / rates (*"Kailash Construction ke liye…"*) → **Send for approval**. Later: `dispatch PS-42 Nicobar AN01F3868` → **Issue slip** → print two copies.
4. Sir: open the PDF, reply "haan" or "3 nahi".
5. Krishna: photo of a bill → check the *made out to* line → **Record bill** → enter in Tally under that company → reply with the voucher number.
6. Engineers: tick and sign the Delivery Slip, send its photo, tap **Correct**.
