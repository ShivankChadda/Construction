// Step 7 · Dispatch (d1-d3): the goods are loaded on MV Kalighat at Port Blair, Abbas writes "dispatch N1 to N5
// MV Kalighat", the bot makes delivery slip DSP-0001 and sends it to Chandramohan; Chadda Sahab and Krishna get a copy.
// The harbour (Port Blair wharf, sea, Car Nicobar) is a schematic, not a map; S12 draws the same one and the ship
// carries on from where this scene leaves it (u = 0.2).
scene((S) => {
  const k = K(S), { T, tl, gsap, $, onFrame } = S, D = k.D;
  k.ambient();
  k.rail(7);
  k.stepHead(7, "Dispatch", "logi");

  // ------------------------------------------------------------ the harbour schematic (same as S12)
  const H = harbour(S, k);
  // the five items drop onto the deck as the narrator says the goods are loaded
  const tLoad = T.w("d2", "लोड होता", -0.3);
  H.tiles.forEach((tile, i) => {
    tl.fromTo(tile, { autoAlpha: 0, y: -240 }, { autoAlpha: 1, y: 0, duration: 0.55, ease: "bounce.out", immediateRender: true }, tLoad + i * 0.24);
  });
  // the ship leaves as the slip says the items are coming (and keeps going in S12)
  const tDep = T.w("d3", "आ रहे हैं", -0.4);
  H.drive((t) => (t < tDep ? 0 : 0.2 * S.clamp((t - tDep) / (T.duration - tDep))));

  // ------------------------------------------------------------ Abbas's phone
  const pa = k.phone({ x: 1450, y: 598, scale: 0.93, title: "Purchase Desk", sub: "bot · Abbas's phone", av: "desk", clock: "9:14" });
  const tPhone = T.w("d2", "अब्बास जी बॉट", -0.4);
  k.in(pa.el, tPhone, { dx: 60, dy: 0 });
  pa.add(-1, { sys: "6 DECEMBER" });
  pa.add(-1, { dir: "in", text: "✅ All 3 bills recorded for *PS-0001*.\n\nWhen it's loaded, send the delivery slip: *dispatch N1 N2 <ship or bus>*, e.g. _dispatch N1 N2 MV Campbell Bay_.", time: "5:31 PM" });
  pa.add(-1, { sys: "TODAY" });
  const tType = T.w("d2", "लिखते हैं", -0.1), tSend = T.w("d2", "डिस्पैच, एन वन", 0.5);
  pa.type(tType, tSend, "dispatch N1 to N5 MV Kalighat");
  pa.add(tSend, { dir: "out", text: "dispatch N1 to N5 MV Kalighat", time: "9:15" });
  const tReply = T.b("d3", 0.2);
  pa.add(tReply, { dir: "in", text: "🚚 *Delivery slips sent*\n• *DSP-0001* → Nicobar via MV Kalighat: N1 TMT steel, N2 Cement OPC 53, N3 Stone aggregate 20 mm, N4 Doors, N5 Aluminium sheets\n\nThe site confirms what arrives; Chadda Sahab and Krishna have the delivery slips.", time: "9:15" });
  k.recorded(tReply + 0.3, "DSP-0001 · 5 items · MV Kalighat → Car Nicobar · by Abbas", { hold: 3.2 });

  // ------------------------------------------------------------ the delivery slip is made, and goes to Chandramohan
  const slip = k.paper("delivery", { x: 600, y: 590, scale: 0.72, z: 15, hidden: true });
  const tSlip = T.w("d3", "डिलीवरी स्लिप बनाता", -0.1);
  // the slip cuts in opaque and grows (a fading paper would show the ship's label through it)
  tl.set(slip, { autoAlpha: 1 }, tSlip);
  tl.fromTo(slip, { scale: 0.45 }, { scale: 0.72, duration: 0.5, ease: "back.out(1.4)", immediateRender: false }, tSlip);

  const pc = k.phone({ x: 1450, y: 598, scale: 0.93, title: "Purchase Desk", sub: "bot · Chandramohan's phone", av: "desk", clock: "9:15", z: 6 });
  gsap.set(pc.el, { autoAlpha: 0 });
  const tSwap = T.w("d3", "सीधे चंद्रमोहन", -0.2);
  // one phone leaves before the other arrives (never two chats faded over each other)
  tl.to(pa.el, { x: 120, autoAlpha: 0, duration: 0.35, ease: "power2.in" }, tSwap);
  tl.fromTo(pc.el, { autoAlpha: 0, x: 120 }, { autoAlpha: 1, x: 0, duration: 0.5, ease: "power3.out", immediateRender: false }, tSwap + 0.4);
  // the paper flies into his phone and becomes the PDF bubble
  const tFly = T.w("d3", "भेजता है", -0.2);
  tl.to(slip, { left: 1450, top: 520, scale: 0.05, duration: 0.7, ease: "power2.in" }, tFly);
  tl.set(slip, { autoAlpha: 0 }, tFly + 0.7);
  pc.add(-1, { sys: "TODAY" });
  pc.add(tFly + 0.6, { dir: "in", doc: { name: "DSP-0001.pdf", meta: "1 page · PDF" }, text: "DSP-0001 delivery slip", time: "9:15" });
  const msg = pc.add(tFly + 1.1, { dir: "in", text: "🚚 *Delivery slip DSP-0001 → Nicobar*\n_via MV Kalighat · sent by Abbas_\n\n1. N1 TMT steel — 5 mt\n2. N2 Cement OPC 53 — 200 bag\n3. N3 Stone aggregate 20 mm — 10 mt\n4. N4 Doors — 5 nos\n5. N5 Aluminium sheets — 100 sheet\n\nWhen it reaches site, tap *All received*, or *Short/damaged* to tell what actually came.",
    time: "9:15", btns: ["✅ All received", "⚠️ Short/damaged"] });
  // "via MV Kalighat" lights up as the narrator names the ship
  const via = [...msg.querySelectorAll("i")].find((e) => e.textContent.includes("MV Kalighat"));
  if (via) tl.fromTo(via, { backgroundColor: "rgba(46,196,182,0)" }, { backgroundColor: "rgba(46,196,182,.35)", duration: 0.3, immediateRender: false }, T.w("d3", "ये आइटम", 0.2));

  // ------------------------------------------------------------ copies: Chadda Sahab and Krishna
  const copy = (key) => {
    const p = D.people[key];
    return `<div style="display:flex;align-items:center;gap:14px;padding:12px 22px 12px 12px;border-radius:999px;background:var(--card2);border:1.5px solid ${p.color}66">
      <div class="av" style="width:54px;height:54px;color:${p.color};background:${p.color}22;border-width:2.5px"><span style="font-size:${p.ini.length > 2 ? 16 : 21}px">${p.ini}</span></div>
      <span style="font:600 28px var(--f-body)">${p.name}</span>
      <span class="icon" style="width:34px;height:34px;color:var(--ink2)">${k.ICON("doc", { sw: 3 })}</span>
      <span style="font:500 26px var(--f-mono);color:var(--ink2)">copy</span></div>`;
  };
  const copies = $(`<div style="display:flex;gap:22px;align-items:center;white-space:nowrap">${copy("appr")}${copy("acct")}</div>`,
    { x: 64, y: 920, center: false, z: 8 });
  const cs = [...copies.children];
  tl.fromTo(cs, { autoAlpha: 0, y: 24 }, { autoAlpha: 1, y: 0, duration: 0.45, stagger: 0.35, ease: "back.out(1.6)", immediateRender: true }, T.w("d3", "चड्ढा साहब और", -0.1));
  cs.forEach((c, i) => k.flash(c, T.w("d3", "कॉपी रहती है", -0.2) + i * 0.1, { color: "#25D366", repeat: 1 }));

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
    lab("PORT BLAIR", "market · wharf", 182);
    lab("CAR NICOBAR", "site", 1031);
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
    return { art, ship, tiles, drive, X0, X1, WATER };
  }
});
