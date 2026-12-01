// Who does what (w1-w5): four columns, one per person; the speaker's column lights up and its jobs land on the words.
scene((S) => {
  const k = K(S), { T, tl, gsap } = S, D = k.D;
  k.ambient({ c1: "rgba(242,193,78,.12)", c2: "rgba(46,196,182,.14)" });

  const head = k.text(`<div class="small" style="font:600 26px var(--f-mono);letter-spacing:.14em;color:var(--muted)">RECAP</div>
    <div class="big" style="font-size:70px">Who does what</div>`, { cls: "", x: 64, y: 70, center: false, z: 10 });
  tl.fromTo(head.children, { autoAlpha: 0, x: -30 }, { autoAlpha: 1, x: 0, duration: 0.55, stagger: 0.1, ease: "power3.out", immediateRender: true }, 0);

  const cols = [
    ["site", "w2", [["ग्रुप में लिस्ट डालिए", "Post the list in the group, as today"],
                    ["डिलीवरी स्लिप से मिलाइए", "Check arrivals against the delivery slip"],
                    ["ऑल रिसीव्ड", "Tap <b>All received</b> or <b>Short</b>"]]],
    ["logi", "w3", [["फ़ॉरवर्ड कीजिए", "Forward the group's list to the bot"],
                    ["बाज़ार और बातचीत", "Market and talks stay outside the bot"],
                    ["बॉट को दुकान बताइए", "Once decided, tell the bot the shop"],
                    ["इंडेंट से ख़रीदिए", "Buy only against the indent"],
                    ["डिस्पैच लिखिए", "Send the dispatch"]]],
    ["appr", "w4", [["स्लिप पर", "Reply on the slip: <b>haan</b> · <b>nahi</b> · <b>3 nahi</b>"],
                    ["आपकी हाँ के बिना", "Without your yes, no paper carries your signature"]]],
    ["acct", "w5", [["इंडेंट प्रिंट", "Print the indents"],
                    ["बिल की फ़ोटो", "Send every bill's photo to the bot"]]],
  ];
  const W = 420, GAP = 32, X0 = 64, Y0 = 250;
  const cards = cols.map(([key, line, jobs], i) => {
    const p = D.people[key];
    const html = `<div style="display:flex;flex-direction:column;gap:6px">
      <div class="av" style="width:104px;height:104px;color:${p.color};background:${p.color}22"><span style="font-size:${p.ini.length > 2 ? 32 : 40}px">${p.ini}</span></div>
      <div style="font:800 40px/1.1 var(--f-head);margin-top:14px">${p.name}</div>
      <div style="font:600 26px var(--f-body);color:${p.color}">${p.role.split(" · ")[0]}</div>
      <div class="jobs" style="display:flex;flex-direction:column;gap:18px;margin-top:22px">
      ${jobs.map(([, en]) => `<div class="job" style="display:flex;gap:14px;align-items:flex-start;font:500 30px/1.3 var(--f-body);color:var(--ink)">
        <span class="icon" style="width:30px;height:30px;flex:none;margin-top:2px;color:${p.color}">${k.ICON("check", { sw: 4.5 })}</span><span>${en}</span></div>`).join("")}
      </div></div>`;
    const c = $card(html, X0 + i * (W + GAP), Y0, W, p.color);
    // the card arrives early (the recap is a map); its jobs arrive as they are said
    k.in(c, 0.25 + i * 0.12, { dy: 40 });
    const jobEls = [...c.querySelectorAll(".job")];
    jobs.forEach(([phrase], j) => tl.fromTo(jobEls[j], { autoAlpha: 0, x: -20 }, { autoAlpha: 1, x: 0, duration: 0.45, ease: "power3.out", immediateRender: true }, T.w(line, phrase, -0.25)));
    // the speaker's column lights; the others rest
    const t0 = T.b(line, -0.2), t1 = T.e(line, 0.2);
    tl.to(c, { borderColor: p.color, y: -14, boxShadow: `0 30px 70px -26px ${p.color}AA`, duration: 0.45, ease: "power2.out" }, t0);
    if (i < cols.length - 1) tl.to(c, { borderColor: "rgba(190,215,240,.18)", y: 0, boxShadow: "0 24px 60px -28px rgba(0,0,0,.75)", duration: 0.45 }, t1);
    return c;
  });
  function $card(html, x, y, w, col) {
    return S.$(`<div class="card" style="padding:34px 30px;width:${w}px;height:700px">${html}</div>`, { x, y, center: false, z: 6 });
  }
  // a thin "now" bar under the heading that slides to the speaker's column
  const bar = S.$(`<div style="height:6px;border-radius:3px;background:${D.people.site.color}"></div>`, { x: X0, y: Y0 - 26, w: W, center: false, z: 7, hidden: true });
  tl.to(bar, { autoAlpha: 1, duration: 0.3 }, T.b("w2", -0.2));
  cols.forEach(([key, line], i) => {
    if (i) tl.to(bar, { left: X0 + i * (W + GAP), backgroundColor: D.people[key].color, duration: 0.6, ease: "power3.inOut" }, T.b(line, -0.3));
  });
});
