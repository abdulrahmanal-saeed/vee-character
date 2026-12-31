/*
 * Vee's Wardrobe (دولاب Vee) — Claude Duet
 * ----------------------------------------
 * A real closet for Vee: hats on shelves, clothes on hangers, glasses in a
 * drawer, ear covers in cubbies, charms on hooks, and a mirror where Vee
 * stands wearing what you picked. Every item is a layer of rig/vee-rig.js.
 *
 * closetSVG(V, boxes, state, opts) draws the whole closet as one SVG string.
 *   V      the VeeRig module
 *   boxes  item bounding boxes in rig world units (wardrobe/item-boxes.js)
 *   state  { accent, worn: { head, face, ears, body, charm }, pose }
 *   opts   { id, doors: 'open' | false, mirror: true }
 * Works in the browser (window.VeeWardrobe) and in Node (require).
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.VeeWardrobe = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const W = 1600, H = 1150;

  // ------------------------------------------------------------ where each item lives
  // cell: x, y, w, h in closet pixels; align: 'bottom' (sits on a shelf) | 'top' (hangs)
  const SPOTS = [];
  const add = (id, x, y, w, h, align, place) => SPOTS.push({ id, x, y, w, h, align, place });
  // Section A — hat shelves (3 shelves) + ear cubbies
  const A = { x: 196, w: 384 };
  [['nightcap', 'partyhat', 'grad'], ['cap', 'beanie', 'flowercrown'], ['crown', 'headset', 'hoodie']].forEach((row, r) => {
    row.forEach((id, i) => { if (id) add(id, A.x + 8 + i * 124, 150 + r * 200, 120, 166, 'bottom', 'shelf'); });
  });
  add('earmuffs', A.x + 14, 770, 170, 230, 'center', 'cubby');
  add('headphones', A.x + 200, 770, 170, 230, 'center', 'cubby');
  // Section B — hanging rail + open drawer
  const B = { x: 598, w: 432 };
  ['scarf', 'bowtie', 'suit', 'cape'].forEach((id, i) => add(id, B.x + 2 + i * 107, 222, 108, 280, 'top', 'hanger'));
  ['glasses', 'sunglasses', 'visor'].forEach((id, i) => add(id, B.x + 26 + i * 128, 600, 124, 120, 'center', 'drawer'));
  // Section C — charms on hooks under the mirror
  const Cx = { x: 1048, w: 356 };
  ['lantern', 'umbrella', 'balloon'].forEach((id, i) => add(id, Cx.x + 14 + i * 112, 858, 106, 156, 'top', 'hook'));

  // ------------------------------------------------------------ how clothes look on a hanger
  // Worn, these wrap around Vee's round body; on a hanger they hang flat like real clothes.
  const HANG_ART = {
    scarf: {
      box: [0, 0, 200, 330],
      svg: () => `<path d="M30,8 Q100,40 170,8 L176,40 Q100,74 24,40 Z" fill="#D9534F"/>
        <path d="M34,40 L82,52 L74,300 L30,300 Z" fill="#D9534F"/><path d="M118,52 L168,40 L172,300 L128,300 Z" fill="#C64541"/>
        <path d="M36,90 L78,98 M34,150 L76,156 M32,210 L75,214 M122,98 L168,90 M124,156 L170,150 M126,214 L171,210" stroke="#F7E3C4" stroke-width="8" stroke-linecap="round" opacity=".9"/>
        <path d="M36,300 v24 M50,300 v24 M64,300 v24 M134,300 v24 M148,300 v24 M162,300 v24" stroke="#F7E3C4" stroke-width="5" stroke-linecap="round"/>`
    },
    suit: {
      box: [0, 0, 220, 300],
      svg: () => `<path d="M60,6 L110,24 L160,6 L208,40 L196,290 L24,290 L12,40 Z" fill="#2E3555"/>
        <path d="M84,14 L110,24 L136,14 L132,120 L110,150 L88,120 Z" fill="#F7F6FB"/>
        <path d="M104,26 L116,26 L122,44 L116,128 L110,140 L104,128 L98,44 Z" fill="#C64541"/>
        <path d="M60,6 L104,130 L74,140 L44,48 Z M160,6 L116,130 L146,140 L176,48 Z" fill="#232944"/>
        <circle cx="128" cy="180" r="6" fill="#E9C46A"/><circle cx="128" cy="220" r="6" fill="#E9C46A"/>
        <path d="M150,70 h30" stroke="#F7F6FB" stroke-width="7" stroke-linecap="round"/>
        <path d="M12,40 L-6,250 L22,256 Z M208,40 L226,250 L198,256 Z" fill="#262c48"/>`
    },
    cape: {
      box: [-10, 0, 240, 320],
      svg: p => `<path d="M70,14 Q110,30 150,14 C190,120 214,220 226,300 Q170,286 110,304 Q50,286 -6,300 C6,220 30,120 70,14 Z" fill="${p.mix(p.accent, '#140f2e', 0.55)}"/>
        <path d="M226,300 Q170,286 110,304 Q50,286 -6,300" fill="none" stroke="#F2C14E" stroke-width="8"/>
        <path d="M70,14 Q110,30 150,14" fill="none" stroke="#F2C14E" stroke-width="8" stroke-linecap="round"/>
        <circle cx="110" cy="30" r="12" fill="#F2C14E"/>
        <path d="M80,60 C70,140 60,220 64,290 M140,60 C150,140 160,220 156,290" fill="none" stroke="${p.mix(p.accent, '#140f2e', 0.3)}" stroke-width="8" opacity=".7"/>`
    }
  };

  // ------------------------------------------------------------ ready-made looks (أطقم جاهزة)
  const LOOKS = {
    sleep: { title_ar: 'النوم', when_ar: 'بعد منتصف الليل', acc: ['nightcap'], pose: { eye: 'closed', screenDim: 0.35, ringGlow: 0.5, mouth: 'small' } },
    cozy: { title_ar: 'الدفا', when_ar: 'يوم هادي في البيت', acc: ['hoodie', 'headphones'], ear: 'copper', pose: { eye: 'happy', mouth: 'cat' } },
    winter: { title_ar: 'الشتا', when_ar: 'الحرارة أقل من ١٥°', acc: ['beanie', 'scarf', 'earmuffs'], pose: { eye: 'happy', mouth: 'grin' } },
    meeting: { title_ar: 'الاجتماع', when_ar: 'في الكالندر اجتماع دلوقتي', acc: ['suit', 'glasses', 'headset'], pose: { mouth: 'smile' } },
    summer: { title_ar: 'الصيف', when_ar: 'مشمس وحر', acc: ['cap', 'sunglasses'], pose: { mouth: 'grin' } },
    party: { title_ar: 'الحفلة', when_ar: 'عيد ميلاد / رأس السنة', acc: ['partyhat', 'bowtie', 'balloon'], pose: { eye: 'star', mouth: 'open', mouthOpen: 0.6 } },
    ramadan: { title_ar: 'رمضان', when_ar: 'من أول رمضان', acc: ['cape', 'lantern'], pose: { eye: 'happy', mouth: 'smile' } },
    eid: { title_ar: 'العيد', when_ar: 'يوم العيد', acc: ['crown', 'bowtie', 'lantern'], pose: { eye: 'happy', mouth: 'grin' } },
    music: { title_ar: 'المزيكا', when_ar: 'بتشغل مزيكا', acc: ['headphones', 'sunglasses'], pose: { mouth: 'grin', tilt: 6 } },
    rain: { title_ar: 'المطر', when_ar: 'الطقس بيقول مطر', acc: ['umbrella', 'scarf'], pose: { mouth: 'small' } },
    spring: { title_ar: 'الربيع', when_ar: 'يوم حلو', acc: ['flowercrown'], pose: { eye: 'happy', mouth: 'grin', fx: { blush: 0.7 } } },
    graduation: { title_ar: 'التخرج', when_ar: 'خلصت كورس / هدف', acc: ['grad', 'bowtie'], pose: { eye: 'happy', mouth: 'grin' } },
    privacy: { title_ar: 'الخصوصية', when_ar: 'المايك والكاميرا مقفولين', acc: ['visor'], pose: { mouth: 'flat' } }
  };

  const SLOTS = ['head', 'ears', 'face', 'body', 'charm'];
  const EAR_STYLES = ['silver', 'gold', 'copper', 'ice'];
  const EAR_AR = { silver: 'فضي ساتان', gold: 'ذهبي مطفي', copper: 'نحاسي دافي', ice: 'زجاج ثلجي' };
  const SLOT_AR = { head: 'الراس', ears: 'الودان', face: 'الوش', body: 'الجسم', charm: 'تعليقة' };

  /** Put on an item: one item per slot, the same item again takes it off. */
  function toggle(V, worn, id) {
    const slot = V.ACCESSORIES[id].slot;
    const next = Object.assign({}, worn);
    next[slot] = next[slot] === id ? null : id;
    return next;
  }
  function wornList(worn) { return SLOTS.map(s => worn[s]).filter(Boolean); }
  function lookToWorn(V, look) {
    const worn = {};
    for (const id of look.acc) worn[V.ACCESSORIES[id].slot] = id;
    return worn;
  }

  // ------------------------------------------------------------ drawing helpers
  const inner = svg => svg.replace(/^<svg[^>]*>/, '').replace(/<\/svg>$/, '');
  function fit(box, cell, align, pad = 8) {
    const [bx, by, bw, bh] = box;
    const s = Math.min((cell.w - 2 * pad) / bw, (cell.h - 2 * pad) / bh);
    const w = bw * s, h = bh * s;
    const x = cell.x + (cell.w - w) / 2;
    const y = align === 'top' ? cell.y + pad : align === 'bottom' ? cell.y + cell.h - pad - h : cell.y + (cell.h - h) / 2;
    return { x, y, w, h, vb: `${bx} ${by} ${bw} ${bh}` };
  }

  function closetSVG(V, boxes, state, opts) {
    opts = opts || {};
    const id = opts.id || 'wd';
    const accent = state.accent || V.SPEC.accent;
    const mix = V.mix;
    const paint = mix(accent, '#ffffff', 0.8), paintD = mix(accent, '#ffffff', 0.55), paintDD = mix(accent, '#2a2140', 0.35);
    const back = mix(accent, '#ffffff', 0.9), backD = mix(accent, '#ffffff', 0.78);
    const gold = '#E2B652', goldD = '#B98A2E';
    const worn = state.worn || {};
    const wornIds = new Set(wornList(worn));

    let s = `<defs>
      <linearGradient id="${id}-wall" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fbf8ff"/><stop offset="1" stop-color="#f0eafa"/></linearGradient>
      <linearGradient id="${id}-floor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e9dccb"/><stop offset="1" stop-color="#d9c6ae"/></linearGradient>
      <linearGradient id="${id}-paint" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="${paintD}"/><stop offset=".08" stop-color="${paint}"/><stop offset=".92" stop-color="${paint}"/><stop offset="1" stop-color="${paintD}"/></linearGradient>
      <linearGradient id="${id}-back" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset=".12" stop-color="${back}"/><stop offset="1" stop-color="${backD}"/></linearGradient>
      <linearGradient id="${id}-gold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFE7A3"/><stop offset=".5" stop-color="${gold}"/><stop offset="1" stop-color="${goldD}"/></linearGradient>
      <linearGradient id="${id}-glass" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset=".5" stop-color="${mix(accent, '#e8f4ff', 0.88)}"/><stop offset="1" stop-color="${mix(accent, '#ffffff', 0.7)}"/></linearGradient>
      <linearGradient id="${id}-velvet" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${mix(accent, '#1b1433', 0.55)}"/><stop offset="1" stop-color="${mix(accent, '#1b1433', 0.35)}"/></linearGradient>
      <radialGradient id="${id}-led" cx=".5" cy="0" r="1"><stop offset="0" stop-color="#fffbe8" stop-opacity=".95"/><stop offset="1" stop-color="#fffbe8" stop-opacity="0"/></radialGradient>
      <filter id="${id}-sh" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="8"/></filter>
      <filter id="${id}-glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    </defs>`;

    // room
    s += `<rect width="${W}" height="${H}" fill="url(#${id}-wall)"/>`;
    s += `<rect y="1078" width="${W}" height="${H - 1078}" fill="url(#${id}-floor)"/>`;
    for (let x = 0; x < W; x += 160) s += `<path d="M${x},1078 L${x - 40},${H}" stroke="#cdb79b" stroke-width="2" opacity=".6"/>`;
    s += `<ellipse cx="800" cy="1082" rx="700" ry="22" fill="#5a4a6e" opacity=".22" filter="url(#${id}-sh)"/>`;

    // doors swung open (static picture only; the page uses real 3D doors)
    if (opts.doors === 'open') {
      const door = (x0, x1, sgn) => `<g>
        <path d="M${x0},110 L${x1},158 L${x1},1006 L${x0},1050 Z" fill="${paintD}"/>
        <path d="M${x0 + sgn * 14},140 L${x1 - sgn * 10},180 L${x1 - sgn * 10},560 L${x0 + sgn * 14},548 Z M${x0 + sgn * 14},590 L${x1 - sgn * 10},598 L${x1 - sgn * 10},984 L${x0 + sgn * 14},1018 Z" fill="${paint}" opacity=".9"/>
        <rect x="${Math.min(x0, x1) + (sgn > 0 ? 70 : 52)}" y="560" width="10" height="70" rx="5" fill="url(#${id}-gold)"/></g>`;
      s += door(170, 46, -1) + door(1430, 1554, 1);
    }

    // cabinet body
    s += `<rect x="150" y="96" width="1300" height="966" rx="14" fill="${paintDD}" opacity=".25" filter="url(#${id}-sh)"/>`;
    s += `<rect x="170" y="110" width="1260" height="940" rx="10" fill="url(#${id}-paint)"/>`;
    // crown moulding + name crest
    s += `<path d="M140,118 L140,84 Q140,70 156,70 L1444,70 Q1460,70 1460,84 L1460,118 Z" fill="${paintD}"/>`;
    s += `<path d="M150,118 L1450,118" stroke="${paint}" stroke-width="6"/>`;
    s += `<path d="M690,72 Q800,6 910,72 Z" fill="${paintD}"/>`;
    s += `<g transform="translate(800 52) scale(.07)"><circle cx="0" cy="0" r="300" fill="${mix(accent, '#ffffff', 0.5)}"/><rect x="-229" y="-170" width="458" height="338" rx="160" fill="#201E36"/><ellipse cx="-112" cy="-26" rx="38" ry="48" fill="#E6E4FF"/><ellipse cx="112" cy="-26" rx="38" ry="48" fill="#E6E4FF"/></g>`;
    // feet
    s += `<rect x="200" y="1048" width="70" height="32" rx="8" fill="${paintD}"/><rect x="1330" y="1048" width="70" height="32" rx="8" fill="${paintD}"/>`;

    // interior back panels
    const sections = [[196, 384], [598, 432], [1048, 356]];
    for (const [x, w] of sections) {
      s += `<rect x="${x}" y="136" width="${w}" height="888" rx="6" fill="url(#${id}-back)"/>`;
      for (let sx = x + 32; sx < x + w; sx += 32) s += `<path d="M${sx},140 V1020" stroke="${backD}" stroke-width="2" opacity=".6"/>`;
      s += `<ellipse cx="${x + w / 2}" cy="140" rx="${w * 0.6}" ry="70" fill="url(#${id}-led)"/>`;
      s += `<rect x="${x + 10}" y="138" width="${w - 20}" height="6" rx="3" fill="#fffbe8"/>`;
    }
    // dividers
    s += `<rect x="580" y="136" width="18" height="888" fill="${paintD}"/><rect x="1030" y="136" width="18" height="888" fill="${paintD}"/>`;

    // Section A shelves + cubbies
    for (const y of [316, 516, 716]) {
      s += `<rect x="196" y="${y}" width="384" height="18" fill="${paintD}"/><rect x="196" y="${y + 18}" width="384" height="8" fill="${paintDD}" opacity=".18"/>`;
    }
    s += `<rect x="378" y="734" width="14" height="290" fill="${paintD}"/>`;

    // Section B rail + hangers
    s += `<rect x="606" y="172" width="416" height="14" rx="7" fill="url(#${id}-gold)"/>`;
    s += `<rect x="600" y="166" width="12" height="26" rx="4" fill="${goldD}"/><rect x="1016" y="166" width="12" height="26" rx="4" fill="${goldD}"/>`;
    SPOTS.filter(p => p.place === 'hanger').forEach(p => {
      const cx = p.x + p.w / 2;
      s += `<path d="M${cx},186 q0,-16 12,-16 q12,0 12,12" fill="none" stroke="#9a9aa8" stroke-width="4" stroke-linecap="round" transform="translate(-12 6)"/>`;
      s += `<path d="M${cx},196 L${cx - 44},230 L${cx + 44},230 Z" fill="none" stroke="${mix(accent, '#6b5a3e', 0.5)}" stroke-width="7" stroke-linejoin="round"/>`;
    });
    // shelf under the clothes
    s += `<rect x="598" y="520" width="432" height="18" fill="${paintD}"/>`;
    // open drawer (top) + closed drawer
    s += `<path d="M612,560 L1016,560 L1006,744 L622,744 Z" fill="url(#${id}-velvet)"/>`;
    s += `<path d="M612,560 L1016,560 L1016,572 L612,572 Z" fill="${paintDD}" opacity=".35"/>`;
    s += `<path d="M604,744 L1024,744 L1034,800 L594,800 Z" fill="${paintD}"/>`;
    s += `<rect x="776" y="762" width="76" height="16" rx="8" fill="url(#${id}-gold)"/>`;
    s += `<rect x="610" y="822" width="408" height="190" rx="8" fill="${paint}" stroke="${paintD}" stroke-width="6"/>`;
    s += `<rect x="776" y="992" width="76" height="12" rx="6" fill="url(#${id}-gold)"/>`;
    // closed drawer front: the ear-colour tray (هاردوير الودان)
    s += `<rect x="742" y="832" width="144" height="30" rx="6" fill="${back}" stroke="${goldD}" stroke-width="3"/>`;
    const earGr = { silver: ['#fbfbfd', '#c3c3cc', '#8d8d99'], gold: ['#f3dfa6', '#c9a453', '#9c7a34'], copper: ['#f4c3a0', '#c0703f', '#8a4a24'], ice: ['#ffffff', '#d8f0ff', '#a9d6f5'] };
    EAR_STYLES.forEach((k, i) => {
      const cx = 660 + i * 102, cy = 932, on = (state.ear || 'silver') === k;
      s += `<defs><linearGradient id="${id}-eg-${k}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${earGr[k][0]}"/><stop offset=".5" stop-color="${earGr[k][1]}"/><stop offset="1" stop-color="${earGr[k][2]}"/></linearGradient></defs>`;
      s += `<g class="vee-ear${on ? ' worn' : ''}" data-ear="${k}" style="cursor:pointer">`;
      s += `<rect class="hit" x="${cx - 44}" y="${cy - 54}" width="88" height="108" rx="16" fill="${on ? mix(accent, '#ffffff', 0.6) : '#fff'}" opacity="${on ? 0.8 : 0}"${on ? ` stroke="${accent}" stroke-width="4"` : ''}/>`;
      s += `<ellipse cx="${cx}" cy="${cy}" rx="20" ry="44" fill="url(#${id}-eg-${k})"${k === 'ice' ? ' opacity=".75" stroke="#ffffff" stroke-width="3"' : ''}/>`;
      s += `<ellipse cx="${cx - 6}" cy="${cy - 14}" rx="4" ry="14" fill="#fff" opacity="${k === 'gold' ? 0.25 : 0.8}"/>`;
      s += `</g>`;
    });

    // Section C mirror
    s += `<path d="M1074,800 L1074,300 A152,152 0 0 1 1378,300 L1378,800 Z" fill="url(#${id}-glass)" stroke="url(#${id}-gold)" stroke-width="16"/>`;
    s += `<path d="M1112,760 L1112,320 A110,110 0 0 1 1180,200" fill="none" stroke="#fff" stroke-width="10" stroke-linecap="round" opacity=".55"/>`;
    s += `<ellipse cx="1226" cy="770" rx="110" ry="16" fill="#5a4a6e" opacity=".18"/>`;
    s += `<g id="${id}-mirror">${opts.mirror === false ? '' : mirrorVee(V, state, id)}</g>`;
    // hooks rod for charms
    s += `<rect x="1060" y="836" width="332" height="12" rx="6" fill="url(#${id}-gold)"/>`;
    SPOTS.filter(p => p.place === 'hook').forEach(p => {
      const cx = p.x + p.w / 2;
      s += `<path d="M${cx},846 v10 q0,10 -10,10" fill="none" stroke="${goldD}" stroke-width="5" stroke-linecap="round"/>`;
    });

    // items
    for (const p of SPOTS) {
      const hang = p.place === 'hanger' && HANG_ART[p.id];
      const box = hang ? hang.box : boxes[p.id];
      if (!box) continue;
      const cell = p.id === 'bowtie' ? Object.assign({}, p, { y: p.y + 6, h: 80 }) : p;
      const g = fit(box, cell, p.align, hang ? 12 : 10);
      const on = wornIds.has(p.id);
      const art = hang ? hang.svg({ accent, mix }) : inner(V.render({ accent, acc: [p.id] }, { id: `${id}-i-${p.id}`, layers: ['acc'] }));
      s += `<g class="vee-item${on ? ' worn' : ''}" data-id="${p.id}" data-slot="${V.ACCESSORIES[p.id].slot}" style="cursor:pointer">`;
      if (on) s += `<rect x="${p.x + 2}" y="${p.y + 2}" width="${p.w - 4}" height="${p.h - 4}" rx="16" fill="${mix(accent, '#ffffff', 0.7)}" opacity=".55" stroke="${accent}" stroke-width="5" filter="url(#${id}-glow)"/>`;
      s += `<rect class="hit" x="${p.x}" y="${p.y}" width="${p.w}" height="${p.h}" rx="16" fill="#fff" opacity="0"/>`;
      s += `<svg x="${g.x}" y="${g.y}" width="${g.w}" height="${g.h}" viewBox="${g.vb}" overflow="visible">${art}</svg>`;
      if (on) s += `<g transform="translate(${p.x + p.w - 18} ${p.y + 18})"><circle r="15" fill="${accent}"/><path d="M-7,0 l5,5 l9,-10" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/></g>`;
      s += `</g>`;
    }
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}"${opts.width ? ` width="${opts.width}"` : ''}>${s}</svg>`;
  }

  /** Vee standing in the mirror, wearing what is worn. */
  function mirrorVee(V, state, id) {
    const pose = Object.assign({}, state.pose || {}, { accent: state.accent || V.SPEC.accent, acc: wornList(state.worn || {}), earStyle: state.ear || 'silver' });
    const art = inner(V.render(pose, { id: `${id}-m` }));
    return `<svg x="1072" y="330" width="310" height="330" viewBox="-40 -20 1080 1100" overflow="visible">${art}</svg>`;
  }

  return { W, H, SPOTS, HANG_ART, LOOKS, SLOTS, SLOT_AR, EAR_STYLES, EAR_AR, toggle, wornList, lookToWorn, closetSVG, mirrorVee };
});
