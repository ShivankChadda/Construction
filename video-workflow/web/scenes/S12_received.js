// Step 8 · Received at site (g1-g4): MV Kalighat reaches Car Nicobar, Chandramohan checks each item against his printed
// delivery slip and taps All received; the site stock updates; then the whole record of this one list, in one place.
// The harbour is S11's, and the ship carries on from where S11 left it (u = 0.2), with the five items on deck.
scene((S) => {
  const k = K(S), { T, tl, gsap, $, onFrame } = S, D = k.D;
  k.ambient();
  const rail = k.rail(8);
  const head = k.stepHead(8, "Received at site", "site");

  // ------------------------------------------------------------ the voyage ends at Car Nicobar
  const H = harbour(S, k);
  const tArr = T.w("g2", "उतरता", -0.3);
  const sine = S.ease("sine.inOut");
  onFrame((t) => {
    const u = 0.2 + 0.8 * sine(S.clamp(t / tArr));
    const calm = 1 - S.clamp((t - tArr + 0.6) / 0.6);   // the ship settles at the island
    gsap.set(H.ship, { left: H.X0 + (H.X1 - H.X0) * u, top: H.WATER - 70 + Math.sin(t * 1.7) * 2.5 * calm, rotation: Math.sin(t * 1.3) * 0.6 * calm });
  });
  // the goods go ashore, one by one (positions in the ship's own frame, which is still now)
  const ashore = [[315, 98], [367, 98], [419, 98], [341, 48], [393, 48]];
  const spots = [[100, 97], [152, 97], [204, 97], [126, 47], [178, 47]];
  H.tiles.forEach((tile, i) => {
    const t0 = tArr + 0.35 + i * 0.28, dur = 0.55;
    onFrame((t) => {
      const u = S.clamp((t - t0) / dur), e = S.ease("power1.inOut")(u);
      const x = spots[i][0] + (ashore[i][0] - spots[i][0]) * e;
      const y = spots[i][1] + (ashore[i][1] - spots[i][1]) * e - 70 * Math.sin(Math.PI * u);
      tile.style.left = x + "px"; tile.style.top = y + "px";
    });
  });

  // ------------------------------------------------------------ the printed delivery slip, ticked line by line
  const slip = k.paper("delivery", { x: 1500, y: 610, scale: 0.62, z: 12, hidden: true });
  const tPrint = T.w("g2", "प्रिंट निकाल", -0.3);
  k.in(slip, tPrint, { dy: 80 });
  const pill = k.text(`<span class="icon" style="width:30px;height:30px;color:var(--site)">${k.ICON("printer", { sw: 3 })}</span>Printed at site`,
    { cls: "pill", x: 1500, y: 404, z: 12, hidden: true });
  k.in(pill, tPrint + 0.25);
  const tZoom = T.w("g2", "स्लिप से", -0.3);
  tl.to(pill, { autoAlpha: 0, duration: 0.3 }, tZoom - 0.3);
  tl.to(slip, { scale: 0.82, left: 1490, top: 600, duration: 0.7, ease: "power3.inOut" }, tZoom);
  const cells = [...slip.querySelectorAll(".rcv")];
  const tTick = T.w("g2", "एक एक", -0.1);
  cells.forEach((td, i) => {
    td.style.position = "relative";
    td.innerHTML = `<span class="u">____</span><span class="ck icon" style="position:absolute;right:8px;top:2px;width:32px;height:32px;color:#15803D;opacity:0">${k.ICON("check", { sw: 5 })}</span>`;
    const t = tTick + i * 0.34;
    tl.to(td.querySelector(".u"), { opacity: 0, duration: 0.12 }, t);
    tl.fromTo(td.querySelector(".ck"), { opacity: 0, scale: 0.3 }, { opacity: 1, scale: 1, duration: 0.3, ease: "back.out(2.5)", immediateRender: false }, t + 0.1);
  });

  // ------------------------------------------------------------ g3: All received, and the stock updates
  const tG3 = T.b("g3", -0.1);
  [H.art, H.ship, ...H.labs].forEach((el) => S.out(el, tG3 + 0.35));
  tl.to(slip, { left: 560, top: 610, scale: 0.66, duration: 0.8, ease: "power3.inOut" }, tG3 + 0.2);
  const pc = k.phone({ x: 1450, y: 598, scale: 0.93, title: "Purchase Desk", sub: "bot · Chandramohan's phone", av: "desk", clock: "8:40" });
  k.in(pc.el, tG3 + 1.0, { dx: 60, dy: 0 });   // after the slip has moved out of its way
  pc.add(-1, { sys: "5 DECEMBER" });
  pc.add(-1, { dir: "in", doc: { name: "DSP-0001.pdf", meta: "1 page · PDF" }, text: "DSP-0001 delivery slip", time: "9:15" });
  const msg = pc.add(-1, { dir: "in", text: "🚚 *Delivery slip DSP-0001 → Nicobar*\n_via MV Kalighat · sent by Abbas_\n\n1. N1 TMT steel — 5 mt\n2. N2 Cement OPC 53 — 200 bag\n3. N3 Stone aggregate 20 mm — 10 mt\n4. N4 Doors — 5 nos\n5. N5 Aluminium sheets — 100 sheet\n\nWhen it reaches site, tap *All received*, or *Short/damaged* to tell what actually came.",
    time: "9:15", btns: ["✅ All received", "⚠️ Short/damaged"] });
  const tTap = T.w("g3", "ऑल रिसीव्ड का बटन", 0.2);
  pc.tap(tTap, msg, 0);
  pc.add(tTap + 0.7, { dir: "in", text: "✅ *DSP-0001* — all received at Nicobar. Thank you.", time: "8:41" });
  k.recorded(tTap + 0.9, "DSP-0001 · all received · by Chandramohan · 7 Dec, 8:41", { hold: 3.0, x: 640 });

  // the site's stock, counted up from what actually arrived
  const tStock = T.w("g3", "स्टॉक", -0.2);
  S.out(slip, tStock);
  const rows = D.items.map((it) => `<div style="display:flex;align-items:center;gap:18px;padding:12px 0;border-bottom:1px solid var(--line)">
      <span class="icon" style="width:46px;height:46px;color:var(--ink2)">${k.ICON(it.icon)}</span>
      <span style="font:600 30px var(--f-body);flex:1">${it.short || it.name}</span>
      <span style="font:600 30px var(--f-mono);color:var(--ok)">+<span class="cnt">0</span> ${it.qty.split(" ")[1]}</span></div>`).join("");
  const stock = k.text(`<div style="display:flex;align-items:center;gap:16px;margin-bottom:10px">
      <span class="icon" style="width:44px;height:44px;color:var(--site)">${k.ICON("box", { sw: 3 })}</span>
      <div><div style="font:800 40px/1.1 var(--f-head)">Car Nicobar · site stock</div>
      <div class="small">updated from DSP-0001, as received</div></div></div>${rows}`,
    { cls: "card", x: 410, y: 640, z: 9, hidden: true, style: "width:690px;padding:30px 36px" });
  k.in(stock, tStock + 0.1);
  [...stock.querySelectorAll(".cnt")].forEach((c, i) => S.count(c, 0, D.items[i].n, tStock + 0.5 + i * 0.25, 1.1, (v) => String(Math.round(v))));

  // ------------------------------------------------------------ g4: the whole record of this one list
  const tG4 = T.b("g4", 0.05);
  [pc.el, stock, head].forEach((el) => S.out(el, tG4 + 0.3));
  const ppl = (key) => { const p = D.people[key]; return `<div class="av" style="width:60px;height:60px;color:${p.color};background:${p.color}22;border-width:2.5px"><span style="font-size:${p.ini.length > 2 ? 18 : 23}px">${p.ini}</span></div>`; };
  const ico = (name, c) => `<div class="av" style="width:60px;height:60px;color:${c};background:${c}22;border-width:2.5px"><span class="icon" style="width:32px;height:32px">${k.ICON(name, { sw: 3 })}</span></div>`;
  const entries = [
    ["किसने माँगा", ppl("site"), "Requirement", "Chandramohan · REQ-NIC-0001 · 5 items", "1 Dec, 10:40"],
    ["किसने मंज़ूर", ppl("appr"), "Approved", "Chadda Sahab · reply “haan” · PS-0001", "3 Dec, 11:20"],
    ["किस दुकान से", ico("shop", "#2EC4B6"), "Shops", "Kar Traders, Hira Metals, Om Traders", "3 Dec"],
    ["किस रेट पर", ico("rupee", "#B392F0"), "Bills", "₹6,41,250 · 3 bills match their indents", "4 Dec"],
    ["किस जहाज़ से", ico("ship", "#2EC4B6"), "Dispatched", "MV Kalighat · DSP-0001", "5 Dec"],
    ["किसने लिया", ppl("site"), "Received", "Chandramohan · all received at Car Nicobar", "7 Dec, 08:40"],
  ];
  const rowH = entries.map(([, av, title, detail, when]) => `<div class="ent" style="display:flex;align-items:center;gap:24px;padding:12px 0;position:relative">
      ${av}<div style="flex:1;min-width:0"><div style="font:700 32px/1.15 var(--f-head)">${title}</div>
      <div style="font:500 27px/1.3 var(--f-body);color:var(--ink2)">${detail}</div></div>
      <div style="font:500 27px var(--f-mono);color:var(--muted);white-space:nowrap">${when}</div></div>`).join("");
  const rec = k.text(`<div style="display:flex;align-items:center;gap:18px;margin-bottom:8px">
      <span class="icon" style="width:52px;height:52px;color:var(--desk)">${k.ICON("ledger", { sw: 2.8 })}</span>
      <div style="font:800 44px/1.1 var(--f-head)">One list, the whole story</div>
      <span style="margin-left:auto;font:600 27px var(--f-mono);color:var(--desk)">REQ-NIC-0001</span></div>
      <div class="ents" style="position:relative;padding-left:4px">${rowH}</div>
      <div class="lockrow" style="display:flex;align-items:center;gap:18px;margin-top:14px;padding-top:16px;border-top:1.5px solid var(--line)">
        <span class="icon" style="width:46px;height:46px;color:var(--desk)">${k.ICON("lock", { sw: 3 })}</span>
        <span style="font:700 32px var(--f-head)">Kept for good</span>
        <span style="font:500 27px var(--f-body);color:var(--ink2)">· one place, on the Purchase Desk</span></div>`,
    { cls: "card", x: 960, y: 590, z: 10, hidden: true, style: "width:1300px;padding:30px 44px 30px" });
  k.in(rec, tG4 + 0.45, { dy: 30 });
  const ents = [...rec.querySelectorAll(".ent")];
  entries.forEach(([ph], i) => tl.fromTo(ents[i], { autoAlpha: 0, x: -40 }, { autoAlpha: 1, x: 0, duration: 0.45, ease: "power3.out", immediateRender: true }, T.w("g4", ph, -0.15)));
  const tLock = T.w("g4", "हमेशा के लिए", -0.2);
  const lockrow = rec.querySelector(".lockrow");
  tl.fromTo(lockrow, { autoAlpha: 0, y: 16 }, { autoAlpha: 1, y: 0, duration: 0.45, ease: "back.out(1.6)", immediateRender: true }, tLock);
  // and step 8 is done: the whole rail is green
  const n8 = rail.querySelectorAll(".node")[7];
  tl.to(n8.querySelector(".dot"), { backgroundColor: "#25D366", borderColor: "#25D366", color: "#06281D", duration: 0.35 }, tLock);
  tl.to(n8.querySelector(".num"), { opacity: 0, duration: 0.2 }, tLock);
  tl.fromTo(n8.querySelector(".ck"), { opacity: 0, scale: 0.4 }, { opacity: 1, scale: 1, duration: 0.4, ease: "back.out(2)", immediateRender: false }, tLock + 0.1);
  const ring8 = n8.querySelector(".ring");
  onFrame((t) => { if (t >= tLock) ring8.style.opacity = 0; });

  // ------------------------------------------------------------ local: the harbour
  function harbour(S, k) {
    const { $, onFrame, gsap } = S;
    const DY = -50, WATER = 720 + DY, X0 = 440, X1 = 780;   // DY lifts the whole harbour
    const waves = [0, 1, 2, 3].map((r) => {
      let d = `M 280 ${738 + r * 34}`;
      for (let x = 280; x < 980; x += 30) d += ` q 15 -7 30 0`;
      return `<path class="wv" d="${d}" stroke="rgba(120,190,230,${0.42 - r * 0.07})" stroke-width="2.4" fill="none"/>`;
    }).join("");
    const art = $(`<svg width="1920" height="1080" viewBox="0 0 1920 1080"><g transform="translate(0 ${DY})">
      <defs><clipPath id="seaclip"><rect x="300" y="722" width="620" height="140"/></clipPath></defs>
      <rect x="300" y="720" width="620" height="140" fill="rgba(46,120,170,.10)"/>
      <g clip-path="url(#seaclip)">${waves}</g>
      <line x1="300" y1="720" x2="920" y2="720" stroke="rgba(120,190,230,.55)" stroke-width="2.4"/>
      <!-- Port Blair wharf: the quay and a crane -->
      <rect x="64" y="700" width="236" height="66" rx="4" fill="#1A3352" stroke="rgba(190,215,240,.45)" stroke-width="2.4"/>
      <g stroke="rgba(190,215,240,.75)" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round">
        <path d="M 120 700 V 560 M 104 700 L 120 600 L 136 700 M 120 568 H 262 M 120 590 L 176 568 M 248 568 V 628"/>
        <rect x="236" y="628" width="24" height="18" rx="2"/>
        <path d="M 84 700 v -10 M 170 700 v -10 M 280 700 v -10"/>
      </g>
      <!-- Car Nicobar: a low island with a palm -->
      <path d="M 912 772 L 940 704 Q 1030 676 1132 704 L 1150 772 Z" fill="#163A2E" stroke="rgba(61,220,132,.55)" stroke-width="2.4"/>
      <g stroke="rgba(61,220,132,.75)" stroke-width="3" fill="none" stroke-linecap="round">
        <path d="M 1118 700 q 4 -40 -6 -76"/>
        <path d="M 1112 624 q -26 -8 -40 10 M 1112 624 q 22 -14 40 2 M 1112 624 q -12 -22 -32 -22 M 1112 624 q 14 -22 34 -18"/>
      </g>
    </g></svg>`, { x: 0, y: 0, center: false, z: 2 });
    const wvs = [...art.querySelectorAll(".wv")];
    onFrame((t) => wvs.forEach((w, r) => w.setAttribute("transform", `translate(${-((t * (14 + r * 4)) % 30)} 0)`)));
    const lab = (txt, sub, x) => $(`<div style="text-align:center;white-space:nowrap">
      <div style="font:600 27px var(--f-mono);letter-spacing:.12em;color:var(--ink)">${txt}</div>
      <div style="font:500 26px var(--f-body);color:var(--muted)">${sub}</div></div>`, { x, y: 820 + DY, z: 3 });
    const labs = [lab("PORT BLAIR", "market · wharf", 182), lab("CAR NICOBAR", "site", 1031)];
    // the ship: label pill above, hull with the bridge aft and an open deck forward for the cargo
    const ship = $(`<div style="width:300px;height:200px">
      <div style="position:absolute;left:0;right:0;top:0;text-align:center"><span class="pill" style="font-size:26px;padding:6px 18px">
        <span class="icon" style="width:28px;height:28px;color:var(--logi)">${k.ICON("ship", { sw: 3 })}</span>MV Kalighat</span></div>
      <svg style="position:absolute;left:0;top:50px" width="300" height="150" viewBox="0 0 300 150">
        <path d="M 10 95 L 290 95 L 268 140 L 30 140 Z" fill="#1A3352" stroke="#BCCBDB" stroke-width="3" stroke-linejoin="round"/>
        <line x1="24" y1="120" x2="276" y2="120" stroke="#FF8A4C" stroke-width="3"/>
        <rect x="30" y="45" width="56" height="50" rx="3" fill="#13263E" stroke="#BCCBDB" stroke-width="3"/>
        <path d="M 40 60 h 10 M 58 60 h 10 M 40 74 h 10 M 58 74 h 10" stroke="#7FD8FF" stroke-width="4" stroke-linecap="round"/>
        <rect x="44" y="20" width="18" height="25" rx="2" fill="#13263E" stroke="#BCCBDB" stroke-width="3"/>
        <line x1="44" y1="30" x2="62" y2="30" stroke="#FF8A4C" stroke-width="4"/>
        <path d="M 272 95 V 58 M 272 64 L 250 95" stroke="#BCCBDB" stroke-width="3" stroke-linecap="round"/>
      </svg></div>`, { x: X0, y: WATER - 70, z: 4 });
    // cargo: the five items, on the deck (positions in the ship's own frame)
    const spots = [[100, 97], [152, 97], [204, 97], [126, 47], [178, 47]];
    const tiles = D.items.map((it, i) => {
      const el = document.createElement("div");
      el.className = "icon";
      Object.assign(el.style, { position: "absolute", left: spots[i][0] + "px", top: spots[i][1] + "px", width: "48px", height: "48px",
        borderRadius: "8px", background: "#22406A", border: "2px solid rgba(190,215,240,.55)", color: "#EDF3FA", padding: "6px" });
      el.innerHTML = k.ICON(it.icon, { sw: 3 });
      ship.appendChild(el);
      return el;
    });
    const drive = (uOf) => onFrame((t) => {
      const u = uOf(t);
      gsap.set(ship, { left: X0 + (X1 - X0) * u, top: WATER - 70 + Math.sin(t * 1.7) * 2.5, rotation: Math.sin(t * 1.3) * 0.6 });
    });
    return { art, ship, tiles, drive, labs, X0, X1, WATER };
  }
});
