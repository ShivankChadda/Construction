# How to use the Purchase Desk — उपयोग गाइड

Save the bot's number as **Purchase Desk**. Send **hi** at any time to see your own help message.
बॉट का नंबर **Purchase Desk** नाम से सेव करें। कभी भी **hi** भेजें — आपकी मदद का मैसेज आ जाएगा।

**The flow — पूरा तरीका**

```
Site engineer posts in Kailash Material group
  → Abbas forwards to Purchase Desk          (one requisition per message)
  → "update"                                 (one requisition slip per site)
  → Abbas says the shop for each item         → purchase slip PS-42 → Dad
  → Dad: haan / 3 nahi / haan + note          → one signed indent per shop (IND-0042-1, -2 …)
  → Krishna prints the indents → Abbas buys
  → shop's challan or bill → Krishna uploads  → checked against the indent
  → Abbas: delivery slip (how each item goes) → Dad, Krishna, site engineer
  → site: All received / Short                → bill vs delivery check, per shop
```

Words used: **indent** = our signed order to a shop (no prices). **Challan** = the shop's delivery paper (quantities only). **Bill** = the shop's paper with rates.
शब्द: **इंडेंट** = दुकान के लिए हमारा साइन किया हुआ ऑर्डर। **चालान** = दुकान का माल वाला कागज़ (बिना रेट)। **बिल** = रेट वाला कागज़।

---

## Site engineers — साइट इंजीनियर (Chandramohan · Tambi Uncle · Sidhu)

**Keep posting in the Kailash Material group as you do now.** Abbas forwards your requirement to the Purchase Desk.
**ग्रुप में पहले की तरह लिखते रहिए।** अब्बास आपकी ज़रूरत Purchase Desk को भेज देंगे।

- You get a message when your requirement is logged, approved, or marked "not available" / "already sent". If anything is wrong, tell Abbas.
- **When material is sent you get the delivery slip** (PDF): what was sent, by which ship or bus, from which shop. When it arrives:
  - everything came → tap **✅ All received**
  - something short or damaged → tap **⚠️ Short/damaged** and write what came, e.g. `1-45, 3-0` (line 1: 45 came, line 3: nothing)

  सब आ गया तो **All received** दबाएँ। कम आया तो **Short/damaged** दबा कर लिखें क्या आया। कमी की खबर अब्बास, पापा और कृष्णा को तुरंत जाती है।
- Optional: send your list straight to the Purchase Desk (text, 🎙 voice, 📷 photo), then tap **✅ Confirm**. If you look after more than one site, say which: *Nicobar: cement 50 bag*.
- `stock` · `used 10 bag cement` · `status` · `received`

---

## Abbas — logistics

**1. Requirements — ज़रूरतें**
- In the group, long-press a requirement post (tick others too) → **Forward → Purchase Desk**. Text, photos and voice notes are all fine. Each message is logged under its site with refs like **N17**.
- **`update`** — whenever you want: all the messages so far become **one requisition slip per site** (PDF for each). Refs don't change. If a site asked for the same thing twice, it's marked *"Asked before … Repeat or extra?"*. Send `remove N21` if it was a repeat.
- `N12 60 bag` fixes a quantity · `remove N12` removes an item · `list` gives all open items with one PDF for the market.

**2. Purchase slip — ख़रीद की स्लिप**
- Say the shop for each item (🎙 voice is fine, **no prices needed**):
  ```
  N17 N18 Om Traders
  N19 se N22 Hira Metals
  N23 nahi mila            (not available — stays pending)
  N24 already sent MV Campbell Bay
  N25 not needed
  ```
- Check the slip (last rate, alerts), then **📤 Send for approval**. When Dad asks something, **reply to that message** (swipe right). `edit PS-42` pulls a slip back.

**3. Indent — इंडेंट**
- After approval you get **one signed indent per shop**. Krishna prints them and tells you (*"Collect them from the office"*). You can also show the PDF on your phone. The shop supplies only what's on its indent.

