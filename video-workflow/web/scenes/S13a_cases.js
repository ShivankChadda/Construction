// When things go differently, cases 1-2 (x1-x3): an item is not available in the market (Abbas says so while naming the
// shops; it stays open and the site is told when the slip is sent), and Chadda Sahab drops one line of a slip ("3 nahi",
// then Confirm: the rest is approved, line 3 is not bought). No rail: the
// eight steps are done. The header and the five case tiles carry on into S13b.
scene((S) => {
  const k = K(S), { T, tl, gsap, $ } = S, D = k.D;
  k.ambient();
  const head = $(`<div class="stephead"><div class="k">Special cases</div><div class="t">When things go differently</div></div>`,
    { x: 64, y: 34, center: false, z: 10 });
  tl.fromTo(head.children, { autoAlpha: 0, x: -30 }, { autoAlpha: 1, x: 0, duration: 0.55, stagger: 0.09, ease: "power3.out", immediateRender: true }, 0.1);
  const C = caseTiles(S, k);
  tl.fromTo(C.tiles, { autoAlpha: 0, y: 24 }, { autoAlpha: 1, y: 0, duration: 0.45, stagger: 0.14, ease: "back.out(1.5)", immediateRender: true }, T.w("x1", "कुछ ऐसे", -0.1));

  // ------------------------------------------------------------ case 1: not available in the market
  // "N4 nahi mila" is said while Abbas names the shops (before approval); the site is told when the slip is sent.
  const t1 = T.b("x2", 0.0);
  C.on(0, t1);
  const ca = chatCard(S, k, { x: 400, y: 655, w: 660, h: 600, title: "Purchase Desk", sub: "bot · Abbas's phone", hidden: true });
  k.in(ca.el, t1 + 0.2, { dx: -40, dy: 0 });
  ca.add(-1, { dir: "in", text: "📋 *Open for Nicobar* — REQ-NIC-0001\nN1 to N5 · say where to buy each item.", time: "10:55" });
  ca.add(T.w("x2", "एन फ़ोर", -0.6), { dir: "out", text: "N1 N5 Hira Metals\nN2 N3 Kar Traders\nN4 nahi mila", time: "11:02" });
  const draft = ca.add(T.w("x2", "आइटम बाक", -0.2), { dir: "in", text: "🧾 *PS-0002* — draft\n_4 items to buy · 1 site · by Abbas_\n\n⏳ N4 Doors — not available _(stays pending)_\n\n*Shops:* Hira Metals (2) · Kar Traders (2)",
    time: "11:02", btns: ["📤 Send for approval", "✏️ Change"] });
  const tSent = T.w("x2", "स्लिप जाते", -0.1);
  ca.tap(tSent, draft, 0);
  ca.add(tSent + 0.6, { dir: "in", text: "📤 *PS-0002* (4 items) sent to Chadda Sahab for approval.", time: "11:03" });
  const chip = k.chip("N4", { x: 960, y: 560, w: 360, ref: true, z: 7, hidden: true });
  k.in(chip, t1 + 0.6);
  const open = k.tag("Stays open", { icon: "clock", bg: "rgba(255,176,32,.16)", color: "#FFB020", x: 960, y: 662, z: 7, hidden: true });
  k.pop(open, T.w("x2", "आइटम बाक", 0.3));
  const cc = chatCard(S, k, { x: 1520, y: 655, w: 660, h: 600, av: "desk", title: "Purchase Desk", sub: "bot · Chandramohan's phone", hidden: true });
  k.in(cc.el, t1 + 0.4, { dx: 40, dy: 0 });
  cc.add(-1, { dir: "in", text: "📥 Abbas logged your requirement from the group: REQ-NIC-0001, 5 items.", time: "1 Dec" });
  const told = T.w("x2", "अपने आप", -0.3);
  cc.add(told, { dir: "in", text: "📝 *Abbas* on your requirements (Nicobar):\n⏳ N4 Doors — not available _(stays pending)_", time: "11:03" });
  const lay = k.svgLayer(6);
  k.arrow(lay, "M 740 760 C 800 760, 800 700, 850 640", T.w("x2", "नहीं मिला", 0.2), { color: "#2EC4B6", dur: 0.5 });
  k.arrow(lay, "M 1070 640 C 1120 700, 1130 760, 1180 760", told - 0.3, { color: "#2EC4B6", dur: 0.5 });

  // ------------------------------------------------------------ case 2: Chadda Sahab drops a line
  const t2 = T.b("x3", -0.1);
  [ca.el, cc.el, chip, open, lay].forEach((el) => S.out(el, t2 + 0.3));
  C.done(0, t2); C.on(1, t2 + 0.2);
  const lines = D.items.map((it, i) => `<div class="ln" style="display:flex;align-items:center;gap:20px;height:78px;border-bottom:1px solid var(--line);position:relative">
      <span style="font:600 28px var(--f-mono);color:var(--muted);width:34px">${i + 1}</span>
      <span class="icon" style="width:44px;height:44px;color:var(--ink2)">${k.ICON(it.icon)}</span>
      <span style="font:600 30px var(--f-body);flex:1">${it.short || it.name}</span>
      <span style="font:500 27px var(--f-mono);color:var(--ink2);width:180px;text-align:right;white-space:nowrap">${it.qty}</span>
      <span style="font:500 27px var(--f-body);color:var(--muted);width:160px;white-space:nowrap">${it.shop}</span>
      <span class="st icon" style="width:40px;height:40px"></span>
      <span class="strike" style="position:absolute;left:60px;right:70px;top:38px;height:4px;border-radius:2px;background:#FF6464;transform:scaleX(0);transform-origin:0 50%"></span></div>`).join("");
  const slip = k.text(`<div style="display:flex;align-items:baseline;gap:18px;margin-bottom:6px">
      <span style="font:800 40px var(--f-head)">PS-0001</span><span class="small">purchase slip · for approval · by Abbas</span></div>${lines}
      <div class="res" style="margin-top:16px;font:700 30px var(--f-body);color:var(--ok);opacity:0">4 of 5 approved · line 3 is not bought</div>`,
    { cls: "card", x: 560, y: 660, z: 7, hidden: true, style: "width:990px;padding:26px 34px 28px" });
  k.in(slip, t2 + 0.45, { dx: -40, dy: 0 });
  const cd = chatCard(S, k, { x: 1500, y: 660, w: 680, h: 600, title: "Purchase Desk", sub: "bot · Chadda Sahab's phone", hidden: true });
  k.in(cd.el, t2 + 0.6, { dx: 40, dy: 0 });
  cd.add(-1, { dir: "in", text: "🧾 *PS-0001* — for your approval\n_5 items to buy · 1 site · by Abbas_\n*Est. value: ₹6,41,250*", time: "11:06" });
  const tNo = T.w("x3", "तीन नहीं", -0.3);
  cd.add(tNo, { dir: "out", text: "3 nahi", time: "11:18" });
  const ask = cd.add(tNo + 0.7, { dir: "in", text: "*PS-0001*: approve 1, 2, 4, 5 · reject 3 (Stone aggregate 20 mm)?", time: "11:18", btns: ["✅ Confirm", "✏️ Change"] });
  cd.tap(T.w("x3", "कन्फ़र्म दबाते", 0.1), ask, 0);
  const tOk = T.w("x3", "बाक़ी सब", -0.3);
  cd.add(tOk + 0.6, { dir: "in", text: "✅ *PS-0001* approved: 4 of 5 lines.\n❌ 3. Stone aggregate 20 mm — not approved", time: "11:19" });
  const lns = [...slip.querySelectorAll(".ln")];
  lns.forEach((ln, i) => {
    const st = ln.querySelector(".st");
    if (i === 2) { st.style.color = "#FF6464"; st.innerHTML = k.ICON("cross", { sw: 4 }); }
    else { st.style.color = "#3DDC84"; st.innerHTML = k.ICON("check", { sw: 4 }); }
    gsap.set(st, { autoAlpha: 0 });
  });
  [0, 1, 3, 4].forEach((i, j) => tl.fromTo(lns[i].querySelector(".st"), { autoAlpha: 0, scale: 0.3 }, { autoAlpha: 1, scale: 1, duration: 0.35, ease: "back.out(2.4)", immediateRender: false }, tOk + 0.4 + j * 0.2));
  const tDrop = T.w("x3", "और वो एक लाइन", -0.1);
  tl.to(lns[2], { backgroundColor: "rgba(255,100,100,.10)", duration: 0.3 }, tDrop);
  tl.to(lns[2].querySelector(".strike"), { scaleX: 1, duration: 0.5, ease: "power2.inOut" }, tDrop + 0.2);
  tl.fromTo(lns[2].querySelector(".st"), { autoAlpha: 0, scale: 0.3 }, { autoAlpha: 1, scale: 1, duration: 0.35, ease: "back.out(2.4)", immediateRender: false }, tDrop + 0.6);
  tl.to([...lns[2].children].filter((c) => !c.classList.contains("st") && !c.classList.contains("strike")), { opacity: 0.45, duration: 0.4 }, tDrop + 0.4);
  tl.to(slip.querySelector(".res"), { opacity: 1, duration: 0.4 }, tDrop + 1.0);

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
