/* Scene runtime (youtube repo film 07's, without its drawn cast): one paused GSAP timeline per scene.
 *
 * A scene file calls scene(S => { ... }) and builds everything on ONE paused GSAP timeline
 * (S.tl), at absolute times taken from the narration (build/timing.json, written by
 * src/timeline.py). The renderer seeks the timeline frame by frame, so every frame is a pure
 * function of t (L15) and lands where the narrator says it should.
 *
 *   T.b(k, off)   start of beat k (a line id such as 'itc4', or its index in the scene)
 *   T.e(k, off)   end of beat k
 *   T.w(k, phrase, off)   when `phrase` starts inside beat k: the manifest gives each
 *                 sentence's start and end; inside a sentence the time is proportional to
 *                 the letters actually spoken (about 0.2 s accuracy)
 */
(function () {
  const TIMING = window.__SCENE || { id: "preview", duration: 8, beats: [] };
  const stage = document.getElementById("stage");
  const tl = gsap.timeline({ paused: true });
  const cues = [];
  const frameFns = [];

  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const lerp = (a, b, p) => a + (b - a) * p;
  const easeFn = (e) => (typeof e === "function" ? e : gsap.parseEase(e || "power2.inOut"));

  function mulberry32(seed) {
    let a = seed >>> 0;
    return function () {
      a |= 0; a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  const beat = (k) => {
    const b = typeof k === "number" ? TIMING.beats[k] : TIMING.beats.find((x) => x.id === k);
    if (!b) throw new Error(`no beat ${k} in ${TIMING.id}`);
    return b;
  };
  const spoken = (s) => s.replace(/[\s,.।?!:;'"()\-]/g, "").length;
  const T = Object.assign({}, TIMING, {
    b: (k, off = 0) => beat(k).start + off,
    e: (k, off = 0) => beat(k).end + off,
    w: (k, phrase, off = 0) => {
      const b = beat(k);
      const idx = b.text.indexOf(phrase);
      if (idx < 0) throw new Error(`'${phrase}' not in ${b.id}`);
      let pos = 0;
      for (const [t0, t1, sent] of b.sents) {
        const j = b.text.indexOf(sent, pos);
        if (j <= idx && idx < j + sent.length + 1) {
          const frac = spoken(sent.slice(0, idx - j)) / Math.max(1, spoken(sent));
          return b.start + t0 + (t1 - t0) * frac + off;
        }
        pos = j + sent.length;
      }
      throw new Error(`'${phrase}' not placed in ${b.id}`);
    },
  });

  /** Make an element from HTML and put it on the stage (centred on x, y unless center:false). */
  function $(html, o = {}) {
    const tpl = document.createElement("template");
    tpl.innerHTML = html.trim();
    const el = tpl.content.firstElementChild;
    el.classList.add("abs");
    (o.parent || stage).appendChild(el);
    if (o.x !== undefined) el.style.left = o.x + "px";
    if (o.y !== undefined) el.style.top = o.y + "px";
    if (o.w !== undefined) el.style.width = o.w + "px";
    if (o.h !== undefined) el.style.height = o.h + "px";
    el.style.zIndex = o.z ?? 1;
    if (o.center !== false) gsap.set(el, { xPercent: -50, yPercent: -50 });
    if (o.hidden) gsap.set(el, { autoAlpha: 0 });
    if (o.style && typeof o.style === "object") Object.assign(el.style, o.style);   // a string style is the caller's own markup
    // placed on the stage means absolutely positioned, whatever the inline style says (an inline
    // position:relative, used to anchor a child label, would drop it back into page flow)
    el.style.position = "absolute";
    return el;
  }

  /** A full-frame container (not centred): a "camera" to push in or pan a whole layout. */
  function group(o = {}) {
    return $(`<div></div>`, Object.assign({ x: 0, y: 0, w: 1920, h: 1080, center: false }, o));
  }

  /** A slow push-in over the whole scene, so the picture is never still (L14). */
  function drift(g, from = 1, to = 1.035, origin = "50% 50%") {
    tl.fromTo(g, { scale: from }, { scale: to, duration: TIMING.duration, ease: "none", transformOrigin: origin }, 0);
  }

  /** Chapter pill, top-left. Present from the first frame (L17). */
  function pill(label, o = {}) {
    const el = $(`<div class="pill">${o.num ? `<span class="num" style="color:var(--gov)">${o.num}</span>` : ""}<span>${label}</span></div>`,
      { x: 64, y: 52, center: false, z: 20 });
    const t0 = o.t ?? 0;
    // at the start of a scene the pill is already there (L17); later it slides in
    if (o.enter !== false) tl.from(el, t0 <= 0.05 ? { x: -24, duration: 0.45, ease: "power3.out" }
                                                   : { x: -24, autoAlpha: 0, duration: 0.45, ease: "power3.out" }, t0);
    return el;
  }

  /** Small grey note at the bottom left (simplifications, the AI voice, "information, not advice"). */
  function note(text, t0, t1, o = {}) {
    const el = $(`<div class="note">${text}</div>`, { x: o.x ?? 64, y: o.y ?? 1022, center: false, z: 20, hidden: true });
    el.style.transform = "translateY(-100%)";
    tl.to(el, { autoAlpha: 1, duration: 0.4 }, t0);
    if (t1 !== undefined) tl.to(el, { autoAlpha: 0, duration: 0.4 }, t1 - 0.4);
    return el;
  }

  function sfx(t, name, o = {}) {
    cues.push({ t: +t.toFixed(3), name, gain: o.gain ?? 1, pan: o.pan ?? 0 });
  }

  function onFrame(fn) { frameFns.push(fn); }

  /** 0..1 progress of a window [t0, t0+dur] with easing, for use inside onFrame. */
  function prog(t, t0, dur, ease = "none") {
    return easeFn(ease)(clamp((t - t0) / dur));
  }

  /** Indian digit grouping: 123456 -> 1,23,456 */
  function inr(v) {
    const s = String(Math.round(v));
    if (s.length <= 3) return s;
    const last3 = s.slice(-3), rest = s.slice(0, -3);
    return rest.replace(/\B(?=(\d{2})+(?!\d))/g, ",") + "," + last3;
  }

  function count(el, from, to, t0, dur, fmt, ease = "power2.out") {
    const f = fmt || ((v) => inr(v));
    onFrame((t) => { el.textContent = f(lerp(from, to, prog(t, t0, dur, ease))); });
  }

  /** Draw SVG strokes on (paths, lines, polylines, circles, rects inside `root`) from t0 over dur. */
  function draw(root, t0, dur = 0.8, o = {}) {
    const els = root.matches && root.matches("path,line,polyline,polygon,circle,rect,ellipse")
      ? [root] : [...root.querySelectorAll(o.sel || "path,line,polyline,polygon,circle,rect,ellipse")];
    els.forEach((p, i) => {
      if (!p.getTotalLength) return;
      const L = p.getTotalLength();
      if (!L) return;
      p.style.strokeDasharray = `${L} ${L + 2}`;
      const fillOp = p.getAttribute("fill") && p.getAttribute("fill") !== "none" ? 1 : null;
      tl.fromTo(p, { strokeDashoffset: L + 1 }, { strokeDashoffset: 0, duration: dur, ease: o.ease || "power2.inOut", immediateRender: true },
        t0 + (o.stagger || 0) * i);
      if (fillOp && o.fill !== false) {
        tl.fromTo(p, { fillOpacity: 0 }, { fillOpacity: 1, duration: dur * 0.6, ease: "power1.out", immediateRender: true },
          t0 + (o.stagger || 0) * i + dur * 0.5);
      }
    });
  }

  /** Pop in: from slightly small and transparent. */
  function pop(el, t, o = {}) {
    if (t <= 0.05) {   // on screen from the first frame (L17)
      tl.fromTo(el, { scale: o.from ?? 0.8, autoAlpha: 1 }, { scale: 1, duration: o.dur ?? 0.45, ease: o.ease || "back.out(1.8)",
        immediateRender: true }, 0);
      return;
    }
    tl.fromTo(el, { scale: o.from ?? 0.8, autoAlpha: 0 }, { scale: 1, autoAlpha: 1, duration: o.dur ?? 0.45,
      ease: o.ease || "back.out(1.8)", immediateRender: true }, t);
  }
  function fadeIn(el, t, o = {}) {
    if (t <= 0.05) {
      // on screen from the first frame of the scene: settle into place, never fade up from nothing (L17)
      tl.fromTo(el, { y: o.dy ?? 16 }, { y: 0, duration: o.dur ?? 0.45, ease: "power2.out", immediateRender: true }, 0);
      return;
    }
    tl.fromTo(el, { autoAlpha: 0, y: o.dy ?? 16 }, { autoAlpha: 1, y: 0, duration: o.dur ?? 0.45, ease: "power2.out",
      immediateRender: true }, t);
  }
  /** Leave fully before the next thing arrives in the same place (L10): fade out ending at t. */
  function out(el, t, dur = 0.35) {
    tl.to(el, { autoAlpha: 0, duration: dur, ease: "power1.in" }, t - dur);
  }

  function canvas(o = {}) {
    const el = $(`<canvas width="${o.w || 1920}" height="${o.h || 1080}"></canvas>`,
      Object.assign({ x: 0, y: 0, center: false }, o));
    return { el, ctx: el.getContext("2d") };
  }

  const S = { T, tl, stage, gsap, $, group, drift, pill, note, sfx, onFrame, prog, count, inr, draw, pop, fadeIn, out,
              canvas, clamp, lerp, ease: easeFn, rng: mulberry32 };

  window.scene = (fn) => { window.__sceneFn = fn; };
  window.__seek = (t) => {
    tl.seek(t, false);
    for (const f of frameFns) f(t);
    // Resolve only after the browser has produced a frame with this state,
    // otherwise a screenshot can catch the previous frame's DOM.
    return new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  };

  /** Every visible piece of text on the stage now, as ink boxes, and the pairs that overlap (L10).
   *  Each element's own text is measured line by line; the vertical extent is the glyphs' ink (canvas
   *  measureText), not the font's line box, which for Baloo and Mukta is far taller than the letters.
   *  An element is never compared with its own ancestor or descendant (a highlighted word inside its sentence). */
  const inkCtx = document.createElement("canvas").getContext("2d");
  function inkBoxes() {
    const items = [];
    const walker = document.createTreeWalker(stage, NodeFilter.SHOW_TEXT);
    const byEl = new Map();
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      if (!n.textContent.trim()) continue;
      const el = n.parentElement;
      if (!byEl.has(el)) byEl.set(el, []);
      byEl.get(el).push(n);
    }
    for (const [el, nodes] of byEl) {
      let a = 1;
      for (let e = el; e && e !== document.body; e = e.parentElement) {
        const cs = getComputedStyle(e);
        if (cs.visibility === "hidden" || cs.display === "none") { a = 0; break; }
        a *= parseFloat(cs.opacity);
      }
      if (a < 0.06) continue;
      const cs = getComputedStyle(el);
      inkCtx.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (const n of nodes) {
        const m = inkCtx.measureText(n.textContent.trim());
        const fa = m.fontBoundingBoxAscent, fd = m.fontBoundingBoxDescent;
        const r = document.createRange();
        r.selectNodeContents(n);
        for (const q of r.getClientRects()) {
          if (q.width < 1 || q.height < 1) continue;
          const k = q.height / (fa + fd);               // on-screen scale of this line
          const base = q.top + fa * k;
          x0 = Math.min(x0, q.left); x1 = Math.max(x1, q.right);
          y0 = Math.min(y0, base - m.actualBoundingBoxAscent * k); y1 = Math.max(y1, base + m.actualBoundingBoxDescent * k);
        }
      }
      if (x1 <= x0 || x1 < 0 || y1 < 0 || x0 > 1920 || y0 > 1080) continue;
      items.push({ el, text: nodes.map((n) => n.textContent.trim()).join(" ").slice(0, 60), a: +a.toFixed(2),
                   fs: parseFloat(cs.fontSize), box: [x0, y0, x1, y1] });
    }
    return items;
  }
  window.__textcheck = (pad = 1) => {
    const items = inkBoxes();
    const pairs = [];
    for (let i = 0; i < items.length; i++) {
      for (let j = i + 1; j < items.length; j++) {
        const A = items[i], B = items[j];
        if (A.el.contains(B.el) || B.el.contains(A.el)) continue;
        const ix = Math.min(A.box[2], B.box[2]) - Math.max(A.box[0], B.box[0]);
        const iy = Math.min(A.box[3], B.box[3]) - Math.max(A.box[1], B.box[1]);
        if (ix > pad && iy > pad) pairs.push({ a: A.text, b: B.text, amin: Math.min(A.a, B.a) });
      }
    }
    return { pairs, small: items.filter((x) => x.fs < 30).map((x) => ({ text: x.text, fs: x.fs })) };
  };

  window.__build = async () => {
    try {
      await document.fonts.ready;
      // load every face the kit uses before building, so what the scene measures is the real type
      await Promise.all((window.__fontsToLoad || []).map((f) => document.fonts.load(f, "Aa₹ 1")));
      window.__sceneFn(S);
      await document.fonts.ready;
      window.__duration = TIMING.duration;
      window.__cues = cues;
      await window.__seek(0);
      window.__ready = true;
    } catch (e) {
      window.__error = String(e && e.stack || e);
    }
  };
  window.addEventListener("error", (e) => { window.__error = String(e.error && e.error.stack || e.message); });
})();
