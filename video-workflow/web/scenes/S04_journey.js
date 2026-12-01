// The journey (t6): one list leaves the Car Nicobar site, goes to the Port Blair market, and comes back by ship
// (a schematic, not a map). On "eight steps" the rail is drawn in at the top; it stays into Step 1.
scene((S) => {
  const k = K(S), { T, tl, gsap } = S, D = k.D;
  k.ambient();

  const SITE = [430, 470], MKT = [1490, 470];
  const node = (x, y, icon, color, name, role) => {
    const c = k.text(`<span class="icon" style="width:84px;height:84px">${k.ICON(icon, { sw: 2.6 })}</span>`,
      { cls: "", x, y, z: 6, style: `width:160px;height:160px;border-radius:50%;display:grid;place-items:center;background:${color}1f;border:3px solid ${color};color:${color}` });
    const l = k.text(`<div style="font:800 42px/1.1 var(--f-head)">${name}</div><div style="font:500 28px var(--f-body);color:var(--ink2);margin-top:4px">${role}</div>`,
      { cls: "", x, y: y + 150, z: 6, style: "text-align:center;white-space:nowrap" });
    S.fadeIn(c, 0); S.fadeIn(l, 0);
    return [c, l];
  };
  const [siteC, siteL] = node(SITE[0], SITE[1], "pin", D.people.site.color, "Car Nicobar", "site");
  const [mktC, mktL] = node(MKT[0], MKT[1], "shop", D.people.logi.color, "Port Blair", "market");

  // the sea between them: three waves that roll (always moving)
  const layer = k.svgLayer(3);
  const waves = [0, 1, 2].map((i) => {
    const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
    p.setAttribute("fill", "none"); p.setAttribute("stroke", `rgba(120,190,230,${0.32 - i * 0.07})`);
    p.setAttribute("stroke-width", "3"); p.setAttribute("stroke-linecap", "round");
    layer.appendChild(p);
    return p;
  });
  S.onFrame((t) => {
    waves.forEach((p, i) => {
      const y0 = 800 + i * 38; let d = "";
      for (let x = 250; x <= 1670; x += 20) d += `${x === 250 ? "M" : "L"} ${x} ${y0 + 8 * Math.sin(x / 70 + t * (1.3 + i * 0.3) + i)} `;
      p.setAttribute("d", d);
    });
  });
  const seaLab = k.text("sea", { cls: "small", x: 960, y: 930, z: 4, style: "font-family:var(--f-mono);letter-spacing:.3em;text-transform:uppercase;color:rgba(120,190,230,.6)" });
  S.fadeIn(seaLab, 0);

  const head = k.text("One list, all the way", { cls: "mid", x: 960, y: 205, z: 6, hidden: true });
  k.in(head, T.w("t6", "एक लिस्ट", -0.2));

  // the list: a paper token that travels site -> market over the top
  const up = `M ${SITE[0] + 70} ${SITE[1] - 70} Q 960 220, ${MKT[0] - 70} ${MKT[1] - 70}`;
  const trail = document.createElementNS("http://www.w3.org/2000/svg", "path");
  trail.setAttribute("d", up); trail.setAttribute("fill", "none"); trail.setAttribute("stroke", "rgba(237,243,250,.45)");
  trail.setAttribute("stroke-width", "3"); trail.setAttribute("stroke-linecap", "round");
  layer.appendChild(trail);
  const LU = trail.getTotalLength();
  const tok = k.text(`<span class="icon" style="width:52px;height:52px">${k.ICON("doc", { sw: 2.8 })}</span>`,
    { cls: "", x: SITE[0] + 70, y: SITE[1] - 70, z: 8, hidden: true,
      style: "width:80px;height:96px;border-radius:8px;display:grid;place-items:center;background:#FBF8F1;color:#1B2633;box-shadow:0 14px 30px -10px rgba(0,0,0,.7)" });
  const tTok = T.w("t6", "एक लिस्ट", 0.1);
  k.pop(tok, tTok);
  const tGo = T.w("t6", "साइट से निकल कर", -0.1), tMk = T.w("t6", "बाज़ार होते हुए", 0.6);
  k.along(tok, up, tGo, tMk - tGo, { ease: "power2.inOut" });
  S.onFrame((t) => {
    const u = S.ease("power2.inOut")(S.clamp((t - tGo) / (tMk - tGo)));
    trail.style.strokeDasharray = `${LU} ${LU + 2}`;
    trail.style.strokeDashoffset = String(LU * (1 - u) + 1);
  });
  tl.fromTo(mktC, { scale: 1 }, { scale: 1.12, duration: 0.2, yoyo: true, repeat: 1, immediateRender: false }, tMk);

  // back by ship
  const tShip = T.w("t6", "जहाज़ से", -0.2), tHome = T.w("t6", "आठ क़दम", -0.4);
  // the ship rides on the top wave: its label above it, its hull on the waterline
  const down = `M ${MKT[0] - 20} 728 C 1300 742, 1100 738, 960 738 S 600 734, ${SITE[0] + 20} 728`;
  const ship = k.text(`<div style="font:700 26px var(--f-body);white-space:nowrap;margin-bottom:-2px">${D.ship}</div>
      <span class="icon" style="width:96px;height:96px;color:#EDF3FA">${k.ICON("ship", { sw: 2.4 })}</span>`,
    { cls: "", x: MKT[0] - 20, y: 728, z: 8, hidden: true, style: "display:flex;flex-direction:column;align-items:center" });
  tl.to(tok, { autoAlpha: 0, scale: 0.4, duration: 0.3 }, tShip);
  k.pop(ship, tShip + 0.1);
  k.along(ship, down, tShip + 0.3, tHome - tShip - 0.3, { ease: "power1.inOut" });
  S.onFrame((t) => { if (t > tShip) gsap.set(ship, { rotation: 3 * Math.sin(t * 3) }); });
  const ok = k.text(`<span class="icon" style="width:40px;height:40px">${k.ICON("check", { sw: 4 })}</span>`,
    { cls: "", x: SITE[0] + 64, y: SITE[1] - 64, z: 9, hidden: true,
      style: "width:64px;height:64px;border-radius:50%;display:grid;place-items:center;background:#25D366;color:#06281D" });
  k.pop(ok, tHome);

  // eight steps: the rail is drawn in, the journey clears away under it
  const tRail = T.w("t6", "आठ क़दम", -0.2);
  k.rail(0, { build: [tRail, 1.4] });
  const tClear = Math.min(T.duration - 0.05, tRail + 1.7);
  [head, siteC, siteL, mktC, mktL, ship, ok, seaLab].forEach((el) => S.out(el, tClear, 0.4));
  tl.to(layer, { autoAlpha: 0, duration: 0.4 }, tClear - 0.4);
});
