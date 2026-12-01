// Opening (h1, h2): the Kailash Material group as it is today. Messages pour in (a site list, a voice note, a photo
// of a handwritten list, "Abbas do it"); then the three questions nobody can answer a month later, and the chat
// scrolls back, searching.
scene((S) => {
  const k = K(S), { T, tl, gsap } = S;
  k.ambient();

  const co = k.text("Kailash Engineering Company", { cls: "small", x: 64, y: 44, center: false, z: 10,
    style: "font-family:var(--f-mono);font-weight:600;letter-spacing:.1em;text-transform:uppercase;color:var(--ink2)" });
  S.fadeIn(co, 0);

  // ------------------------------------------------------------------ the group, already busy on frame 0
  const g = k.phone({ x: 690, y: 598, scale: 0.93, title: "Kailash Material", sub: "Chandramohan, Abbas, Chadda Sahab, +11",
    av: "group", clock: "10:38" });
  S.fadeIn(g.el, 0);
  const SC = { tambi: "#6A1B9A", siddhu: "#C2185B", ami: "#00838F", abbas: "#00897B", chand: "#E65100", dad: "#B8860B" };
  const first = g.add(0, { sys: "TODAY" });
  const pre = [
    ["Tambi Uncle", SC.tambi, "Kamorta: shuttering ply 20 sheets, binding wire 25 kg", "8:05"],
    ["Abbas", SC.abbas, "ok", "8:12"],
    ["Siddhu", SC.siddhu, "Diglipur: welding rods 2 pkt", "8:20"],
    ["Ami", SC.ami, "Sir gitti kab aayega?", "8:33"],
    ["Abbas", SC.abbas, "Tomorrow by Campbell Bay", "8:41"],
    ["Chandramohan", SC.chand, "Cement khatam ho raha hai", "9:02"],
    ["Chadda Sahab", SC.dad, "Abbas check rate first", "9:15"],
    ["Abbas", SC.abbas, "ok sir", "9:16"],
    ["Tambi Uncle", SC.tambi, "Kamorta: 2 tins primer, 1 roll tape", "9:40"],
  ];
  const preRows = pre.map(([who, c, text, time]) => g.add(0, { dir: "in", sender: who, scol: c, text, time }));

  // ------------------------------------------------------------------ h1: the day's flood, on the words
  g.add(T.w("h1", "ढेरों", -0.2), { dir: "in", sender: "Abbas", scol: SC.abbas, text: "noted", time: "10:31" });
  g.add(T.w("h1", "मैसेज आते", -0.1), { dir: "in", sender: "Ami", scol: SC.ami, text: "ok", time: "10:32" });
  g.add(T.w("h1", "साइट की लिस्ट", -0.2), { dir: "in", sender: "Tambi Uncle", scol: SC.tambi,
    text: "*Kamorta requirement*\n1. Cement 60 bags\n2. Sand 2 truck\n3. PVC pipe 4 inch, 10 nos", time: "10:33" });
  const vn = g.add(T.w("h1", "वॉइस नोट", -0.2), { dir: "in", sender: "Siddhu", scol: SC.siddhu, voice: { dur: "0:42", seed: 3 }, time: "10:35" });
  // the kit's ▶ falls to the emoji font (an orange box): draw the play triangle as SVG instead
  vn.querySelector(".pl").innerHTML = `<svg viewBox="0 0 36 36" width="36" height="36"><path d="M11 7 L29 18 L11 29 Z" fill="#54656F"/></svg>`;
  const paper = `<div class="photo" style="height:210px;position:relative;overflow:hidden;background:#C9B79A">
    <div style="position:absolute;left:34px;top:14px;width:300px;height:250px;transform:rotate(-4deg);background:#FFFDF2;
      background-image:repeating-linear-gradient(transparent 0 25px, rgba(70,110,170,.25) 25px 26px);box-shadow:0 6px 12px rgba(0,0,0,.35)">
      <svg viewBox="0 0 300 250" width="300" height="250" fill="none" stroke="#2E3A79" stroke-width="2.6" stroke-linecap="round">
        <path d="M30 22 q20 -8 40 0 t40 0 t40 -2"/>
        ${[50, 76, 102, 128, 154, 180].map((y, i) => `<path d="M24 ${y} l8 0 M44 ${y} q12 -7 24 0 t24 0 t${18 + (i % 3) * 8} -2"/>
          <path d="M${190 + (i % 2) * 14} ${y} q10 -6 20 0 t16 0"/>`).join("")}
      </svg></div></div>`;
  g.add(T.w("h1", "फ़ोटो", -0.2), { dir: "in", sender: "Ami", scol: SC.ami, photo: paper, text: "Diglipur list", time: "10:36" });
  const dad = g.add(T.w("h1", "अब्बास, डू इट", -0.25), { dir: "in", sender: "Chadda Sahab", scol: SC.dad, text: "Abbas do it", time: "10:37" });
  tl.fromTo(dad.querySelector(".bub"), { boxShadow: "0 0 0 0 rgba(242,193,78,0)" },
    { boxShadow: "0 0 0 6px rgba(242,193,78,.95)", duration: 0.3, yoyo: true, repeat: 3, immediateRender: false }, T.w("h1", "अब्बास, डू इट", 0.2));
  // h2 opens on "the work gets done": a dispatch note
  g.add(T.w("h2", "काम चलता", -0.1), { dir: "in", sender: "Abbas", scol: SC.abbas, text: "Done sir. Loaded in ship.", time: "10:38" });

  // ------------------------------------------------------------------ right: the day's count
  const cnt = k.text(`<div style="display:flex;align-items:center;gap:26px">
      <div class="icon" style="width:72px;height:72px;color:var(--ink2)">${k.ICON("group")}</div>
      <div><div style="font:600 26px var(--f-body);color:var(--ink2)">Kailash Material · messages today</div>
      <div class="cn" style="font:600 84px/1 var(--f-mono);font-variant-numeric:tabular-nums;letter-spacing:.02em;margin-top:8px">96</div></div></div>`,
    { cls: "card", x: 1420, y: 300, z: 6, style: "width:800px;padding:30px 40px" });
  S.fadeIn(cnt, 0);
  const num = cnt.querySelector(".cn");
  const c0 = T.b("h1"), c1 = T.w("h1", "अब्बास, डू इट", 0.3);
  S.onFrame((t) => { num.textContent = String(Math.round(96 + 51 * S.ease("power1.inOut")(S.clamp((t - c0) / (c1 - c0))))); });

  // ------------------------------------------------------------------ h2: the three questions, a month later
  const later = k.text("A month later…", { cls: "mid", x: 1420, y: 470, z: 6, hidden: true, style: "color:var(--ink2);font-size:40px" });
  k.in(later, T.w("h2", "एक महीने बाद", -0.2));
  const qs = [["किसने मंज़ूर", "Who approved these doors?", "stamp"], ["किस रेट", "At what rate?", "rupee"],
    ["पूरे पहुँचे", "Did all of them reach site?", "ship"]];
  const cards = qs.map(([cue, text, icon], i) => {
    const c = k.text(`<div style="display:flex;align-items:center;gap:24px">
        <div style="width:64px;height:64px;border-radius:50%;background:rgba(255,176,32,.16);color:var(--warn);display:grid;place-items:center;flex:none;font:800 38px var(--f-head)">?</div>
        <div style="font:700 36px/1.2 var(--f-head)">${text}</div>
        <div class="icon" style="width:52px;height:52px;margin-left:auto;color:var(--muted)">${k.ICON(icon)}</div></div>`,
      { cls: "card", x: 1420, y: 590 + i * 128, z: 6, hidden: true, style: "width:800px;padding:20px 30px;border-left:8px solid var(--warn)" });
    k.in(c, T.w("h2", cue, -0.3), { dx: 40, dy: 0 });
    return c;
  });

  // "the answer is hard to find": the chat scrolls back up, searching
  const tS = T.w("h2", "जवाब ढूँढना", -0.1);
  const targets = [preRows[7], preRows[4], preRows[1], first];
  targets.forEach((row, i) => g.scrollTo(tS + i * 0.55, row, { top: 10 }));
  const srch = k.text(`<span class="icon" style="width:34px;height:34px;color:var(--warn)">${k.ICON("clock")}</span>&nbsp; Scrolling back through the group…`,
    { cls: "small", x: 1420, y: 980, z: 6, hidden: true, style: "display:flex;align-items:center;color:var(--ink2);font-size:28px;white-space:nowrap" });
  k.in(srch, tS);
  cards.forEach((c, i) => tl.to(c, { x: 6, duration: 0.07, yoyo: true, repeat: 3, ease: "none" }, T.w("h2", "मुश्किल", 0.1 + i * 0.12)));
});
