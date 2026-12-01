// Step 6 · Purchase and bill (b1-b5): Abbas takes each indent to its shop, and each shop is to supply exactly what
// is on it; the shop's bill comes with the goods, Krishna sends its photo to the bot, the bot checks it against the
// indent, Krishna taps Record, the bill goes to Chadda Sahab and its rates become the next "last rates".
scene((S) => {
  const k = K(S), { T, tl, gsap } = S, D = k.D;
  k.ambient();
  k.rail(6);
  k.stepHead(6, "Purchase & bill", "acct");
  const teal = D.people.logi.color;

  // ---------------------------------------------------------------- b2: Abbas, the indents, the shops
  const XS = [820, 1250, 1680], SHOPS = [["Kar Traders", "IND-0001-1"], ["Hira Metals", "IND-0001-2"], ["Om Traders", "IND-0001-3"]];
  const cards = SHOPS.map(([shop], i) => k.shop(shop, { x: XS[i], y: 330, z: 7, w: 380 }));
  // Abbas with the three indents, in the left column from frame 0
  const ab = k.who("logi", { x: 64, y: 470, center: false, size: 84, fs: 32, role: "3 indents in hand", z: 8 });
  const mini = (no) => `<div class="pp" style="width:120px;height:150px;background:#FBF8F1;border-radius:4px;padding:10px;box-shadow:0 10px 22px -10px rgba(0,0,0,.8)">
      <div style="height:9px;background:#15803D;border-radius:2px;margin-bottom:8px"></div>
      <div style="height:7px;background:#C9C2B1;margin:6px 0;width:80%"></div><div style="height:7px;background:#C9C2B1;margin:6px 0;width:62%"></div>
      <div style="height:22px;border:2px solid #1E3A8A;margin-top:12px"></div></div>
      <div class="lb" style="font:600 26px var(--f-mono);margin-top:8px;white-space:nowrap;color:var(--ink2)">${no.slice(-6)}</div>`;
  const inds = SHOPS.map(([, no], i) => k.text(mini(no), { cls: "", x: 120 + i * 140, y: 680, z: 8,
    style: "display:flex;flex-direction:column;align-items:center" }));
  cards.forEach((c, i) => k.in(c, 0.2 + i * 0.1, { dy: -20 }));

  // he goes shop to shop: his token travels, each indent lands at its shop, the shop gives its items back
  const tok = k.avatar("logi", { size: 76, x: 300, y: 520, z: 9, hidden: true });
  const tGo = T.w("b2", "दुकानों पर जाते", -0.4);
  tl.set(tok, { autoAlpha: 1 }, tGo);
  const stops = XS.map((x) => [x - 40, 445]);
  const path = `M 300 520 C 400 445, ${stops[0][0] - 120} 445, ${stops[0][0]} 445 L ${stops[1][0]} 445 L ${stops[2][0]} 445`;
  const dur = 3.6;
  k.along(tok, path, tGo, dur, { ease: "power1.inOut" });
  const tArr = [tGo + 1.0, tGo + 2.25, tGo + 3.5];
  const chipsAt = [["N2", "N3"], ["N1", "N5"], ["N4"]];
  const allChips = [];
  SHOPS.forEach((_, i) => {
    // the indent lands on its shop's card (top-right corner); its label goes first
    tl.to(inds[i].querySelector(".lb"), { autoAlpha: 0, duration: 0.2 }, tArr[i] - 0.7);
    tl.to(inds[i], { left: XS[i] + 150, top: 352, scale: 0.42, duration: 0.6, ease: "power3.inOut" }, tArr[i] - 0.5);
    tl.fromTo(cards[i], { borderColor: "rgba(190,215,240,.18)" }, { borderColor: teal, duration: 0.3, immediateRender: false }, tArr[i]);
    chipsAt[i].forEach((ref, j) => {
      const c = k.chip(ref, { ref: true, x: XS[i], y: 590 + j * 104, z: 7, w: 410 });
      gsap.set(c, { scale: 0.9 });
      k.in(c, tArr[i] + 0.25 + j * 0.2, { dy: -30 });
      allChips.push(c);
    });
  });
  tl.to(tok, { autoAlpha: 0, duration: 0.3 }, tGo + dur + 0.3);
  tl.to(ab.querySelector("div:last-child div:last-child"), { autoAlpha: 0, duration: 0.2 }, tGo + dur);
  // the rule: each shop supplies what is on its indent; anything else is caught at the bill check
  const tRule = T.w("b2", "वही देना है", -0.3);
  allChips.forEach((c) => tl.fromTo(c, { boxShadow: "0 0 0 0 rgba(46,196,182,0)" }, { boxShadow: "0 0 0 4px rgba(46,196,182,.85)", duration: 0.3, yoyo: true, repeat: 1, immediateRender: false }, tRule));
  const rule = k.text(`<span class="icon" style="width:40px;height:40px;color:#25D366;vertical-align:-8px;margin-right:14px">${k.ICON("check", { sw: 4 })}</span>Only what is on its indent. No more, nothing else.`,
    { cls: "", x: 1250, y: 880, z: 8, hidden: true, style: "font:700 38px var(--f-head);white-space:nowrap" });
  k.in(rule, T.w("b2", "न ज़्यादा", -0.3));
  const catchL = k.text(`<span class="icon" style="width:32px;height:32px;color:var(--warn);vertical-align:-6px;margin-right:12px">${k.ICON("warn", { sw: 3 })}</span>Anything else is caught at the bill check`,
    { cls: "", x: 1250, y: 950, z: 8, hidden: true, style: "font:500 30px var(--f-body);color:var(--ink2);white-space:nowrap" });
  k.in(catchL, T.w("b2", "बिल की जाँच", -0.3));

  // ---------------------------------------------------------------- b3: the shop's bill, photographed by Krishna
  const tB3 = T.b("b3", 0);
  [...cards, ...allChips, ...inds, rule, catchL, ab].forEach((el) => k.out(el, tB3 + 0.3));
  const BX = 905;
  const bill = k.paper("bill", { shop: "Kar Traders", no: "KT/1187", indent: "IND-0001-1", lines: [["Cement OPC 53", 200, 460, "bag"], ["Stone aggregate 20 mm", 10, 2100, "MT"]],
    x: BX, y: 560, scale: 0.9, z: 6, w: 820 });
  const br = bill.getBoundingClientRect();          // measured before its entrance moves it
  k.in(bill, T.w("b3", "दुकान का बिल", -0.4), { dy: 40 });
  const ph = k.phone({ x: 1530, y: 598, scale: 0.93, title: "Purchase Desk", sub: "Krishna's phone", av: "desk", clock: "5:28 PM" });
  k.in(ph.el, tB3 + 0.4, { dx: 60, dy: 0 });
  ph.add(0, { sys: "TODAY" });
  ph.add(0, { dir: "in", text: "🖨 Thanks. Abbas has been told the 3 indents for PS-0001 are printed.", time: "11:24" });
  // the photo: a camera flash over the bill, then the photo in the chat
  const tPhoto = T.w("b3", "बिल की फ़ोटो", -0.2);
  const cam = k.text("", { cls: "", x: BX, y: 560, z: 9, hidden: true, style: `width:780px;height:470px;border:6px solid #fff;border-radius:18px` });
  tl.fromTo(cam, { autoAlpha: 0, scale: 1.15 }, { autoAlpha: 1, scale: 1, duration: 0.3, ease: "power2.out", immediateRender: false }, tPhoto - 0.4);
  tl.to(cam, { autoAlpha: 0, duration: 0.25 }, tPhoto + 0.2);
  const flash = k.text("", { cls: "", x: 960, y: 540, z: 30, hidden: true, style: "width:1920px;height:1080px;background:#fff" });
  tl.fromTo(flash, { autoAlpha: 0.0 }, { autoAlpha: 0.55, duration: 0.06, yoyo: true, repeat: 1, immediateRender: false }, tPhoto);
  const W = bill.offsetWidth, H = bill.offsetHeight, sc = 380 / W;
  const clone = bill.cloneNode(true);
  clone.removeAttribute("class"); clone.className = "paper";
  clone.style.cssText = `position:absolute;left:0;top:0;width:${W}px;transform:scale(${sc});transform-origin:0 0;box-shadow:none`;
  const photo = `<div style="position:relative;width:380px;height:${Math.round(H * sc)}px;overflow:hidden;border-radius:8px;margin-bottom:6px;background:#FBF8F1">${clone.outerHTML}</div>`;
  ph.add(tPhoto + 0.35, { dir: "out", photo, text: "bill", time: "5:30 PM" });

  // ---------------------------------------------------------------- b4: the bot reads it and matches it to the indent
  const tRead = T.w("b4", "बॉट बिल पढ़ता", -0.2);
  const bar = k.text("", { cls: "", x: BX, y: 0, z: 9, hidden: true, style: "width:780px;height:6px;background:#25D366;box-shadow:0 0 18px #25D366" });
  tl.set(bar, { autoAlpha: 1, top: br.top }, tRead);
  tl.to(bar, { top: br.bottom, duration: 1.4, ease: "sine.inOut" }, tRead);
  tl.set(bar, { autoAlpha: 0 }, tRead + 1.45);
  const reply = ph.add(T.w("b4", "इंडेंट से मिलाता", 0), { dir: "in", time: "5:30 PM",
    text: "🧾 *Bill BL-0001* — Kar Traders (no. KT/1187)\nAgainst indent *IND-0001-1* (Kar Traders, approved by M. C. Chadda)\n\n1. Cement OPC 53 — 200 bag × ₹460 = *₹92,000* ✅\n2. Stone aggregate 20 mm — 10 mt × ₹2,100 = *₹21,000* ✅\n\nLines ₹1,13,000 · *Total ₹1,13,000*\n✔ Matches the approved indent.",
    btns: ["✅ Record"] });
  // the four checks, in the left column, each with its part of the bill lit
  const hl = (els, t0, t1) => {
    tl.to(els, { backgroundColor: "rgba(37,211,102,.28)", duration: 0.3 }, t0);
    tl.to(els, { backgroundColor: "rgba(255,255,255,0)", duration: 0.3 }, t1);
  };
  const totalEl = [...bill.children].find((e) => e.textContent.startsWith("Total"));
  const checks = [
    ["Every item was approved", "मंज़ूर नहीं था", bill.querySelectorAll("td:nth-child(2)")],
    ["Quantity within approval", "ज़्यादा मात्रा", bill.querySelectorAll("td:nth-child(3)")],
    ["Rate vs last time", "ज़्यादा रेट", bill.querySelectorAll("td:nth-child(4)")],
    ["Total adds up", "ग़लत जोड़", [totalEl]],
  ];
  const ckEls = checks.map(([txt, said, els], i) => {
    const el = k.text(`<span class="icon" style="width:40px;height:40px;color:#3DDC84;vertical-align:-9px;margin-right:16px">${k.ICON("check", { sw: 4 })}</span>${txt}`,
      { cls: "", x: 64, y: 440 + i * 96, center: false, z: 8, hidden: true, style: "font:600 32px var(--f-body);white-space:nowrap" });
    const t = T.w("b4", said, -0.3);
    k.in(el, t, { dx: -24, dy: 0 });
    const next = i < 3 ? T.w("b4", checks[i + 1][1], -0.3) : T.b("b5", 0);
    hl(els, t, next);
    return el;
  });

  // ---------------------------------------------------------------- b5: Record -> to Chadda Sahab, and the new last rates
  const tTap = T.w("b5", "रिकॉर्ड का बटन", -0.1);
  ph.tap(tTap, reply, 0);
  ph.add(tTap + 0.6, { dir: "in", text: "✅ *BL-0001* (shop bill) recorded and sent to Chadda Sahab, Abbas.", time: "5:31 PM" });
  ckEls.forEach((el) => k.out(el, tTap + 0.5));
  const ds = k.who("appr", { x: 64, y: 470, center: false, size: 84, fs: 32, role: "gets the checked bill", hidden: true, z: 8 });
  const tDad = T.w("b5", "चड्ढा साहब के पास", -0.4);
  k.in(ds, tDad - 0.2, { dx: -24, dy: 0 });
  const doc = k.icon("doc", { size: 64, color: "#BCCBDB", x: 1400, y: 560, z: 12, hidden: true });
  tl.set(doc, { autoAlpha: 1 }, tDad);
  k.along(doc, "M 1380 560 C 1100 380, 420 380, 120 500", tDad, 0.9);
  tl.to(doc, { autoAlpha: 0, duration: 0.2 }, tDad + 0.9);
  // the last-rates card: this bill's rates become the rates the next slip shows
  const rate = (name, r, u) => `<div style="display:flex;justify-content:space-between;gap:20px;margin-top:12px;font:500 28px var(--f-body)">
      <span>${name}</span><span class="mono" style="white-space:nowrap">₹${k.inr(r)} / ${u}</span></div>
      <div class="small" style="text-align:right;color:var(--muted)">Kar Traders, <span class="dt">18 Nov</span></div>`;
  const lr = k.text(`<div style="display:flex;align-items:center;gap:14px"><span class="icon" style="width:42px;height:42px;color:#25D366">${k.ICON("db", { sw: 3 })}</span>
      <span class="head" style="font:700 34px var(--f-head)">Last rates</span></div>
      ${rate("Cement OPC 53", 460, "bag")}${rate("Stone aggregate", 2100, "MT")}`,
    { cls: "card", x: 64, y: 640, center: false, z: 8, hidden: true, style: "width:470px;padding:24px 28px" });
  const tLast = T.w("b5", "पिछला रेट बन जाते", -0.4);
  k.in(lr, tLast - 0.9, { dx: -24, dy: 0 });
  lr.querySelectorAll(".dt").forEach((d, i) => {
    S.onFrame((t) => { d.textContent = t >= tLast + 0.2 + i * 0.25 ? "4 Dec" : "18 Nov"; });
    tl.fromTo(d, { color: "#8197AF" }, { color: "#3DDC84", duration: 0.3, immediateRender: false }, tLast + 0.2 + i * 0.25);
  });
  k.recorded(tLast + 0.6, "Bill BL-0001 · Kar Traders · ₹1,13,000 · matches IND-0001-1", { x: 720, hold: Infinity });
});
