// The team (t1-t5): four people, each card on its name, the job lighting up as it is said; the Purchase Desk sits in
// the middle, linked to all four (it keeps their record).
scene((S) => {
  const k = K(S), { T, tl, gsap } = S, D = k.D;
  k.ambient();

  const head = k.text("Four people", { cls: "big", x: 960, y: 196, z: 6 });
  S.fadeIn(head, 0);

  const slots = [
    ["site", 520, 476, "चंद्रमोहन जी", "ज़रूरत वही लिखते", "t2", "Writes what the site needs"],
    ["logi", 1400, 476, "अब्बास जी", "बाज़ार से सामान", "t3", "Buys in the market, sends to site"],
    ["appr", 520, 766, "चड्ढा साहब", "सिर्फ़ उन्हीं की", "t4", "Approves every purchase. Only him."],
    ["acct", 1400, 766, "कृष्णा जी", "इंडेंट का प्रिंट", "t5", "Prints the indents, keeps the bills"],
  ];
  const hub = [960, 621];
  const layer = k.svgLayer(4);
  const hubEl = k.text(`<span class="icon" style="width:52px;height:52px">${k.ICON("bot", { sw: 3 })}</span>`,
    { cls: "", x: hub[0], y: hub[1], z: 8,
      style: "width:96px;height:96px;border-radius:50%;display:grid;place-items:center;background:#25D366;color:#06281D;border:4px solid #7CF0AE" });
  S.fadeIn(hubEl, 0);
  S.onFrame((t) => { hubEl.style.boxShadow = `0 0 0 ${8 + 8 * (0.5 + 0.5 * Math.sin(t * 2.4))}px rgba(37,211,102,.14)`; });

  slots.forEach(([key, x, y, name, jobCue, lid, job], i) => {
    const p = D.people[key];
    // the empty slot is there from frame 0, so the cards fill a frame that is already set
    const slot = k.text("", { cls: "", x, y, z: 5, style: "width:760px;height:180px;border-radius:22px;border:2px dashed rgba(190,215,240,.22)" });
    S.fadeIn(slot, 0);
    const card = k.pcard(key, { x, y, w: 760, z: 6, hidden: true, job });
    const tName = T.w(lid, name, -0.2);
    k.in(card, tName, { s: 0.9, dy: 20 });
    tl.to(slot, { autoAlpha: 0, duration: 0.3 }, tName + 0.2);
    // the link to the hub, from the card's inner edge
    const ex = x < hub[0] ? x + 380 : x - 380, ey = y < hub[1] ? y + 60 : y - 60;
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", `M ${hub[0]} ${hub[1]} L ${ex} ${ey}`);
    path.setAttribute("stroke", p.color); path.setAttribute("stroke-width", "3"); path.setAttribute("fill", "none");
    path.setAttribute("stroke-linecap", "round"); path.setAttribute("opacity", ".75");
    layer.appendChild(path);
    const L = path.getTotalLength();
    path.style.strokeDasharray = `${L} ${L + 2}`;
    tl.fromTo(path, { strokeDashoffset: L + 1 }, { strokeDashoffset: 0, duration: 0.5, ease: "power2.out", immediateRender: true }, tName + 0.35);
    // the job lights up in the person's colour as it is said
    const jb = card.querySelector(".jb");
    const tJob = T.w(lid, jobCue, -0.15);
    tl.to(jb, { color: p.color, duration: 0.35 }, tJob);
    tl.fromTo(card, { borderColor: p.color + "55" }, { borderColor: p.color, duration: 0.3, yoyo: true, repeat: 1, immediateRender: false }, tJob);
  });

  const foot = k.text(`<span style="color:#25D366;font-weight:700">Purchase Desk</span> keeps the record of all four`,
    { cls: "body", x: 960, y: 960, z: 6, hidden: true, style: "font-size:34px;white-space:nowrap" });
  k.in(foot, T.w("t5", "उनके पास है", -0.6));
});
