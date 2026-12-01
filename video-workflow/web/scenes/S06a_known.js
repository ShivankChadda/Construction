// Step 2 · Market, part 1 (m1-m3): this step happens outside the bot. Abbas already knows the shop for four of the
// five items (cement from Kar Traders is Chadda Sahab's standing instruction); the doors have no shop yet.
scene((S) => {
  const k = K(S), { T, tl, gsap, $ } = S, D = k.D;
  k.ambient();
  k.rail(2);
  k.stepHead(2, "Market", "logi", { kicker: "outside the bot" });

  // a tag next to a chip (own helper: 27 px text)
  const tagEl = (html, o) => $(`<div class="tag" style="font-size:27px;background:${o.bg};color:${o.color}">` +
    (o.icon ? `<span class="icon" style="width:28px;height:28px">${k.ICON(o.icon, { sw: 3 })}</span>` : "") + `${html}</div>`,
    { x: o.x, y: o.y, center: false, z: 8, hidden: true });

  // the five items carry on from step 1, in the same place (frame 0)
  const chipY = (i) => 428 + i * 108;
  const chips = D.items.map((it, i) => k.chip(it.ref, { x: 64, y: chipY(i), center: false, w: 470, z: 6, ref: true }));

  // the boundary: everything in this step happens out here
  const box = $(`<div style="border:3px dashed rgba(190,215,240,.42);border-radius:28px"></div>`,
    { x: 36, y: 372, w: 1150, h: 668, center: false, z: 2, hidden: true });
  const boxLab = $(`<div style="display:flex;align-items:center;gap:12px;font:600 26px var(--f-mono);letter-spacing:.14em;color:#FFB020">
      <span class="icon" style="width:30px;height:30px">${k.ICON("handshake", { sw: 3 })}</span>OUTSIDE THE BOT</div>`,
    { x: 600, y: 390, center: false, z: 3, hidden: true });
  const tBox = T.w("m1", "बॉट के बाहर", -0.5);
  tl.fromTo(box, { autoAlpha: 0, scale: 0.98 }, { autoAlpha: 1, scale: 1, duration: 0.6, ease: "power3.out", immediateRender: false }, tBox);
  k.in(boxLab, tBox + 0.2, { dx: -20, dy: 0 });

  // the Purchase Desk, dimmed: nothing goes in yet
  const desk = $(`<div class="card" style="width:500px;padding:44px 40px;display:flex;flex-direction:column;align-items:center;gap:14px;text-align:center">
      <div class="av bot" style="width:128px;height:128px"><span class="icon" style="width:72px;height:72px">${k.ICON("bot", { sw: 3 })}</span></div>
      <div class="mid">Purchase Desk</div>
      <div style="display:flex;align-items:center;gap:12px;font:600 32px var(--f-body);color:var(--ink2)">
        <span class="icon" style="width:36px;height:36px;color:#8197AF">${k.ICON("lock", { sw: 3 })}</span>Nothing goes in yet</div>
      <div class="small" style="font-size:26px">until the shops are decided</div></div>`,
    { x: 1540, y: 700, z: 4, hidden: true });
  tl.fromTo(desk, { autoAlpha: 0, x: 40 }, { autoAlpha: 0.72, x: 0, duration: 0.6, ease: "power3.out", immediateRender: false }, tBox + 0.4);

  // m2: Abbas already knows four of them
  const tKnow = T.w("m2", "पहले से पता", -0.1);
  [0, 1, 2, 4].forEach((i, j) => k.flash(chips[i], tKnow + j * 0.12, { color: "#2EC4B6", repeat: 1 }));

  const ok = { bg: "rgba(46,196,182,.16)", color: "#2EC4B6", icon: "shop" };
  const tagY = (i) => chipY(i) + 24;
  const tCem = T.w("m2", "सीमेंट हमेशा कार ट्रेडर्स", -0.1);
  const tN2 = tagEl("Kar Traders · always", Object.assign({ x: 570, y: tagY(1) }, ok));
  k.in(tN2, tCem + 0.3, { dx: -24, dy: 0 });

  // Chadda Sahab's standing instruction, above the work area
  const p = D.people.appr;
  const inst = $(`<div class="card" style="display:flex;align-items:center;gap:20px;padding:18px 26px;border-left:8px solid ${p.color}">
      <div class="av" style="width:72px;height:72px;color:${p.color};background:${p.color}22"><span style="font-size:22px">${p.ini}</span></div>
      <div><div style="font:700 30px var(--f-head)">Cement: Kar Traders, always.</div>
      <div class="small" style="font-size:26px">Chadda Sahab's standing instruction</div></div></div>`,
    { x: 620, y: 196, center: false, z: 5, hidden: true });
  const tInst = T.w("m2", "चड्ढा साहब पहले ही", -0.2);
  k.in(inst, tInst, { dy: -20 });
  k.flash(tN2, tInst + 0.2, { color: p.color, repeat: 1 });

  const tSteel = T.w("m2", "सरिया और शीट", -0.1);
  const tN1 = tagEl("Hira Metals", Object.assign({ x: 570, y: tagY(0) }, ok));
  const tN5 = tagEl("Hira Metals", Object.assign({ x: 570, y: tagY(4) }, ok));
  k.in(tN1, tSteel + 0.15, { dx: -24, dy: 0 });
  k.in(tN5, tSteel + 0.45, { dx: -24, dy: 0 });

  const tStone = T.w("m2", "गिट्टी, कार", -0.1);
  const tN3 = tagEl("Kar Traders", Object.assign({ x: 570, y: tagY(2) }, ok));
  k.in(tN3, tStone + 0.15, { dx: -24, dy: 0 });

  // m3: the doors have no shop
  const tDoor = T.w("m3", "दरवाज़े", -0.15);
  tl.to(chips[3], { borderColor: "#FFB020", backgroundColor: "rgba(255,176,32,.16)", duration: 0.4 }, tDoor);
  tl.fromTo(chips[3], { x: 0 }, { x: 10, duration: 0.07, yoyo: true, repeat: 5, ease: "sine.inOut", immediateRender: false }, tDoor + 0.1);
  const tN4 = tagEl("No shop fixed", { x: 570, y: tagY(3), bg: "rgba(255,176,32,.18)", color: "#FFB020", icon: "warn" });
  k.pop(tN4, T.w("m3", "दुकान तय नहीं", -0.2), { from: 0.7 });
  // a question mark that keeps asking, beside the tag
  const qm = $(`<div style="font:800 64px var(--f-head);color:#FFB020">?</div>`, { x: 860, y: tagY(3) + 22, z: 8, hidden: true });
  k.pop(qm, T.w("m3", "दुकान तय नहीं", 0.3));
  const tQ = T.w("m3", "दुकान तय नहीं", 0.3);
  S.onFrame((t) => { if (t > tQ + 0.5) gsap.set(qm, { y: Math.sin((t - tQ) * 3.2) * 6 }); });
});
