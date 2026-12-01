// Step 2 · Market, part 3 (m7-m8): the visits, calls, rate slips and talk all stay outside the bot; no indent and no
// rate comparison go in. Meanwhile the items show as open, and Abbas's morning list counts the days.
scene((S) => {
  const k = K(S), { T, tl, gsap, $ } = S, D = k.D;
  k.ambient();
  k.rail(2, { held: true });

  // ---------------------------------------------------------------- two halves, on screen from the first frame
  const left = $(`<div style="border:3px dashed rgba(255,176,32,.55);border-radius:28px"></div>`,
    { x: 64, y: 160, w: 866, h: 860, center: false, z: 2 });
  const right = $(`<div class="card" style="border-color:rgba(37,211,102,.55)"></div>`,
    { x: 990, y: 160, w: 866, h: 860, center: false, z: 2 });
  [left, right].forEach((el, i) => tl.fromTo(el, { y: 20 }, { y: 0, duration: 0.55, ease: "power3.out", immediateRender: true }, 0.06 * i));

  const head = (parent, title, sub, color, icon) => $(`<div>
      <div style="display:flex;align-items:center;gap:16px;font:800 52px var(--f-head);color:${color}">
        <span class="icon" style="width:52px;height:52px">${k.ICON(icon, { sw: 2.8 })}</span>${title}</div>
      <div class="small" style="font-size:28px;margin-top:6px">${sub}</div></div>`, { parent, x: 46, y: 38, center: false });
  head(left, "Outside the bot", "Where the buying is worked out", "#FFB020", "handshake");
  head(right, "In the bot", "Nothing yet, until a shop is decided", "#25D366", "bot");

  // ---------------------------------------------------------------- left: the work, tile by tile as it is named
  const tiles = [
    ["ये सारी बातचीत", "handshake", "Discussions", "with Chadda Sahab"],
    ["दुकानों के चक्कर", "shop", "Shop visits", "Karan, Om, Hira…"],
    ["फ़ोन", "call", "Phone calls", "to the shops"],
    ["रेट की पर्चियाँ", "note", "Rate slips", "on paper"],
  ];
  tiles.forEach(([w, icon, title, sub], i) => {
    const el = $(`<div class="card" style="width:370px;height:230px;padding:26px 28px;background:var(--card2)">
        <span class="icon" style="width:72px;height:72px;color:#FFB020">${k.ICON(icon, { sw: 2.6 })}</span>
        <div style="font:700 36px var(--f-head);margin-top:12px">${title}</div>
        <div class="small" style="font-size:27px">${sub}</div></div>`,
      { parent: left, x: 46 + (i % 2) * 394, y: 196 + Math.floor(i / 2) * 256, center: false, hidden: true });
    k.in(el, T.w("m7", w, -0.3), { dy: 30 });
  });
  const stay = $(`<div class="pill" style="font-size:30px;color:#FFB020;border-color:rgba(255,176,32,.5)">
      <span class="icon" style="width:34px;height:34px">${k.ICON("lock", { sw: 3 })}</span>It stays outside</div>`,
    { parent: left, x: 433, y: 786, hidden: true });
  k.pop(stay, T.w("m7", "बाहर ही रहना", -0.2), { from: 0.8 });

  // ---------------------------------------------------------------- right: what does NOT go in
  const nots = [["न कोई इंडेंट", "No indent"], ["न रेट की तुलना", "No rate comparison"]];
  nots.forEach(([w, txt], i) => {
    const t = T.w("m7", w, -0.3);
    const row = $(`<div style="display:flex;align-items:center;gap:26px">
        <div style="width:84px;height:84px;border-radius:50%;background:rgba(255,100,100,.16);color:#FF6464;display:grid;place-items:center">
          <span class="icon" style="width:44px;height:44px">${k.ICON("cross", { sw: 3.4 })}</span></div>
        <div style="position:relative;font:700 46px var(--f-head);color:var(--ink2)">${txt}
          <i style="position:absolute;left:-6px;right:-6px;top:52%;height:5px;border-radius:3px;background:#FF6464;transform-origin:0 50%"></i></div></div>`,
      { parent: right, x: 60, y: 300 + i * 170, center: false, hidden: true });
    k.in(row, t, { dx: 30, dy: 0 });
    tl.fromTo(row.querySelector("i"), { scaleX: 0 }, { scaleX: 1, duration: 0.45, ease: "power2.inOut", immediateRender: true }, t + 0.45);
  });
  const later = $(`<div class="small" style="font-size:28px;width:740px">Only the decision goes in later: <b style="color:var(--ink)">which shop, for which item.</b></div>`,
    { parent: right, x: 60, y: 660, center: false, hidden: true });
  k.in(later, T.e("m7", -1.6));

  // ---------------------------------------------------------------- m8: meanwhile, the items wait in the bot
  const t8 = T.b("m8", -0.05);
  [left, right].forEach((el) => k.out(el, t8 + 0.35, { dy: 0 }));

  const chip = k.chip("N4", { x: 64, y: 380, center: false, w: 520, z: 6, ref: true, hidden: true });
  k.in(chip, T.w("m8", "दरवाज़े", -0.1), { dx: -30, dy: 0 });
  const open = $(`<div class="tag" style="font-size:28px;background:rgba(37,211,102,.16);color:#25D366">
      <span class="icon" style="width:30px;height:30px">${k.ICON("bot", { sw: 3 })}</span>Open in the bot</div>`,
    { x: 64, y: 506, center: false, z: 6, hidden: true });
  k.in(open, T.w("m8", "बाक़ी दिखते", -0.2), { dx: -20, dy: 0 });
  const wait = $(`<div class="tag" style="font-size:28px;background:rgba(255,176,32,.18);color:#FFB020">
      <span class="icon" style="width:30px;height:30px">${k.ICON("clock", { sw: 3 })}</span>Waiting 4 days</div>`,
    { x: 360, y: 506, center: false, z: 6, hidden: true });
  const tWait = T.w("m8", "कितने दिन से रुका", -0.2);
  k.pop(wait, tWait, { from: 0.7 });
  const card = $(`<div class="callout" style="width:760px;border-left-color:#2EC4B6">
      <div style="display:flex;align-items:center;gap:16px;font:700 34px var(--f-head)">
        <span class="icon" style="width:42px;height:42px;color:#2EC4B6">${k.ICON("sun", { sw: 2.8 })}</span>Every morning</div>
      <div class="body" style="margin-top:8px">Anything waiting more than 3 days shows on Abbas's list, with how many days.</div></div>`,
    { x: 64, y: 640, center: false, z: 6, hidden: true });
  const tList = T.w("m8", "सुबह की लिस्ट", -0.3);
  k.in(card, T.w("m8", "तीन दिन से", -0.2), { dy: 24 });

  const ph = k.phone({ x: 1400, y: 598, scale: 0.93, title: "Purchase Desk", sub: "bot · Abbas's phone", av: "desk", clock: "8:00" });
  k.in(ph.el, t8 + 0.45, { dx: 60, dy: 0 });
  ph.add(-1, { dir: "in", text: "📥 *Logged from the group* — 1 message\n\n📍 *NICOBAR* — REQ-NIC-0001\nN1 TMT steel — 5 mt\nN2 Cement OPC 53 — 200 bag\nN3 Stone aggregate 20 mm — 10 mt\nN4 Doors — 5 nos\nN5 Aluminium sheets — 100 sheet", time: "10:42" });
  ph.add(-1, { sys: "TODAY" });
  const msg = ph.add(tList + 0.2, { dir: "in", time: "8:00",
    text: "🌅 *Good morning, Abbas* — today's list\n\n📍 *NICOBAR* · REQ-NIC-0001\nWaiting for a shop:\n⏳ N1 TMT steel · 4 days\n⏳ N2 Cement · 4 days\n⏳ N3 Stone · 4 days\n⏳ N4 Doors · 4 days\n⏳ N5 Alu. sheets · 4 days\n\nApproved, not dispatched: none" });
  // the doors' line, marked when the narrator says "how many days"
  const tx = msg.querySelector(".tx");
  tx.innerHTML = tx.innerHTML.replace("N4 Doors · 4 days", '<span class="hl" style="border-radius:6px;padding:0 4px;margin:0 -4px">N4 Doors · 4 days</span>');
  tl.fromTo(tx.querySelector(".hl"), { backgroundColor: "rgba(255,176,32,0)" }, { backgroundColor: "rgba(255,176,32,.45)", duration: 0.4, immediateRender: true }, tWait);
});
