# How to use the Purchase Desk — उपयोग गाइड

Save the bot's number as **Purchase Desk**. Send **hi** at any time to see your own help message.
बॉट का नंबर **Purchase Desk** नाम से सेव करें। कभी भी **hi** भेजें — आपकी मदद का मैसेज आ जाएगा।

---

## Site engineers — साइट इंजीनियर

**Keep posting in the Kailash Material group as you do now.** Abbas forwards your requirement to the Purchase Desk.
**ग्रुप में पहले की तरह लिखते रहिए।** अब्बास आपकी ज़रूरत Purchase Desk को भेज देंगे।

You will get a message when the bot logs your requirement (*"Abbas logged this requirement from the group"*). If anything is wrong, tell Abbas.

**When material is dispatched — माल भेजे जाने पर**
The Purchase Desk sends you the list: what was sent, with whom (Prem by ship, Anand Bus…) and where to collect it.
When it arrives:
- everything came → tap **✅ All received**
- something short or damaged → tap **⚠️ Short/damaged** and write what came, e.g. `1-45, 3-0` (line 1: 45 came, line 3: nothing)

सब आ गया तो **All received** दबाएँ। कम आया तो **Short/damaged** दबा कर लिखें क्या आया।
**This is the only new thing you have to do.** — बस यही एक नया काम है।

**Optional — message the Purchase Desk directly — चाहें तो सीधे भी भेज सकते हैं**
- Send your list as text, a 🎙 voice note, or a 📷 photo. Check it, then tap **✅ Confirm**.
- `stock` — site stock · `used 10 bag cement` — record usage · `received` — deliveries due

---

## Abbas — logistics

**From the group — ग्रुप से** (once or twice a day — दिन में एक-दो बार)
- In the group, **long-press one requirement post, tick all the other new ones, then Forward → Purchase Desk**. Text, photos and voice notes can all go together.
- The bot logs each one under its site and sends you **one summary**. If a post doesn't say which site, tap the site button. Chat and reminders are skipped automatically.
- Wrong quantity? Send `N12 60 bag`. Not needed? Send `remove N12`.
- After you post a dispatch in the group (photo of the list + caption like *"Car Nicobar Sector – items handed over to Prem in ship"*), **forward that post too**. The bot reads the items and asks the site to confirm receipt.
- Every morning you get **today's list**: what each site is waiting for, how many days, and what's approved but not dispatched.

**Purchase list — in your chat with the bot — ख़रीद की लिस्ट**
- `list` — all open requirements by site, with a PDF to take to the market.
- Say **which shop for each item**. A 🎙 voice note is fine; **no prices needed** (add one only if you already know it).
  For items you are not buying now, say why:
  ```
  N17 N18 Om Traders
  N19 se N22 Hira Metals
  N23 nahi mila            (not available — stays pending)
  N24 already sent MV Campbell Bay
  N25 not needed
  ```
  The bot shows the list with the **last rate paid** for each item and any alerts (new shop, more than asked,
  bought recently). Then tap **📤 Send for approval**. Sites are told about the not-available / already-sent items.
- When Dad asks something, **reply to that message** (swipe right). Your answer goes back to him.
- **A question for Sir?** Just type it, or send a voice note: *"Monday cement jayega? Hira se binding wire kitna lena hai?"* Several messages in a row go together as one. Sir's reply comes back in your chat; reply on it to continue. — सर से कुछ पूछना हो तो बस लिख दें या बोल दें, जवाब यहीं आएगा।
- `edit PS-42` — pull a list back to change it.
- **After approval you get one signed challan per shop.** Show each at its shop (on the phone or printed).
  The shop supplies only what is on its challan, on credit. The shopkeeper can scan the QR to check it.
- **After buying, send a 📷 photo of the shop's bill** (caption "bill", or the bot asks). The bot reads it and checks it
  against the challan: items not approved, more than approved, rate higher than last time, total not matching.
  Tap **✅ Record bill** — it goes to Dad and accounts, and the rates are saved for next time.
  Several pages? Send them one after another within 15 minutes.
- `dispatch PS-42 Nicobar MV Campbell Bay` — another way to record a dispatch, if you didn't post one in the group.
- `slips` — recent lists · `stock` — stock at all sites

---

## Approver — मंज़ूरी देने वाले

Each purchase list comes as a **PDF + a summary + buttons**, grouped by site. Every line shows the **shop** Abbas chose and the **last rate paid** for that item (from earlier bills and Zoho Books), with an estimated value. Lines with ⚠️ need a look: new shop, more than the site asked for, bought recently, or a quoted price above last time. Items Abbas is *not* buying now (not available, already sent, not needed) are listed at the end.
हर लिस्ट PDF और सारांश के साथ आएगी — हर आइटम की दुकान और पिछला रेट। ⚠️ वाली लाइन ध्यान से देखें।

**Reply to the slip — स्लिप के मैसेज पर जवाब दें:**

| You send — आप भेजें | Result — नतीजा |
|---|---|
| **haan** / **yes** / **ok** / **Abbas do it** / tap ✅ | Everything approved — सब मंज़ूर |
| **nahi** / **no** / tap ❌ | Everything rejected — सब नामंज़ूर |
| **3 nahi** | All approved except line 3 — लाइन 3 छोड़ कर सब मंज़ूर |
| **only 1 2** / **sirf 1 2** | Only lines 1 and 2 approved — सिर्फ 1 और 2 |
| Anything else, e.g. *"cement 420 kyun?"* | Sent to Abbas as your question; the slip keeps waiting — अब्बास को सवाल चला जाएगा |

- For a partial approval (some lines only), the bot asks you to tap **Confirm** once.
- A 🎙 voice reply also works. The bot shows what it heard and asks you to tap **Confirm**.
- If several slips are waiting, **reply on the slip's own message** (swipe right on it), or write e.g. `yes PS-42`.
- `pending` — slips waiting for you. `report` — this month's spending by site and vendor.
- **Abbas's questions** (*"Monday cement jayega?"*) also come here, marked ❓. **Reply on the question** (swipe right) to answer him. A reply on a question never approves a slip. If you type *haan* without swiping while a slip is also waiting, the bot asks which one you meant. — अब्बास के सवाल का जवाब उसी मैसेज पर दें।

When you approve, the list and **one challan per shop** are issued with **your name, initials stamp, date and a verification code**. Shops supply on credit only against these challans. Without your "yes", nothing carries your name.

When Abbas records a shop's bill, you get it **checked against your approval**: anything extra, more than approved, or a higher rate is marked ⚠️. Krishna and Himani (accounts) get the same copy.

In the group you no longer need to write "Abbas do it" for every item. Approve the slip instead; that is where you see the price.
आपकी "हाँ" के बिना किसी स्लिप पर आपका नाम नहीं आता।

---

## Video script outline (Hindi, 2–3 minutes per person)

1. Everyone: save the Purchase Desk number and send "hi" (show the help reply).
2. Engineers: keep posting in the group; when the 🚚 message comes, tap "All received" (or "Short/damaged" and type `1-45`).
3. Abbas: forward a group requirement to the bot; type `list`; send a voice note saying which shop for each item, one "nahi mila", one "already sent" → Send.
4. Dad: open the PDF (shop and last rate per line), reply "haan", then show the signed challans with his name and stamp.
5. Abbas: show a challan at the shop; after buying, send the photo of the bill → Record bill. Dad and accounts get it checked.
