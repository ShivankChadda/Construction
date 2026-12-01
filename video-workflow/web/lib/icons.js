/* One family of line icons, 48 x 48, stroke = currentColor, 2.6 px, round joins. No clip art: every icon is a few
   strokes in the same weight, so they read as one system with the type. ICON(name, {fill}) returns an SVG string. */
(function () {
  const P = {
    // TMT bars: a tied bundle of ribbed rods
    steel: `<g stroke-width="2.6"><line x1="6" y1="16" x2="42" y2="16"/><line x1="6" y1="22" x2="42" y2="22"/>
      <line x1="6" y1="28" x2="42" y2="28"/><line x1="6" y1="34" x2="42" y2="34"/>
      <path d="M14 12 v26 M34 12 v26" stroke-width="3.2"/>
      <path d="M9 16 l2 -2 M17 16 l2 -2 M25 16 l2 -2 M37 16 l2 -2 M9 34 l2 -2 M21 34 l2 -2 M29 34 l2 -2 M39 34 l2 -2" stroke-width="1.6"/></g>`,
    cement: `<path d="M12 10 h24 l3 6 v20 l-3 6 h-24 l-3 -6 v-20 z"/><path d="M9 16 h30 M9 36 h30"/>
      <path d="M17 22 h14 M17 27 h10" stroke-width="2.2"/>`,
    stone: `<path d="M5 40 h38"/><path d="M8 40 l5 -9 l7 -2 l4 -7 l8 1 l5 8 l4 9"/>
      <path d="M15 31 l3 3 M25 22 l-1 6 l5 3 M33 29 l-4 4" stroke-width="2"/>`,
    door: `<rect x="12" y="6" width="24" height="36" rx="1.5"/><path d="M8 42 h32"/><circle cx="30" cy="25" r="1.8" fill="currentColor"/>
      <rect x="16" y="11" width="16" height="10" rx="1" stroke-width="2"/><rect x="16" y="28" width="16" height="9" rx="1" stroke-width="2"/>`,
    sheet: `<path d="M8 33 l16 7 l16 -7 l-16 -7 z"/><path d="M8 27 l16 7 l16 -7"/><path d="M8 21 l16 7 l16 -7 l-16 -7 z"/>
      <path d="M8 21 v12 M40 21 v12" stroke-width="2"/>`,
    shop: `<path d="M7 18 l3 -9 h28 l3 9"/><path d="M7 18 q4 5 8.5 0 q4.25 5 8.5 0 q4.25 5 8.5 0 q4.5 5 8.5 0"/>
      <path d="M10 21 v19 h28 v-19"/><path d="M19 40 v-11 h10 v11"/>`,
    ship: `<path d="M6 30 h36 l-5 9 h-26 z"/><path d="M12 30 v-8 h16 v8"/><path d="M28 30 v-13 h7 v13"/><path d="M16 22 v-5 h5 v5"/>
      <path d="M4 43 q3 -2 6 0 t6 0 t6 0 t6 0 t6 0 t6 0" stroke-width="2"/>`,
    phone: `<rect x="14" y="5" width="20" height="38" rx="4"/><path d="M21 9 h6"/><circle cx="24" cy="37" r="1.5" fill="currentColor"/>`,
    call: `<path d="M14 7 l6 1 l2 8 l-4 3 q3 7 10 10 l3 -4 l8 2 l1 6 q-2 6 -8 5 q-16 -3 -24 -20 q-1 -7 6 -11 z"/>`,
    printer: `<rect x="13" y="6" width="22" height="11" rx="1"/><rect x="6" y="17" width="36" height="16" rx="3"/>
      <rect x="13" y="27" width="22" height="15" rx="1" fill="var(--paper, #fff)"/><path d="M17 33 h14 M17 37 h10" stroke-width="2"/>
      <circle cx="36" cy="22" r="1.6" fill="currentColor"/>`,
    doc: `<path d="M12 5 h17 l9 9 v29 h-26 z"/><path d="M29 5 v9 h9"/><path d="M17 22 h14 M17 28 h14 M17 34 h9" stroke-width="2.2"/>`,
    check: `<path d="M9 25 l9 9 l21 -21" stroke-width="4"/>`,
    cross: `<path d="M12 12 l24 24 M36 12 l-24 24" stroke-width="4"/>`,
    warn: `<path d="M24 6 l20 35 h-40 z"/><path d="M24 19 v10" stroke-width="3.4"/><circle cx="24" cy="35" r="2" fill="currentColor"/>`,
    clock: `<circle cx="24" cy="24" r="18"/><path d="M24 13 v12 l8 5"/>`,
    qr: `<rect x="6" y="6" width="13" height="13" rx="1"/><rect x="29" y="6" width="13" height="13" rx="1"/>
      <rect x="6" y="29" width="13" height="13" rx="1"/><path d="M29 29 h5 v5 M38 29 h4 M29 38 v4 h4 M38 36 v6 h4 v-4" stroke-width="2.4"/>`,
    lock: `<rect x="10" y="21" width="28" height="21" rx="3"/><path d="M16 21 v-6 a8 8 0 0 1 16 0 v6"/><path d="M24 29 v6" stroke-width="3"/>`,
    bot: `<path d="M8 10 h32 a3 3 0 0 1 3 3 v19 a3 3 0 0 1 -3 3 h-19 l-9 8 v-8 h-4 a3 3 0 0 1 -3 -3 v-19 a3 3 0 0 1 3 -3 z"/>
      <path d="M14 18 h20 M14 24 h20 M14 30 h11" stroke-width="2.4"/>`,
    ledger: `<path d="M10 6 h26 a3 3 0 0 1 3 3 v33 h-26 a3 3 0 0 1 -3 -3 z"/><path d="M10 37 a3 3 0 0 1 3 -3 h26"/>
      <path d="M17 14 h15 M17 20 h15 M17 26 h10" stroke-width="2.2"/>`,
    group: `<circle cx="17" cy="17" r="6"/><circle cx="33" cy="17" r="6"/><path d="M5 40 q0 -12 12 -12 q12 0 12 12"/>
      <path d="M27 29 q2 -1 6 -1 q12 0 12 12"/>`,
    forward: `<path d="M27 10 l14 13 l-14 13 v-8 q-15 0 -21 10 q2 -18 21 -19 z"/>`,
    mic: `<rect x="17" y="5" width="14" height="24" rx="7"/><path d="M10 23 a14 14 0 0 0 28 0 M24 37 v6 M17 43 h14"/>`,
    camera: `<path d="M6 16 h8 l3 -5 h14 l3 5 h8 v24 h-36 z"/><circle cx="24" cy="27" r="7"/>`,
    truck: `<path d="M4 12 h24 v20 h-24 z"/><path d="M28 18 h9 l7 8 v6 h-16"/><circle cx="12" cy="35" r="4"/><circle cx="35" cy="35" r="4"/>`,
    box: `<path d="M24 5 l18 9 v20 l-18 9 l-18 -9 v-20 z"/><path d="M6 14 l18 9 l18 -9 M24 23 v20"/>`,
    rupee: `<path d="M14 9 h22 M14 17 h22 M14 9 h6 a8 8 0 0 1 0 16 h-6 l16 15"/>`,
    stamp: `<path d="M18 6 h12 v10 q0 4 4 6 v6 h-20 v-6 q4 -2 4 -6 z"/><path d="M8 33 h32 v6 h-32 z"/><path d="M12 43 h24"/>`,
    scan: `<path d="M6 16 v-10 h10 M32 6 h10 v10 M42 32 v10 h-10 M16 42 h-10 v-10"/><path d="M12 24 h24" stroke-width="3"/>`,
    handshake: `<path d="M4 20 l8 -6 l8 3 l8 -3 l6 3 l10 -3"/><path d="M12 14 l-8 16 l6 4 M44 14 l-6 18"/>
      <path d="M14 30 l6 6 q2 2 4 0 l2 -2 q2 2 4 0 l2 -2 q2 1 3 -1 l-11 -11 l-6 3"/>`,
    pin: `<path d="M24 43 q-14 -15 -14 -24 a14 14 0 0 1 28 0 q0 9 -14 24 z"/><circle cx="24" cy="19" r="5"/>`,
    eye: `<path d="M4 24 q10 -14 20 -14 q10 0 20 14 q-10 14 -20 14 q-10 0 -20 -14 z"/><circle cx="24" cy="24" r="6"/>`,
    db: `<ellipse cx="24" cy="11" rx="15" ry="5"/><path d="M9 11 v26 q0 5 15 5 q15 0 15 -5 v-26"/><path d="M9 24 q0 5 15 5 q15 0 15 -5"/>`,
    send: `<path d="M5 24 l38 -17 l-12 36 l-8 -14 z"/><path d="M23 29 l20 -22"/>`,
    pen: `<path d="M8 40 l4 -12 l22 -22 l8 8 l-22 22 z"/><path d="M28 12 l8 8"/>`,
    note: `<path d="M10 8 h28 v24 l-10 10 h-18 z"/><path d="M28 42 v-10 h10"/><path d="M16 17 h16 M16 24 h12" stroke-width="2.2"/>`,
    sun: `<circle cx="24" cy="24" r="8"/><path d="M24 5 v5 M24 38 v5 M5 24 h5 M38 24 h5 M10.5 10.5 l3.5 3.5 M34 34 l3.5 3.5 M10.5 37.5 l3.5 -3.5 M34 14 l3.5 -3.5"/>`,
    hand: `<path d="M18 26 v-15 a3 3 0 0 1 6 0 v12 M24 21 v-3 a3 3 0 0 1 6 0 v5 M30 21 a3 3 0 0 1 6 0 v8 q0 13 -12 14 q-8 0 -12 -8 l-5 -9 a3 3 0 0 1 5 -3 l4 5"/>`,
  };
  window.ICON = (name, o = {}) => {
    const body = P[name];
    if (!body) throw new Error(`no icon ${name}`);
    const sw = o.sw ?? 2.6;
    return `<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"${o.style ? ` style="${o.style}"` : ""}>${body}</svg>`;
  };
  window.ICON_NAMES = Object.keys(P);
})();
