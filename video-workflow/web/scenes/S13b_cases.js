// When things go differently, cases 3-5 (x4-x6): a shop bill that doesn't match its indent (Krishna sees the warnings
// first; once recorded the bill goes to Chadda Sahab and Abbas with them), a short delivery at site, and a bill that
// matches no indent at all. The header and the case tiles are S13a's, on screen from the first frame.
scene((S) => {
  const k = K(S), { T, tl, gsap, $ } = S, D = k.D;
  k.ambient();
  $(`<div class="stephead"><div class="k">Special cases</div><div class="t">When things go differently</div></div>`,
    { x: 64, y: 34, center: false, z: 10 });
  const C = caseTiles(S, k);
  C.done(0, 0, true); C.on(1, 0, true);
  const tdCells = (paper, row) => [...paper.querySelectorAll("tbody tr")][row].querySelectorAll("td");
  const mark = (el, t, c = "rgba(255,100,100,.28)") => tl.fromTo(el, { backgroundColor: "rgba(255,100,100,0)" }, { backgroundColor: c, duration: 0.3, immediateRender: false }, t);

  // ------------------------------------------------------------ case 3: the bill doesn't match
  const t3 = T.b("x4", 0.0);
  C.done(1, t3); C.on(2, t3 + 0.15);
  const bill = k.paper("bill", { shop: "Kar Traders", no: "KT/1203", indent: "IND-0001-1", lines: [["Cement OPC 53", 210, 495, "bag"]],
    x: 400, y: 640, w: 640, z: 7, hidden: true });
  k.in(bill, t3 + 0.3, { dx: -40, dy: 0 });
  const bc = tdCells(bill, 0);
  mark(bc[2], T.w("x4", "दो सौ दस", -0.1));
  mark(bc[3], T.w("x4", "लगा दिया", -0.6));
  const ck = chatCard(S, k, { x: 1080, y: 660, w: 640, h: 640, title: "Purchase Desk", sub: "bot · Krishna's phone", hidden: true });
  k.in(ck.el, t3 + 0.5, { dy: 30 });
  ck.add(-1, { dir: "in", text: "✅ *BL-0001* (shop bill) recorded and sent to Chadda Sahab, Abbas.", time: "6 Dec" });
  ck.add(T.w("x4", "बिल बना दिया", -0.2), { dir: "out", text: "📷 Photo · bill KT/1203", time: "5:02 PM" });
  const chk = ck.add(T.w("x4", "बॉट बिल पर", -0.2), { dir: "in", text: "🧾 *Bill BL-0002* — Kar Traders (no. KT/1203)\nAgainst indent *IND-0001-1*\n\n1. Cement OPC 53 — 210 bag × 495 = *1,03,950*\n    ⚠️ Billed 210 bag; approved 200 bag\n    ⚠️ Rate ₹495 is 7.6% above last ₹460 (Kar Traders, 18 Nov)\n\n*Total 1,03,950*",
    time: "5:02 PM", btns: ["✅ Record bill"] });
  // Krishna sees it first
  const kr = alertee(S, k, "acct", { x: 1665, y: 420, z: 7, hidden: true });
  k.in(kr, T.w("x4", "पहले देखते", -0.4), { dx: 30, dy: 0 });
  tl.to(kr, { borderColor: "#B392F0", backgroundColor: "#2A2140", duration: 0.3 }, T.w("x4", "पहले देखते", -0.2));
  tl.to(kr.querySelector(".bell"), { opacity: 1, duration: 0.2 }, T.w("x4", "पहले देखते", -0.2));
  const tRec = T.w("x4", "रिकॉर्ड करते", 0.1);
  ck.tap(tRec, chk, 0);
  ck.add(tRec + 0.6, { dir: "in", text: "✅ *BL-0002* (shop bill) recorded and sent to Chadda Sahab, Abbas — with its warnings.", time: "5:03 PM" });
  // then it reaches Chadda Sahab and Abbas, warnings and all
  const ap = alertee(S, k, "appr", { x: 1665, y: 640, z: 7, hidden: true });
  const ab = alertee(S, k, "logi", { x: 1665, y: 800, z: 7, hidden: true });
  const lay3 = k.svgLayer(6);
  const tA = T.w("x4", "चड्ढा साहब और अब्बास", -0.3), tB = T.w("x4", "अब्बास जी के पास", -0.3);
  k.in(ap, tA - 0.2, { dx: 30, dy: 0 }); k.in(ab, tB - 0.2, { dx: 30, dy: 0 });
  k.arrow(lay3, "M 1405 700 C 1440 680, 1450 650, 1470 645", tA - 0.4, { color: "#FFB020", dur: 0.35 });
  k.arrow(lay3, "M 1405 760 C 1440 780, 1450 800, 1470 802", tB - 0.4, { color: "#FFB020", dur: 0.35 });
  ap.light(tA); ab.light(tB);

  // ------------------------------------------------------------ case 4: short at site
  const t4 = T.b("x5", -0.1);
  [bill, ck.el, kr, ap, ab, lay3].forEach((el) => S.out(el, t4 + 0.3));
  C.done(2, t4); C.on(3, t4 + 0.2);
  const line = k.text(`<div style="display:flex;align-items:center;gap:18px;margin-bottom:18px">
      <span class="icon" style="width:58px;height:58px;color:var(--ink2)">${k.ICON("sheet")}</span>
      <div><div style="font:800 40px/1.1 var(--f-head)">Aluminium sheets</div><div class="small">DSP-0001 · line 5 · N5</div></div></div>
      <div style="display:flex;gap:22px">
        <div style="flex:1;padding:18px 22px;border-radius:16px;background:var(--card2)"><div class="small">Sent</div><div style="font:700 64px var(--f-mono)">100</div></div>
        <div class="arr" style="flex:1;padding:18px 22px;border-radius:16px;background:var(--card2);border:2px solid transparent"><div class="small">Arrived</div><div style="font:700 64px var(--f-mono)"><span class="cnt">100</span></div></div></div>
      <div class="gap" style="margin-top:18px;font:700 34px var(--f-body);color:var(--bad);opacity:0">5 sheets short</div>`,
    { cls: "card", x: 400, y: 640, z: 7, hidden: true, style: "width:640px;padding:30px 34px" });
  k.in(line, t4 + 0.45, { dx: -40, dy: 0 });
  const tArr = T.w("x5", "पचानवे", -0.2);
  S.count(line.querySelector(".cnt"), 100, 95, tArr, 0.8, (v) => String(Math.round(v)));
  tl.to(line.querySelector(".arr"), { borderColor: "#FF6464", duration: 0.3 }, tArr + 0.5);
  tl.to(line.querySelector(".gap"), { opacity: 1, duration: 0.35 }, tArr + 0.7);
  const cs = chatCard(S, k, { x: 1080, y: 660, w: 640, h: 640, title: "Purchase Desk", sub: "bot · Chandramohan's phone", hidden: true });
  k.in(cs.el, t4 + 0.6, { dy: 30 });
  const dsp = cs.add(-1, { dir: "in", text: "🚚 *Delivery slip DSP-0001 → Nicobar*\n_via MV Kalighat · sent by Abbas_\n\n1. N1 TMT steel — 5 mt\n…\n5. N5 Aluminium sheets — 100 sheet", time: "7 Dec", btns: ["✅ All received", "⚠️ Short/damaged"] });
  const tShort = T.w("x5", "शॉर्ट या डैमेज्ड", 0.2);
  cs.tap(tShort, dsp, 1);
  cs.add(tShort + 0.6, { dir: "in", text: "Tell me what actually came for DSP-0001:\n1. TMT steel — 5 mt\n…\n5. Aluminium sheets — 100 sheet\n\nReply like *1-45, 3-0* (line – qty received).", time: "8:44" });
  cs.add(T.w("x5", "क्या आया", -0.2), { dir: "out", text: "5-95", time: "8:45" });
  const tKami = T.w("x5", "कमी की", -0.2);
  cs.add(tKami, { dir: "in", text: "⚠️ *DSP-0001 short*: Aluminium sheets — 95 of 100 sheet came. Abbas, Chadda Sahab and Krishna have been told.", time: "8:45" });
  const who = [["logi", "अब्बास जी", 480], ["appr", "चड्ढा साहब, और", 640], ["acct", "कृष्णा जी", 800]].map(([key, ph, y]) => {
    const el = alertee(S, k, key, { x: 1665, y, z: 7, hidden: true });
    k.in(el, tKami + 0.2, { dx: 30, dy: 0 });
    el.light(T.w("x5", ph, -0.15));
    return el;
  });

  // ------------------------------------------------------------ case 5: bought without approval
  const t5 = T.b("x6", -0.1);
  [line, cs.el, ...who].forEach((el) => S.out(el, t5 + 0.3));
  C.done(3, t5); C.on(4, t5 + 0.2);
  const bill5 = k.paper("bill", { shop: "Om Traders", no: "OT/0458", indent: "none", lines: [["Wall putty", 10, 780, "bag"]],
    x: 400, y: 640, w: 640, z: 7, hidden: true });
  k.in(bill5, t5 + 0.45, { dx: -40, dy: 0 });
  const refLine = [...bill5.querySelectorAll("div")].find((d) => d.textContent.startsWith("To: "));
  const c5 = chatCard(S, k, { x: 1080, y: 660, w: 640, h: 640, title: "Purchase Desk", sub: "bot · Krishna's phone", hidden: true });
  k.in(c5.el, t5 + 0.6, { dy: 30 });
  c5.add(-1, { dir: "in", text: "✅ *BL-0002* (shop bill) recorded and sent to Chadda Sahab, Abbas — with its warnings.", time: "6 Dec" });
  c5.add(T.w("x6", "तो उसका बिल", -0.2), { dir: "out", text: "📷 Photo · bill OT/0458", time: "6:10 PM" });
  const tNone = T.w("x6", "किसी इंडेंट से", 0.0);
  if (refLine) mark(refLine, tNone - 0.3);
  c5.add(tNone + 0.3, { dir: "in", text: "🧾 *Bill BL-0003* — Om Traders (no. OT/0458)\n\n1. Wall putty — 10 bag × 780 = *7,800*\n\n*Total 7,800*", time: "6:10 PM" });
  const tNot = T.w("x6", "नहीं थी", -0.5);
  c5.add(tNot, { dir: "in", text: "⚠️ No approved indent matches this bill — this purchase was not approved", time: "6:10 PM" });
  const badge = k.text(`<div style="display:flex;align-items:center;gap:20px">
      <span class="icon" style="width:72px;height:72px;color:var(--bad)">${k.ICON("cross", { sw: 3.6 })}</span>
      <div><div style="font:800 44px/1.05 var(--f-head);color:var(--bad);white-space:nowrap">Not approved</div>
      <div class="small" style="margin-top:6px">no indent behind this bill</div></div></div>`,
    { cls: "card", x: 1662, y: 640, z: 7, hidden: true, style: "width:390px;padding:28px 26px;border:2.5px solid #FF6464;background:#2A1518" });
  k.pop(badge, tNot + 0.2, { from: 0.7 });
  const lay5 = k.svgLayer(6);
  k.arrow(lay5, "M 1405 640 C 1430 640, 1440 640, 1462 640", tNot + 0.05, { color: "#FF6464", dur: 0.3 });

  // ------------------------------------------------------------ local helpers (the same in S13a and S13b)
  // The case index: five numbered tiles under the header; the active case glows in its colour, finished ones dim.
  function caseTiles(S, k, o) {
    const titles = ["Not available in the market", "Chadda Sahab drops a line", "The bill doesn't match", "Short at site", "Bought without approval"];
    const cols = ["#2EC4B6", "#F2C14E", "#B392F0", "#FF8A4C", "#FF6464"];
    const row = S.$(`<div style="display:flex;gap:26px;width:1792px">${titles.map((tt, i) => `
      <div class="ct" style="flex:1;display:flex;align-items:center;gap:16px;padding:14px 18px;border-radius:18px;background:var(--card);border:2px solid var(--cardEdge);height:104px">
        <div class="cn" style="width:52px;height:52px;border-radius:50%;display:grid;place-items:center;flex:none;font:700 26px var(--f-mono);border:2.5px solid ${cols[i]};color:${cols[i]}">${i + 1}</div>
        <div class="cl" style="font:600 26px/1.18 var(--f-body);color:var(--ink2)">${tt}</div></div>`).join("")}</div>`,
      { x: 64, y: 182, center: false, z: 8 });
    const tiles = [...row.querySelectorAll(".ct")];
    const api = { row, tiles, cols, titles };
    // light case i (0-based) at t; the case before it is dimmed as done
    api.on = (i, t, instant) => {
      const v = { borderColor: cols[i], backgroundColor: cols[i] + "26" };
      if (instant) { S.gsap.set(tiles[i], v); tiles[i].querySelector(".cl").style.color = "var(--ink)"; }
      else { S.tl.to(tiles[i], Object.assign({ duration: 0.35 }, v), t); S.tl.to(tiles[i].querySelector(".cl"), { color: "#EDF3FA", duration: 0.3 }, t);
        S.tl.fromTo(tiles[i], { scale: 1 }, { scale: 1.05, duration: 0.18, yoyo: true, repeat: 1, immediateRender: false }, t); }
    };
    api.done = (i, t, instant) => {
      const v = { borderColor: "rgba(190,215,240,.18)", backgroundColor: "#13263E", opacity: 0.55 };
      if (instant) S.gsap.set(tiles[i], v); else S.tl.to(tiles[i], Object.assign({ duration: 0.35 }, v), t);
      if (instant) tiles[i].querySelector(".cl").style.color = "var(--ink2)"; else S.tl.to(tiles[i].querySelector(".cl"), { color: "#BCCBDB", duration: 0.3 }, t);
    };
    return api;
  }

  // A WhatsApp chat as a card (no phone body): header with who it is, then bubbles that scroll like the phone's.
  function chatCard(S, k, o) {
    const { $, tl, onFrame } = S;
    let av;
    if (o.av === "desk" || !o.av) av = `<div class="av bot" style="width:56px;height:56px;border-width:0"><span class="icon" style="width:32px;height:32px">${k.ICON("bot", { sw: 3 })}</span></div>`;
    else { const p = k.D.people[o.av]; av = `<div class="av" style="width:56px;height:56px;border-width:0;background:${p.color};color:#0A1524"><span style="font:800 ${p.ini.length > 2 ? 17 : 22}px var(--f-head)">${p.ini}</span></div>`; }
    const H = o.h || 600, HEAD = 86;
    const el = $(`<div style="width:${o.w || 640}px;height:${H}px;border-radius:28px;overflow:hidden;background:var(--wa-bg);color:#111B21;box-shadow:0 30px 70px -28px rgba(0,0,0,.85)">
      <div style="height:${HEAD}px;background:var(--wa-head);color:#fff;display:flex;align-items:center;gap:16px;padding:0 22px">${av}
        <div style="min-width:0"><div style="font:600 27px/1.15 var(--f-body);white-space:nowrap">${o.title || "Purchase Desk"}</div>
        <div style="font:400 22px/1.2 var(--f-body);opacity:.88;white-space:nowrap">${o.sub || ""}</div></div></div>
      <div class="cc" style="position:absolute;left:0;right:0;top:${HEAD}px;bottom:0;overflow:hidden;background-image:radial-gradient(rgba(120,95,60,.07) 1.4px,transparent 1.9px);background-size:22px 22px">
        <div class="st" style="position:absolute;left:0;right:0;top:0;padding:16px 16px 12px;display:flex;flex-direction:column;gap:10px"></div></div></div>`,
      { x: o.x, y: o.y, center: o.center ?? true, z: o.z ?? 6, hidden: o.hidden });
    const st = el.querySelector(".st"), VIEW = H - HEAD;
    const marks = [];
    const c = { el };
    c.add = (t, m) => {
      const row = document.createElement("div");
      row.className = `row ${m.dir || "in"}`;
      let inner = "";
      if (m.sender) inner += `<div class="snd" style="color:${m.scol || "#1FA855"}">${k.esc(m.sender)}</div>`;
      if (m.text) inner += `<span class="tx">${k.waFmt(m.text)}</span>`;
      inner += `<span class="mt">${m.time || ""}${m.dir === "out" ? '<span class="tk">✓✓</span>' : ""}</span>`;
      if (m.btns) inner += `<div class="btns">${m.btns.map((b) => `<div>${k.esc(b)}</div>`).join("")}</div>`;
      row.innerHTML = `<div class="bub">${inner}</div>`;
      st.appendChild(row);
      marks.push([Math.max(0, t), Math.min(0, VIEW - (row.offsetTop + row.offsetHeight + 14))]);
      if (t > 0) tl.fromTo(row, { autoAlpha: 0, y: 18, scale: 0.97 }, { autoAlpha: 1, y: 0, scale: 1, duration: 0.38, ease: "power2.out", immediateRender: true }, t);
      return row;
    };
    onFrame((t) => {
      let y = 0, prev = 0;
      for (const [tm, target] of marks) {
        if (t < tm) break;
        const u = tm <= 0 ? 1 : S.ease("power3.out")(S.clamp((t - tm) / 0.5));
        y = prev + (target - prev) * u; prev = target;
      }
      st.style.transform = `translateY(${y}px)`;
    });
    c.tap = (t, row, i = 0) => {
      const b = row.querySelectorAll(".btns div")[i];
      const dot = document.createElement("div");
      dot.className = "tapdot";
      Object.assign(dot.style, { position: "absolute", left: "50%", top: "50%", marginLeft: "-32px", marginTop: "-32px" });
      b.appendChild(dot);
      tl.fromTo(dot, { autoAlpha: 0, scale: 1.6 }, { autoAlpha: 1, scale: 0.8, duration: 0.25, ease: "power2.out", immediateRender: true }, t - 0.25);
      tl.to(dot, { autoAlpha: 0, scale: 1.3, duration: 0.3 }, t + 0.05);
      tl.to(b, { backgroundColor: "#D9FDD3", duration: 0.2 }, t);
    };
    return c;
  }

  // a person who gets told: avatar, name, and a bell that lights up
  function alertee(S, k, key, o) {
    const p = k.D.people[key];
    const el = S.$(`<div style="display:flex;align-items:center;gap:18px;padding:14px 26px 14px 14px;border-radius:999px;background:var(--card2);border:2px solid ${p.color}55;white-space:nowrap">
      <div class="av" style="width:66px;height:66px;color:${p.color};background:${p.color}22"><span style="font-size:${p.ini.length > 2 ? 20 : 26}px">${p.ini}</span></div>
      <span style="font:700 30px var(--f-head)">${p.name}</span>
      <span class="bell icon" style="width:38px;height:38px;color:var(--warn);opacity:.25">${k.ICON("warn", { sw: 3 })}</span></div>`, o);
    el.light = (t) => {
      S.tl.to(el, { borderColor: "#FFB020", backgroundColor: "#3A2A0E", duration: 0.3 }, t);
      S.tl.to(el.querySelector(".bell"), { opacity: 1, duration: 0.2 }, t);
      S.tl.fromTo(el.querySelector(".bell"), { rotation: -18 }, { rotation: 18, duration: 0.12, yoyo: true, repeat: 5, ease: "sine.inOut", immediateRender: false }, t);
    };
    return el;
  }
});
