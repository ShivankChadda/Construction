// Step 1 · Requirement (r1-r5): Chandramohan posts in the group as always, Abbas forwards it to the Purchase Desk,
// the bot logs REQ-NIC-0001 with refs N1-N5 and tells Chandramohan. Nothing new for the engineer.
scene((S) => {
  const k = K(S), { T, tl, gsap } = S, D = k.D;
  k.ambient();
  k.rail(1, { from: 0 });
  k.stepHead(1, "Requirement", "site");

  // left column: the five items, built as the narrator names them
  const said = ["पाँच टन", "दो सौ बैग", "दस टन", "पाँच दरवाज़े", "सौ एल्यूमिनियम"];
  const chips = D.items.map((it, i) => {
    const c = k.chip(it.ref, { x: 64, y: 428 + i * 108, center: false, w: 470, z: 6 });
    k.in(c, T.w("r2", said[i], -0.1), { dx: -30, dy: 0 });
    return c;
  });

  // the two phones: the group, and Abbas's chat with the Purchase Desk
  const g = k.phone({ x: 856, y: 598, scale: 0.93, title: "Kailash Material", sub: "14 participants", av: "group", clock: "10:40" });
  k.in(g.el, T.b("r1", 0.3), { dy: 40 });
  g.add(-1, { sys: "TODAY" });
  g.add(-1, { dir: "in", sender: "Siddhu", scol: "#C2185B", text: "Diglipur: welding rods 2 pkt, binding wire 25 kg", time: "9:12" });
  g.add(-1, { dir: "in", sender: "Chadda Sahab", scol: "#B8860B", text: "Abbas do it", time: "9:30" });
  const post = g.add(T.w("r2", "अपनी लिस्ट", -0.3), { dir: "in", sender: "Chandramohan", scol: "#E65100",
    text: "*Car Nicobar site requirement*\n1. TMT steel 5 ton\n2. Cement 200 bags\n3. Stone (gitti) 10 ton\n4. Doors 5 nos\n5. Aluminium sheets 100 nos", time: "10:40" });

  const d = k.phone({ x: 1432, y: 598, scale: 0.93, title: "Purchase Desk", sub: "bot · Abbas's phone", av: "desk", clock: "10:42" });
  const tIn = T.b("r3", 0.1);
  k.in(d.el, tIn, { dx: 60, dy: 0 });

  // the forward: the post lights up, a forward token flies from the group to the desk
  tl.fromTo(post.querySelector(".bub"), { boxShadow: "0 0 0 0 rgba(46,196,182,0)" },
    { boxShadow: "0 0 0 6px rgba(46,196,182,.95)", duration: 0.3, yoyo: true, repeat: 3, immediateRender: false }, T.w("r3", "पोस्ट", -0.2));
  const tok = k.icon("forward", { size: 74, color: "#2EC4B6", x: 860, y: 560, z: 20, hidden: true });
  const tFly = T.w("r3", "फ़ॉरवर्ड", -0.5);
  tl.set(tok, { autoAlpha: 1 }, tFly);
  k.along(tok, "M 1010 520 C 1110 380, 1200 380, 1300 470", tFly, 0.8);
  tl.to(tok, { autoAlpha: 0, duration: 0.2 }, tFly + 0.8);
  d.add(tFly + 0.75, { dir: "out", fwd: true, text: "*Car Nicobar site requirement*\n1. TMT steel 5 ton\n2. Cement 200 bags\n3. Stone (gitti) 10 ton\n4. Doors 5 nos\n5. Aluminium sheets 100 nos", time: "10:42" });

  // the bot logs it and numbers the items
  const tLog = T.b("r4", 0.6);
  d.add(tLog, { dir: "in", text: "📥 *Logged from the group* — 1 message\n\n📍 *NICOBAR* — REQ-NIC-0001\nN1 TMT steel — 5 mt\nN2 Cement OPC 53 — 200 bag\nN3 Stone aggregate 20 mm — 10 mt\nN4 Doors — 5 nos\nN5 Aluminium sheets — 100 sheet", time: "10:42" });
  const tRefs = T.w("r4", "एन वन", -0.2);
  chips.forEach((c, i) => {
    const r = c.querySelector(".ref");
    tl.fromTo(r, { opacity: 0, scale: 0.4 }, { opacity: 1, scale: 1, duration: 0.35, ease: "back.out(2.4)", immediateRender: false }, tRefs + i * 0.22);
  });
  // and tells Chandramohan: a notification drops onto the group phone's top
  const note = k.text(`<div style="display:flex;gap:16px;align-items:flex-start">
      <div class="av bot" style="width:54px;height:54px;flex:none"><span class="icon" style="width:30px;height:30px">${k.ICON("bot", { sw: 3 })}</span></div>
      <div><div style="font:700 24px var(--f-body);color:#111B21">Purchase Desk <span style="font-weight:400;color:#667781">· to Chandramohan</span></div>
      <div style="font:400 23px/1.3 var(--f-body);color:#111B21">📥 Abbas logged your requirement from the group: REQ-NIC-0001, 5 items.</div></div></div>`,
    { cls: "", x: 856, y: 262, z: 25, hidden: true,
      style: "width:476px;background:#fff;border-radius:22px;padding:16px 18px;box-shadow:0 20px 40px -12px rgba(0,0,0,.6)" });
  const tNote = T.w("r4", "चंद्रमोहन जी को", -0.2);
  // it slides down opaque (a banner): never half-transparent over the header
  tl.set(note, { autoAlpha: 1 }, tNote);
  tl.fromTo(note, { y: -150, scale: 0.94 }, { y: 0, scale: 1, duration: 0.5, ease: "back.out(1.4)", immediateRender: false }, tNote);
  k.recorded(T.w("r4", "दर्ज हो गई", -0.4), "REQ-NIC-0001 · Car Nicobar · 5 items · by Chandramohan (via the group)", { hold: 3.2 });

  // r5: nothing new for the engineer
  const t5 = T.b("r5", -0.1);
  [g.el, d.el].forEach((el) => S.out(el, t5 + 0.35));
  S.out(note, t5 + 0.75);   // the notification leaves after the phone under it, so its words never sit on the header
  const card = k.text(`<div style="display:flex;align-items:center;gap:30px">
      <div class="av" style="width:128px;height:128px;color:#FF8A4C;background:#FF8A4C22"><span style="font-size:48px">CM</span></div>
      <div><div class="small" style="letter-spacing:.12em;font-family:var(--f-mono);font-weight:600">FOR THE SITE ENGINEER</div>
      <div class="big" style="font-size:72px">Nothing new.</div></div></div>
      <div class="body" style="margin-top:26px;font-size:36px">Keep posting in the group, exactly as today.<br>The bot does the rest.</div>`,
    { cls: "card", x: 1190, y: 600, z: 12, hidden: true, style: "padding:46px 56px;border-left:10px solid #FF8A4C" });
  k.in(card, t5 + 0.45, { dy: 30 });
  const ok = k.icon("check", { size: 70, color: "#3DDC84", x: 1610, y: 470, z: 13, hidden: true, sw: 3.5 });
  k.pop(ok, T.w("r5", "बाक़ी काम", -0.2));
});
