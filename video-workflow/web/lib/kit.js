/* The film's kit: the shared data (one story, used by every scene) and the pieces every scene builds from.
 *
 *   scene(S => { const k = K(S); ... })
 *
 * Every piece is placed on the stage and animated on the scene's one GSAP timeline (S.tl) or by an onFrame function
 * of t, so every frame is a pure function of its time (youtube repo L15). Sizes are for a 1920 x 1080 frame watched on
 * a phone: body text 26 px or more, headings 46-76 px.
 */
(function () {
  const D = {
    company: "Kailash Engineering Company",
    addr: "22, Deshmesh Market, Port Blair, Andaman and Nicobar Islands",
    approver: "Munishwer Chander Chadda",
    people: {
      site: { name: "Chandramohan", role: "Site engineer · Car Nicobar", job: "Writes what the site needs", ini: "CM", color: "#FF8A4C" },
      logi: { name: "Abbas", role: "Logistics head", job: "Buys in the market, sends to site", ini: "A", color: "#2EC4B6" },
      appr: { name: "Chadda Sahab", role: "Approver", job: "Approves every purchase", ini: "MCC", color: "#F2C14E" },
      acct: { name: "Krishna", role: "Accountant", job: "Prints indents, keeps the bills", ini: "K", color: "#B392F0" },
      desk: { name: "Purchase Desk", role: "WhatsApp bot", job: "Keeps the record", ini: "", color: "#25D366" },
    },
    // the one requirement the film follows (Car Nicobar, posted by Chandramohan)
    items: [
      { ref: "N1", name: "TMT steel", qty: "5 MT", unit: "mt", n: 5, icon: "steel", shop: "Hira Metals", last: 68000, lastU: "MT", lastFrom: "Hira Metals, 12 Nov" },
      { ref: "N2", name: "Cement OPC 53", qty: "200 bags", unit: "bag", n: 200, icon: "cement", shop: "Kar Traders", last: 460, lastU: "bag", lastFrom: "Kar Traders, 18 Nov" },
      { ref: "N3", name: "Stone aggregate 20 mm", short: "Stone aggregate", qty: "10 MT", unit: "mt", n: 10, icon: "stone", shop: "Kar Traders", last: 2100, lastU: "MT", lastFrom: "Kar Traders, 18 Nov" },
      { ref: "N4", name: "Doors", qty: "5 nos", unit: "nos", n: 5, icon: "door", shop: "Om Traders", quoted: 8650 },
      { ref: "N5", name: "Aluminium sheets", qty: "100 sheets", unit: "sheet", n: 100, icon: "sheet", shop: "Hira Metals", last: 1450, lastU: "sheet", lastFrom: "Hira Metals, 3 Nov" },
    ],
    shops: ["Kar Traders", "Hira Metals", "Om Traders"],
    // door quotes Abbas collects off the bot (step 2)
    quotes: [["Karan Trading", 8400], ["Om Traders", 8650], ["Hira Metals", 8900]],
    steps: ["Requirement", "Market", "Shops", "Approval", "Indents", "Purchase & bill", "Dispatch", "Received"],
    stepActor: ["site", "logi", "logi", "appr", "acct", "acct", "logi", "site"],
    ship: "MV Kalighat",
    req: "REQ-NIC-0001", slip: "PS-0001", dsp: "DSP-0001",
  };
  D.total = D.items.reduce((a, it) => a + it.n * (it.last || it.quoted), 0);   // 6,41,250
  window.DATA = D;
  // every face and weight the scenes use, loaded before a scene is built so measurements are of the real fonts
  window.__fontsToLoad = ["400 25px Inter", "500 25px Inter", "600 25px Inter", "700 25px Inter", "italic 400 20px Inter",
    "600 40px Archivo", "700 40px Archivo", "800 40px Archivo", "400 20px 'IBM Plex Mono'", "500 20px 'IBM Plex Mono'",
    "600 20px 'IBM Plex Mono'", "400 25px 'Noto Color Emoji'"];

  const inr = (v) => {   // Indian grouping: 641250 -> 6,41,250
    const s = String(Math.round(v)); if (s.length <= 3) return s;
    return s.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ",") + "," + s.slice(-3);
  };
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const waFmt = (s) => esc(s).replace(/\*([^*\n]+)\*/g, "<b>$1</b>").replace(/(^|[\s(])_([^_\n]+)_(?=$|[\s).,!?:])/g, "$1<i>$2</i>")
    .replace(/\n/g, "<br>");

  window.K = function (S) {
    const { $, tl, gsap, onFrame, T } = S;
    const k = { D, inr, esc, waFmt, ICON: window.ICON };
    const ease = S.ease;

    // ------------------------------------------------------------------ ambient light (always moving, L14)
    k.ambient = (o = {}) => {
      const a = $(`<div class="glow" style="width:760px;height:760px;background:${o.c1 || "rgba(46,196,182,.22)"}"></div>`,
        { x: 300, y: 260, z: 0 });
      const b = $(`<div class="glow" style="width:900px;height:900px;background:${o.c2 || "rgba(91,140,255,.16)"}"></div>`,
        { x: 1600, y: 860, z: 0 });
      onFrame((t) => {
        gsap.set(a, { x: Math.sin(t * 0.21) * 90, y: Math.cos(t * 0.17) * 60 });
        gsap.set(b, { x: Math.cos(t * 0.15) * 110, y: Math.sin(t * 0.19) * 70 });
      });
    };

    // ------------------------------------------------------------------ people
    k.avatar = (key, o = {}) => {
      const p = D.people[key], size = o.size || 96;
      const inner = key === "desk" ? `<span class="icon" style="width:${size * 0.56}px;height:${size * 0.56}px">${ICON("bot", { sw: 3 })}</span>`
        : `<span style="font-size:${size * (p.ini.length > 2 ? 0.3 : 0.38)}px">${p.ini}</span>`;
      const el = $(`<div class="av${key === "desk" ? " bot" : ""}" style="width:${size}px;height:${size}px;color:${p.color};` +
        `background:${p.color}22">${inner}</div>`, o);
      return el;
    };
    // avatar + name (+ role) in a row; for labels next to things
    k.who = (key, o = {}) => {
      const p = D.people[key], size = o.size || 64;
      const inner = key === "desk" ? `<span class="icon" style="width:${size * 0.56}px;height:${size * 0.56}px">${ICON("bot", { sw: 3 })}</span>`
        : `<span style="font-size:${size * (p.ini.length > 2 ? 0.3 : 0.38)}px">${p.ini}</span>`;
      return $(`<div style="display:flex;align-items:center;gap:${Math.round(size * 0.25)}px;white-space:nowrap">
        <div class="av${key === "desk" ? " bot" : ""}" style="width:${size}px;height:${size}px;color:${p.color};background:${p.color}22">${inner}</div>
        <div><div style="font:700 ${o.fs || 30}px/1.1 var(--f-head)">${o.name || p.name}</div>
        ${o.role === false ? "" : `<div style="font:500 ${Math.round((o.fs || 30) * 0.8)}px/1.25 var(--f-body);color:var(--ink2)">${o.role || p.role}</div>`}</div></div>`, o);
    };
    k.pcard = (key, o = {}) => {
      const p = D.people[key];
      const inner = key === "desk" ? `<span class="icon" style="width:62px;height:62px">${ICON("bot", { sw: 3 })}</span>`
        : `<span style="font-size:${p.ini.length > 2 ? 34 : 44}px">${p.ini}</span>`;
      return $(`<div class="pcard" style="border-color:${p.color}55">
        <div class="av${key === "desk" ? " bot" : ""}" style="width:112px;height:112px;color:${p.color};background:${p.color}22">${inner}</div>
        <div><div class="nm">${o.name || p.name}</div><div class="rl" style="color:${p.color}">${o.role || p.role}</div>
        <div class="jb">${o.job || p.job}</div></div></div>`, o);
    };

    // ------------------------------------------------------------------ the 8-step rail
    // active: 1..8. The rail is on screen from the first frame; at `t` (default 0.15 s after the scene's first line
    // starts) the previous step turns green and this one lights up in its actor's colour.
    //   k.rail(3)               first scene of step 3: step 2 turns green, step 3 lights up as the narrator says it
    //   k.rail(2, {held: true}) a later scene of step 2: step 2 is already lit at frame 0
    //   k.rail(0, {build: [t, dur]})  the journey scene: the rail is drawn in, no step active
    k.rail = (active, o = {}) => {
      const nodes = D.steps.map((lab, i) => `<div class="node${i === 1 ? " off" : ""}" data-i="${i}">
        <div class="ring"></div><div class="dot"><span class="num">${i + 1}</span>
        <span class="ck icon" style="position:absolute;width:26px;height:26px;opacity:0">${ICON("check", { sw: 5 })}</span></div>
        <div class="bar"><i></i></div><div class="lab">${lab}</div></div>`).join("");
      const el = $(`<div class="rail">${nodes}</div>`, { x: 64, y: 30, center: false, z: 30 });
      const ns = [...el.querySelectorAll(".node")];
      const prevDone = o.from ?? active - 1;          // steps done before this scene
      const setDone = (n, instant, t) => {
        const dot = n.querySelector(".dot"), num = n.querySelector(".num"), ck = n.querySelector(".ck");
        const v = { backgroundColor: "#25D366", borderColor: "#25D366", color: "#06281D" };
        if (instant) { gsap.set(dot, v); gsap.set(num, { opacity: 0 }); gsap.set(ck, { opacity: 1 }); n.querySelector(".lab").style.color = "var(--ink2)"; return; }
        tl.to(dot, Object.assign({ duration: 0.35 }, v), t);
        tl.to(num, { opacity: 0, duration: 0.2 }, t);
        tl.fromTo(ck, { opacity: 0, scale: 0.4 }, { opacity: 1, scale: 1, duration: 0.4, ease: "back.out(2)", immediateRender: false }, t + 0.1);
        tl.to(n.querySelector(".lab"), { color: "#BCCBDB", duration: 0.3 }, t);
      };
      const setNow = (n, i, instant, t) => {
        const c = D.people[D.stepActor[i]].color;
        const dot = n.querySelector(".dot"), ring = n.querySelector(".ring"), lab = n.querySelector(".lab");
        ring.style.borderColor = c;
        if (instant) { gsap.set(dot, { backgroundColor: c, borderColor: c, color: "#0A1524" }); lab.style.color = "var(--ink)"; gsap.set(ring, { opacity: 0.45 }); }
        else {
          tl.to(dot, { backgroundColor: c, borderColor: c, color: "#0A1524", duration: 0.35 }, t);
          tl.to(lab, { color: "#EDF3FA", duration: 0.3 }, t);
          tl.fromTo(dot, { scale: 1 }, { scale: 1.18, duration: 0.18, yoyo: true, repeat: 1, ease: "power2.out", immediateRender: false }, t);
          S.sfx(t, "step");
        }
        // the active step breathes: a ring that swells and fades every 1.6 s (pure function of t)
        const t0 = instant ? 0 : t;
        onFrame((tt) => {
          if (tt < t0) { ring.style.opacity = 0; return; }
          const ph = ((tt - t0) % 1.6) / 1.6;
          ring.style.transform = `scale(${0.85 + ph * 0.45})`;
          ring.style.opacity = String(0.55 * (1 - ph));
        });
      };
      gsap.set(ns.map((n) => n.querySelector(".ring")), { opacity: 0 });
      // the previous step, when this scene animates it from "now" to done, is not set done up front (it would show
      // its check on the previous actor's colour for the first half second)
      const animPrev = !o.held && !o.build && active >= 2 && prevDone === active - 1;
      ns.forEach((n, i) => {
        if (i < prevDone && !(animPrev && i === active - 2)) { setDone(n, true); n.querySelector(".bar i").style.transform = "scaleX(1)"; }
      });
      if (o.build) {
        // the journey scene: the rail is built step by step, from t over dur
        const t0 = o.build[0], dur = o.build[1];
        tl.from(el, { y: -30, autoAlpha: 0, duration: 0.5, ease: "power3.out" }, t0);
        ns.forEach((n, i) => {
          const ti = t0 + 0.3 + (dur - 0.6) * i / (ns.length - 1);
          tl.from(n.querySelector(".dot"), { scale: 0.3, autoAlpha: 0, duration: 0.35, ease: "back.out(2)" }, ti);
          tl.from(n.querySelector(".lab"), { autoAlpha: 0, y: -8, duration: 0.3 }, ti + 0.05);
          if (i < ns.length - 1) tl.from(n.querySelector(".bar"), { scaleX: 0, transformOrigin: "0% 50%", duration: (dur - 0.6) / 7, ease: "none" }, ti + 0.1);
        });
        return el;
      }
      if (o.held) {           // a later scene of the same step: the step is already the active one at frame 0
        setNow(ns[active - 1], active - 1, true);
        return el;
      }
      if (active >= 1) {
        const t = o.t ?? (T.beats.length ? T.b(0, 0.15) : 0.15);
        if (active - 1 > prevDone - 1 && active >= 2 && prevDone === active - 1) {
          const prev = ns[active - 2];
          setDone(prev, false, t);
          tl.fromTo(prev.querySelector(".bar i"), { scaleX: 0 }, { scaleX: 1, duration: 0.5, ease: "power2.inOut", immediateRender: false }, t);
          // until t, the previous step is still the active one
          const pc = D.people[D.stepActor[active - 2]].color;
          gsap.set(prev.querySelector(".dot"), { backgroundColor: pc, borderColor: pc, color: "#0A1524" });
          prev.querySelector(".lab").style.color = "var(--ink)";
        }
        setNow(ns[active - 1], active - 1, false, t + 0.2);
      }
      return el;
    };

    // ------------------------------------------------------------------ step heading (top left, under the rail)
    k.stepHead = (n, title, actor, o = {}) => {
      const p = D.people[actor];
      const el = $(`<div class="stephead"><div class="k">Step ${n}${o.kicker ? " · " + o.kicker : ""}</div><div class="t">${title}</div>
        ${o.noWho ? "" : `<div class="w"><div class="av${actor === "desk" ? " bot" : ""}" style="width:52px;height:52px;color:${p.color};background:${p.color}22;border-width:2.5px">
        <span style="font-size:${p.ini.length > 2 ? 15 : 20}px">${p.ini}</span></div><span>${o.who || p.name}</span></div>`}</div>`,
        { x: o.x ?? 64, y: o.y ?? 168, center: false, z: 10 });
      const t = o.t ?? T.b(0, 0.1);
      tl.fromTo(el.children, { autoAlpha: 0, x: -30 }, { autoAlpha: 1, x: 0, duration: 0.55, stagger: 0.09, ease: "power3.out", immediateRender: true }, t);
      if (o.out !== undefined) S.out(el, o.out);
      return el;
    };

    // ------------------------------------------------------------------ item chips, shops, tags
    k.item = (ref) => D.items.find((x) => x.ref === ref);
    k.chip = (ref, o = {}) => {
      const it = k.item(ref);
      const el = $(`<div class="chip" style="width:${o.w || 470}px">
        <div class="ic">${ICON(it.icon)}</div>
        <div class="tx"><div class="nm">${o.name || it.short || it.name}</div><div class="qt">${it.qty}</div></div>
        <div class="ref"${o.ref ? "" : ' style="opacity:0"'}>${it.ref}</div></div>`, o);
      return el;
    };
    k.shop = (name, o = {}) => $(`<div class="shop"${o.w ? ` style="width:${o.w}px"` : ""}><div class="ic icon">${ICON("shop")}</div><div class="nm">${name}</div></div>`, o);
    k.tag = (html, o = {}) => $(`<div class="tag" style="background:${o.bg || "rgba(37,211,102,.16)"};color:${o.color || "var(--desk)"}">${o.icon ? `<span class="icon" style="width:26px;height:26px">${ICON(o.icon, { sw: 3 })}</span>` : ""}${html}</div>`, o);
    k.text = (html, o = {}) => $(`<div class="${o.cls || "body"}"${o.style ? ` style="${o.style}"` : ""}>${html}</div>`, o);
    k.icon = (name, o = {}) => $(`<div class="icon" style="width:${o.size || 64}px;height:${o.size || 64}px;color:${o.color || "var(--ink)"}">${ICON(name, { sw: o.sw })}</div>`, o);

    // ------------------------------------------------------------------ the "Recorded" toast, bottom centre
    k.recorded = (t, text, o = {}) => {
      const el = $(`<div class="rec"><div class="bk icon">${ICON("ledger", { sw: 2.8 })}</div><div class="k">RECORDED</div><div class="v">${text}</div></div>`,
        { x: o.x ?? 960, y: o.y ?? 1000, z: 40, hidden: true });
      tl.fromTo(el, { autoAlpha: 0, y: 40 }, { autoAlpha: 1, y: 0, duration: 0.5, ease: "back.out(1.6)", immediateRender: false }, t);
      S.sfx(t + 0.08, "rec");
      if (o.hold !== Infinity) tl.to(el, { autoAlpha: 0, y: 30, duration: 0.35, ease: "power2.in" }, t + (o.hold || 3.4));
      return el;
    };

    // ------------------------------------------------------------------ appear / leave helpers
    // entrances keep the element's own scale (a phone set at 0.78 arrives at 0.78)
    const sc = (el) => Number(gsap.getProperty(el, "scaleX")) || 1;
    k.in = (el, t, o = {}) => { const s0 = sc(el); return tl.fromTo(el, { autoAlpha: 0, y: o.dy ?? 24, x: o.dx ?? 0, scale: s0 * (o.s ?? 0.97) },
      { autoAlpha: 1, y: 0, x: 0, scale: s0, duration: o.dur ?? 0.5, ease: o.ease || "power3.out", immediateRender: true }, t); };
    k.pop = (el, t, o = {}) => { const s0 = sc(el); return tl.fromTo(el, { autoAlpha: 0, scale: s0 * (o.from ?? 0.6) },
      { autoAlpha: 1, scale: s0, duration: o.dur ?? 0.45, ease: o.ease || "back.out(1.8)", immediateRender: true }, t); };
    k.out = (el, t, o = {}) => tl.to(el, { autoAlpha: 0, y: o.dy ?? -16, duration: o.dur ?? 0.35, ease: "power2.in" }, t - (o.dur ?? 0.35));
    k.move = (el, t, to, o = {}) => tl.to(el, Object.assign({ duration: o.dur ?? 0.8, ease: o.ease || "power3.inOut" }, to), t);
    // a soft glow ring that pulses around an element (to point at it while the narrator names it)
    k.flash = (el, t, o = {}) => {
      const c = o.color || "#25D366";
      tl.fromTo(el, { boxShadow: `0 0 0 0px ${c}00` }, { boxShadow: `0 0 0 6px ${c}`, duration: 0.25, yoyo: true, repeat: o.repeat ?? 3, ease: "power1.inOut", immediateRender: false }, t);
    };

    // ------------------------------------------------------------------ arrows drawn on (SVG over the stage)
    k.svgLayer = (z = 5) => {
      const el = $(`<svg width="1920" height="1080" viewBox="0 0 1920 1080" style="pointer-events:none"></svg>`, { x: 0, y: 0, center: false, z });
      return el;
    };
    k.arrow = (layer, d, t, o = {}) => {
      const c = o.color || "#BCCBDB";
      const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
      g.innerHTML = `<path d="${d}" fill="none" stroke="${c}" stroke-width="${o.w || 4}" stroke-linecap="round" ${o.dash ? `stroke-dasharray="${o.dash}"` : ""}/>`;
      layer.appendChild(g);
      const path = g.querySelector("path");
      const L = path.getTotalLength();
      const end = path.getPointAtLength(L), pre = path.getPointAtLength(Math.max(0, L - 12));
      const ang = Math.atan2(end.y - pre.y, end.x - pre.x) * 180 / Math.PI;
      const head = document.createElementNS("http://www.w3.org/2000/svg", "path");
      head.setAttribute("d", "M -18 -11 L 2 0 L -18 11");
      head.setAttribute("fill", "none"); head.setAttribute("stroke", c); head.setAttribute("stroke-width", o.w || 4);
      head.setAttribute("stroke-linecap", "round"); head.setAttribute("stroke-linejoin", "round");
      head.setAttribute("transform", `translate(${end.x},${end.y}) rotate(${ang})`);
      g.appendChild(head);
      if (!o.dash) {
        path.style.strokeDasharray = `${L} ${L + 2}`;
        tl.fromTo(path, { strokeDashoffset: L + 1 }, { strokeDashoffset: 0, duration: o.dur ?? 0.7, ease: "power2.inOut", immediateRender: true }, t);
      } else tl.fromTo(path, { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.4, immediateRender: true }, t);
      tl.fromTo(head, { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.15, immediateRender: true }, t + (o.dur ?? 0.7) - 0.1);
      return g;
    };

    // ------------------------------------------------------------------ a token that travels along a path (a message, a ship)
    k.along = (el, d, t0, dur, o = {}) => {
      const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
      p.setAttribute("d", d);
      const L = p.getTotalLength();
      const e = ease(o.ease || "power2.inOut");
      onFrame((t) => {
        const u = e(S.clamp((t - t0) / dur));
        const q = p.getPointAtLength(L * u);
        gsap.set(el, { left: q.x, top: q.y });
        if (o.rotate) {
          const q2 = p.getPointAtLength(Math.min(L, L * u + 2));
          gsap.set(el, { rotation: Math.atan2(q2.y - q.y, q2.x - q.x) * 180 / Math.PI });
        }
      });
    };

    // ------------------------------------------------------------------ the phone (WhatsApp-like, light)
    // k.phone({x, y, scale, title, sub, av:'group'|'desk'|personKey, clock}) -> {el, add(t, msg), tap(t, row, i), scrollTo}
    // Messages are added in time order. Each is laid out once (fonts are loaded first), so the chat scrolls as WhatsApp
    // does: the newest message sits on the input bar, older ones go up and out of the top.
    k.phone = (o = {}) => {
      let avStyle, avInner;
      if (o.av === "group") { avStyle = "background:#8D6E63;color:#fff"; avInner = `<span class="icon" style="width:34px;height:34px">${ICON("group", { sw: 3 })}</span>`; }
      else if (o.av === "desk" || !o.av) { avStyle = "background:#25D366;color:#06281D"; avInner = `<span class="icon" style="width:36px;height:36px">${ICON("bot", { sw: 3 })}</span>`; }
      else { const p = D.people[o.av]; avStyle = `background:${p.color};color:#0A1524`; avInner = `<span style="font:800 ${p.ini.length > 2 ? 18 : 24}px var(--f-head)">${p.ini}</span>`; }
      const el = $(`<div class="phone"><div class="scr">
        <div class="sb"><span>${o.clock || "10:42"}</span><span style="letter-spacing:2px">▲ ▮</span></div>
        <div class="hd"><span style="font-size:30px;margin-right:-6px">←</span><div class="av" style="${avStyle}">${avInner}</div>
          <div style="min-width:0"><b>${o.title || "Purchase Desk"}</b><small>${o.sub || ""}</small></div></div>
        <div class="chat"><div class="stack"></div></div>
        <div class="cmp"><div class="in">${o.placeholder || "Message"}</div><div class="mic">${ICON("mic", { sw: 3 })}</div></div>
      </div></div>`, { x: o.x ?? 960, y: o.y ?? 560, z: o.z ?? 5 });
      if (o.scale) gsap.set(el, { scale: o.scale });
      const stack = el.querySelector(".stack"), chat = el.querySelector(".chat");
      const VIEW = 960 - 32 - 136 - 96;          // chat height inside the screen
      const marks = [];                          // [t, scroll target]
      const ph = { el, stack };
      ph.add = (t, m) => {
        const row = document.createElement("div");
        if (m.sys) { row.className = "sysmsg"; row.textContent = m.sys; }
        else {
          row.className = `row ${m.dir || "in"}`;
          let inner = "";
          if (m.sender) inner += `<div class="snd" style="color:${m.scol || "#1FA855"}">${esc(m.sender)}</div>`;
          if (m.fwd) inner += `<div class="fwd">↪ Forwarded</div>`;
          if (m.doc) inner += `<div class="doc"><div class="pdf">PDF</div><div><b>${esc(m.doc.name)}</b><small>${esc(m.doc.meta || "1 page · PDF")}</small></div></div>`;
          if (m.voice) {
            const bars = Array.from({ length: 30 }, (_, i) => 8 + Math.round(26 * Math.abs(Math.sin(i * 1.7 + (m.voice.seed || 1)) * Math.cos(i * 0.6))));
            inner += `<div class="voice"><div class="pl icon"><svg viewBox="0 0 24 24" fill="currentColor"><path d="M7 4.5 L19 12 L7 19.5 Z"/></svg></div><div class="wv">${bars.map((h) => `<i style="height:${h}px"></i>`).join("")}</div></div>
              <div class="vd">${esc(m.voice.dur || "0:12")}</div>`;
          }
          if (m.photo) inner += m.photo;
          if (m.text) inner += `<span class="tx">${waFmt(m.text)}</span>`;
          inner += `<span class="mt">${m.time || ""}${m.dir === "out" ? '<span class="tk">✓✓</span>' : ""}</span>`;
          if (m.btns) inner += `<div class="btns">${m.btns.map((b) => `<div>${esc(b)}</div>`).join("")}</div>`;
          row.innerHTML = `<div class="bub"${m.w ? ` style="width:${m.w}px"` : ""}>${inner}</div>`;
        }
        stack.appendChild(row);
        const bottom = row.offsetTop + row.offsetHeight + 14;
        // t <= 0: already in the chat when the scene opens (no entrance)
        marks.push([Math.max(0, t), Math.min(0, VIEW - bottom)]);
        if (t > 0) tl.fromTo(row, { autoAlpha: 0, y: 18, scale: 0.97 }, { autoAlpha: 1, y: 0, scale: 1, duration: 0.38, ease: "power2.out", immediateRender: true }, t);
        if (t > 0 && !m.sys && !m.quiet) S.sfx(t, m.dir === "out" ? "send" : "msg", { gain: 0.8 });
        if (m.voice && m.voice.play) {      // the waveform fills while the note plays
          const bars = [...row.querySelectorAll(".wv i")];
          const [p0, p1] = m.voice.play;
          onFrame((tt) => { const u = S.clamp((tt - p0) / (p1 - p0)); bars.forEach((b, i) => b.classList.toggle("p", i / bars.length < u)); });
        }
        return row;
      };
      // scroll so that `row` (already added) sits at the bottom of the chat, or with its top at `top` px
      ph.scrollTo = (t, row, o2 = {}) => {
        const y = o2.top !== undefined ? -(row.offsetTop - o2.top) : Math.min(0, VIEW - (row.offsetTop + row.offsetHeight + 14));
        marks.push([t, y]);
      };
      onFrame((t) => {
        let y = 0, prev = 0;
        for (const [tm, target] of marks) {
          if (t < tm) break;
          const u = tm <= 0 ? 1 : ease("power3.out")(S.clamp((t - tm) / 0.5));
          y = prev + (target - prev) * u;
          prev = target;
        }
        stack.style.transform = `translateY(${y}px)`;
      });
      // a finger tap on button i of a message row (the button turns green and stays)
      ph.tap = (t, row, i = 0) => {
        const b = row.querySelectorAll(".btns div")[i];
        const dot = document.createElement("div");
        dot.className = "tapdot";
        Object.assign(dot.style, { position: "absolute", left: "50%", top: "50%", marginLeft: "-32px", marginTop: "-32px" });
        b.appendChild(dot);
        tl.fromTo(dot, { autoAlpha: 0, scale: 1.6 }, { autoAlpha: 1, scale: 0.8, duration: 0.25, ease: "power2.out", immediateRender: true }, t - 0.25);
        tl.to(dot, { autoAlpha: 0, scale: 1.3, duration: 0.3 }, t + 0.05);
        tl.to(b, { backgroundColor: "#D9FDD3", duration: 0.2 }, t);
        S.sfx(t, "tap");
        return b;
      };
      // type into the composer, letter by letter, then clear it when the message is sent
      ph.type = (t0, t1, text) => {
        const box = el.querySelector(".cmp .in");
        const ph0 = box.textContent;
        onFrame((t) => {
          if (t < t0 || t >= t1) { box.textContent = ph0; box.style.color = "#8696A0"; return; }
          const n = Math.round(text.length * S.clamp((t - t0) / Math.max(0.3, (t1 - t0) * 0.85)));
          box.textContent = text.slice(0, n) || "​";
          box.style.color = "#111B21";
        });
      };
      return ph;
    };

    // ------------------------------------------------------------------ paper documents (as the bot prints them)
    const qr = (seed, size = 104) => {
      let h = 0; for (const c of seed) h = Math.imul(h ^ c.charCodeAt(0), 2654435761) >>> 0;
      const n = 21, rnd = S.rng(h), cells = [];
      const finder = (x, y) => (x < 7 && y < 7) || (x >= n - 7 && y < 7) || (x < 7 && y >= n - 7);
      for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
        if (finder(x, y)) {
          const fx = x >= n - 7 ? x - (n - 7) : x, fy = y >= n - 7 ? y - (n - 7) : y;
          const ring = Math.max(Math.abs(fx - 3), Math.abs(fy - 3));
          if (ring !== 2) cells.push(`<rect x="${x}" y="${y}" width="1" height="1"/>`);
        } else if (rnd() < 0.48) cells.push(`<rect x="${x}" y="${y}" width="1" height="1"/>`);
      }
      return `<svg class="qr" viewBox="-1 -1 23 23" style="width:${size}px;height:${size}px;background:#fff" fill="#1B2633">${cells.join("")}</svg>`;
    };
    k.qr = qr;
    const head = (title, right) => `<div class="ph"><div class="co"><b>${D.company}</b><small>${D.addr}</small></div>
      <div class="dt"><b>${title}</b>${right.map((r) => `<span>${r}</span>`).join("<br>")}</div></div>`;
    const sigBlock = (code, seed) => `<div class="sig"><div><div class="lb">APPROVED AND DIGITALLY SIGNED BY</div>
      <div class="nm">${D.approver}</div><div style="font-size:17px">Approved on WhatsApp · 5 Dec 2026, 11:20 AM · Reply: “haan”</div>
      <div class="cd">Verification code ${code}</div></div>
      <div style="display:flex;gap:16px;align-items:center"><div class="stamp"><div><small>APPROVED</small>MCC<small>KEC</small></div></div>${qr(seed)}</div></div>`;
    k.sigBlock = sigBlock;
    k.paper = (kind, o = {}) => {
      let html = "";
      if (kind === "slip") {
        const approved = o.approved;
        const rows = D.items.map((it, i) => `<tr><td>${i + 1}</td><td>${it.name} <span style="color:#66717F">(${it.ref})</span></td>
          <td class="n">${it.qty}</td><td>${it.shop}</td><td class="n">${it.last ? "₹" + inr(it.last) : "quoted ₹" + inr(it.quoted)}</td></tr>`).join("");
        html = `${head("PURCHASE SLIP", [D.slip + " · v1", "Prepared by Abbas"])}
          <div class="banner" style="background:${approved ? "#15803D" : "#B45309"}">${approved ? "APPROVED — 5 OF 5 ITEMS" : "AWAITING APPROVAL — NOT VALID FOR PURCHASE"}</div>
          <div class="sec">CAR NICOBAR · ${D.req}</div>
          <table><thead><tr><th>#</th><th>Item</th><th class="n">Qty</th><th>Shop</th><th class="n">Last rate</th></tr></thead><tbody>${rows}</tbody></table>
          <div style="margin-top:12px;font-weight:700">Est. value: ₹${inr(D.total)} <span style="font-weight:400;color:#66717F;font-size:18px">(last rates paid; actual prices come from the shop bills)</span></div>
          ${approved ? `<div class="sigwrap">${sigBlock("7Q4K-2M9P", "PS-0001")}</div>` : `<div class="sig" style="border-color:#B45309"><div><b>Awaiting approval.</b> Sent to Chadda Sahab on WhatsApp.</div></div>`}`;
      } else if (kind === "indent") {
        const shop = o.shop, its = D.items.filter((x) => x.shop === shop), no = o.no;
        html = `${head("PURCHASE INDENT", [no, "Valid 7 days"])}
          <div class="banner" style="background:#15803D">APPROVED PURCHASE ORDER — SUPPLY ON CREDIT</div>
          <div style="font:700 15px var(--f-body);color:#66717F;letter-spacing:.06em">TO</div>
          <div style="font:800 34px var(--f-head);margin-bottom:6px">${shop}</div>
          <div style="font-size:19px;margin-bottom:10px">Please supply the items below to our representative <b>Abbas</b> on credit, against this indent. Write <b>${no}</b> on your bill.</div>
          <table><thead><tr><th>#</th><th>Item</th><th class="n">Qty</th><th>For site</th></tr></thead><tbody>
          ${its.map((it, i) => `<tr><td>${i + 1}</td><td>${it.name}</td><td class="n">${it.qty}</td><td>Car Nicobar</td></tr>`).join("")}</tbody></table>
          <div class="note"><b>Supply only these items and quantities.</b> No prices: the shop bills at its rate, and the bill is checked against this indent. Scan the QR code to check the indent is genuine.</div>
          ${sigBlock(o.code || "7Q4K-2M9P", no)}`;
      } else if (kind === "delivery") {
        html = `${head("DELIVERY SLIP", [D.dsp, "7 Dec 2026"])}
          <div style="font:700 15px var(--f-body);color:#66717F;letter-spacing:.06em">TO SITE</div>
          <div style="font:800 34px var(--f-head)">Car Nicobar · Chandramohan</div>
          <div style="font-size:20px;margin:6px 0 10px"><b>Sent by:</b> ${D.ship} &nbsp; · &nbsp; <b>Dispatched by:</b> Abbas</div>
          <table><thead><tr><th>#</th><th>Ref</th><th>Item</th><th class="n">Qty</th><th>Shop</th><th class="n">Received</th></tr></thead><tbody>
          ${D.items.map((it, i) => `<tr><td>${i + 1}</td><td>${it.ref}</td><td>${it.name}</td><td class="n">${it.qty}</td><td>${it.shop}</td><td class="n rcv">____</td></tr>`).join("")}</tbody></table>
          <div class="note">On arrival the site confirms on WhatsApp: All received, or Short/damaged with what actually came.</div>`;
      } else if (kind === "bill") {
        // a shop's own bill (its letterhead, its rates)
        const lines = o.lines;
        const sub = lines.reduce((a, l) => a + l[1] * l[2], 0);
        html = `<div style="display:flex;justify-content:space-between;border-bottom:2px solid #7A2E1F;padding-bottom:10px;margin-bottom:12px">
          <div><div style="font:800 34px var(--f-head);color:#7A2E1F">${o.shop.toUpperCase()}</div><div style="font-size:17px;color:#66717F">Building materials · Port Blair</div></div>
          <div style="text-align:right;font-size:19px"><b>TAX INVOICE</b><br>No. ${o.no}<br>6 Dec 2026</div></div>
          <div style="font-size:19px;margin-bottom:8px">To: Kailash Engineering Company · Ref: <b>${o.indent}</b></div>
          <table><thead><tr><th>#</th><th>Item</th><th class="n">Qty</th><th class="n">Rate</th><th class="n">Amount</th></tr></thead><tbody>
          ${lines.map((l, i) => `<tr><td>${i + 1}</td><td>${l[0]}</td><td class="n">${l[1]} ${l[3]}</td><td class="n">${inr(l[2])}</td><td class="n">${inr(l[1] * l[2])}</td></tr>`).join("")}</tbody></table>
          <div style="text-align:right;margin-top:10px;font:700 24px var(--f-body)">Total ₹${inr(o.total ?? sub)}</div>`;
      }
      const el = $(`<div class="paper"${o.w ? ` style="width:${o.w}px"` : ""}>${html}</div>`, o);
      if (o.scale) gsap.set(el, { scale: o.scale });
      return el;
    };

    return k;
  };
})();
