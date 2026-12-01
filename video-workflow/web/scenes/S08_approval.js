// Step 4 · Approval (a1-a6): the slip reaches Chadda Sahab's phone with its PDF; replies are simple (haan / nahi /
// 3 nahi); a question goes to Abbas and the slip waits; only his own number approves; he replies "haan" and the slip
// gets his name, stamp and verification code.
scene((S) => {
  const k = K(S), { T, tl, gsap } = S, D = k.D;
  k.ambient();
  k.rail(4);
  k.stepHead(4, "Approval", "appr");
  const gold = D.people.appr.color;

  // ---------------------------------------------------------------- Chadda Sahab's phone (in frame from frame 0)
  const ph = k.phone({ x: 840, y: 598, scale: 0.93, title: "Purchase Desk", sub: "Chadda Sahab's phone", av: "desk", clock: "11:06" });
  ph.add(0, { sys: "TODAY" });
  ph.add(0, { dir: "in", text: "🌙 *Yesterday's summary*\n📍 NICOBAR: 5 items waiting for a slip", time: "7:30 PM" });
  const tDoc = T.w("a2", "स्लिप आती है", -0.2);
  ph.add(tDoc, { dir: "in", doc: { name: "PS-0001_v1_PENDING.pdf", meta: "1 page · PDF" }, text: "PS-0001 — for your approval", time: "11:06" });
  const slipLines = D.items.map((it, i) => `*${i + 1}.* ${it.name} (${it.ref}) — ${it.qty.replace(" sheets", " sheet").replace(" bags", " bag").replace(" MT", " mt")}\n` +
    `    🏪 ${it.shop} · ${it.last ? `last ₹${k.inr(it.last)} (${it.lastFrom})` : `quoted ₹${k.inr(it.quoted)} · no past rate`}`).join("\n");
  const tSum = T.w("a2", "साइट के हिसाब से", -0.3);
  ph.add(tSum, { dir: "in", text: `🧾 *PS-0001* — for your approval\n_5 items to buy · 1 site · by Abbas_\n\n📍 *NICOBAR*\n${slipLines}\n\n*Shops:* Hira Metals (2) · Kar Traders (2) · Om Traders (1)\n*Est. value: ₹${k.inr(D.total)}*`, time: "11:06" });
  const tBtn = T.b("a3", 0.1);
  const btnRow = ph.add(tBtn, { dir: "in", text: `*PS-0001* · 5 items · est. ₹${k.inr(D.total)}\n\nReply *haan* to approve all, *nahi* to reject.\nTo drop a line: *3 nahi*.\nAnything else goes to Abbas as a question.`,
    time: "11:06", btns: ["✅ Approve all", "❌ Reject", "❓ Ask Abbas"] });

  // ---------------------------------------------------------------- the PDF beside it (right)
  const RX = 1512;
  const paper = k.paper("slip", { x: RX, y: 560, scale: 0.86, z: 6 });
  k.in(paper, T.w("a2", "पी डी एफ़", -0.1), { dx: 50, dy: 0 });
  const hl = (els, t0, t1, c = "rgba(242,193,78,.42)") => {
    tl.to(els, { backgroundColor: c, duration: 0.3 }, t0);
    if (t1 !== undefined) tl.to(els, { backgroundColor: "rgba(255,255,255,0)", duration: 0.3 }, t1);
  };
  const sec = paper.querySelector(".sec");
  hl(sec, T.w("a2", "साइट के हिसाब से", -0.1), T.w("a2", "हर आइटम की दुकान", -0.1));
  hl(paper.querySelectorAll("td:nth-child(4)"), T.w("a2", "हर आइटम की दुकान", -0.1), T.w("a2", "पिछला रेट", -0.1));
  hl(paper.querySelectorAll("td:nth-child(5)"), T.w("a2", "पिछला रेट", -0.1), T.w("a2", "कुल अंदाज़न", -0.1));
  const estLine = [...paper.children].find((e) => e.textContent.startsWith("Est. value"));
  hl(estLine, T.w("a2", "कुल अंदाज़न", -0.1), T.b("a3", 0));
  k.out(paper, T.b("a3", 0.45));

  // ---------------------------------------------------------------- left column: the estimated value, counted up
  const est = k.text(`<div class="mono" style="font-size:26px;letter-spacing:.12em;color:var(--muted);font-weight:600">ESTIMATED VALUE</div>
      <div class="head" style="font:800 70px/1.05 var(--f-head);margin-top:8px;font-variant-numeric:tabular-nums"><span class="v">₹0</span></div>
      <div class="small" style="margin-top:10px;color:var(--ink2)">at the last rates paid<br>5 items · 3 shops · from Abbas</div>`,
    { cls: "card", x: 64, y: 430, center: false, z: 8, hidden: true, style: `width:470px;padding:28px 32px;border-left:8px solid ${gold}` });
  const tEst = T.w("a2", "कुल अंदाज़न", -0.2);
  k.in(est, tEst, { dx: -30, dy: 0 });
  const v = est.querySelector(".v");
  const t6 = T.w("a2", "छह लाख", 0.1);
  S.onFrame((t) => {
    const u = S.ease("power2.out")(S.clamp((t - (tEst + 0.4)) / Math.max(0.6, t6 + 0.9 - (tEst + 0.4))));
    v.textContent = "₹" + k.inr(Math.round(D.total * u / 250) * 250);
  });
  tl.fromTo(est.querySelector(".head"), { color: "#EDF3FA" }, { color: gold, duration: 0.35, yoyo: true, repeat: 1, immediateRender: false }, t6);

  // ---------------------------------------------------------------- a3: how to reply
  const pillCss = "display:inline-block;background:#D9FDD3;color:#111B21;border-radius:14px 4px 14px 14px;padding:8px 18px;font:600 30px var(--f-body);min-width:150px;text-align:center";
  const row = (pill, res, icon, col) => `<div class="rw" style="display:flex;align-items:center;gap:22px;margin-top:22px">
      <span style="${pillCss}">${pill}</span>
      <span class="icon" style="width:34px;height:34px;color:var(--muted)">${k.ICON("send", { sw: 3 })}</span>
      <span style="font:600 32px var(--f-body);flex:1">${res}</span>
      <span class="icon" style="width:44px;height:44px;color:${col}">${k.ICON(icon, { sw: 4 })}</span></div>`;
  const cheat = k.text(`<div class="mid" style="font-size:44px">Reply on the slip</div>
      ${row("haan", "Whole slip approved", "check", "#3DDC84")}
      ${row("nahi", "Whole slip rejected", "cross", "#FF6464")}
      ${row("3 nahi", "<span class=\"l1\">Bot shows what stays</span><br><span class=\"l2\">One <b>Confirm</b> tap</span><br><span class=\"l3\">All except line 3</span>", "check", "#3DDC84")}`,
    { cls: "card", x: RX, y: 540, z: 8, hidden: true, style: "width:720px;padding:36px 40px 40px" });
  const rws = cheat.querySelectorAll(".rw");
  gsap.set(rws, { autoAlpha: 0 });
  k.in(cheat, T.b("a3", 0.5), { dx: 40, dy: 0 });
  [T.w("a3", "हाँ लिखिए", -0.2), T.w("a3", "नहीं लिखिए", -0.2), T.w("a3", "तीन नहीं", -0.2)].forEach((t, i) =>
    tl.fromTo(rws[i], { autoAlpha: 0, x: 30 }, { autoAlpha: 1, x: 0, duration: 0.45, ease: "power3.out", immediateRender: false }, t));
  // a partial approval: the bot shows what stays, one Confirm tap, then all except line 3
  const l2 = cheat.querySelector(".l2"), l3 = cheat.querySelector(".l3"), ck3 = rws[2].querySelector(".icon:last-child");
  gsap.set([l2, l3, ck3], { autoAlpha: 0 });
  tl.fromTo(l2, { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.35, immediateRender: false }, T.w("a3", "कन्फ़र्म", -0.2));
  tl.fromTo([l3, ck3], { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.35, immediateRender: false }, T.w("a3", "तीसरी लाइन छोड़ कर", -0.2));
  k.out(cheat, T.b("a4", 0.3));

  // ---------------------------------------------------------------- a4: a question goes to Abbas (a hypothetical)
  const ifq = k.text("If he asks a question…", { cls: "mid", x: RX, y: 250, z: 8, hidden: true, style: "font-size:40px;color:var(--ink2)" });
  const qb = k.text(`<div style="font:600 22px var(--f-body);color:#B8860B;margin-bottom:2px">Chadda Sahab</div>doors ka rate itna kyun?`,
    { cls: "", x: RX - 150, y: 400, z: 8, hidden: true,
      style: "background:#D9FDD3;color:#111B21;font:400 32px/1.3 var(--f-body);padding:14px 22px;border-radius:18px 4px 18px 18px;box-shadow:0 10px 30px -10px rgba(0,0,0,.6)" });
  const ab = k.who("logi", { x: RX + 60, y: 690, size: 96, fs: 36, role: "Logistics head", hidden: true, z: 8 });
  const waitT = k.text(`<span class="icon" style="width:40px;height:40px;color:var(--warn);vertical-align:-8px;margin-right:12px">${k.ICON("clock", { sw: 3 })}</span>Goes to Abbas · the slip waits`,
    { cls: "body", x: RX, y: 880, z: 8, hidden: true, style: "font-size:34px;color:var(--ink);white-space:nowrap" });
  const lay = k.svgLayer(7);
  const tQ = T.w("a4", "दरवाज़े का रेट", -0.4);
  k.in(ifq, T.b("a4", 0.4));
  k.pop(qb, tQ, { from: 0.8 });
  const arr = k.arrow(lay, `M ${RX - 150} 460 C ${RX - 160} 560, ${RX - 120} 640, ${RX - 50} 680`, T.w("a4", "अब्बास जी के पास", -0.6), { color: "#2EC4B6", w: 5 });
  k.in(ab, T.w("a4", "अब्बास जी के पास", -0.3), { dx: 30, dy: 0 });
  k.in(waitT, T.w("a4", "इंतज़ार", -0.4));
  const tA5 = T.b("a5", 0.3);
  [ifq, qb, ab, waitT].forEach((el) => k.out(el, tA5));
  tl.to(arr, { autoAlpha: 0, duration: 0.3 }, tA5 - 0.3);

  // ---------------------------------------------------------------- a5: only his own number approves
  const ruleRow = (icon, iconCol, text, tagHtml) => k.text(`<div style="display:flex;align-items:center;gap:26px">
      <div style="width:96px;height:96px;border-radius:24px;background:rgba(190,215,240,.09);display:grid;place-items:center;flex:none">
        <span class="icon" style="width:58px;height:58px;color:${iconCol}">${k.ICON(icon, { sw: 2.8 })}</span></div>
      <div style="font:600 34px/1.25 var(--f-body);flex:1">${text}</div></div>
      <div class="res" style="margin:18px 0 0 122px">${tagHtml}</div>`,
    { cls: "card", x: RX, y: 0, z: 8, hidden: true, style: "width:720px;padding:28px 32px" });
  const tagHtml = (txt, col, bg, icon) => `<span class="tag" style="background:${bg};color:${col};font-size:28px">
      <span class="icon" style="width:28px;height:28px">${k.ICON(icon, { sw: 4 })}</span>${txt}</span>`;
  const r1 = ruleRow("bot", "#25D366", "Reply from Chadda Sahab's own number", tagHtml("Counted", "#3DDC84", "rgba(61,220,132,.16)", "check"));
  const r2 = ruleRow("call", "#BCCBDB", "“Yes” on a phone call", tagHtml("Not counted", "#FF6464", "rgba(255,100,100,.16)", "cross"));
  gsap.set(r1, { top: 400 }); gsap.set(r2, { top: 700 });
  const res1 = r1.querySelector(".res"), res2 = r2.querySelector(".res");
  gsap.set([res1, res2], { autoAlpha: 0 });
  k.in(r1, T.w("a5", "सिर्फ़ चड्ढा साहब के नंबर", -0.4), { dx: 40, dy: 0 });
  tl.fromTo(res1, { autoAlpha: 0, scale: 0.7 }, { autoAlpha: 1, scale: 1, duration: 0.4, ease: "back.out(2)", immediateRender: false }, T.w("a5", "होती है", -0.2));
  k.in(r2, T.w("a5", "फ़ोन पर कहा गया", -0.3), { dx: 40, dy: 0 });
  tl.fromTo(res2, { autoAlpha: 0, scale: 0.7 }, { autoAlpha: 1, scale: 1, duration: 0.4, ease: "back.out(2)", immediateRender: false }, T.w("a5", "नहीं गिना जाता", -0.2));
  const tA6 = T.b("a6", 0.2);
  [r1, r2].forEach((el) => k.out(el, tA6));

  // ---------------------------------------------------------------- a6: "haan" -> the signed slip
  const tTyped = T.w("a6", "हाँ लिखते", 0.5);
  ph.type(T.b("a6", -0.1), tTyped, "haan");
  ph.add(tTyped, { dir: "out", text: "haan", time: "11:20" });
  ph.add(tTyped + 0.9, { dir: "in", text: "✅ *PS-0001 approved* — 5 of 5 items.\nIndents (one per shop) have gone to Abbas, and to Krishna to print.", time: "11:20" });
  tl.to(btnRow.querySelector(".btns div"), { backgroundColor: "#D9FDD3", duration: 0.2 }, tTyped);

  const signed = k.paper("slip", { approved: true, x: RX, y: 540, scale: 0.86, z: 6 });
  k.in(signed, T.w("a6", "स्लिप पर उनका नाम", -0.6), { dx: 50, dy: 0 });
  const sig = signed.querySelector(".sig"), nm = sig.querySelector(".nm"), cd = sig.querySelector(".cd"), stamp = sig.querySelector(".stamp");
  gsap.set(stamp, { autoAlpha: 0 });
  hl(nm, T.w("a6", "उनका नाम", -0.1), T.w("a6", "उनकी मोहर", 0));
  tl.fromTo(stamp, { autoAlpha: 0, scale: 2.6, rotation: -30 }, { autoAlpha: 1, scale: 1, rotation: -12, duration: 0.32, ease: "power4.in", immediateRender: false }, T.w("a6", "मोहर", -0.25));
  tl.fromTo(signed, { x: 0 }, { x: 4, duration: 0.05, yoyo: true, repeat: 3, immediateRender: false }, T.w("a6", "मोहर", 0.07));
  hl(cd, T.w("a6", "वेरिफ़िकेशन कोड", -0.1));
  k.recorded(T.w("a6", "लग जाता", -0.2), "PS-0001 approved · reply “haan” · 5 Dec, 11:20", { x: 1400, hold: Infinity });
});
