# Log: Purchase Desk workflow film (Hindi voice)

Folder `video-workflow/` of the Construction repo · started 2026-12-01 · branch `claude/festive-galileo-pknpkw`. Built
with the youtube repo's methods (its Hindi web engine from film 07, its Sarvam narration, its speech check, its text
check and quality gate), but it is a training film for the company, not a YouTube channel film, so it lives next to
the bot it explains, as the October tutorial (`video/` on `claude/purchase-desk-tutorial-video`) did.

Channel: none (a training film for Kailash Engineering Company) · Voice: Hindi, Sarvam Bulbul v3 `aditya` · Screen:
English · Delivery: Google Drive, next to the October tutorial

## Brief (the user's words, verbatim)

> I want you to make me a workflow video for our AI bot. We have discussed it many times. We also made a prompt of it,
> or the workflow artifact of it, which was very helpful. Now I want you to make a video in Hindi which will explain the
> workflow to my father, to Abbas, who is logistic head, to engineer, say Chandramohan, and to my accountant Krishna.
> The workflow is very simple. I want you to, it shouldn't be like clip art based video. It should be professional but
> also animated. People should be wanting to watch that video, but it should not be like clip art kind of thing.
> Anyways, what happens is when engineer sends his material list on Kailash material group, sometimes it is very
> straightforward and Abbas knows where to order the items. But there are times, many times, where he has to discuss
> with my father as to which item must be purchased from where. He needs to do the market research. He needs to gather
> the rate. Now, all of these things should be done out of the AI bot. AI bot is basically a record keeper, which makes
> sure that people abide to the system. So, for example, a requisition comes where he's supposed to get 5 tons of
> steel, 200 kg of cement, 200 bags of cement, sorry, not 200 kg, 10 tons of stone, five doors, 100 sheets, aluminum
> sheets, okay? So now he already knows where he have to get the items for some of them. For example, he knows that
> cement has to be purchased from car traders. That is basically from where we always get, and my father has already
> pre-guided him to get it from there. Whereas he doesn't know where to get the doors. He would have to do the market
> research. He goes to current trading, he goes to Om traders, he goes to Hira Metal, and he gathered the rate. Now he
> cannot pre-tell the AI that he has to get these items from these. So no indent has to be raised. All the discussions
> are done off the AI bot. He goes to these shops, he gets the rate, he discusses with my father, because there are
> many other things that goes into the purchasing, the relationship we have with the shopkeeper, the credit limit they
> are ready to pay us, which only my father knows. After all that discussion, my father then tells him that, okay,
> Abbas, we can get doors from Om Trader. At that point, Abbas would raise the AI, the doors inquiry to the AI bot, and
> he would suggest that, this is where we are going to get it. Once the list is ready, AI bot, as it does its work, it
> sorts the item per shops, it sends it to my father for approval. My father approves it, and then when my father
> approves it, then the accountant comes into the play. He prints out the indent. That indent is given to the Abbas.
> Abbas then, now after this, all the work is done on like actual field by Abbas. He goes to shops, he purchases
> everything, he gets the bill. Now again, AI bot comes into the play. When all the purchases are done, the bills are
> shared by accountant. Accountant share those bills to the AI bot. Abbas shares all the dispatch details, all the
> delivery slips are made, and then it is sent to the site engineer, Chandramohan. He gets a list that these items are
> arriving by MV Kalighat ship. Then on site, Chandramohan, what he's going to do is he's going to print that delivery
> dispatch slip, and once the things arrive, he's going to take it, and then he's going to tell the AI bot that yes, we
> have received it. So all the things are recorded on our system forever. Now I want you to make a very detailed
> video. You can think about other scenarios as well. You can fill in the details, and it should be in Hindi. You can
> use Sarvam API for Hindi. Just make me the complete video. You already have the idea what we are supposed to do. We
> have been discussing it for a very long time. Go for it.

## Decisions

- **The flow is the 29 Nov demo's** ("KEC Purchase Desk Demo" artifact: four phones, Krishna prints indents and uploads
  bills), which matches the brief: requirement → market (outside the bot) → shops into the bot → approval → indents
  printed by Krishna → purchase and bills (Krishna sends them) → dispatch → received at site. Every bot message on
  screen is written as the demo's bot writes it (emoji, bold, refs), trimmed where a line would only confuse.
