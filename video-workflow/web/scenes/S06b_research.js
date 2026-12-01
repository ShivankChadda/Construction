// Step 2 · Market, part 2 (m4-m6): Abbas takes a door rate from three shops, then talks to Chadda Sahab, who weighs
// what only he knows (relationship, credit limit, credit days) and picks Om Traders although Karan Trading was cheapest.
scene((S) => {
  const k = K(S), { T, tl, gsap, $ } = S, D = k.D;
  k.ambient();
  k.rail(2, { held: true });

  // the three shops, on screen from the first frame
  const xs = [400, 960, 1520];
  const shops = D.quotes.map(([name, rate], i) => {
    const el = k.shop(name, { x: xs[i], y: 268, w: 400, z: 6 });
    tl.fromTo(el, { y: 18 }, { y: 0, duration: 0.55, ease: "power3.out", immediateRender: true }, 0.05 * i);
    return { name, rate, x: xs[i], el };
  });

  // a paper rate slip under each shop
  const rot = [-2.4, 1.8, -1.2];
  const slips = shops.map((s, i) => {
    const el = $(`<div style="width:270px;padding:14px 20px 16px;background:#FFFDF4;color:#1B2633;border-radius:4px;
        box-shadow:0 20px 34px -16px rgba(0,0,0,.75);
        background-image:repeating-linear-gradient(transparent 0 35px, rgba(70,110,170,.14) 35px 36px)">
        <div style="font:600 26px var(--f-body);color:#5A6472">Doors · per door</div>
        <div style="font:700 46px/1.15 var(--f-mono)">₹${k.inr(s.rate)}</div></div>`, { x: s.x, y: 438, z: 7, hidden: true });
    gsap.set(el, { rotation: rot[i] });
    return el;
  });

  // Abbas goes round the market
  const ab = k.avatar("logi", { size: 88, x: 150, y: 588, z: 9, hidden: true });
  k.pop(ab, T.w("m4", "बाज़ार जाते", -0.2));
  const said = ["करण ट्रेडिंग", "ओम ट्रेडर्स", "हीरा मेटल्स"];
  said.forEach((w, i) => {
    const t = T.w("m4", w, -0.55);
    k.move(ab, t, { left: shops[i].x, top: 588 }, { dur: 0.6 });
    tl.fromTo(slips[i], { autoAlpha: 0, y: -40, scale: 0.9 }, { autoAlpha: 1, y: 0, scale: 1, duration: 0.45, ease: "back.out(1.6)", immediateRender: false }, t + 0.45);
  });
  const tAll = T.w("m4", "तीनों से रेट", -0.1);
  slips.forEach((s, i) => tl.fromTo(s, { scale: 1 }, { scale: 1.07, duration: 0.2, yoyo: true, repeat: 1, ease: "power2.out", immediateRender: false }, tAll + i * 0.15));

  // m5: the call with Chadda Sahab
  const tCall = T.w("m5", "चड्ढा साहब से बात", -0.4);
  tl.to(ab, { autoAlpha: 0, duration: 0.3 }, tCall - 0.1);
  const callG = $(`<div style="width:760px;height:200px"></div>`, { x: 485, y: 770, z: 6, hidden: true });
  callG.innerHTML = `
    <svg width="760" height="200" style="position:absolute;left:0;top:0"><line x1="180" y1="70" x2="580" y2="70" stroke="#BCCBDB" stroke-width="3" stroke-dasharray="10 10"/></svg>
    <div class="av" style="position:absolute;left:66px;top:10px;width:120px;height:120px;color:#2EC4B6;background:#2EC4B622"><span style="font-size:46px">A</span></div>
    <div class="av" style="position:absolute;left:574px;top:10px;width:120px;height:120px;color:#F2C14E;background:#F2C14E22"><span style="font-size:36px">MCC</span></div>
    <div style="position:absolute;left:0;top:146px;width:252px;text-align:center;font:600 30px var(--f-body)">Abbas</div>
    <div style="position:absolute;left:508px;top:146px;width:252px;text-align:center;font:600 30px var(--f-body)">Chadda Sahab</div>
    <div class="cph" style="position:absolute;left:342px;top:32px;width:76px;height:76px;border-radius:50%;background:#25D366;color:#06281D;display:grid;place-items:center">
      <span class="icon" style="width:42px;height:42px">${k.ICON("call", { sw: 3 })}</span></div>`;
  k.in(callG, tCall, { dy: 30 });
  const cph = callG.querySelector(".cph");
  S.onFrame((t) => {
    if (t < tCall) return;
    const ph = ((t - tCall) % 1.2) / 1.2;
    cph.style.boxShadow = `0 0 0 ${Math.round(ph * 26)}px rgba(37,211,102,${(0.45 * (1 - ph)).toFixed(3)})`;
    cph.style.transform = `rotate(${Math.sin((t - tCall) * 14) * (ph < 0.3 ? 8 : 0)}deg)`;
  });

  // "price alone doesn't decide", then "only Chadda Sahab knows"
  const pill = (html, icon, color) => $(`<div class="pill" style="font-size:30px;color:${color}">
      <span class="icon" style="width:34px;height:34px">${k.ICON(icon, { sw: 3 })}</span>${html}</div>`, { x: 485, y: 975, z: 7, hidden: true });
  const price = pill("Price alone doesn't decide", "rupee", "#BCCBDB");
  const tPrice = T.w("m5", "सिर्फ़ रेट से तय", -0.2);
  k.in(price, tPrice);
  // the slips step back while the narrator says it
  slips.forEach((s) => tl.to(s, { opacity: 0.55, duration: 0.4 }, tPrice));
  const knows = pill("Only Chadda Sahab knows", "lock", "#F2C14E");
  const tKnows = T.w("m5", "सिर्फ़ चड्ढा साहब जानते", -0.2);
  k.out(price, tKnows);
  k.in(knows, tKnows + 0.05);

  // three things that decide a purchase, besides price
  const factors = [["रिश्ता", "handshake", "Our relationship with the shop"], ["कितना उधार", "rupee", "How much credit it gives"],
                   ["कितने दिन", "clock", "For how many days"]];
  const fcards = factors.map(([w, icon, txt], i) => {
    const el = $(`<div class="card" style="display:flex;align-items:center;gap:22px;padding:16px 28px;width:780px;border-left:8px solid #F2C14E">
        <span class="icon" style="width:52px;height:52px;color:#F2C14E">${k.ICON(icon, { sw: 2.8 })}</span>
        <span style="font:600 34px var(--f-body)">${txt}</span></div>`, { x: 1400, y: 700 + i * 116, z: 6, hidden: true });
    k.in(el, T.w("m5", w, -0.35), { dx: 40, dy: 0 });
    return el;
  });

  // m6: the cheapest is not the choice
  const tCheap = T.w("m6", "सबसे सस्ता", -0.25);
  tl.to(slips[0], { opacity: 1, duration: 0.3 }, tCheap);
  const cheap = $(`<div class="tag" style="font-size:28px;background:rgba(61,220,132,.18);color:#3DDC84">Cheapest</div>`, { x: 680, y: 438, z: 8, hidden: true });
  k.pop(cheap, tCheap + 0.1);

  const tSays = T.w("m6", "फिर भी चड्ढा साहब", -0.2);
  fcards.forEach((c, i) => k.out(c, tSays + 0.05 * i, { dy: 0 }));
  const quote = $(`<div class="card" style="width:800px;padding:26px 34px;border-left:10px solid #F2C14E">
      <div style="font:600 26px var(--f-mono);letter-spacing:.1em;color:#F2C14E">CHADDA SAHAB</div>
      <div style="font:700 42px/1.2 var(--f-head);margin-top:8px">“Abbas, take the doors from Om Traders.”</div></div>`,
    { x: 1400, y: 816, z: 7, hidden: true });
  k.in(quote, tSays + 0.35, { dx: 40, dy: 0 });

  const tOm = T.w("m6", "ओम ट्रेडर्स से लो", -0.2);
  tl.to(shops[1].el, { borderColor: "#25D366", boxShadow: "0 0 0 5px rgba(37,211,102,.9)", duration: 0.35 }, tOm);
  tl.to(slips[1], { opacity: 1, boxShadow: "0 0 0 5px rgba(37,211,102,.9), 0 20px 34px -16px rgba(0,0,0,.75)", duration: 0.35 }, tOm);
  [0, 2].forEach((i) => { tl.to([shops[i].el, slips[i]], { opacity: 0.4, duration: 0.4 }, tOm + 0.1); });
  tl.to(cheap, { opacity: 0.4, duration: 0.4 }, tOm + 0.1);
  const tick = $(`<div style="width:64px;height:64px;border-radius:50%;background:#25D366;color:#06281D;display:grid;place-items:center">
      <span class="icon" style="width:38px;height:38px">${k.ICON("check", { sw: 5 })}</span></div>`, { x: 1150, y: 226, z: 9, hidden: true });
  k.pop(tick, tOm + 0.2);
});
