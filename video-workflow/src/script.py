"""The narration, one id per line: (id, Hindi as spoken, English meaning for the subtitles).

Written for the voice, not the screen (youtube repo L25, L255):
  - everyday spoken Hindi with the English words the team uses (slip, indent, bill, dispatch, approve);
  - all Devanagari, numbers as words, so Sarvam says them as a Hindi speaker does;
  - one idea a sentence, commas where the narrator breathes; sentences end with । or ?
  - names as the team says them: चंद्रमोहन जी, अब्बास जी, चड्ढा साहब, कृष्णा जी.
The screen is in English (the user's rule for the Purchase Desk films, 20 Oct 2026: "The text shouldn't be in
Hindi. Keep it in English."). Every claim about the bot is checked against the 29 Nov demo and src/purchasebot
(docs/FACTS.md).
"""

LINES = [
    # ------------------------------------------------------------ opening
    ('h1', 'कैलाश मटीरियल ग्रुप में, रोज़ ढेरों मैसेज आते हैं। साइट की लिस्ट, वॉइस नोट, फ़ोटो, '
           'और बीच में, चड्ढा साहब का, अब्बास, डू इट।',
     'Every day the Kailash Material group fills up: site lists, voice notes, photos, and in between, '
     '"Abbas, do it."'),
    ('h2', 'काम चलता है। लेकिन एक महीने बाद कोई पूछे, कि ये दरवाज़े किसने मंज़ूर किए थे, किस रेट पर लिए, '
           'और साइट पर पूरे पहुँचे या नहीं, तो जवाब ढूँढना मुश्किल हो जाता है।',
     'The work gets done. But a month later, ask who approved these doors, at what rate, and whether all of '
     'them reached site, and the answer is hard to find.'),
    ('h3', 'इसी के लिए हमने बनाया है, पर्चेज़ डेस्क। ये व्हाट्सऐप पर एक बॉट है, जो हमारा रिकॉर्ड रखता है।',
     'That is why we built the Purchase Desk: a WhatsApp bot that keeps our record.'),
    ('h4', 'ये ख़रीदने का फ़ैसला नहीं करता। फ़ैसले वैसे ही होंगे, जैसे आज होते हैं। '
           'ये बस हर क़दम लिख लेता है, और ध्यान रखता है, कि हर कोई सिस्टम के हिसाब से चले।',
     'It does not decide what to buy. Decisions stay as they are today. It writes down every step, and keeps '
     'watch that everyone follows the system.'),
    ('h5', 'एक लाइन याद रखिए। बात कहीं भी हो, रिकॉर्ड एक ही जगह।',
     'Remember one line: talk anywhere, record in one place.'),

    # ------------------------------------------------------------ the team
    ('t1', 'इस सिस्टम में चार लोग हैं।',
     'Four people work this system.'),
    ('t2', 'चंद्रमोहन जी, कार निकोबार साइट के इंजीनियर। ज़रूरत वही लिखते हैं।',
     'Chandramohan, the engineer at the Car Nicobar site. He writes what the site needs.'),
    ('t3', 'अब्बास जी, लॉजिस्टिक्स हेड। बाज़ार से सामान ख़रीदना, और साइट तक भेजना, उनका काम है।',
     'Abbas, logistics head. Buying in the market and sending to site is his job.'),
    ('t4', 'चड्ढा साहब। हर ख़रीद की मंज़ूरी, सिर्फ़ उन्हीं की होती है।',
     'Chadda Sahab. Every purchase is approved by him alone.'),
    ('t5', 'और कृष्णा जी, अकाउंटेंट। इंडेंट का प्रिंट, और बिल का हिसाब, उनके पास है।',
     'And Krishna, the accountant: he prints the indents and keeps the bills.'),
    ('t6', 'आज हम, एक लिस्ट का पूरा सफ़र देखेंगे। साइट से निकल कर, बाज़ार होते हुए, जहाज़ से वापस साइट तक। '
           'आठ क़दम में।',
     "Today we follow one list all the way: from site, through the market, and back to site by ship. "
     "Eight steps."),

    # ------------------------------------------------------------ 1 requirement
    ('r1', 'पहला क़दम। ज़रूरत।',
     'Step one: the requirement.'),
    ('r2', 'चंद्रमोहन जी, कैलाश मटीरियल ग्रुप में अपनी लिस्ट डालते हैं, बिल्कुल पहले की तरह। '
           'पाँच टन सरिया, दो सौ बैग सीमेंट, दस टन गिट्टी, पाँच दरवाज़े, और सौ एल्यूमिनियम शीट।',
     'Chandramohan posts his list in the Kailash Material group, exactly as before: 5 tonnes of steel, '
     '200 bags of cement, 10 tonnes of stone, 5 doors and 100 aluminium sheets.'),
    ('r3', 'अब्बास जी, ये पोस्ट, पर्चेज़ डेस्क को फ़ॉरवर्ड कर देते हैं।',
     'Abbas forwards the post to the Purchase Desk.'),
    ('r4', 'बॉट लिस्ट पढ़ कर, हर आइटम को एक नंबर देता है, एन वन से एन फ़ाइव तक, '
           'और इसे कार निकोबार साइट के नाम दर्ज कर लेता है। चंद्रमोहन जी को भी मैसेज आ जाता है, '
           'कि उनकी लिस्ट दर्ज हो गई।',
     'The bot reads the list, numbers each item, N1 to N5, and logs it under the Car Nicobar site. '
     'Chandramohan gets a message that his list is logged.'),
    ('r5', 'इंजीनियर के लिए, कुछ नया नहीं है। वो ग्रुप में लिखते रहें। बाक़ी काम, बॉट का है।',
     'Nothing new for the engineer. Keep writing in the group; the bot does the rest.'),

    # ------------------------------------------------------------ 2 market (off the bot)
    ('m1', 'दूसरा क़दम। बाज़ार। और ये क़दम, बॉट के बाहर होता है।',
     'Step two: the market. This step happens outside the bot.'),
    ('m2', 'कुछ आइटम में, अब्बास जी को पहले से पता है, कि कहाँ से लेना है। '
           'सीमेंट हमेशा कार ट्रेडर्स से आता है, ये चड्ढा साहब पहले ही बता चुके हैं। '
           'सरिया और शीट, हीरा मेटल्स से। गिट्टी, कार ट्रेडर्स से।',
     'For some items Abbas already knows the shop. Cement always comes from Kar Traders; Chadda Sahab settled '
     'that long ago. Steel and sheets from Hira Metals, stone from Kar Traders.'),
    ('m3', 'लेकिन दरवाज़े? इनकी दुकान तय नहीं है।',
     'But the doors? No shop is fixed for them.'),
    ('m4', 'तो अब्बास जी बाज़ार जाते हैं। करण ट्रेडिंग, ओम ट्रेडर्स, और हीरा मेटल्स। तीनों से रेट लेते हैं।',
     'So Abbas goes to the market: Karan Trading, Om Traders and Hira Metals, and takes a rate from each.'),
    ('m5', 'फिर, चड्ढा साहब से बात करते हैं। क्योंकि ख़रीद, सिर्फ़ रेट से तय नहीं होती। '
           'दुकान से हमारा रिश्ता कैसा है, वो कितना उधार देगा, कितने दिन का, ये बातें, सिर्फ़ चड्ढा साहब जानते हैं।',
     'Then he talks to Chadda Sahab, because price alone does not decide a purchase. Our relationship with the '
     'shop, how much credit it gives and for how long: only Chadda Sahab knows these.'),
    ('m6', 'यहाँ, करण ट्रेडिंग सबसे सस्ता था। फिर भी चड्ढा साहब कहते हैं, अब्बास, दरवाज़े ओम ट्रेडर्स से लो।',
     'Here Karan Trading was the cheapest. Still, Chadda Sahab says: "Abbas, take the doors from Om Traders."'),
    ('m7', 'ये सारी बातचीत, दुकानों के चक्कर, फ़ोन, रेट की पर्चियाँ, ये सब बॉट के बाहर होता है, '
           'और बाहर ही रहना चाहिए। बॉट में न कोई इंडेंट बनता है, न रेट की तुलना डाली जाती है।',
     'All of this, the shop visits, the calls, the rate slips, happens outside the bot and should stay outside. '
     'No indent is raised in the bot, and no rate comparison goes into it.'),
    ('m8', 'तब तक, दरवाज़े बॉट में बाक़ी दिखते हैं। और तीन दिन से ज़्यादा रुकें, तो अब्बास जी की सुबह की लिस्ट बताती है, '
           'कि ये आइटम कितने दिन से रुका है।',
     "Meanwhile the doors show as open in the bot. Once they have waited more than three days, Abbas's morning "
     "list says how long the item has been waiting."),

    # ------------------------------------------------------------ 3 shops into the bot
    ('s1', 'तीसरा क़दम। दुकान तय हो गई, अब बॉट को बताइए।',
     'Step three: the shops are decided, now tell the bot.'),
    ('s2', 'फ़ैसला होते ही, अब्बास जी बॉट को एक वॉइस नोट भेजते हैं। '
           'एन वन और एन फ़ाइव, हीरा मेटल्स। एन टू और एन थ्री, कार ट्रेडर्स। '
           'एन फ़ोर, ओम ट्रेडर्स, आठ हज़ार छह सौ पचास।',
     'Once it is decided, Abbas sends the bot a voice note: "N1 and N5 Hira Metals. N2 and N3 Kar Traders. '
     'N4 Om Traders, 8,650."'),
    ('s3', 'रेट बताना ज़रूरी नहीं। दरवाज़ों का रेट उन्होंने इसलिए बताया, क्योंकि ये नया आइटम है, '
           'और इसका कोई पुराना रेट नहीं है।',
     'A rate is not required. He gave one for the doors because they are a new item, with no past rate.'),
    ('s4', 'अब बॉट अपना काम करता है। आइटम को, दुकान के हिसाब से छाँटता है, और हर आइटम के आगे, '
           'पिछली बार का रेट लगा देता है, पुराने बिलों और ज़ोहो बुक्स से।',
     'Now the bot does its part: it sorts the items by shop and puts the last rate paid next to each, from '
     'past bills and Zoho Books.'),
    ('s5', 'कुछ अलग हो, जैसे नई दुकान, पिछली बार से ज़्यादा रेट, या हाल ही में यही चीज़ ख़रीदी गई हो, '
           'तो बॉट वहीं चेतावनी लगा देता है।',
     'If something is unusual, a new shop, a rate above last time, or the same thing bought recently, '
     'the bot puts a warning right there.'),
    ('s6', 'सब ठीक है, तो अब्बास जी दबाते हैं, सेंड फ़ॉर अप्रूवल का बटन। ये बन गई, पर्चेज़ स्लिप।',
     'All good, so Abbas taps "Send for approval". That is the purchase slip.'),

    # ------------------------------------------------------------ 4 approval
    ('a1', 'चौथा क़दम। मंज़ूरी।',
     'Step four: approval.'),
    ('a2', 'चड्ढा साहब के फ़ोन पर, स्लिप आती है, पी डी एफ़ के साथ। साइट के हिसाब से, हर आइटम की दुकान, '
           'पिछला रेट, और कुल अंदाज़न रक़म। लगभग छह लाख, इकतालीस हज़ार।',
     "The slip reaches Chadda Sahab's phone with a PDF: by site, each item's shop, its last rate, and the "
     "estimated total, about 6.41 lakh rupees."),
    ('a3', 'जवाब देना आसान है। हाँ लिखिए, तो पूरी स्लिप मंज़ूर। नहीं लिखिए, तो पूरी नामंज़ूर। '
           'और, तीन नहीं, लिखिए, तो बॉट दिखाता है कि क्या मंज़ूर होगा। एक बार कन्फ़र्म दबाइए, और तीसरी लाइन छोड़ कर, बाक़ी सब मंज़ूर।',
     'Replying is simple. "Haan": the whole slip is approved. "Nahi": all of it is rejected. "3 nahi": '
     'the bot shows what stays; one Confirm tap, and everything except line 3 is approved.'),
    ('a4', 'कोई सवाल हो, जैसे, दरवाज़े का रेट इतना क्यों, तो वो सवाल सीधा अब्बास जी के पास चला जाता है, '
           'और स्लिप इंतज़ार करती है।',
     'Any question, like "why is the door rate so high?", goes straight to Abbas, and the slip waits.'),
    ('a5', 'एक बात साफ़ है। मंज़ूरी, सिर्फ़ चड्ढा साहब के नंबर से होती है। फ़ोन पर कहा गया हाँ, '
           'रिकॉर्ड में नहीं गिना जाता।',
     'One thing is clear: only Chadda Sahab\'s number can approve. A "yes" said on a phone call does not '
     'count in the record.'),
    ('a6', 'चड्ढा साहब, हाँ लिखते हैं। स्लिप पर उनका नाम, उनकी मोहर, और एक वेरिफ़िकेशन कोड लग जाता है।',
     'Chadda Sahab replies "haan". The slip gets his name, his stamp and a verification code.'),

    # ------------------------------------------------------------ 5 indents
    ('i1', 'पाँचवाँ क़दम। इंडेंट।',
     'Step five: the indents.'),
    ('i2', 'मंज़ूरी मिलते ही, बॉट हर दुकान का अलग इंडेंट बना देता है। यहाँ तीन दुकानें हैं, तो तीन इंडेंट। '
           'कार ट्रेडर्स, हीरा मेटल्स, और ओम ट्रेडर्स।',
     'The moment it is approved, the bot makes one indent per shop. Three shops, three indents: Kar Traders, '
     'Hira Metals and Om Traders.'),
    ('i3', 'तीनों, एक पी डी एफ़ में, कृष्णा जी के पास पहुँचते हैं। वो प्रिंट निकालते हैं, अब्बास जी को देते हैं, '
           'और बॉट में, प्रिंटेड का बटन दबा देते हैं।',
     'All three reach Krishna in one PDF. He prints them, hands them to Abbas, and taps "Printed" in the bot.'),
    ('i4', 'इंडेंट पर रेट नहीं होता। सिर्फ़ आइटम, मात्रा, साइट, और चड्ढा साहब की मंज़ूरी। '
           'दुकानदार इसी के बदले उधार पर माल देता है, और क्यू आर कोड स्कैन करके देख सकता है, कि इंडेंट असली है।',
     "An indent has no prices: only items, quantities, the site and Chadda Sahab's approval. The shop supplies "
     "on credit against it, and can scan the QR code to check that it is genuine."),

    # ------------------------------------------------------------ 6 purchase and bills
    ('b1', 'छठा क़दम। ख़रीद, और बिल।',
     'Step six: the purchase and the bills.'),
    ('b2', 'अब काम मैदान में है। अब्बास जी इंडेंट लेकर दुकानों पर जाते हैं। हर दुकान को वही देना है, '
           'जो उसके इंडेंट पर लिखा है। न ज़्यादा, न कुछ और। कुछ और आया, तो बिल की जाँच में पकड़ा जाएगा।',
     'Now the work is in the field. Abbas takes the indents to the shops. Each shop is to supply only what is on '
     'its indent: no more, nothing else. Anything else is caught when the bill is checked.'),
    ('b3', 'माल के साथ, दुकान का बिल आता है। कृष्णा जी, बिल की फ़ोटो, बॉट को भेजते हैं।',
     "The shop's bill comes with the goods. Krishna sends a photo of the bill to the bot."),
    ('b4', 'बॉट बिल पढ़ता है, और इंडेंट से मिलाता है। कोई आइटम जो मंज़ूर नहीं था, मंज़ूर से ज़्यादा मात्रा, '
           'पिछली बार से ज़्यादा रेट, या ग़लत जोड़, सब पकड़ में आता है।',
     'The bot reads the bill and matches it to the indent. An item that was not approved, more than approved, '
     'a rate above last time, or a wrong total: all of it is caught.'),
    ('b5', 'बिल ठीक है, तो कृष्णा जी, रिकॉर्ड का बटन दबाते हैं। बिल चड्ढा साहब के पास चला जाता है, '
           'और इसके रेट, अगली ख़रीद के लिए, पिछला रेट बन जाते हैं।',
     "The bill is right, so Krishna taps \"Record\". It goes to Chadda Sahab, and its rates become the last "
     "rates for the next purchase."),

    # ------------------------------------------------------------ 7 dispatch
    ('d1', 'सातवाँ क़दम। डिस्पैच।',
     'Step seven: dispatch.'),
    ('d2', 'माल, एम वी कालीघाट पर लोड होता है। अब्बास जी बॉट को लिखते हैं, डिस्पैच, एन वन से एन फ़ाइव, '
           'एम वी कालीघाट।',
     'The goods are loaded on MV Kalighat. Abbas writes to the bot: "dispatch N1 to N5 MV Kalighat".'),
    ('d3', 'बॉट डिलीवरी स्लिप बनाता है, और सीधे चंद्रमोहन जी को भेजता है। ये आइटम, एम वी कालीघाट से आ रहे हैं। '
           'चड्ढा साहब और कृष्णा जी के पास भी, इसकी कॉपी रहती है।',
     'The bot makes the delivery slip and sends it straight to Chandramohan: these items are coming on '
     'MV Kalighat. Chadda Sahab and Krishna keep a copy too.'),

    # ------------------------------------------------------------ 8 received
    ('g1', 'आठवाँ, और आख़िरी क़दम। साइट पर माल पहुँचा।',
     'Step eight, the last: the goods reach site.'),
    ('g2', 'चंद्रमोहन जी, डिलीवरी स्लिप का प्रिंट निकाल कर रखते हैं। जहाज़ से माल उतरता है, '
           'तो वो स्लिप से, एक एक आइटम मिलाते हैं।',
     'Chandramohan keeps a printout of the delivery slip. When the ship unloads, he checks each item against it.'),
    ('g3', 'सब पूरा आया, तो बॉट में दबाइए, ऑल रिसीव्ड का बटन। बस। साइट का स्टॉक भी, अपने आप अपडेट हो जाता है।',
     'Everything came? Tap "All received" in the bot. That is all. The site\'s stock updates by itself.'),
    ('g4', 'अब देखिए। एक लिस्ट, और उसकी पूरी कहानी, एक जगह। किसने माँगा, किसने मंज़ूर किया, '
           'किस दुकान से, किस रेट पर, किस जहाज़ से, और साइट पर किसने लिया। हमेशा के लिए।',
     'Now look: one list and its whole story, in one place. Who asked, who approved, which shop, what rate, '
     'which ship, and who received it at site. For good.'),

    # ------------------------------------------------------------ when it is not straight
    ('x1', 'अब, कुछ ऐसे मौक़े, जब सब कुछ सीधा नहीं चलता।',
     'Now, a few times when things do not go straight.'),
    ('x2', 'पहला। बाज़ार में सामान मिला ही नहीं। दुकानें बताते वक़्त, अब्बास जी लिखते हैं, एन फ़ोर, नहीं मिला। '
           'आइटम बाक़ी रहता है, और स्लिप जाते ही, साइट को अपने आप ख़बर चली जाती है।',
     'One: the market does not have it. When he names the shops, Abbas writes "N4 nahi mila". The item stays '
     'open, and when the slip goes out the site is told automatically.'),
    ('x3', 'दूसरा। चड्ढा साहब एक लाइन नहीं चाहते। वो लिखते हैं, तीन नहीं, और कन्फ़र्म दबाते हैं। बाक़ी सब मंज़ूर हो जाता है, '
           'और वो एक लाइन, नहीं ख़रीदी जाती।',
     'Two: Chadda Sahab does not want one line. He writes "3 nahi" and taps Confirm. The rest is approved, and that one line is '
     'not bought.'),
    ('x4', 'तीसरा। दुकान ने, दो सौ की जगह, दो सौ दस बैग का बिल बना दिया, या रेट, पिछली बार से ज़्यादा लगा दिया। '
           'बॉट बिल पर चेतावनी लगाता है। कृष्णा जी उसे पहले देखते हैं, और रिकॉर्ड करते ही, बिल उसी चेतावनी के साथ, चड्ढा साहब और अब्बास जी के पास पहुँचता है।',
     'Three: the shop bills 210 bags instead of 200, or charges more than last time. The bot flags the bill, '
     'Krishna sees the warning first, and once he records it, the bill reaches Chadda Sahab and Abbas with the warning.'),
    ('x5', 'चौथा। साइट पर, सौ की जगह, पचानवे शीट पहुँचीं। चंद्रमोहन जी दबाते हैं, शॉर्ट या डैमेज्ड का बटन, '
           'और लिखते हैं कि क्या आया। कमी की ख़बर, उसी वक़्त, अब्बास जी, चड्ढा साहब, और कृष्णा जी को चली जाती है।',
     'Four: 95 sheets reach site instead of 100. Chandramohan taps "Short/damaged" and writes what came. '
     'Abbas, Chadda Sahab and Krishna hear about the shortage at once.'),
    ('x6', 'और अगर कोई चीज़, बिना मंज़ूरी के ख़रीदी गई? तो उसका बिल, किसी इंडेंट से नहीं मिलेगा, '
           'और बॉट उस पर साफ़ लिख देगा, कि ये ख़रीद, मंज़ूर नहीं थी।',
     'And if something is bought without approval? Its bill matches no indent, and the bot says plainly that '
     'this purchase was not approved.'),

    # ------------------------------------------------------------ who does what
    ('w1', 'तो, किसका क्या काम है।',
     'So, who does what.'),
    ('w2', 'चंद्रमोहन जी। ग्रुप में लिस्ट डालिए, जैसे आज डालते हैं। माल आए, तो डिलीवरी स्लिप से मिलाइए, '
           'और ऑल रिसीव्ड, या शॉर्ट का बटन, दबाइए।',
     'Chandramohan: post your list in the group as you do today. When goods arrive, check them against the '
     'delivery slip and tap "All received" or "Short".'),
    ('w3', 'अब्बास जी। ग्रुप की लिस्ट, बॉट को फ़ॉरवर्ड कीजिए। बाज़ार और बातचीत, बॉट के बाहर। '
           'फ़ैसला होने पर, बॉट को दुकान बताइए, इंडेंट से ख़रीदिए, और डिस्पैच लिखिए।',
     'Abbas: forward the group lists to the bot. Market and discussion stay outside the bot. Once decided, tell '
     'the bot the shop, buy against the indent, and send the dispatch.'),
    ('w4', 'चड्ढा साहब। स्लिप पर, हाँ, नहीं, या तीन नहीं। आपकी हाँ के बिना, किसी काग़ज़ पर आपके दस्तख़त नहीं आते।',
     'Chadda Sahab: reply on the slip, "haan", "nahi" or "3 nahi". Without your yes, no paper carries your signature.'),
    ('w5', 'कृष्णा जी। इंडेंट प्रिंट कीजिए, और हर बिल की फ़ोटो, बॉट को भेजिए।',
     'Krishna: print the indents, and send every bill\'s photo to the bot.'),

    # ------------------------------------------------------------ close
    ('c1', 'याद रखिए। बात कहीं भी हो, रिकॉर्ड एक ही जगह। पर्चेज़ डेस्क।',
     'Remember: talk anywhere, record in one place. The Purchase Desk.'),
    ('c2', 'नंबर सेव कीजिए, और हाय भेजिए। आपके काम की पूरी मदद, वहीं मिल जाएगी।',
     'Save the number and send "hi". The help for your part is right there.'),
]

ENGLISH = {lid: en for lid, _, en in LINES}
LINES2 = [(lid, hi) for lid, hi, _ in LINES]
