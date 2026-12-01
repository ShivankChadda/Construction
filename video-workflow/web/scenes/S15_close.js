// Close (c1, c2 + 4 s): the one line to remember, the Purchase Desk, "save the number and send hi", the end card.
scene((S) => {
  const k = K(S), { T, tl, gsap } = S, D = k.D;
  k.ambient({ c1: "rgba(37,211,102,.16)", c2: "rgba(91,140,255,.14)" });

  // c1: the line, and the desk
  const l1 = k.text("Talk anywhere.", { cls: "big", x: 64, y: 330, center: false, z: 8, style: "font-size:96px;color:var(--ink2)" });
  const l2 = k.text("Record in one place.", { cls: "big", x: 64, y: 450, center: false, z: 8, style: "font-size:96px;color:var(--desk)" });
  k.in(l1, T.w("c1", "बात कहीं भी", -0.2), { dx: -30, dy: 0 });
  k.in(l2, T.w("c1", "रिकॉर्ड एक ही", -0.2), { dx: -30, dy: 0 });
  const desk = S.$(`<div style="display:flex;align-items:center;gap:28px">
      <div class="av bot" style="width:120px;height:120px"><span class="icon" style="width:66px;height:66px">${k.ICON("bot", { sw: 3 })}</span></div>
      <div><div style="font:800 52px/1.05 var(--f-head)">Purchase Desk</div><div class="body" style="font-size:30px">Kailash Engineering Company</div></div></div>`,
    { x: 64, y: 640, center: false, z: 8, hidden: true });
  k.in(desk, T.w("c1", "पर्चेज़ डेस्क", -0.3), { dy: 20 });

  // c2: a phone: "hi" and the help reply
  const ph = k.phone({ x: 1440, y: 598, scale: 0.93, title: "Purchase Desk", sub: "bot · Abbas's phone", av: "desk", clock: "9:05" });
  k.in(ph.el, 0.3, { dx: 60, dy: 0 });
  ph.add(-1, { sys: "Save this number as Purchase Desk" });
  const tHi = T.w("c2", "हाय भेजिए", -0.2);
  ph.type(T.b("c2", 0.4), tHi, "hi");
  ph.add(tHi, { dir: "out", text: "hi", time: "9:05" });
  ph.add(tHi + 1.0, { dir: "in", time: "9:05", text: "🙏 Namaste Abbas.\n\n*1. Requirements* — forward site posts from the group to me.\n*2. Purchase slip* — say the shop per item: _N1 N2 Om Traders_. Then 📤 *Send for approval*.\n*3. Indent* — after approval you get one per shop; Krishna prints them.\n*4. Bill* — Krishna sends me the shop's bill photo.\n*5. Delivery slip* — _dispatch N1 N2 MV Kalighat_" });
  const save = k.tag("Save the number · send <b>&nbsp;hi&nbsp;</b>", { x: 64, y: 820, center: false, z: 8, hidden: true, icon: "phone" });
  save.style.fontSize = "30px";
  k.in(save, T.w("c2", "नंबर सेव", -0.2), { dy: 16 });

  // end card: everything else steps away, the name stays
  const tEnd = T.e("c2", 0.8);
  [l1, l2, save].forEach((el) => S.out(el, tEnd));
  tl.to(ph.el, { autoAlpha: 0, x: 80, duration: 0.5, ease: "power2.in" }, tEnd - 0.5);
  tl.to(desk, { left: 960, top: 470, xPercent: -50, yPercent: -50, scale: 1.25, duration: 0.9, ease: "power3.inOut" }, tEnd);
  const credit = k.text("Narration: AI voice (Sarvam) · Kailash Engineering Company, Port Blair", { cls: "small", x: 960, y: 1010, z: 8, hidden: true });
  k.in(credit, tEnd + 0.6, { dy: 10 });
});
