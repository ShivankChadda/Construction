// The Purchase Desk (h3, h4, h5): a WhatsApp bot that keeps the record. It does not decide; it writes every step
// down and keeps everyone on the system. The golden line: talk anywhere, record in one place.
scene((S) => {
  const k = K(S), { T, tl, gsap } = S;
  k.ambient({ c1: "rgba(37,211,102,.16)" });

  // ------------------------------------------------------------------ h3: the bot appears
  const kick = k.text("That is why we built", { cls: "mid", x: 960, y: 250, z: 6, style: "color:var(--ink2);font-size:40px;font-weight:600" });
  S.fadeIn(kick, 0);
  const block = k.text(`<div style="display:flex;flex-direction:column;align-items:center">
      <div class="av bot b-av" style="width:210px;height:210px;border-width:5px"><span class="icon" style="width:118px;height:118px">${k.ICON("bot", { sw: 2.8 })}</span></div>
      <div class="big b-ti" style="margin-top:34px;font-size:88px">Purchase Desk</div>
      <div class="body b-sub" style="margin-top:14px;font-size:38px;white-space:nowrap"><span class="s1">A WhatsApp bot</span><span class="s2" style="margin-left:0.3em">that keeps our record</span></div></div>`,
    { cls: "", x: 960, y: 560, z: 6 });
  const tDesk = T.w("h3", "पर्चेज़ डेस्क", -0.15);
  k.pop(block.querySelector(".b-av"), tDesk, { from: 0.4 });
  k.in(block.querySelector(".b-ti"), tDesk + 0.15);
  k.in(block.querySelector(".s1"), T.w("h3", "व्हाट्सऐप", -0.1), { dy: 10 });
  const s2 = block.querySelector(".s2");
  s2.style.color = "#25D366";
  k.in(s2, T.w("h3", "रिकॉर्ड रखता", -0.2), { dy: 10 });
  gsap.set(block.querySelector(".b-sub"), { display: "block" });
  [block.querySelector(".s1"), s2].forEach((e) => (e.style.display = "inline-block"));
  // the bot "breathes" while it is the subject
  S.onFrame((t) => {
    const a = block.querySelector(".b-av");
    if (t > tDesk + 0.6) a.style.boxShadow = `0 0 0 ${6 + 10 * (0.5 + 0.5 * Math.sin((t - tDesk) * 2.6))}px rgba(37,211,102,.16)`;
  });

  // ------------------------------------------------------------------ h4: what it is not, and what it is
  const t4 = T.b("h4", -0.2);
  S.out(kick, t4);
  tl.to(block.querySelector(".b-sub"), { autoAlpha: 0, duration: 0.3 }, t4 - 0.3);
  tl.to(block, { y: -320, scale: 0.62, duration: 0.8, ease: "power3.inOut" }, t4);

  const left = k.text(`<div style="display:flex;align-items:center;gap:22px">
        <div style="width:76px;height:76px;border-radius:50%;background:rgba(255,100,100,.16);color:var(--bad);display:grid;place-items:center;flex:none">
          <span class="icon" style="width:44px;height:44px">${k.ICON("cross", { sw: 3 })}</span></div>
        <div style="font:800 44px/1.1 var(--f-head)">It does <span style="color:var(--bad)">not</span> decide<br>what to buy</div></div>
      <div class="l2 body" style="margin-top:28px;padding-top:24px;border-top:1.5px solid var(--line);font-size:34px">Decisions stay as they are today:<br>with the people.</div>`,
    { cls: "card", x: 540, y: 690, z: 6, hidden: true, style: "width:760px;padding:40px 44px" });
  k.in(left, T.w("h4", "फ़ैसला नहीं करता", -0.4));
  k.in(left.querySelector(".l2"), T.w("h4", "फ़ैसले वैसे ही", -0.2), { dy: 12 });

  const row = (icon, text, cls) => `<div class="${cls}" style="display:flex;align-items:center;gap:22px;margin-top:22px">
      <div style="width:76px;height:76px;border-radius:50%;background:rgba(61,220,132,.16);color:var(--ok);display:grid;place-items:center;flex:none">
        <span class="icon" style="width:44px;height:44px">${k.ICON(icon, { sw: 3 })}</span></div>
      <div style="font:800 40px/1.15 var(--f-head)">${text}</div></div>`;
  const right = k.text(`<div style="font:600 26px var(--f-mono);letter-spacing:.12em;color:var(--desk)">WHAT IT DOES</div>
      ${row("check", "Writes down<br>every step", "r1")}${row("check", "Keeps everyone<br>on the system", "r2")}`,
    { cls: "card", x: 1380, y: 690, z: 6, hidden: true, style: "width:760px;padding:36px 44px 44px;border-color:rgba(37,211,102,.45)" });
  const tR1 = T.w("h4", "हर क़दम लिख", -0.4);
  k.in(right, tR1);
  gsap.set(right.querySelector(".r2"), { autoAlpha: 0 });
  k.in(right.querySelector(".r2"), T.w("h4", "सिस्टम के हिसाब", -0.4), { dy: 12 });
  k.flash(right.querySelector(".r1 > div"), tR1 + 0.6, { color: "#3DDC84", repeat: 1 });

  // ------------------------------------------------------------------ h5: talk anywhere, record in one place
  const t5 = T.b("h5", -0.1);
  [left, right, block].forEach((el) => S.out(el, t5 + 0.2));

  // the talk: bubbles, a call, a shop, a paper slip, scattered on the left
  const bubbles = [
    [300, 330, "chat", "#FFFFFF"], [470, 250, "chat", "#D9FDD3"], [640, 360, "call", null], [380, 470, "shop", null],
    [560, 520, "chat", "#FFFFFF"], [760, 260, "note", null], [800, 450, "chat", "#D9FDD3"], [230, 560, "phone", null],
  ];
  const ledger = k.text(`<div class="icon" style="width:120px;height:120px">${k.ICON("ledger", { sw: 2.6 })}</div>`,
    { cls: "", x: 1500, y: 400, z: 7, hidden: true,
      style: "width:220px;height:220px;border-radius:50%;display:grid;place-items:center;background:rgba(37,211,102,.14);border:3px solid #25D366;color:#25D366" });
  k.pop(ledger, t5 + 0.5);
  const tFly = T.w("h5", "रिकॉर्ड एक ही जगह", -0.3);
  bubbles.forEach(([x, y, icon, bg], i) => {
    const el = bg
      ? k.text(`<div style="width:120px;height:14px;border-radius:7px;background:#B8C3BD"></div><div style="width:80px;height:14px;border-radius:7px;background:#B8C3BD;margin-top:12px"></div>`,
        { cls: "", x, y, z: 6, hidden: true, style: `padding:20px 24px;border-radius:20px;background:${bg};box-shadow:0 14px 30px -12px rgba(0,0,0,.6)` })
      : k.text(`<span class="icon" style="width:54px;height:54px">${k.ICON(icon)}</span>`,
        { cls: "", x, y, z: 6, hidden: true, style: "width:100px;height:100px;border-radius:50%;display:grid;place-items:center;background:var(--card2);border:1.5px solid var(--cardEdge);color:var(--ink2)" });
    k.pop(el, t5 + 0.35 + i * 0.12, { from: 0.5 });
    // bob gently while they wait
    S.onFrame((t) => { if (t < tFly + i * 0.06) gsap.set(el, { rotation: 4 * Math.sin(t * 1.7 + i) }); });
    const ti = tFly + i * 0.06;
    k.along(el, `M ${x} ${y} C ${x + 300} ${y - 160}, ${1200} ${260}, 1500 400`, ti, 0.9, { ease: "power2.in" });
    tl.to(el, { scale: 0.2, autoAlpha: 0, duration: 0.25, ease: "power2.in" }, ti + 0.7);
  });
  tl.fromTo(ledger, { scale: 1 }, { scale: 1.16, duration: 0.18, yoyo: true, repeat: 1, ease: "power2.out", immediateRender: false }, tFly + 1.0);

  const l1 = k.text("Talk anywhere.", { cls: "big", x: 960, y: 730, z: 6, hidden: true, style: "font-size:84px" });
  const l2 = k.text("Record in one place.", { cls: "big", x: 960, y: 840, z: 6, hidden: true, style: "font-size:84px;color:#25D366" });
  k.in(l1, T.w("h5", "बात कहीं भी", -0.2));
  k.in(l2, T.w("h5", "रिकॉर्ड एक ही जगह", -0.1));
});