**4. Bill or challan — बिल या चालान**
- Give the shop's **challan or bill** to Krishna; she uploads it. Or send a 📷 photo yourself from the shop. Then a problem (extra quantity, higher rate, item not approved) shows up before you leave the counter. The same bill can't be recorded twice.

**5. Delivery slip — डिलीवरी स्लिप**
- When things are loaded, say how each item goes, one line per ship / bus:
  ```
  dispatch
  N17 N18 MV Campbell Bay
  K4 Anand bus
  D9 D10 MV Swaraj Dweep
  ```
  One delivery slip per site and carrier goes to the site, Dad and Krishna. Forwarding your usual dispatch post from the group (photo + caption) still works too.
- `match PS-42` — shop bill vs delivery slip vs what the site received, line by line.
- `slips` · `stock`

---

## Dad — approver · मंज़ूरी

Each purchase slip comes as a **PDF + summary + buttons**, grouped by site, with the **shop** and the **last rate paid** for each item. Lines with ⚠️ need a look.

| You send — आप भेजें | Result — नतीजा |
|---|---|
| **haan** / **yes** / **ok** / tap ✅ | Everything approved — सब मंज़ूर |
| **haan, cement ka rate check karna** | Approve **with a note**: one tap to confirm. The note is printed on every indent — नोट के साथ मंज़ूर |
| **nahi** / **no** / tap ❌ | Everything rejected — सब नामंज़ूर |
| **3 nahi** | All approved except line 3 |
| **only 1 2** / **sirf 1 2** | Only lines 1 and 2 |
| Anything else, e.g. *"bricks kitne ka hai?"* | Goes to Abbas as your question; the slip keeps waiting |

- Partial approvals, notes and 🎙 voice replies always ask for one **Confirm** tap.
- If several slips are waiting, reply on the slip's own message, or write `yes PS-42`.
- You also get: every **shop bill / challan** checked against your approval, every **delivery slip**, any **short delivery**, and per shop a **bill vs delivery** check (✅ match / ⚠️ to check).
- `update` · `match PS-42` · `pending` · `report`

Your name, initials stamp and a verification code go only on what you approved. आपकी "हाँ" के बिना किसी इंडेंट पर आपका नाम नहीं आता।

---

## Krishna — accounts · अकाउंट्स

1. **Indents to print.** When Dad approves, you get one PDF with all the indents for that slip (one page per shop). Print it, give it to Abbas, tap **🖨 Printed**. Abbas is told.
2. **Shop papers.** For every **challan or bill** Abbas gives you, send a 📷 photo (or PDF) to the Purchase Desk. Several pages: send them one after another. The bot reads it and checks it against the indent: not approved, more than approved, rate above last time, total not adding up. Tap **✅ Record**. A challan without rates is recorded as a challan. The bill that comes later (even at month end) is matched to the same indent.
3. **Before paying a shop**, look at its **bill vs delivery** check: billed = sent = received. ⚠️ lines → ask Abbas.
- `match PS-42` · `report` (spend and credit by shop) · `pending` · `update`

---

## Shivank — observer

- Gets approved slips and the evening summary.
- With `watch: true` in the roster: a **👁 Live** copy of every message to and from the Purchase Desk, with all PDFs and photos. Send the bot any message once a day to keep it flowing.

---

## Video script outline (Hindi, 2–3 minutes per person)

1. Everyone: save the Purchase Desk number and send "hi".
2. Engineers: keep posting in the group; when the 🚚 delivery slip comes, tap "All received" (or "Short/damaged" and type `1-45`).
3. Abbas: forward group posts → `update` → voice note with the shops → Send. After approval: collect indents from Krishna, buy, hand the papers to Krishna, send `dispatch N17 N18 MV Campbell Bay`.
4. Dad: open the PDF, reply "haan" (or "haan, <note>" → Confirm). Show the indent with his name, stamp and note.
5. Krishna: print the indents → Printed. Photograph a shop challan and a bill → Record. Show the bill-vs-delivery check.
