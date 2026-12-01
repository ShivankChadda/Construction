// Step 5 · Indents (i1-i4): the approved slip becomes one indent per shop (Kar Traders, Hira Metals, Om Traders);
// they reach Krishna in one PDF, he prints them, hands them to Abbas and taps "Printed"; an indent carries no
// prices, only items, quantities, the site and the approval, and its QR shows the shop it is genuine.
scene((S) => {
  const k = K(S), { T, tl, gsap } = S, D = k.D;
  k.ambient();
  k.rail(5);
  k.stepHead(5, "Indents", "acct");
  const violet = D.people.acct.color;

  // ---------------------------------------------------------------- the signed slip, where step 4 left it
  const slip = k.paper("slip", { approved: true, x: 1512, y: 540, scale: 0.86, z: 6 });
  const tSplit = T.w("i2", "अलग इंडेंट", -0.3);
  tl.to(slip, { left: 290, top: 650, scale: 0.42, duration: 0.9, ease: "power3.inOut" }, tSplit);

  // ---------------------------------------------------------------- three indents, one per shop
  const SHOPS = [["Kar Traders", "IND-0001-1", "कार ट्रेडर्स"], ["Hira Metals", "IND-0001-2", "हीरा मेटल्स"], ["Om Traders", "IND-0001-3", "ओम ट्रेडर्स"]];
  const XS = [810, 1250, 1690];
  const tShops = T.w("i2", "तीन दुकानें", -0.2), tFan = T.w("i2", "तीन इंडेंट", -0.3);
  const lay0 = k.svgLayer(4);
  tl.to(lay0, { autoAlpha: 0, duration: 0.3 }, T.b("i3", 0));
  const cols = SHOPS.map(([shop, no, said], i) => {
    const card = k.shop(shop, { x: XS[i], y: 300, z: 8, hidden: true, w: 380 });
    const p = k.paper("indent", { shop, no, x: XS[i], y: 548, scale: 0.46, z: 7 });
    const n = k.text(`${no}<span style="color:var(--muted)"> · ${D.items.filter((x) => x.shop === shop).length === 1 ? "1 item" : "2 items"}</span>`,
      { cls: "mono", x: XS[i], y: 752, z: 8, hidden: true, style: "font:600 28px var(--f-mono);color:var(--ink);white-space:nowrap" });
    k.in(card, tShops + i * 0.15, { dy: -20 });
    // each indent flies out of the slip into its column
    // each indent is drawn out of the slip: a line from the slip, then the indent grows in its column
    k.arrow(lay0, `M 500 640 C 560 640, ${XS[i] - 260} 548, ${XS[i] - 205} 548`, tFan + i * 0.18, { color: "rgba(179,146,240,.75)", w: 3, dur: 0.45 });
    tl.fromTo(p, { scale: 0.3, autoAlpha: 0 }, { scale: 0.46, autoAlpha: 1, duration: 0.55, ease: "back.out(1.4)", immediateRender: true }, tFan + 0.3 + i * 0.18);
    k.in(n, tFan + 0.5 + i * 0.18);
    // lit as its shop is named
    const tn = T.w("i2", said, -0.15);
    tl.fromTo(card, { boxShadow: "0 0 0 0px rgba(179,146,240,0)", borderColor: "rgba(190,215,240,.18)" },
      { boxShadow: "0 0 0 5px rgba(179,146,240,.9)", borderColor: violet, duration: 0.3, immediateRender: false }, tn);
    tl.to(card, { boxShadow: "0 0 0 0px rgba(179,146,240,0)", duration: 0.5 }, tn + 1.2);
    tl.fromTo(p, { scale: 0.46 }, { scale: 0.5, duration: 0.3, yoyo: true, repeat: 1, ease: "power2.out", immediateRender: false }, tn);
    return { card, p, n };
  });

  // ---------------------------------------------------------------- i3: one PDF to Krishna, printed, handed to Abbas
  const tI3 = T.b("i3", 0);
  k.out(slip, tI3 + 0.4);
  // the three indents fold into one PDF: they leave in place, the PDF appears where they were and flies to Krishna
  cols.forEach(({ card, p, n }) => { k.out(card, tI3 + 0.35); k.out(n, tI3 + 0.35); k.out(p, tI3 + 0.35, { dy: 0 }); });
  const pdf = k.text(`<div style="width:120px;height:150px;border-radius:10px;background:#E5484D;color:#fff;font:800 34px var(--f-body);display:grid;place-items:end center;padding-bottom:18px;box-shadow:0 20px 40px -14px rgba(0,0,0,.8)">PDF</div>
      <div style="font:600 28px var(--f-mono);margin-top:12px;color:var(--ink);white-space:nowrap">3 pages</div>`,
    { cls: "", x: 1250, y: 560, z: 9, hidden: true, style: "display:flex;flex-direction:column;align-items:center" });
  k.pop(pdf, tI3 + 0.3, { from: 0.4 });
  const tFlyPdf = T.w("i3", "कृष्णा जी के पास", -0.9);
  tl.to(pdf.lastElementChild, { autoAlpha: 0, duration: 0.2 }, tFlyPdf - 0.2);      // the label goes before the flight
  tl.to(pdf, { left: 790, top: 520, scale: 0.3, autoAlpha: 0, duration: 0.7, ease: "power2.in" }, tFlyPdf);
  const ph = k.phone({ x: 760, y: 598, scale: 0.93, title: "Purchase Desk", sub: "Krishna's phone", av: "desk", clock: "11:21", z: 5 });
  k.in(ph.el, tI3 + 0.4, { dx: -60, dy: 0 });
  ph.add(0, { sys: "TODAY" });
  ph.add(0, { dir: "in", text: "✅ *PS-0001 approved* by M. C. Chadda — 5 of 5 items.", time: "11:20" });
  const tPdf = T.w("i3", "कृष्णा जी के पास", -0.3);
  ph.add(tPdf, { dir: "in", doc: { name: "IND-0001_print.pdf", meta: "3 pages · PDF" }, text: "PS-0001 indents — 3 pages, one per shop. Print and hand to Abbas.", time: "11:21" });
  const btn = ph.add(tPdf + 0.7, { dir: "in", text: "🖨 Tap when the 3 indents for PS-0001 are printed and handed to Abbas.", time: "11:21", btns: ["🖨 Printed"] });

  // the printer, and three sheets coming out of it
  const PX = 1420, PY = 470;
  const printer = k.icon("printer", { size: 250, color: "#BCCBDB", x: PX, y: PY, z: 7, hidden: true, sw: 1.8 });
  const tPrint = T.w("i3", "प्रिंट निकालते", -0.4);
  k.pop(printer, tPrint - 0.3, { from: 0.85 });
  const sheets = [0, 1, 2].map((i) => {
    const sh = k.text(`<div style="height:10px;background:#15803D;border-radius:2px;margin-bottom:10px"></div>
      <div style="height:8px;background:#C9C2B1;margin:6px 0;width:80%"></div><div style="height:8px;background:#C9C2B1;margin:6px 0;width:64%"></div>
      <div style="height:8px;background:#C9C2B1;margin:6px 0;width:72%"></div><div style="height:28px;border:2px solid #1E3A8A;margin-top:12px"></div>`,
      { cls: "", x: PX, y: PY + 60, z: 6, hidden: true, style: "width:150px;height:190px;background:#FBF8F1;border-radius:4px;padding:14px;box-shadow:0 12px 26px -10px rgba(0,0,0,.7)" });
    const t = tPrint + 0.2 + i * 0.55;
    tl.fromTo(sh, { autoAlpha: 1, top: PY + 10, rotation: 0 }, { autoAlpha: 1, top: PY + 190 + i * 10, left: PX - 30 + i * 30, rotation: (i - 1) * 5, duration: 0.5, ease: "power2.out", immediateRender: false }, t);
    tl.set(sh, { autoAlpha: 0 }, 0);
    tl.set(sh, { autoAlpha: 1 }, t);
    return sh;
  });
  // handed to Abbas
  const ab = k.who("logi", { x: 1560, y: 900, size: 84, fs: 32, role: "gets the 3 indents", hidden: true, z: 8 });
  const tHand = T.w("i3", "अब्बास जी को देते", -0.3);
  k.in(ab, tHand - 0.4, { dx: 30, dy: 0 });
  sheets.forEach((sh, i) => tl.to(sh, { left: 1290 + i * 14, top: 905, scale: 0.42, rotation: 0, duration: 0.7, ease: "power3.inOut" }, tHand + i * 0.12));
  // the tap on "Printed"
  const tTap = T.w("i3", "प्रिंटेड का बटन", -0.1);
  ph.tap(tTap, btn, 0);
  ph.add(tTap + 0.6, { dir: "in", text: "🖨 Thanks. Abbas has been told the 3 indents for PS-0001 are printed.", time: "11:24" });
  k.recorded(tTap + 0.8, "3 indents printed by Krishna · handed to Abbas", { x: 1290, hold: 3.0 });

  // ---------------------------------------------------------------- i4: what an indent says (the Om Traders one, close up)
  const tI4 = T.b("i4", 0);
  [ph.el, printer, ab, ...sheets].forEach((el) => k.out(el, tI4 + 0.4));
  const big = k.paper("indent", { shop: "Om Traders", no: "IND-0001-3", x: 1270, y: 588, scale: 0.84, z: 6 });
  const r = (sel) => big.querySelector(sel).getBoundingClientRect();
  const rBan = r(".banner"), rTab = r("table"), rSig = r(".sig"), rQr = r(".qr");
  k.in(big, tI4 + 0.3, { dx: 60, dy: 0 });

  const lay = k.svgLayer(9);
  const CX = 600;           // callouts' right edge
  const callout = (html, y, t, col, target) => {
    const el = k.text(html, { cls: "", x: CX, y, z: 10, hidden: true,
      style: `transform-origin:100% 50%;font:600 32px/1.2 var(--f-body);white-space:nowrap;padding:14px 22px;border-radius:16px;background:var(--card);border:1.5px solid ${col}88` });
    gsap.set(el, { xPercent: -100 });
    k.in(el, t, { dx: -30, dy: 0 });
    k.arrow(lay, `M ${CX + 14} ${y} C ${CX + 110} ${y}, ${target[0] - 120} ${target[1]}, ${target[0] - 10} ${target[1]}`, t + 0.2, { color: col, w: 4, dur: 0.5 });
    return el;
  };
  const icn = (n, c) => `<span class="icon" style="width:34px;height:34px;color:${c};vertical-align:-7px;margin-right:12px">${k.ICON(n, { sw: 3 })}</span>`;
  {
    const y = rTab.top + rTab.height * 0.5, t = T.w("i4", "रेट नहीं होता", -0.4), x0 = rTab.right + 150;
    const el = k.text(`${icn("cross", "#FF6464")}No prices`, { cls: "", x: x0, y: y + 70, z: 10, hidden: true,
      style: "font:600 32px/1.2 var(--f-body);white-space:nowrap;padding:14px 22px;border-radius:16px;background:var(--card);border:1.5px solid #FF646488" });
    k.in(el, t, { dx: 30, dy: 0 });
    k.arrow(lay, `M ${x0} ${y + 36} C ${x0} ${y + 10}, ${rTab.right + 40} ${y}, ${rTab.right - 6} ${y}`, t + 0.2, { color: "#FF6464", w: 4, dur: 0.5 });
  }
  callout(`${icn("doc", "#BCCBDB")}Items · quantities · site`, rTab.top - 66, T.w("i4", "आइटम, मात्रा, साइट", -0.3), "#BCCBDB", [rTab.left + 10, rTab.top + 18]);
  callout(`${icn("stamp", "#F2C14E")}Chadda Sahab's approval`, rSig.top + rSig.height * 0.5, T.w("i4", "चड्ढा साहब की मंज़ूरी", -0.3), "#F2C14E", [rSig.left + 6, rSig.top + rSig.height * 0.5]);
  callout(`${icn("handshake", "#25D366")}Supplied on credit against it`, rBan.top + rBan.height * 0.5 - 40, T.w("i4", "उधार पर माल", -0.3), "#25D366", [rBan.left + 6, rBan.top + rBan.height * 0.5]);

  // the scan of the QR, and the answer
  const tScan = T.w("i4", "क्यू आर कोड", -0.2);
  const pad = 18;
  const frame = k.text("", { cls: "", x: rQr.left - pad, y: rQr.top - pad, center: false, z: 11, hidden: true,
    style: `width:${rQr.width + 2 * pad}px;height:${rQr.height + 2 * pad}px;border:5px solid #25D366;border-radius:14px;box-shadow:0 0 0 4px rgba(37,211,102,.25)` });
  const line = k.text("", { cls: "", x: rQr.left - 6, y: rQr.top, center: false, z: 12, hidden: true,
    style: `width:${rQr.width + 12}px;height:4px;background:#25D366;box-shadow:0 0 14px #25D366` });
  k.pop(frame, tScan, { from: 1.3, ease: "power3.out" });
  tl.set(line, { autoAlpha: 1 }, tScan + 0.3);
  tl.fromTo(line, { y: 0 }, { y: rQr.height, duration: 0.7, yoyo: true, repeat: 3, ease: "sine.inOut", immediateRender: false }, tScan + 0.3);
  tl.set(line, { autoAlpha: 0 }, tScan + 3.2);
  const badge = k.text(`${icn("check", "#3DDC84")}Genuine · not yet supplied`, { cls: "", x: 1270, y: 972, z: 12, hidden: true,
    style: "font:700 32px var(--f-body);white-space:nowrap;padding:14px 26px;border-radius:999px;background:#0E2E26;border:2px solid rgba(61,220,132,.6);color:#EDF3FA" });
  k.pop(badge, T.w("i4", "असली है", -0.5), { from: 0.7 });
});