- **Names from the user's own records:** "car traders" is **M/s Kar Traders** and "current trading" is **Karan Trading
  (I) Pvt Ltd** (both vendors in the company's Zoho Books); Om Traders and Hira Metals are the bot's known vendors.
  Chandramohan is the Car Nicobar engineer in the bot's roster. The approver is "चड्ढा साहब" in the narration (what the
  team says; the October film's choice) and **Munishwer Chander Chadda** (MCC) on the signed papers, the name the user
  gave in October.
- **Screen in English, voice in Hindi** (the user's rule for the Purchase Desk films, 20 Oct 2026, round 1 of the
  tutorial: "The text shouldn't be in Hindi. Keep it in English."; youtube repo L284). English subtitles as a sidecar.
- **Voice: Sarvam Bulbul v3, `aditya`, pace 1.0, temperature 0.45** (as asked; the youtube repo's Hindi voice from
  film 07). All Devanagari, numbers as words. 1,416 words, 9.5 min of speech, 149 words a minute.
- **Not clip art:** no drawn people. People are avatars with initials in their role colour (site engineer orange,
  logistics teal, approver gold, accounts violet, the bot green); things are one family of line icons; the bot's real
  output is shown in WhatsApp-style phones and its real papers (purchase slip, indent, delivery slip) on paper. A
  night-blue stage, Archivo and Inter type, an 8-step rail across the top that lights each step as the narrator
  reaches it. The look was shown to the user as a still (`docs/look_step1.png`) before the other scenes were built
  (youtube repo L283).
- **Example numbers** (illustrative, consistent): last rates TMT ₹68,000/MT, cement ₹460/bag, stone ₹2,100/MT,
  sheets ₹1,450/sheet; door quotes Karan Trading ₹8,400, Om Traders ₹8,650, Hira Metals ₹8,900; estimated total
  ₹6,41,250. Karan Trading is the cheapest and Chadda Sahab still picks Om Traders: the point of step 2.
- **Shape:** 13 chapters, 10:18. The story follows one list end to end, then five cases that go differently, a
  recap card per person, and the line to remember: "बात कहीं भी हो, रिकॉर्ड एक ही जगह" (Talk anywhere, record in one
  place).
- **Build:** the kit (`web/lib/kit.js`, `style.css`, `icons.js`) was built and proven on Step 1; the other scenes were
  built by four parallel builders from the same kit and brief, each checked with stills and the text check.

## Checks

- Speech check (`youtube-/tools/asr_check.py`, Sarvam read-back): first pass 4 FAIL, 23 WARN. Fixes: button names
  said with "का बटन" ("ऑल रिसीव्ड का बटन" had been heard as "और रिसीव्ड"); `src/retake.py` asked for up to four more
  takes of every sentence that read back above 3% and kept the clearest (इंडेंट had been heard as इंडियन, इवेंट,
  इंटेंट). Remaining flags are spellings (पर्चेज़/परचेस, चड्ढा written in Latin letters).
- **Fact audit** (an independent agent, every line against the 29 Nov demo's code and `src/purchasebot`): 55 of 65
  supported, 1 wrong, 9 overstated. Reworded and re-voiced:
  - x2 (wrong): "N4 nahi mila" is said while Abbas names the shops (after approval the bot answers "N4 is not an open
    requirement"), and the site is told when the slip goes out, not at once;
  - a3, x3: "3 nahi" shows what stays approved and takes one Confirm tap; "haan"/"nahi" act at once;
  - x4: Krishna sees a bill's warnings first; once he records it, the bill reaches Chadda Sahab and Abbas with them;
  - s5: the alerts are a new shop, a rate above last time, the same thing bought recently ("more than the site asked"
    is only in the older Python bot);
  - m8: the morning list shows an item's age once it has waited three days;
  - a2: "about 6.41 lakh" (the total is ₹6,41,250); w4: "no paper carries your signature" (a rejected slip still
    names him); b2: the indent's rule, which the bill check enforces; h4 (English only): "keeps watch".
  - Kept on the user's own words: s4 "sorts the items by shop" (the brief: "it sorts the item per shops"). The slip
    lists items by site with each one's shop and a shop count; it is split by shop at the indents.

- **Text check** (`web/render.mjs --textcheck`, occlusion-aware, 0.1 s step): 0 overlapping or cut text runs on all
  18 scenes (one fix of mine: the notification over the group phone's header slides in opaque and leaves last).
- **Review pages** (`youtube-/tools/review_grid.py --every 4`, 14 pages, all opened): one fault, the story's
  calendar. The morning list said the doors waited 4 days (5 Dec) while the slip was signed 3 Dec and the bills
  dated 4 Dec. The later dates moved two days (signed 5 Dec, bills 6 Dec, dispatch 7 Dec, received 9 Dec) in the kit
  and five scenes; six scenes re-rendered (youtube repo L293, CHECKLIST V33).
- **Sound:** narration −15.7 LUFS (speech); a synthesised pad and arpeggio bed and 53 soft UI sounds (message, send,
  tap, step, "Recorded") 22.4 LU or more under the voice on every line; a 5 ms look-ahead limiter on the mix so
  loudnorm reaches −14 LUFS in linear mode (first mux: −14.8).
- **Quality gate** (`youtube-/tools/qc.py`): PASS, h264 1920x1080 30 fps, −14.2 LUFS, −1.5 dBTP, no black, no
  freeze of 5 s, no silence of 3 s; no thumbnail (not a YouTube upload).

## Deliveries

| # | Date | Cut | Where | QC |
|---|---|---|---|---|
| 1 | 12-01 | first cut, 10:37, 13 chapters; English subtitles (.srt) | Drive `Kailash Construction/Purchase Desk workflow (Hindi)/` ([folder](https://drive.google.com/drive/folders/1vJZH5pCIkku5Q0KU4QBGlnu0CPTXPOZh), [film](https://drive.google.com/file/d/1PQfVP_XIE0JKCENiA7jzvZvLrI4y8K_c/view), [subtitles](https://drive.google.com/file/d/1eGJXuk7SMdxMgXMVqRFE8loKFVmL_pGi/view)), MD5 verified | `qc.py` PASS: h264 1920x1080 30 fps, −14.2 LUFS, −1.5 dBTP, no black, no freeze, no silence; text check 0 on all 18 scenes; speech check clean after retakes; fact audit closed; review pages all opened. No thumbnail (not a YouTube upload) |

## Feedback rounds

| # | Date | The user said (verbatim) | What was wrong | Fix and commit |
|---|---|---|---|---|

## Rebuild

```bash
cd video-workflow/src
python3 narration.py          # Sarvam narration (cached; only changed sentences cost credits)
python3 retake.py             # clearest take of each sentence, by read-back (then narration.py again)
python3 timeline.py           # build/timing.json
cd ../web && npm install && ln -s /opt/node-tools/node_modules/playwright node_modules/playwright && cd ..
node web/render.mjs --textcheck --step 0.1
node web/render.mjs --jobs 3  # build/scenes/*.mp4 (+ sound cues)
cd src && python3 assemble.py && python3 audio.py && python3 mux.py && python3 captions.py
```
