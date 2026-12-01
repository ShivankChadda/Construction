// Step 3 · Shops into the bot (s1-s6): Abbas tells the bot the shop for each item in one voice note (a rate only for
// the new item), the bot sorts the items by shop, adds the last rate paid (past bills + Zoho Books) and flags anything
// unusual; Abbas taps Send for approval and the purchase slip PS-0001 exists.
scene((S) => {
  const k = K(S), { T, tl, gsap, $ } = S, D = k.D;
  k.ambient();
  k.rail(3);
  k.stepHead(3, "Shops into the bot", "logi", { out: T.e("s1", -0.1) });

  const tagEl = (html, o) => $(`<div class="tag" style="font-size:27px;background:${o.bg};color:${o.color}">` +
    (o.icon ? `<span class="icon" style="width:28px;height:28px">${k.ICON(o.icon, { sw: 3 })}</span>` : "") + `${html}</div>`,
    { x: o.x, y: o.y, center: false, z: 8, hidden: true });

  // ---------------------------------------------------------------- the five items, on the board from frame 0
  const X0 = 700, Y0 = (i) => 200 + i * 128;
  const chips = D.items.map((it, i) => {
    const c = k.chip(it.ref, { x: X0, y: Y0(i), center: false, w: 470, z: 6, ref: true });
    gsap.set(c, { transformOrigin: "0 0" });
    tl.fromTo(c, { y: 16 }, { y: 0, duration: 0.5, ease: "power3.out", immediateRender: true }, 0.04 * i);
    return c;
  });
  const decided = $(`<div class="pill" style="font-size:30px;color:#2EC4B6">
      <span class="icon" style="width:34px;height:34px">${k.ICON("check", { sw: 3.6 })}</span>A shop is decided for every item</div>`,
    { x: 935, y: 900, z: 7, hidden: true });
  k.in(decided, T.w("s1", "दुकान तय", -0.2));
  k.out(decided, T.b("s2", 1.6));

  // ---------------------------------------------------------------- Abbas's chat with the bot
  const ph = k.phone({ x: 330, y: 598, scale: 0.93, title: "Purchase Desk", sub: "bot · Abbas's phone", av: "desk", clock: "11:02" });
  k.in(ph.el, T.b("s2", -0.4), { dx: -60, dy: 0 });
  ph.add(-1, { sys: "TODAY" });
  ph.add(-1, { dir: "in", time: "8:00", text: "🌅 *Good morning, Abbas* — today's list\n\n📍 *NICOBAR* · REQ-NIC-0001\nWaiting for a shop:\n⏳ N1 TMT steel · 4 days\n⏳ N2 Cement · 4 days\n⏳ N3 Stone · 4 days\n⏳ N4 Doors · 4 days\n⏳ N5 Alu. sheets · 4 days" });
  const tVoice = T.w("s2", "वॉइस नोट", -0.2);
  ph.add(tVoice, { dir: "out", time: "11:02", voice: { dur: "0:09", seed: 2, play: [T.w("s2", "एन वन", -0.2), T.e("s2")] } });

  // s2: what he says lands on the board, item by item
  const ok = { bg: "rgba(46,196,182,.16)", color: "#2EC4B6", icon: "shop" };
  const tagY = (i) => Y0(i) + 24;
  const tHira = T.w("s2", "हीरा मेटल्स", -0.1), tKar = T.w("s2", "कार ट्रेडर्स", -0.1), tOm = T.w("s2", "ओम ट्रेडर्स", -0.1);
  const tRate = T.w("s2", "आठ हज़ार", -0.1);
  const said = [];
  [[0, tHira, "Hira Metals"], [4, tHira + 0.25, "Hira Metals"], [1, tKar, "Kar Traders"], [2, tKar + 0.25, "Kar Traders"],
   [3, tOm, "Om Traders"]].forEach(([i, t, name]) => {
    const el = tagEl(name, Object.assign({ x: 1210, y: tagY(i) }, ok));
    k.in(el, t, { dx: -24, dy: 0 });
    said.push(el);
  });
  const rateTag = $(`<div class="tag" style="font:600 28px var(--f-mono);background:rgba(242,193,78,.18);color:#F2C14E">₹8,650</div>`,
    { x: 1478, y: tagY(3), center: false, z: 8, hidden: true });
  k.pop(rateTag, tRate, { from: 0.7 });
  said.push(rateTag);
  ph.add(T.e("s2", 0.3), { dir: "in", time: "11:02", text: "🎙 I heard: “N1 N5 Hira Metals, N2 N3 Kar Traders, N4 Om Traders 8650”" });

  // s3: the rate is optional; doors are new
  const note = $(`<div class="callout" style="width:900px;border-left-color:#F2C14E;display:flex;align-items:center;gap:22px">
      <span class="icon" style="width:52px;height:52px;color:#F2C14E;flex:none">${k.ICON("rupee", { sw: 2.8 })}</span>
      <div class="body" style="color:var(--ink)"><b>A rate is optional.</b> Given here only because doors are a new item, with no past rate.</div></div>`,
    { x: 1245, y: 905, z: 7, hidden: true });
  k.in(note, T.w("s3", "ज़रूरी नहीं", -0.3));
  k.flash(rateTag, T.w("s3", "दरवाज़ों का रेट", -0.1), { color: "#F2C14E", repeat: 3 });
  k.flash(chips[3], T.w("s3", "नया आइटम", -0.1), { color: "#F2C14E", repeat: 3 });
  const t4 = T.b("s4", 0.1);
  k.out(note, t4 + 0.35, { dy: 10 });
  said.forEach((el, i) => k.out(el, t4 + 0.35 + 0.04 * i, { dy: 0 }));

  // s4: the bot sorts by shop
  const slipRow = ph.add(T.b("s4", 0.3), { dir: "in", time: "11:03", text: [
    "🧾 *PS-0001* — draft", "_5 items to buy · 1 site · by Abbas_", "", "📍 *NICOBAR*",
    "*1.* TMT steel (N1) — 5 mt", "    🏪 Hira Metals · last ₹68,000 (Hira Metals, 12 Nov)",
    "*2.* Cement OPC 53 (N2) — 200 bag", "    🏪 Kar Traders · last ₹460 (Kar Traders, 18 Nov)",
    "*3.* Stone aggregate 20 mm (N3) — 10 mt", "    🏪 Kar Traders · last ₹2,100 (Kar Traders, 18 Nov)",
    "*4.* Doors (N4) — 5 nos", "    🏪 Om Traders · quoted ₹8,650 · no past rate",
    "*5.* Aluminium sheets (N5) — 100 sheet", "    🏪 Hira Metals · last ₹1,450 (Hira Metals, 3 Nov)",
    "", "*Shops:* Hira Metals (2) · Kar Traders (2) · Om Traders (1)", "*Est. value: ₹6,41,250*"].join("\n") });

  const cols = { "Kar Traders": 650, "Hira Metals": 1055, "Om Traders": 1460 };
  const slotY = [290, 470];
  const place = { N1: ["Hira Metals", 0], N5: ["Hira Metals", 1], N2: ["Kar Traders", 0], N3: ["Kar Traders", 1], N4: ["Om Traders", 0] };
  const tSort = T.w("s4", "दुकान के हिसाब से छाँटता", -0.25);
  D.items.forEach((it, i) => {
    const [shop, slot] = place[it.ref];
    tl.to(chips[i], { left: cols[shop] + 2, top: slotY[slot], scale: 0.8, duration: 0.8, ease: "power3.inOut" }, tSort + i * 0.12);
  });
  Object.entries(cols).forEach(([name, x], j) => {
    const h = k.shop(name, { x, y: 176, center: false, w: 380, z: 6, hidden: true });
    k.in(h, tSort + 1.05 + j * 0.1, { dy: -16 });
  });
  // the last rate paid, under each item
  const tLast = T.w("s4", "पिछली बार का रेट", -0.25);
  D.items.forEach((it, i) => {
    const [shop, slot] = place[it.ref];
    const l1 = it.last ? `last ₹${k.inr(it.last)} / ${it.lastU}` : `quoted ₹${k.inr(it.quoted)}`;
    const l2 = it.last ? `paid ${it.lastFrom.split(", ")[1]}` : "new item, no past rate";
    const el = $(`<div><div style="font:600 28px var(--f-body);color:${it.last ? "var(--ink)" : "#F2C14E"}">${l1}</div>
        <div class="small" style="font-size:26px">${l2}</div></div>`,
      { x: cols[shop] + 10, y: slotY[slot] + 82, center: false, z: 7, hidden: true });
    k.in(el, tLast + i * 0.15, { dy: -10 });
  });
  const src = $(`<div class="pill" style="font-size:28px;color:var(--ink2)">
      <span class="icon" style="width:34px;height:34px;color:#25D366">${k.ICON("db", { sw: 2.8 })}</span>Last rates from past bills + Zoho Books</div>`,
    { x: 1250, y: 662, z: 7, hidden: true });
  k.in(src, T.w("s4", "पुराने बिलों", -0.2));
  // the phone shows the slip from its top while the rates are read, then scrolls down to the total
  ph.scrollTo(tLast, slipRow, { top: 8 });
  ph.scrollTo(T.e("s4", -0.6), slipRow);

  // s5: what the bot would flag (none on this slip)
  const legend = $(`<div class="card" style="width:1190px;padding:22px 32px 24px">
      <div style="font:600 26px var(--f-mono);letter-spacing:.12em;color:#FFB020">THE BOT FLAGS ANYTHING UNUSUAL</div>
      <div style="display:flex;gap:44px;margin-top:14px">
        <div class="it" style="display:flex;align-items:center;gap:12px;font:600 30px var(--f-body)"><span class="icon" style="width:38px;height:38px;color:#FFB020">${k.ICON("warn", { sw: 2.8 })}</span>New shop</div>
        <div class="it" style="display:flex;align-items:center;gap:12px;font:600 30px var(--f-body)"><span class="icon" style="width:38px;height:38px;color:#FFB020">${k.ICON("warn", { sw: 2.8 })}</span>Rate above last time</div>
        <div class="it" style="display:flex;align-items:center;gap:12px;font:600 30px var(--f-body)"><span class="icon" style="width:38px;height:38px;color:#FFB020">${k.ICON("warn", { sw: 2.8 })}</span>Bought recently</div></div>
      <div class="res" style="display:flex;align-items:center;gap:12px;margin-top:16px;font:700 32px var(--f-head);color:#3DDC84">
        <span class="icon" style="width:40px;height:40px">${k.ICON("check", { sw: 4 })}</span>This slip: 0 alerts</div></div>`,
    { x: 1245, y: 840, z: 7, hidden: true });
  k.in(legend, T.b("s5", -0.1), { dy: 30 });
  const items = legend.querySelectorAll(".it");
  ["नई दुकान", "पिछली बार से ज़्यादा रेट", "हाल ही में"].forEach((w, i) => {
    tl.fromTo(items[i], { autoAlpha: 0, y: 12 }, { autoAlpha: 1, y: 0, duration: 0.4, ease: "power3.out", immediateRender: true }, T.w("s5", w, -0.2));
  });
  const res = legend.querySelector(".res");
  tl.fromTo(res, { autoAlpha: 0, x: -20 }, { autoAlpha: 1, x: 0, duration: 0.45, ease: "power3.out", immediateRender: true }, T.e("s5", -0.5));

  // s6: Send for approval -> the purchase slip
  const btnRow = ph.add(T.b("s6", -0.2), { dir: "in", time: "11:03", text: "*PS-0001* · 5 items · est. ₹6,41,250\n\nSend more lines or changes, or send it for approval.",
    btns: ["📤 Send for approval", "✏️ Change", "🗑 Discard"] });
  const tTap = T.w("s6", "सेंड फ़ॉर अप्रूवल", 0.1);
  ph.tap(tTap, btnRow, 0);
  ph.add(tTap + 0.8, { dir: "in", time: "11:04", text: "📤 *PS-0001* (5 items, est. ₹6,41,250) sent to Chadda Sahab for approval." });

  const tSlip = T.w("s6", "ये बन गई", -0.1);
  const frame = $(`<div style="border:3px solid #25D366;border-radius:24px;box-shadow:0 0 40px rgba(37,211,102,.22)"></div>`,
    { x: 630, y: 150, w: 1226, h: 545, center: false, z: 3, hidden: true });
  tl.fromTo(frame, { autoAlpha: 0, scale: 1.03 }, { autoAlpha: 1, scale: 1, duration: 0.5, ease: "power3.out", immediateRender: false }, tSlip);
  const tab = $(`<div class="pill" style="font-size:28px;border-color:#25D366;color:var(--ink)">
      <span class="icon" style="width:32px;height:32px;color:#25D366">${k.ICON("doc", { sw: 2.8 })}</span>PS-0001 · purchase slip · est. ₹6,41,250</div>`,
    { x: 664, y: 150, center: false, z: 9, hidden: true });
  gsap.set(tab, { yPercent: -50 });
  k.in(tab, tSlip + 0.2, { dy: 10 });
  k.recorded(T.w("s6", "पर्चेज़ स्लिप", 0.2), "PS-0001 · 5 items · 3 shops · est. ₹6,41,250 · by Abbas", { x: 1245, hold: 3.0 });
});
