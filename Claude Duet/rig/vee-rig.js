/*
 * Vee Vector Rig — Claude Duet concept (v0.1)
 * --------------------------------------------
 * One source for everything in this folder: the live preview page, the
 * concept sheets and the new gesture GIFs are all drawn from this file.
 *
 * Vee is split into the layers the Main Character spec asks for:
 *   shadow · ring-back · shell · ears · screen (face: eyes, mouth, fx) ·
 *   ring-front · highlight · accessories · particles
 *
 * Proportions are measured from "Main Character/assets/base/vee.png"
 * (shell circle, earpieces, screen and eye placement) and the colours come
 * from "Main Character/character.json". This is a vector translation of
 * the original 3D render, made so each part can move and change on its own.
 *
 * World units: viewBox 0..1000, shell centre (500,500), shell radius 300
 * (shell diameter 600 = the "reference diameter" used by the pose table).
 *
 * Works in the browser (window.VeeRig) and in Node (require).
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.VeeRig = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  // ---------------------------------------------------------------- colour
  const SPEC = {
    accent: '#614FAF',
    screen: '#201E36',
    eye: '#E6E4FF',
    charge: '#166D55',
    themes: {
      lavender: '#614FAF', mint: '#08786F', pink: '#A53D66', blue: '#315BB0', copper: '#9B531B',
      // proposed in this folder
      graphite: '#4A4E5C', pearl: '#8C86A8'
    }
  };
  function hex2rgb(h) {
    h = h.replace('#', '');
    if (h.length === 3) h = h.split('').map(c => c + c).join('');
    return [0, 2, 4].map(i => parseInt(h.substr(i, 2), 16));
  }
  function rgb2hex(c) {
    return '#' + c.map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('');
  }
  function mix(a, b, t) {
    const A = hex2rgb(a), B = hex2rgb(b);
    return rgb2hex(A.map((v, i) => v + (B[i] - v) * t));
  }
  const f = n => (Math.round(n * 100) / 100).toString();

  // ---------------------------------------------------------------- math
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const ease = t => t < 0 ? 0 : t > 1 ? 1 : t * t * (3 - 2 * t);
  /** 0 outside [a,b], rises to 1 in the middle, smooth both ends. */
  function bump(t, a, b) {
    if (t <= a || t >= b) return 0;
    const u = (t - a) / (b - a);
    return Math.sin(Math.PI * u);
  }
  /** 0 before a, 1 after b, smooth in between. */
  const ramp = (t, a, b) => ease((t - a) / (b - a));
  /** Eye openness with a blink centred at c (duration d). */
  function blink(t, c, d = 0.06) {
    const x = Math.abs(t - c) / (d / 2);
    return x >= 1 ? 1 : 0.08 + 0.92 * x * x;
  }

  // ---------------------------------------------------------------- pose
  function defaultPose() {
    return {
      accent: SPEC.accent,
      x: 0, y: 0, tilt: 0, sx: 1, sy: 1, // body transform
      lookX: 0, lookY: 0, // where the face looks (-1..1): moves screen + ears
      eye: 'oval', eyeR: null, // eye shape (left/both) and optional right override
      openL: 1, openR: 1, eyeScale: 1, eyeGap: 1,
      lid: 0, lidR: null, // slanted lid: + worried (outer side down), - focused/angry
      eyeX: 0, eyeY: 0, // pupils-free gaze offset inside the screen
      mouth: 'smile', mouthOpen: 0, mouthW: 1,
      glow: 1, // eye glow strength
      ringPhase: 0, ringGlow: 1, ringColor: null, ringTilt: 0, ringComet: true, ringScale: 1,
      earStyle: 'silver', // silver | gold | copper | ice
      spin: null, // 0..1 = one turn around the vertical axis (Spin gesture)
      eyeSpin: 0, // rotation of spiral eyes (deg)
      beat: 0, // 0..1 music pulse (headphones)
      weather: null, // 'sun' | 'rain' | 'cloud' | 'night'
      screenDim: 0, // 0..1 dims the face (sleep / focus)
      acc: [], // accessory ids
      fx: {} // particles / on-screen effects
    };
  }
  function pose(over) { return Object.assign(defaultPose(), over || {}, { fx: Object.assign({}, (over && over.fx) || {}) }); }

  // ---------------------------------------------------------------- parts
  const C = { x: 500, y: 500, r: 300 };
  const SCREEN = { w: 458, h: 338, rx: 160, cy: 500 };
  const EYE = { dx: 112, y: 474, rx: 38, ry: 48 };
  const MOUTH = { y: 556 };
  const EAR = { dx: 272, rx: 52, ry: 134 };
  const RINGS = [
    { rx: 392, ry: 118, rot: 15, dy: 52 },
    { rx: 392, ry: 118, rot: -15, dy: 52 }
  ];

  function ellipsePoint(ring, ang, extraRot, sc) {
    sc = sc || 1;
    const a = (ring.rot + extraRot) * Math.PI / 180;
    const px = ring.rx * sc * Math.cos(ang), py = ring.ry * sc * Math.sin(ang);
    return [C.x + px * Math.cos(a) - py * Math.sin(a), C.y + (ring.dy || 0) + px * Math.sin(a) + py * Math.cos(a), Math.sin(ang)];
  }
  function ringArc(ring, extraRot, front, sc) {
    // front half = local angles 0..PI (lower half of the ellipse, crossing in front)
    const pts = [];
    const a0 = front ? 0 : Math.PI, a1 = front ? Math.PI : Math.PI * 2;
    for (let i = 0; i <= 48; i++) {
      const [x, y] = ellipsePoint(ring, lerp(a0, a1, i / 48), extraRot, sc);
      pts.push((i ? 'L' : 'M') + f(x) + ',' + f(y));
    }
    return pts.join(' ');
  }

  function eyeShape(shape, open, scale, lid, side, id, glowCol) {
    // returns SVG for one eye centred at 0,0
    const s = scale;
    const col = SPEC.eye;
    const stroke = (d, w = 15) => `<path d="${d}" fill="none" stroke="${col}" stroke-width="${f(w * s)}" stroke-linecap="round" stroke-linejoin="round"/>`;
    switch (shape) {
      case 'happy': return stroke(`M${f(-34 * s)},${f(14 * s)} Q0,${f(-44 * s)} ${f(34 * s)},${f(14 * s)}`);
      case 'closed': return stroke(`M${f(-34 * s)},${f(-8 * s)} Q0,${f(28 * s)} ${f(34 * s)},${f(-8 * s)}`, 13);
      case 'line': return `<rect x="${f(-36 * s)}" y="${f(-8 * s)}" width="${f(72 * s)}" height="${f(16 * s)}" rx="${f(8 * s)}" fill="${col}"/>`;
      case 'heart': {
        const k = s * 1.05;
        return `<path transform="scale(${f(k)})" d="M0,30 C-8,22 -44,4 -44,-16 C-44,-32 -30,-42 -18,-42 C-8,-42 -2,-36 0,-30 C2,-36 8,-42 18,-42 C30,-42 44,-32 44,-16 C44,4 8,22 0,30 Z" fill="#FFD3E6"/>`;
      }
      case 'spiral': {
        let d = '';
        for (let i = 0; i <= 40; i++) {
          const a = i / 40 * Math.PI * 4.2, r = 4 + i * 1.05;
          d += (i ? 'L' : 'M') + f(r * Math.cos(a) * s) + ',' + f(r * Math.sin(a) * s);
        }
        return `<path d="${d}" fill="none" stroke="${col}" stroke-width="${f(9 * s)}" stroke-linecap="round" transform="rotate(${f(eyeShape.spin || 0)})"/>`;
      }
      case 'star': {
        const k = s;
        return `<path transform="scale(${f(k)})" d="M0,-50 C6,-14 14,-6 46,0 C14,6 6,14 0,50 C-6,14 -14,6 -46,0 C-14,-6 -6,-14 0,-50 Z" fill="${col}"/>`;
      }
      case 'wide': open = Math.max(open, 1); scale *= 1.18; // falls through
      default: {
        const rx = EYE.rx * (shape === 'wide' ? 1.18 : 1) * s;
        const ry = Math.max(5, EYE.ry * (shape === 'wide' ? 1.18 : 1) * s * clamp(open, 0, 1.3));
        if (!lid) return `<ellipse cx="0" cy="0" rx="${f(rx)}" ry="${f(ry)}" fill="${col}"/>`;
        // slanted lid: cut the top of the eye with a line. lid>0 = outer side lower (worried/thinking)
        const outer = side === 'L' ? -1 : 1;
        const depth = Math.abs(lid) * ry * 1.1;
        const yOuter = -ry + (lid > 0 ? depth : 0);
        const yInner = -ry + (lid < 0 ? depth : 0);
        const xo = outer * (rx + 4), xi = -outer * (rx + 4);
        const cid = id + side;
        return `<clipPath id="${cid}"><path d="M${f(xo)},${f(yOuter)} L${f(xi)},${f(yInner)} L${f(xi)},${f(ry + 4)} L${f(xo)},${f(ry + 4)} Z"/></clipPath>` +
          `<ellipse cx="0" cy="0" rx="${f(rx)}" ry="${f(ry)}" fill="${col}" clip-path="url(#${cid})"/>`;
      }
    }
  }

  function mouthShape(p) {
    const w = p.mouthW, col = SPEC.eye, o = p.mouthOpen;
    switch (p.mouth) {
      case 'none': return '';
      case 'grin': return `<path d="M${f(-40 * w)},-4 Q0,2 ${f(40 * w)},-4 Q${f(34 * w)},${f(38 + 10 * o)} 0,${f(40 + 10 * o)} Q${f(-34 * w)},${f(38 + 10 * o)} ${f(-40 * w)},-4 Z" fill="${col}"/>`;
      case 'open': return `<ellipse cx="0" cy="${f(6 + 6 * o)}" rx="${f(18 * w + 6 * o)}" ry="${f(8 + 20 * o)}" fill="${col}"/>`;
      case 'o': return `<ellipse cx="0" cy="8" rx="${f(11 * w)}" ry="${f(13 + 4 * o)}" fill="${col}"/>`;
      case 'flat': return `<rect x="${f(-26 * w)}" y="4" width="${f(52 * w)}" height="11" rx="5.5" fill="${col}"/>`;
      case 'small': return `<path d="M${f(-16 * w)},4 Q0,16 ${f(16 * w)},4" fill="none" stroke="${col}" stroke-width="9" stroke-linecap="round"/>`;
      case 'wavy': return `<path d="M${f(-30 * w)},10 q${f(7.5 * w)},-12 ${f(15 * w)},0 t${f(15 * w)},0 t${f(15 * w)},0 t${f(15 * w)},0" fill="none" stroke="${col}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>`;
      case 'cat': return `<path d="M${f(-26 * w)},4 q${f(13 * w)},16 ${f(26 * w)},0 q${f(13 * w)},16 ${f(26 * w)},0" fill="none" stroke="${col}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>`;
      case 'smile':
      default: return `<path d="M${f(-30 * w)},0 Q0,4 ${f(30 * w)},0 Q${f(26 * w)},${f(28 + 10 * o)} 0,${f(30 + 10 * o)} Q${f(-26 * w)},${f(28 + 10 * o)} ${f(-30 * w)},0 Z" fill="${col}"/>`;
    }
  }

  /** Soft fabric texture (knit stitches or cotton weave) as an SVG pattern. */
  function knit(id, base, line, kind) {
    if (kind === 'cotton') {
      return `<defs><pattern id="${id}" width="16" height="16" patternUnits="userSpaceOnUse"><rect width="16" height="16" fill="${base}"/>
        <path d="M0,8 h16 M8,0 v16" stroke="${line}" stroke-width="1.5" opacity=".5"/><circle cx="4" cy="4" r="1.5" fill="#fff" opacity=".35"/></pattern></defs>`;
    }
    return `<defs><pattern id="${id}" width="22" height="20" patternUnits="userSpaceOnUse"><rect width="22" height="20" fill="${base}"/>
      <path d="M2,2 L11,16 L20,2" fill="none" stroke="${line}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" opacity=".8"/>
      <path d="M5,4 L11,13" stroke="#fff" stroke-width="2" opacity=".25"/></pattern></defs>`;
  }

  /** Where an ear sits for a pose (used by the ears and by ear accessories). */
  function earPos(p, side) {
    const s = side === 'L' ? -1 : 1;
    if (p.spin != null) { // turning around: ears ride the sphere at longitude +-90deg
      const a = p.spin * Math.PI * 2 + s * Math.PI / 2;
      return { cx: C.x + EAR.dx * Math.sin(a), cy: C.y, k: 0.35 + 0.65 * Math.abs(Math.sin(a)), s, z: Math.cos(a) };
    }
    const toward = s * p.lookX > 0; // ear on the side the face turns to
    const k = toward ? 1 - 0.45 * Math.abs(p.lookX) : 1;
    const cx = C.x + s * EAR.dx * (toward ? 1 + 0.06 * Math.abs(p.lookX) : 1 - 0.12 * Math.abs(p.lookX)) + p.lookX * 24;
    return { cx, cy: C.y + p.lookY * 20, k, s, z: 1 };
  }

  // ---------------------------------------------------------------- accessories
  // Each accessory: { id, slot, title_ar, draw(p, ids) -> svg }. slot: head | face | body | charm
  // Drawn in body space (they move with the shell), face accessories in screen space.
  const ACCESSORIES = {
    nightcap: {
      slot: 'head', title_ar: 'طاقية النوم', when_ar: 'وضع النوم بعد منتصف الليل',
      draw: p => {
        const a = mix(p.accent, '#1b1636', 0.35), b = mix(p.accent, '#ffffff', 0.75);
        return `<g transform="rotate(-14 500 210)">
          <path d="M318,262 C330,150 430,95 540,80 C640,66 720,120 760,190 C700,150 640,150 610,175 C660,200 690,235 682,262 Z" fill="${a}"/>
          <path d="M540,80 C600,70 660,92 712,140" fill="none" stroke="${b}" stroke-width="14" stroke-linecap="round" opacity=".55"/>
          <path d="M395,150 C460,112 540,100 600,108" fill="none" stroke="${b}" stroke-width="14" stroke-linecap="round" opacity=".55"/>
          <rect x="304" y="240" width="392" height="52" rx="26" fill="${b}"/>
          <circle cx="770" cy="205" r="38" fill="${b}"/>
        </g>`;
      }
    },
    partyhat: {
      slot: 'head', title_ar: 'قبعة الحفلة', when_ar: 'عيد ميلاد / رأس السنة',
      draw: p => {
        const a = '#FFB84D', b = mix(p.accent, '#ffffff', 0.2);
        return `<g transform="rotate(12 520 200)">
          <path d="M430,232 L520,40 L610,232 Z" fill="${a}"/>
          <path d="M466,155 L540,128 L552,155 L476,183 Z M447,196 L570,152 L585,186 L460,232 Z" fill="${b}" opacity=".85"/>
          <circle cx="520" cy="40" r="26" fill="#FF6FA8"/>
          <path d="M424,232 Q520,252 616,232" fill="none" stroke="#fff" stroke-width="12" stroke-linecap="round"/>
        </g>`;
      }
    },
    grad: {
      slot: 'head', title_ar: 'قبعة التخرج', when_ar: 'وضع التعلم / إنجاز كورس',
      draw: p => `<g>
          <path d="M392,212 Q500,172 608,212 L600,262 Q500,236 400,262 Z" fill="#23203a"/>
          <path d="M290,180 L500,110 L710,180 L500,250 Z" fill="#2d2a48"/>
          <path d="M290,180 L500,110 L710,180 L500,250 Z" fill="none" stroke="${mix(p.accent, '#ffffff', 0.5)}" stroke-width="4" opacity=".6"/>
          <circle cx="500" cy="180" r="12" fill="#F2C14E"/>
          <path d="M500,180 Q620,190 650,262" fill="none" stroke="#F2C14E" stroke-width="7"/>
          <path d="M640,258 L660,258 L668,312 L632,312 Z" fill="#F2C14E"/>
        </g>`
    },
    cap: {
      slot: 'head', title_ar: 'كاب الشمس', when_ar: 'طقس مشمس / خروج',
      draw: p => {
        const a = mix(p.accent, '#ffffff', 0.15), d = mix(p.accent, '#000000', 0.25);
        return `<g>
          <path d="M268,330 C262,200 370,140 500,140 C630,140 738,200 732,330 C640,300 360,300 268,330 Z" fill="${a}"/>
          <path d="M500,142 L500,312" stroke="${d}" stroke-width="5" opacity=".5"/>
          <circle cx="500" cy="146" r="14" fill="${d}"/>
          <path d="M268,326 C360,296 640,296 732,326 C760,346 700,380 500,372 C300,380 240,346 268,326 Z" fill="${d}"/>
        </g>`;
      }
    },
    headset: {
      slot: 'head', title_ar: 'سماعة المكالمات', when_ar: 'أثناء مكالمة أو وضع الاجتماع',
      draw: () => `<g>
          <path d="M232,430 C232,170 768,170 768,430" fill="none" stroke="#2b2840" stroke-width="26" stroke-linecap="round"/>
          <path d="M232,430 C232,170 768,170 768,430" fill="none" stroke="#5c5878" stroke-width="8" stroke-linecap="round" opacity=".7"/>
          <path d="M770,560 C770,660 700,700 610,690" fill="none" stroke="#2b2840" stroke-width="12" stroke-linecap="round"/>
          <rect x="566" y="672" width="56" height="34" rx="17" fill="#2b2840"/>
          <circle cx="580" cy="689" r="6" fill="#7CF5C8"/>
        </g>`
    },
    scarf: {
      slot: 'body', title_ar: 'كوفية الشتا', when_ar: 'طقس بارد',
      draw: () => `<g>
          <path d="M232,690 C350,770 650,770 768,690 L752,742 C640,820 360,820 248,742 Z" fill="#D9534F"/>
          <path d="M260,712 C370,786 630,786 740,712" fill="none" stroke="#F7E3C4" stroke-width="10" stroke-dasharray="26 18" opacity=".85"/>
          <path d="M640,770 L690,770 L708,900 L650,905 Z" fill="#C64541"/>
          <path d="M650,880 l8,30 M668,882 l6,30 M686,880 l6,28" stroke="#F7E3C4" stroke-width="6" stroke-linecap="round"/>
        </g>`
    },
    lantern: {
      slot: 'charm', title_ar: 'فانوس رمضان', when_ar: 'رمضان والعيد — يتعلق في الحلقة المدارية',
      draw: p => `<g transform="translate(905 560) scale(1.7)">
          <path d="M0,-40 L0,0" stroke="#F2C14E" stroke-width="4"/>
          <path d="M-36,-58 a20,20 0 1 0 16,34 a15,15 0 1 1 -16,-34 Z" fill="#F2C14E"/>
          <path d="M-24,0 L24,0 L34,18 L-34,18 Z" fill="#C9962B"/>
          <path d="M-34,18 L34,18 L26,88 L-26,88 Z" fill="#F2C14E"/>
          <path d="M-20,26 L20,26 L14,80 L-14,80 Z" fill="#FFF1B8"/>
          <circle cx="0" cy="53" r="10" fill="#FFB84D"/>
          <path d="M-32,88 L32,88 L14,106 L-14,106 Z" fill="#C9962B"/>
          <circle cx="0" cy="112" r="6" fill="#C9962B"/>
        </g>`
    },
    glasses: {
      slot: 'face', title_ar: 'نضارة القراءة', when_ar: 'بتلبسها لوحدها وقت البحث والقراءة والتركيز', auto: ['Searching', 'Focus', 'Reading'],
      draw: () => `<g fill="none" stroke="#E9C46A" stroke-width="9">
          <circle cx="${C.x - EYE.dx}" cy="${EYE.y}" r="66"/>
          <circle cx="${C.x + EYE.dx}" cy="${EYE.y}" r="66"/>
          <path d="M${C.x - 46},${EYE.y - 6} Q${C.x},${EYE.y - 30} ${C.x + 46},${EYE.y - 6}"/>
        </g>`
    },
    visor: {
      slot: 'face', title_ar: 'قناع الخصوصية', when_ar: 'وضع الحماية — Vee مش بتسمع ولا بتشوف',
      draw: p => `<g>
          <rect x="${C.x - 205}" y="${EYE.y - 62}" width="410" height="124" rx="62" fill="#0d0c18" opacity=".92"/>
          <rect x="${C.x - 205}" y="${EYE.y - 62}" width="410" height="124" rx="62" fill="none" stroke="${mix(p.accent, '#ffffff', 0.55)}" stroke-width="6"/>
          <path d="M${C.x - 22},${EYE.y - 4} v-12 a22,22 0 0 1 44,0 v12" fill="none" stroke="${SPEC.eye}" stroke-width="8"/>
          <rect x="${C.x - 30}" y="${EYE.y - 6}" width="60" height="44" rx="10" fill="${SPEC.eye}"/>
        </g>`
    },
    // ------------------------------------------------ wardrobe additions
    hoodie: {
      slot: 'head', title_ar: 'هودي قطن', when_ar: 'يوم هادي / برد خفيف — قماش ناعم قصاد لمعة الزجاج',
      drawBehind: (p, ids) => {
        const c = '#EDE3D3';
        return `<g>${knit(ids + 'kh', c, '#d8cbb6', 'cotton')}
          <path d="M150,560 C140,300 290,130 500,126 C710,130 860,300 850,560 C860,700 820,800 780,850 Q500,890 220,850 C180,800 140,700 150,560 Z" fill="url(#${ids}kh)"/>
          <path d="M220,850 Q500,890 780,850" fill="none" stroke="#d2c3aa" stroke-width="14" stroke-linecap="round"/></g>`;
      },
      draw: p => {
        const c = '#E6DAC6', d = '#c9b89c';
        return `<g>
          <path d="M150,560 C140,300 290,130 500,126 C710,130 860,300 850,560 L790,560 C790,330 670,196 500,196 C330,196 210,330 210,560 Z" fill="${c}"/>
          <path d="M210,560 C210,330 330,196 500,196 C670,196 790,330 790,560" fill="none" stroke="${d}" stroke-width="12" opacity=".7"/>
          <path d="M150,560 C140,300 290,130 500,126 C710,130 860,300 850,560" fill="none" stroke="#ffffff" stroke-width="6" opacity=".35"/>
          <path d="M330,740 C300,800 320,860 300,900 M670,740 C700,800 680,860 700,900" fill="none" stroke="${d}" stroke-width="8" stroke-linecap="round"/>
          <circle cx="300" cy="906" r="12" fill="#E2B652"/><circle cx="700" cy="906" r="12" fill="#E2B652"/>
        </g>`;
      }
    },
    beanie: {
      slot: 'head', title_ar: 'طاقية صوف', when_ar: 'برد / الشتا',
      draw: (p, ids) => `<g>
          ${knit(ids + 'kb', '#E9A23B', '#D48A2A')}
          <path d="M262,342 C255,182 380,140 500,140 C620,140 745,182 738,342 Z" fill="url(#${ids}kb)"/>
          <path d="M330,200 C360,180 400,170 430,166 M570,166 C600,170 640,180 670,200" fill="none" stroke="#F6C66B" stroke-width="10" stroke-linecap="round" opacity=".7"/>
          <path d="M248,318 C360,288 640,288 752,318 L748,374 C640,344 360,344 252,374 Z" fill="#C9822A"/>
          ${[290, 340, 390, 440, 490, 540, 590, 640, 690].map(x => `<path d="M${x},${312 - Math.abs(500 - x) * 0.02} v46" stroke="#A86A1E" stroke-width="6" stroke-linecap="round" opacity=".6"/>`).join('')}
          <circle cx="500" cy="138" r="46" fill="#FFF7EA"/><circle cx="486" cy="124" r="14" fill="#fff"/>
        </g>`
    },
    flowercrown: {
      slot: 'head', title_ar: 'تاج ورد', when_ar: 'الربيع / يوم حلو',
      draw: () => {
        let g = '';
        const cols = ['#FF8FB8', '#FFD166', '#ffffff', '#C3A6FF', '#FF8FB8', '#FFD166', '#ffffff'];
        for (let i = 0; i < 7; i++) {
          const a = (-150 + i * 20) * Math.PI / 180, x = 500 + 312 * Math.cos(a), y = 515 + 312 * Math.sin(a);
          g += `<ellipse cx="${f(x - 22)}" cy="${f(y + 14)}" rx="18" ry="8" transform="rotate(-30 ${f(x - 22)} ${f(y + 14)})" fill="#6BBF8A"/>`;
          for (let k = 0; k < 5; k++) {
            const b = k * 72 * Math.PI / 180;
            g += `<circle cx="${f(x + 15 * Math.cos(b))}" cy="${f(y + 15 * Math.sin(b))}" r="13" fill="${cols[i]}"/>`;
          }
          g += `<circle cx="${f(x)}" cy="${f(y)}" r="9" fill="#F4A259"/>`;
        }
        return `<g>${g}</g>`;
      }
    },
    crown: {
      slot: 'head', title_ar: 'تاج العيد', when_ar: 'يوم العيد / إنجاز كبير',
      draw: () => `<g transform="rotate(-8 500 170)">
          <path d="M390,222 L376,110 L444,160 L500,84 L556,160 L624,110 L610,222 Z" fill="#F2C14E"/>
          <path d="M390,222 L376,110 L444,160 L500,84 L556,160 L624,110 L610,222 Z" fill="none" stroke="#C9962B" stroke-width="6" stroke-linejoin="round"/>
          <rect x="386" y="200" width="228" height="34" rx="10" fill="#D9A836"/>
          <circle cx="500" cy="217" r="11" fill="#FF6FA8"/><circle cx="445" cy="217" r="8" fill="#7CC6FE"/><circle cx="555" cy="217" r="8" fill="#7CC6FE"/>
          <circle cx="376" cy="110" r="10" fill="#FFF1B8"/><circle cx="500" cy="84" r="12" fill="#FFF1B8"/><circle cx="624" cy="110" r="10" fill="#FFF1B8"/>
        </g>`
    },
    sunglasses: {
      slot: 'face', title_ar: 'نضارة شمس شفافة', when_ar: 'صيف / شمس قوية — العيون بتبان من وراها',
      draw: (p, ids) => `<g>
          <defs><linearGradient id="${ids}lens" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5b3f9e" stop-opacity=".55"/><stop offset=".55" stop-color="#2a1d52" stop-opacity=".45"/><stop offset="1" stop-color="#e26aa0" stop-opacity=".6"/></linearGradient></defs>
          <path d="M${C.x - 36},${EYE.y - 22} Q${C.x},${EYE.y - 40} ${C.x + 36},${EYE.y - 22}" fill="none" stroke="#1a1828" stroke-width="12"/>
          <rect x="${C.x - EYE.dx - 72}" y="${EYE.y - 50}" width="144" height="104" rx="46" fill="url(#${ids}lens)"/>
          <rect x="${C.x + EYE.dx - 72}" y="${EYE.y - 50}" width="144" height="104" rx="46" fill="url(#${ids}lens)"/>
          <rect x="${C.x - EYE.dx - 72}" y="${EYE.y - 50}" width="144" height="104" rx="46" fill="none" stroke="#F2C14E" stroke-width="6"/>
          <rect x="${C.x + EYE.dx - 72}" y="${EYE.y - 50}" width="144" height="104" rx="46" fill="none" stroke="#F2C14E" stroke-width="6"/>
          <path d="M${C.x - EYE.dx - 44},${EYE.y - 22} l40,-14 M${C.x + EYE.dx - 44},${EYE.y - 22} l40,-14" stroke="#ffffff" stroke-width="10" stroke-linecap="round" opacity=".35"/>
        </g>`
    },
    earmuffs: {
      slot: 'ears', title_ar: 'غطا ودان', when_ar: 'برد شديد / وضع الهدوء',
      draw: p => {
        const L = earPos(p, 'L'), R = earPos(p, 'R');
        const cup = e => `<ellipse cx="${f(e.cx)}" cy="${f(e.cy)}" rx="${f((EAR.rx + 30) * e.k)}" ry="${EAR.ry - 6}" fill="#FFF4F8"/>
          <ellipse cx="${f(e.cx)}" cy="${f(e.cy)}" rx="${f((EAR.rx + 30) * e.k)}" ry="${EAR.ry - 6}" fill="none" stroke="#F7B6CF" stroke-width="8" stroke-dasharray="4 14" stroke-linecap="round"/>`;
        return `<g><path d="M${f(L.cx)},${f(L.cy - 100)} C${f(L.cx)},140 ${f(R.cx)},140 ${f(R.cx)},${f(R.cy - 100)}" fill="none" stroke="#F28AB2" stroke-width="22" stroke-linecap="round"/>${cup(L)}${cup(R)}</g>`;
      }
    },
    headphones: {
      slot: 'ears', title_ar: 'سماعة مزيكا', when_ar: 'بتشغل مزيكا أو بودكاست — بتنبض مع الإيقاع',
      draw: p => {
        const L = earPos(p, 'L'), R = earPos(p, 'R');
        const b = 1 + 0.07 * (p.beat || 0); // cups pulse with the music
        const cup = e => `<g transform="translate(${f(e.cx)} ${f(e.cy)}) scale(${f(b)}) translate(${f(-e.cx)} ${f(-e.cy)})"><rect x="${f(e.cx - (EAR.rx + 22) * e.k)}" y="${f(e.cy - 112)}" width="${f(2 * (EAR.rx + 22) * e.k)}" height="224" rx="${f(40 * e.k)}" fill="#2b2840"/>
          <rect x="${f(e.cx - (EAR.rx + 6) * e.k)}" y="${f(e.cy - 90)}" width="${f(2 * (EAR.rx + 6) * e.k)}" height="180" rx="${f(32 * e.k)}" fill="none" stroke="${mix(p.accent, '#ffffff', 0.35 + 0.4 * (p.beat || 0))}" stroke-width="${f(8 + 6 * (p.beat || 0))}"/></g>`;
        return `<g><path d="M${f(L.cx)},${f(L.cy - 110)} C${f(L.cx - 10)},120 ${f(R.cx + 10)},120 ${f(R.cx)},${f(R.cy - 110)}" fill="none" stroke="#2b2840" stroke-width="30" stroke-linecap="round"/>
          <path d="M${f(L.cx + 30)},${f(L.cy - 150)} C${f(L.cx + 40)},170 ${f(R.cx - 40)},170 ${f(R.cx - 30)},${f(R.cy - 150)}" fill="none" stroke="${mix(p.accent, '#ffffff', 0.35)}" stroke-width="8" stroke-linecap="round" opacity=".8"/>
          ${cup(L)}${cup(R)}</g>`;
      }
    },
    bowtie: {
      slot: 'body', title_ar: 'بيبيونة', when_ar: 'حفلة / مناسبة شيك',
      draw: () => `<g transform="translate(500 724)">
          <path d="M-14,-8 L-92,-46 C-104,-20 -104,20 -92,46 L-14,8 Z" fill="#D94F70"/>
          <path d="M14,-8 L92,-46 C104,-20 104,20 92,46 L14,8 Z" fill="#D94F70"/>
          <path d="M-70,-24 L-70,24 M70,-24 L70,24" stroke="#B83B5C" stroke-width="6" stroke-linecap="round" opacity=".6"/>
          <rect x="-20" y="-24" width="40" height="48" rx="12" fill="#B83B5C"/>
        </g>`
    },
    suit: {
      slot: 'body', title_ar: 'بدلة الاجتماعات', when_ar: 'اجتماع / وضع الشغل',
      draw: (p, ids) => `<g clip-path="url(#${ids}shellClip)">
          <path d="M180,690 L420,684 L500,820 L580,684 L820,690 L820,860 L180,860 Z" fill="#2E3555"/>
          <path d="M420,684 L500,820 L580,684 Z" fill="#F7F6FB"/>
          <path d="M486,690 L514,690 L522,716 L512,790 L500,804 L488,790 L478,716 Z" fill="#C64541"/>
          <path d="M420,684 L470,760 L440,790 Z M580,684 L530,760 L560,790 Z" fill="#232944"/>
          <circle cx="600" cy="790" r="9" fill="#E9C46A"/>
          <path d="M640,740 l34,0" stroke="#F7F6FB" stroke-width="8" stroke-linecap="round"/>
        </g>`
    },
    cape: {
      slot: 'body', title_ar: 'عباية/كاب', when_ar: 'رمضان / ليلة مميزة',
      drawBehind: p => {
        const a = mix(p.accent, '#140f2e', 0.55), b = mix(p.accent, '#140f2e', 0.3);
        return `<g>
          <path d="M240,560 C190,700 150,840 118,960 Q220,930 300,968 Q400,930 500,972 Q600,930 700,968 Q780,930 882,960 C850,840 810,700 760,560 Z" fill="${a}"/>
          <path d="M300,968 Q400,930 500,972 Q600,930 700,968" fill="none" stroke="#F2C14E" stroke-width="10"/>
          <path d="M118,960 Q220,930 300,968 M700,968 Q780,930 882,960" fill="none" stroke="#F2C14E" stroke-width="10"/>
          <path d="M330,640 C300,760 280,860 300,960 M670,640 C700,760 720,860 700,960" fill="none" stroke="${b}" stroke-width="12" opacity=".7"/>
        </g>`;
      },
      draw: () => `<g>
          <path d="M226,620 C330,700 670,700 774,620" fill="none" stroke="#F2C14E" stroke-width="10" stroke-linecap="round"/>
          <circle cx="500" cy="682" r="22" fill="#F2C14E"/><circle cx="500" cy="682" r="10" fill="#C9962B"/>
        </g>`
    },
    umbrella: {
      slot: 'charm', title_ar: 'شمسية', when_ar: 'مطر',
      draw: () => `<g transform="translate(150 0) rotate(-12 690 150)">
          <path d="M470,190 A220,130 0 0 1 910,190 Q873,168 836,190 Q799,168 763,190 Q726,168 690,190 Q653,168 617,190 Q580,168 543,190 Q507,168 470,190 Z" fill="#5BC0EB"/>
          <path d="M690,60 Q640,120 617,190 M690,60 Q740,120 763,190" fill="none" stroke="#3A9BC8" stroke-width="6"/>
          <path d="M690,60 L690,40" stroke="#2b2840" stroke-width="8" stroke-linecap="round"/>
          <path d="M690,190 L690,430 a26,26 0 0 1 -52,0" fill="none" stroke="#2b2840" stroke-width="10" stroke-linecap="round"/>
        </g>`
    },
    balloon: {
      slot: 'charm', title_ar: 'بالونة', when_ar: 'عيد ميلاد / خبر حلو',
      draw: () => `<g>
          <path d="M884,468 C920,400 860,330 905,250" fill="none" stroke="#8a84a8" stroke-width="4"/>
          <ellipse cx="910" cy="160" rx="72" ry="88" fill="#FF6FA8"/>
          <path d="M900,246 l10,-6 l10,6 Z" fill="#E0558F"/>
          <ellipse cx="886" cy="124" rx="16" ry="26" fill="#fff" opacity=".55" transform="rotate(-20 886 124)"/>
        </g>`
    }
  };

  // ---------------------------------------------------------------- particles
  function particles(p, ids) {
    const fx = p.fx || {};
    let s = '';
    const fade = (t, a, b) => bump(t, a, b);
    if (fx.zzz != null) { // 0..1 loop
      for (let i = 0; i < 3; i++) {
        const t = (fx.zzz + i / 3) % 1;
        const x = 760 + t * 120, y = 330 - t * 210, sc = 0.6 + t * 0.8, op = bump(t, 0, 1);
        s += `<path transform="translate(${f(x)} ${f(y)}) scale(${f(sc)})" d="M-20,-20 H20 L-20,20 H20" fill="none" stroke="${mix(p.accent, '#ffffff', 0.35)}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round" opacity="${f(op)}"/>`;
      }
    }
    if (fx.hearts != null) {
      const seeds = [[-230, 0.0, 1.0], [250, 0.22, 0.8], [-140, 0.45, 0.7], [180, 0.62, 1.1], [40, 0.8, 0.6]];
      for (const [dx, off, sc] of seeds) {
        const t = fx.hearts - off;
        if (t < 0 || t > 0.5) continue;
        const u = t / 0.5;
        const x = 500 + dx + Math.sin(u * 6) * 20, y = 300 - u * 260, op = bump(u, 0, 1);
        s += `<path transform="translate(${f(x)} ${f(y)}) scale(${f(sc * (0.6 + u * 0.5))})" d="M0,30 C-8,22 -44,4 -44,-16 C-44,-32 -30,-42 -18,-42 C-8,-42 -2,-36 0,-30 C2,-36 8,-42 18,-42 C30,-42 44,-32 44,-16 C44,4 8,22 0,30 Z" fill="#FF8FB8" opacity="${f(op)}"/>`;
      }
    }
    if (fx.sparkle != null && fx.sparkle > 0) {
      const t = fx.sparkle; // 0..1 one burst
      const seeds = [[-320, -200, 1], [330, -170, 0.8], [-280, 160, 0.6], [300, 190, 0.9], [0, -360, 0.7], [-380, -20, 0.5]];
      for (const [dx, dy, k] of seeds) {
        const sc = k * bump(t, 0, 1) * 1.2;
        s += `<path transform="translate(${f(500 + dx * (0.8 + t * 0.3))} ${f(500 + dy * (0.8 + t * 0.3))}) scale(${f(sc)}) rotate(${f(t * 90)})" d="M0,-30 C4,-8 8,-4 30,0 C8,4 4,8 0,30 C-4,8 -8,4 -30,0 C-8,-4 -4,-8 0,-30 Z" fill="#fff" filter="url(#${ids}soft)"/>`;
        s += `<path transform="translate(${f(500 + dx * (0.8 + t * 0.3))} ${f(500 + dy * (0.8 + t * 0.3))}) scale(${f(sc * 0.75)}) rotate(${f(t * 90)})" d="M0,-30 C4,-8 8,-4 30,0 C8,4 4,8 0,30 C-4,8 -8,4 -30,0 C-8,-4 -4,-8 0,-30 Z" fill="${mix(p.accent, '#ffffff', 0.6)}"/>`;
      }
    }
    if (fx.waves != null && fx.waves > 0) { // sound waves hitting the right ear
      for (let i = 0; i < 3; i++) {
        const t = (fx.wavesPhase || 0) + i / 3;
        const u = t % 1;
        const r = 60 + u * 150, op = fx.waves * (1 - u);
        s += `<path d="M${f(840 + r * 0.25)},${f(500 - r)} A${f(r)},${f(r)} 0 0 1 ${f(840 + r * 0.25)},${f(500 + r)}" fill="none" stroke="${mix(p.accent, '#ffffff', 0.3)}" stroke-width="10" stroke-linecap="round" opacity="${f(op)}"/>`;
      }
    }
    if (fx.check != null && fx.check > 0) {
      const t = fx.check, len = 150 * ease(t * 1.6);
      s += `<g transform="translate(800 250) scale(${f(0.8 + 0.2 * bump(t, 0, 0.6))})" opacity="${f(Math.min(1, t * 3))}">
        <circle r="62" fill="#fff" opacity=".9"/><circle r="62" fill="none" stroke="${mix(p.accent, '#2fbf71', 0.75)}" stroke-width="8"/>
        <path d="M-28,2 L-8,22 L30,-20" fill="none" stroke="#2fbf71" stroke-width="13" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="${f(len)} 200"/></g>`;
    }
    if (fx.notes != null) { // music notes floating up
      const seeds = [[-300, 0, 1], [320, 0.33, 0.85], [-220, 0.66, 0.7]];
      for (const [dx, off, k] of seeds) {
        const u = (fx.notes + off) % 1, op = bump(u, 0, 1);
        const x = 500 + dx + Math.sin(u * 7) * 26, y = 520 - u * 380;
        s += `<g transform="translate(${f(x)} ${f(y)}) scale(${f(k)}) rotate(${f(Math.sin(u * 6) * 14)})" opacity="${f(op)}" fill="${mix(p.accent, '#2a2140', 0.25)}">
          <ellipse cx="-14" cy="22" rx="18" ry="13" transform="rotate(-20 -14 22)"/><rect x="0" y="-40" width="7" height="62"/>
          <path d="M3,-40 Q30,-30 28,-6 Q22,-22 3,-24 Z"/></g>`;
      }
    }
    if (fx.dizzy != null) { // little stars circling above the head
      for (let i = 0; i < 4; i++) {
        const a = (fx.dizzy * 2 + i / 4) * Math.PI * 2;
        const x = 500 + 250 * Math.cos(a), y = 175 + 48 * Math.sin(a), sc = 0.7 + 0.3 * Math.sin(a);
        s += `<path transform="translate(${f(x)} ${f(y)}) scale(${f(sc)})" d="M0,-26 L7,-8 L26,-8 L11,4 L16,24 L0,12 L-16,24 L-11,4 L-26,-8 L-7,-8 Z" fill="#FFD166" stroke="#E9A23B" stroke-width="3" opacity="${f((fx.dizzyAmt == null ? 1 : fx.dizzyAmt))}"/>`;
      }
    }
    if (p.weather === 'rain') { // soft drops of light falling around the glass
      const t = fx.rain || 0;
      for (let i = 0; i < 14; i++) {
        const x = 130 + ((i * 271) % 740), u = (t * (1 + (i % 3) * 0.25) + i * 0.137) % 1, y = 60 + u * 880;
        s += `<path d="M${x},${f(y)} l-6,26" stroke="${mix(p.accent, '#8fd0ff', 0.65)}" stroke-width="8" stroke-linecap="round" opacity="${f(0.85 * bump(u, 0, 1))}"/>`;
      }
    }
    if (p.weather === 'sun') { // warm glints on the ring
      const t = fx.sun || 0;
      for (let i = 0; i < 3; i++) {
        const [x, y, z] = ellipsePoint(RINGS[i % 2], (t + i / 3) * Math.PI * 2, p.ringTilt, p.ringScale);
        if (z > 0) s += `<path transform="translate(${f(x)} ${f(y)}) scale(${f(0.6 + 0.4 * Math.sin(t * 12 + i))})" d="M0,-24 C3,-6 6,-3 24,0 C6,3 3,6 0,24 C-3,6 -6,3 -24,0 C-6,-3 -3,-6 0,-24 Z" fill="#FFE7A3"/>`;
      }
    }
    if (fx.question != null && fx.question > 0) {
      const t = fx.question;
      s += `<g transform="translate(790 230) rotate(${f(10 * Math.sin(t * 6))})" opacity="${f(Math.min(1, t * 3))}">
        <path d="M-26,-30 C-26,-62 26,-62 26,-30 C26,-6 0,-4 0,18" fill="none" stroke="${mix(p.accent, '#ffffff', 0.25)}" stroke-width="16" stroke-linecap="round"/>
        <circle cx="0" cy="48" r="10" fill="${mix(p.accent, '#ffffff', 0.25)}"/></g>`;
    }
    return s;
  }

  function screenFx(p, ids) {
    const fx = p.fx || {};
    let s = '';
    if (fx.battery != null) {
      const lv = clamp(fx.battery, 0, 1);
      const x = C.x - 70, y = MOUTH.y - 4, w = 140, h = 50;
      const g = fx.batteryColor || mix('#3ddc97', SPEC.charge, 0.15);
      s += `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="14" fill="none" stroke="${SPEC.eye}" stroke-width="7" opacity=".85"/>`;
      s += `<rect x="${x + w + 4}" y="${y + 15}" width="10" height="20" rx="4" fill="${SPEC.eye}" opacity=".85"/>`;
      s += `<rect x="${x + 9}" y="${y + 9}" width="${f((w - 18) * lv)}" height="${h - 18}" rx="7" fill="${g}" filter="url(#${ids}glow)"/>`;
      s += `<path transform="translate(${C.x} ${y + h / 2}) scale(.9)" d="M6,-22 L-14,4 L0,4 L-6,22 L14,-4 L0,-4 Z" fill="#ffffff" opacity="${f(0.6 + 0.4 * Math.sin((fx.batteryPulse || 0) * Math.PI * 2))}"/>`;
    }
    if (fx.dots != null) { // "typing" dots in place of the mouth
      for (let i = 0; i < 3; i++) {
        const b = Math.max(0, Math.sin((fx.dots * 2 - i * 0.18) * Math.PI * 2));
        s += `<circle cx="${C.x - 40 + i * 40}" cy="${f(MOUTH.y + 14 - b * 16)}" r="11" fill="${SPEC.eye}" opacity="${f(0.45 + 0.55 * b)}" filter="url(#${ids}glow)"/>`;
      }
    }
    if (fx.scan != null) {
      const y = SCREEN.cy - SCREEN.h / 2 + SCREEN.h * fx.scan;
      s += `<rect x="${C.x - SCREEN.w / 2}" y="${f(y - 3)}" width="${SCREEN.w}" height="6" fill="${mix(p.accent, '#ffffff', 0.55)}" opacity=".85" filter="url(#${ids}glow)"/>`;
      s += `<rect x="${C.x - SCREEN.w / 2}" y="${f(y - 46)}" width="${SCREEN.w}" height="46" fill="url(#${ids}scan)" opacity=".5"/>`;
    }
    if (fx.blush) {
      s += `<ellipse cx="${C.x - 150}" cy="${MOUTH.y - 6}" rx="34" ry="14" fill="#FF8FB8" opacity="${f(0.45 * fx.blush)}" filter="url(#${ids}soft)"/>`;
      s += `<ellipse cx="${C.x + 150}" cy="${MOUTH.y - 6}" rx="34" ry="14" fill="#FF8FB8" opacity="${f(0.45 * fx.blush)}" filter="url(#${ids}soft)"/>`;
    }
    return s;
  }

  // ---------------------------------------------------------------- render
  /**
   * render(pose, opts) -> SVG string
   * opts.id      unique id prefix (needed when several Vees share a page)
   * opts.viewBox custom viewBox (default '0 0 1000 1000')
   * opts.width/height  pixel size attributes
   * opts.bg      'none' | 'studio' (studio = soft backdrop like the original GIFs)
   * opts.layers  array of layer names to draw (exploded views); default all
   */
  function render(pIn, opts) {
    const p = pose(pIn);
    opts = opts || {};
    const ids = (opts.id || 'vee') + '-';
    const A = p.accent;
    const L = opts.layers ? new Set(opts.layers) : null;
    const on = n => !L || L.has(n);
    const vb = opts.viewBox || '0 0 1000 1000';
    const [vx, vy, vw, vh] = vb.split(/[ ,]+/).map(Number);
    const ringCol = p.ringColor || (p.weather === 'sun' ? '#FFD98A' : p.weather === 'rain' ? mix(A, '#bfe6ff', 0.75) : mix(A, '#ffffff', 0.7));
    const shellHi = mix(A, '#ffffff', 0.84), shellMid = mix(A, '#ffffff', 0.58), shellLo = mix(A, '#ffffff', 0.3), shellRim = mix(A, '#ffffff', 0.12);

    const defs = `<defs>
      <radialGradient id="${ids}shell" cx="0.4" cy="0.32" r="0.78">
        <stop offset="0" stop-color="${shellHi}"/><stop offset="0.5" stop-color="${shellMid}"/>
        <stop offset="0.86" stop-color="${shellLo}"/><stop offset="1" stop-color="${shellRim}"/></radialGradient>
      <radialGradient id="${ids}glass" cx="0.5" cy="0.55" r="0.55">
        <stop offset="0.6" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff" stop-opacity=".35"/></radialGradient>
      <radialGradient id="${ids}screen" cx="0.45" cy="0.38" r="0.75">
        <stop offset="0" stop-color="${mix(SPEC.screen, A, 0.12)}"/><stop offset="0.7" stop-color="${mix(SPEC.screen, '#000000', 0.25)}"/>
        <stop offset="1" stop-color="${mix(SPEC.screen, A, 0.5)}"/></radialGradient>
      <linearGradient id="${ids}silver" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#fbfbfd"/><stop offset="0.45" stop-color="#c3c3cc"/>
        <stop offset="0.7" stop-color="#eeeef3"/><stop offset="1" stop-color="#8d8d99"/></linearGradient>
      <linearGradient id="${ids}ear-gold" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#f3dfa6"/><stop offset="0.5" stop-color="#c9a453"/><stop offset="1" stop-color="#9c7a34"/></linearGradient>
      <linearGradient id="${ids}ear-copper" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#f4c3a0"/><stop offset="0.5" stop-color="#c0703f"/><stop offset="1" stop-color="#8a4a24"/></linearGradient>
      <linearGradient id="${ids}ear-ice" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#ffffff" stop-opacity=".95"/><stop offset="0.5" stop-color="#d8f0ff" stop-opacity=".45"/><stop offset="1" stop-color="#a9d6f5" stop-opacity=".7"/></linearGradient>
      <radialGradient id="${ids}sunglow" cx="0.5" cy="0.5" r="0.5">
        <stop offset="0" stop-color="#FFD27A" stop-opacity=".55"/><stop offset="0.6" stop-color="#FFB547" stop-opacity=".18"/><stop offset="1" stop-color="#FFB547" stop-opacity="0"/></radialGradient>
      <linearGradient id="${ids}scan" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="${mix(A, '#ffffff', 0.5)}" stop-opacity="0"/><stop offset="1" stop-color="${mix(A, '#ffffff', 0.5)}" stop-opacity=".7"/></linearGradient>
      <radialGradient id="${ids}floor" cx="0.5" cy="0.5" r="0.5">
        <stop offset="0" stop-color="${mix(A, '#3a3550', 0.75)}" stop-opacity=".42"/><stop offset="1" stop-color="${mix(A, '#3a3550', 0.75)}" stop-opacity="0"/></radialGradient>
      <linearGradient id="${ids}bg" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#f7f6f9"/><stop offset="0.72" stop-color="#eeedf2"/><stop offset="1" stop-color="#e6e4ec"/></linearGradient>
      <filter id="${ids}glow" x="-60%" y="-60%" width="220%" height="220%">
        <feGaussianBlur stdDeviation="9" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
      <filter id="${ids}soft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="6"/></filter>
      <filter id="${ids}blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="16"/></filter>
      <clipPath id="${ids}screenClip"><rect x="${C.x - SCREEN.w / 2}" y="${SCREEN.cy - SCREEN.h / 2}" width="${SCREEN.w}" height="${SCREEN.h}" rx="${SCREEN.rx}"/></clipPath>
      <clipPath id="${ids}shellClip"><circle cx="${C.x}" cy="${C.y}" r="${C.r}"/></clipPath>
    </defs>`;

    let out = '';
    if (opts.bg === 'studio') {
      out += `<rect x="${vx}" y="${vy}" width="${vw}" height="${vh}" fill="url(#${ids}bg)"/>`;
    }
    if (p.weather === 'sun' && on('fx')) out += `<circle cx="${C.x}" cy="${C.y}" r="470" fill="url(#${ids}sunglow)"/>`;
    // shadow (reacts to height)
    if (on('shadow')) {
      const h = clamp(-p.y / 200, -0.3, 1);
      const k = 1 - 0.35 * h;
      out += `<ellipse id="${ids}L-shadow" cx="${f(C.x + p.x * 0.6)}" cy="930" rx="${f(250 * k)}" ry="${f(34 * k)}" fill="url(#${ids}floor)" opacity="${f(clamp(1 - 0.5 * h, 0.3, 1))}"/>`;
    }

    const bodyT = `translate(${f(p.x)} ${f(p.y)}) rotate(${f(p.tilt)} ${C.x} ${C.y}) translate(${C.x} ${C.y}) scale(${f(p.sx)} ${f(p.sy)}) translate(${-C.x} ${-C.y})`;
    let body = '';

    // accessories that sit behind the body (cape)
    if (on('acc')) {
      for (const a of p.acc) {
        const acc = ACCESSORIES[a];
        if (acc && acc.drawBehind) body += `<g id="${ids}A-${a}-back">${acc.drawBehind(p, ids)}</g>`;
      }
    }
    // ring back
    if (on('ring')) {
      body += `<g id="${ids}L-ring-back" opacity="${f(0.45 * p.ringGlow)}">` +
        RINGS.map(r => `<path d="${ringArc(r, p.ringTilt, false, p.ringScale)}" fill="none" stroke="${ringCol}" stroke-width="4"/>`).join('') + `</g>`;
    }
    // ears (behind the shell edge, follow the look direction)
    const ear = (side) => {
      const { cx, cy, k, s } = earPos(p, side);
      const fill = p.earStyle && p.earStyle !== 'silver' ? `url(#${ids}ear-${p.earStyle})` : `url(#${ids}silver)`;
      const matte = p.earStyle === 'gold' ? 0.25 : 0.8; // matte gold: soft highlight
      return `<g id="${ids}L-ear-${side}">
        <ellipse cx="${f(cx)}" cy="${f(cy)}" rx="${f(EAR.rx * k)}" ry="${EAR.ry}" fill="${fill}"${p.earStyle === 'ice' ? ` stroke="#ffffff" stroke-width="4"` : ''}/>
        <ellipse cx="${f(cx + s * 10 * k)}" cy="${f(cy)}" rx="${f(EAR.rx * 0.55 * k)}" ry="${f(EAR.ry * 0.78)}" fill="none" stroke="#9c9ca8" stroke-width="4" opacity=".7"/>
        <ellipse cx="${f(cx - s * 14 * k)}" cy="${f(cy - 40)}" rx="${f(8 * k)}" ry="38" fill="#fff" opacity="${matte}"/></g>`;
    };

    if (on('ears') && p.spin != null) body += ['L', 'R'].filter(sd => earPos(p, sd).z <= 0).map(ear).join('');
    // shell
    if (on('shell')) {
      body += `<g id="${ids}L-shell">
        <circle cx="${C.x}" cy="${C.y}" r="${C.r}" fill="url(#${ids}shell)"/>
        <circle cx="${C.x}" cy="${C.y}" r="${C.r}" fill="url(#${ids}glass)"/>
        <circle cx="${C.x}" cy="${C.y}" r="${C.r - 2}" fill="none" stroke="${mix(A, '#ffffff', 0.45)}" stroke-width="4" opacity=".7"/>
        <rect x="${C.x - 52}" y="${C.y - C.r + 26}" width="104" height="26" rx="13" fill="${mix(A, '#ffffff', 0.7)}" stroke="${mix(A, '#ffffff', 0.35)}" stroke-width="3"/>
        <path d="M${C.x - 220},${C.y + 150} A${C.r - 18},${C.r - 18} 0 0 0 ${C.x + 220},${C.y + 150}" fill="none" stroke="#fff" stroke-width="6" opacity=".35"/>
      </g>`;
    }

    if (on('ears')) body += ['L', 'R'].filter(sd => earPos(p, sd).z > 0).map(ear).join('');

    // screen + face
    if (on('screen') || on('face') || on('acc')) {
      let sdx = p.lookX * 72, sdy = p.lookY * 52;
      let ssx = 1 - 0.12 * Math.abs(p.lookX), ssy = 1 - 0.1 * Math.abs(p.lookY);
      const spinA = p.spin != null ? p.spin * Math.PI * 2 : 0;
      const faceAway = p.spin != null && Math.cos(spinA) < 0.08;
      if (p.spin != null) { sdx = 205 * Math.sin(spinA); ssx = Math.max(0.05, Math.cos(spinA)); }
      const sT = `translate(${f(C.x + sdx)} ${f(SCREEN.cy + sdy)}) scale(${f(ssx)} ${f(ssy)}) translate(${-C.x} ${-SCREEN.cy})`;
      let scr = '';
      if (on('screen')) {
        scr += `<rect x="${C.x - SCREEN.w / 2}" y="${SCREEN.cy - SCREEN.h / 2}" width="${SCREEN.w}" height="${SCREEN.h}" rx="${SCREEN.rx}" fill="url(#${ids}screen)"/>`;
        scr += `<rect x="${C.x - SCREEN.w / 2}" y="${SCREEN.cy - SCREEN.h / 2}" width="${SCREEN.w}" height="${SCREEN.h}" rx="${SCREEN.rx}" fill="none" stroke="${mix(A, '#ffffff', 0.25)}" stroke-width="7" opacity=".75"/>`;
      }
      if (on('face')) {
        const fdx = p.lookX * 26 + p.eyeX, fdy = p.lookY * 20 + p.eyeY;
        const dim = 1 - 0.55 * p.screenDim;
        let face = `<g transform="translate(${f(fdx)} ${f(fdy)})" opacity="${f(dim)}">`;
        face += `<g filter="url(#${ids}glow)" opacity="${f(clamp(p.glow, 0, 1.2))}">`;
        const gap = EYE.dx * p.eyeGap;
        eyeShape.spin = p.eyeSpin;
        face += `<g transform="translate(${f(C.x - gap)} ${EYE.y})">${eyeShape(p.eye, p.openL, p.eyeScale, p.lid, 'L', ids + 'lid', null)}</g>`;
        face += `<g transform="translate(${f(C.x + gap)} ${EYE.y})">${eyeShape(p.eyeR || p.eye, p.openR, p.eyeScale, p.lidR == null ? p.lid : p.lidR, 'R', ids + 'lid', null)}</g>`;
        face += `<g transform="translate(${C.x} ${MOUTH.y})">${p.fx && p.fx.battery != null ? '' : mouthShape(p)}</g>`;
        face += `</g>`;
        face += screenFx(p, ids);
        face += `</g>`;
        scr += `<g clip-path="url(#${ids}screenClip)">${face}</g>`;
      }
      // face accessories (glasses, visor) ride on the screen
      if (on('acc')) for (const a of p.acc) {
        const acc = ACCESSORIES[a];
        if (acc && acc.slot === 'face') scr += `<g id="${ids}A-${a}" transform="translate(${f(p.lookX * 26)} ${f(p.lookY * 20)})">${acc.draw(p, ids)}</g>`;
      }
      if (on('screen')) {
        scr += `<path d="M${C.x - 170},${SCREEN.cy - 118} Q${C.x - 120},${SCREEN.cy - 150} ${C.x - 20},${SCREEN.cy - 146}" fill="none" stroke="#fff" stroke-width="12" stroke-linecap="round" opacity=".14"/>`;
      }
      if (!faceAway) body += `<g id="${ids}L-screen" transform="${sT}">${scr}</g>`;
    }

    // ring front + comet
    if (on('ring')) {
      let rf = `<g id="${ids}L-ring-front" filter="url(#${ids}glow)" opacity="${f(clamp(p.ringGlow, 0, 1.3))}">`;
      rf += RINGS.map(r => `<path d="${ringArc(r, p.ringTilt, true, p.ringScale)}" fill="none" stroke="${ringCol}" stroke-width="5" stroke-linecap="round"/>`).join('');
      if (p.ringComet) {
        RINGS.forEach((r, i) => {
          const ang = (p.ringPhase + i * 0.5) * Math.PI * 2;
          const [x, y, z] = ellipsePoint(r, ang, p.ringTilt, p.ringScale);
          if (z > 0) rf += `<circle cx="${f(x)}" cy="${f(y)}" r="9" fill="#fff"/>`;
        });
      }
      rf += `</g>`;
      // comet behind the body
      let rb = '';
      if (p.ringComet) RINGS.forEach((r, i) => {
        const ang = (p.ringPhase + i * 0.5) * Math.PI * 2;
        const [x, y, z] = ellipsePoint(r, ang, p.ringTilt, p.ringScale);
        if (z <= 0) rb += `<circle cx="${f(x)}" cy="${f(y)}" r="7" fill="#fff" opacity=".5"/>`;
      });
      body = body.replace(`<g id="${ids}L-ring-back"`, rb + `<g id="${ids}L-ring-back"`);
      body += rf;
    }

    // highlight
    if (on('highlight')) {
      body += `<g id="${ids}L-highlight" clip-path="url(#${ids}shellClip)">
        <ellipse cx="392" cy="318" rx="92" ry="44" transform="rotate(-34 392 318)" fill="#fff" opacity=".6" filter="url(#${ids}blur)"/>
        <ellipse cx="380" cy="314" rx="40" ry="16" transform="rotate(-34 380 314)" fill="#fff" opacity=".85"/>
      </g>`;
    }

    // head/body/charm accessories
    if (on('acc')) {
      for (const a of p.acc) {
        const acc = ACCESSORIES[a];
        if (acc && acc.slot !== 'face' && acc.draw) body += `<g id="${ids}A-${a}">${acc.draw(p, ids)}</g>`;
      }
    }

    out += `<g id="${ids}L-body" transform="${bodyT}">${body}</g>`;
    if (on('fx')) out += `<g id="${ids}L-fx">${particles(p, ids)}</g>`;

    const wh = (opts.width ? ` width="${opts.width}"` : '') + (opts.height ? ` height="${opts.height}"` : '');
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${vb}"${wh}>${defs}${out}</svg>`;
  }

  // ---------------------------------------------------------------- expressions
  const EXPRESSIONS = {
    Idle: { title_ar: 'هادية', pose: {} },
    Happy: { title_ar: 'مبسوطة', pose: { eye: 'happy', mouth: 'grin' } },
    Wink: { title_ar: 'غمزة', pose: { eyeR: 'closed', mouth: 'grin', tilt: -6 } },
    Curious: { title_ar: 'فضولية', pose: { tilt: 10, lookX: 0.35, lid: 0.0, lidR: -0.35, mouth: 'small' } },
    Worried: { title_ar: 'قلقانة', pose: { lid: 0.45, mouth: 'wavy', lookY: 0.15 } },
    Surprised: { title_ar: 'متفاجئة', pose: { eye: 'wide', mouth: 'o', sy: 1.04, sx: 0.97, y: -10 } },
    Focus: { title_ar: 'تركيز', pose: { eye: 'line', mouth: 'flat', ringGlow: 0.5, screenDim: 0.15, acc: ['glasses'] } },
    Love: { title_ar: 'امتنان', pose: { eye: 'heart', mouth: 'grin', fx: { blush: 1 } } },
    StarStruck: { title_ar: 'منبهرة', pose: { eye: 'star', mouth: 'open', mouthOpen: 0.6 } },
    Sleepy: { title_ar: 'نعسانة', pose: { eye: 'closed', mouth: 'small', screenDim: 0.4, ringGlow: 0.5, acc: ['nightcap'], fx: { zzz: 0.2 } } },
    Charging: { title_ar: 'بتشحن', pose: { eye: 'closed', fx: { battery: 0.7 }, ringColor: '#7CF5C8' } },
    Listening: { title_ar: 'بتسمع', pose: { lookX: 0.3, tilt: 6, mouth: 'small', fx: { waves: 1, wavesPhase: 0.2 } } }
  };

  // ---------------------------------------------------------------- gestures (30 frames x 100ms)
  // Each gesture: at(t) with t in [0,1) -> pose. Loops start and end on the same pose.
  const breathe = t => ({ y: Math.sin(t * Math.PI * 2) * 6, sy: 1 + Math.sin(t * Math.PI * 2) * 0.008 });
  const GESTURES = {
    Charging: {
      title_ar: 'الشحن', role_ar: 'لما الموبايل يتوصل بالشاحن',
      desc_ar: 'Vee مغمضة ومرتاحة، بطارية على الشاشة بتتملى، والحلقة المدارية بتنوّر أخضر ونقطة ضوء بتلف حواليها.',
      at: t => Object.assign(breathe(t), {
        eye: 'closed', openL: 1, openR: 1, ringColor: '#7CF5C8', ringGlow: 1.15, ringPhase: t,
        fx: { battery: 0.2 + 0.8 * ramp(t, 0.05, 0.85), batteryPulse: t * 3 },
        screenDim: 0.05
      })
    },
    Summoned: {
      title_ar: 'النداء', role_ar: 'لما المستخدم يقول "Hey Vee" أو يضغط زرارها',
      desc_ar: 'Vee سرحانة وباصة لتحت، موجات صوت توصل لودنها، تفوق بنطة صغيرة، تلف ناحية اللي بينادي وتبتسم.',
      at: t => {
        const wake = ramp(t, 0.22, 0.32), back = ramp(t, 0.86, 1);
        const jump = bump(t, 0.26, 0.46);
        const squash = bump(t, 0.2, 0.28);
        const turn = bump(t, 0.34, 0.86);
        const drowsy = (1 - wake) + back;
        return {
          y: 12 * drowsy - 46 * jump + 6 * Math.sin(t * 6.283),
          sx: 1 + 0.05 * squash - 0.03 * jump, sy: 1 - 0.06 * squash + 0.04 * jump,
          lookY: 0.32 * drowsy - 0.1 * jump, lookX: 0.45 * turn,
          tilt: 7 * turn,
          openL: drowsy > 0.5 ? 0.42 : 1.08 * blink(t, 0.62), openR: drowsy > 0.5 ? 0.42 : 1.08 * blink(t, 0.62),
          eye: (t > 0.27 && t < 0.38) ? 'wide' : 'oval',
          lid: 0.25 * drowsy,
          mouth: t < 0.27 || t > 0.9 ? 'small' : (t < 0.4 ? 'o' : 'grin'),
          fx: { waves: bump(t, 0.08, 0.42) * 1.4 > 1 ? 1 : bump(t, 0.08, 0.42) * 1.4, wavesPhase: t * 3, sparkle: bump(t, 0.3, 0.6) > 0 ? (t - 0.3) / 0.3 : 0 },
          ringPhase: t * 1.5, ringGlow: 0.7 + 0.5 * wake * (1 - back)
        };
      }
    },
    Nod: {
      title_ar: 'الموافقة', role_ar: 'تمام / اتنفذ — بديل أوضح للغمزة لما الأمر يخلص',
      desc_ar: 'إيماءتين بالراس لتحت ولفوق بعيون فرحانة، وبعدها علامة صح صغيرة تظهر جنبها.',
      at: t => {
        const n = bump(t, 0.08, 0.3) + bump(t, 0.32, 0.54);
        return Object.assign(breathe(t), {
          lookY: 0.55 * n, y: 14 * n + Math.sin(t * 6.283) * 4, tilt: 0,
          eye: t > 0.06 && t < 0.92 ? 'happy' : 'oval', mouth: 'grin',
          fx: { check: t > 0.55 && t < 0.95 ? (t - 0.55) / 0.4 : 0 }, ringPhase: t
        });
      }
    },
    Shake: {
      title_ar: 'الاعتذار', role_ar: 'مقدرتش أنفذ / مش متاح دلوقتي',
      desc_ar: 'تهز راسها يمين وشمال بلطف بعيون قلقانة وفم متموج، وبعدها ترجع لنص ابتسامة.',
      at: t => {
        const sh = Math.sin(ramp(t, 0.1, 0.62) * Math.PI * 4) * bump(t, 0.08, 0.66);
        const sad = ramp(t, 0.05, 0.15) * (1 - ramp(t, 0.8, 0.95));
        return Object.assign(breathe(t), {
          lookX: 0.6 * sh, tilt: -5 * sh, lid: 0.45 * sad, lookY: 0.12 * sad,
          mouth: sad > 0.5 ? (t < 0.68 ? 'wavy' : 'flat') : 'smile', eyeScale: 1 - 0.08 * sad,
          ringPhase: t, ringGlow: 1 - 0.3 * sad
        });
      }
    },
    Searching: {
      title_ar: 'البحث', role_ar: 'بتدوّر في الملفات / النت / الإشعارات',
      desc_ar: 'خط مسح بيعدي على الشاشة، العيون بتبص يمين وشمال وفوق، النقطة المضيئة بتلف أسرع، وفي الآخر "لقيتها" بلمعة.',
      at: t => {
        const lx = -0.5 * bump(t, 0.06, 0.3) + 0.55 * bump(t, 0.3, 0.55) + 0.3 * bump(t, 0.55, 0.78);
        const ly = -0.35 * bump(t, 0.55, 0.78);
        const found = bump(t, 0.8, 0.98);
        return Object.assign(breathe(t), {
          lookX: lx, lookY: ly, eyeScale: 0.9 + 0.2 * found, eye: found > 0.3 ? 'wide' : 'oval',
          mouth: found > 0.3 ? 'grin' : 'small', openL: blink(t, 0.29), openR: blink(t, 0.29),
          fx: { scan: t < 0.78 ? (t * 2.56) % 1 : null, sparkle: found > 0 ? (t - 0.8) / 0.18 : 0 },
          ringPhase: t * 3, ringGlow: 1.1,
          acc: ['glasses'] // reading glasses go on by themselves while searching
        });
      }
    },
    Thanks: {
      title_ar: 'الامتنان', role_ar: 'لما المستخدم يقول شكرًا أو يمدحها',
      desc_ar: 'العيون تصغر وتتحول لقلوب، خدود وردي خفيف، قلوب صغيرة تطلع لفوق، وتتمايل يمين وشمال.',
      at: t => {
        const inH = t > 0.2 && t < 0.86;
        const pop = bump(t, 0.14, 0.26) + bump(t, 0.8, 0.92);
        const k = inH ? 1 + 0.25 * bump(t, 0.2, 0.32) : 1;
        return Object.assign(breathe(t), {
          eye: inH ? 'heart' : 'oval', eyeScale: (1 - 0.85 * pop) * k,
          mouth: 'grin', tilt: 7 * Math.sin(ramp(t, 0.2, 0.86) * Math.PI * 4) * (inH ? 1 : 0),
          fx: { hearts: inH ? (t - 0.2) / 0.66 * 1.3 : null, blush: inH ? ramp(t, 0.2, 0.3) : 0 },
          ringPhase: t
        });
      }
    }
  };

  // ---------------------------------------------------------------- round 2: 9 more gestures, just for Vee
  Object.assign(GESTURES, {
    WakeUp: {
      title_ar: 'الصحيان', role_ar: 'أول ما الموبايل يتفتح الصبح، أو بعد هزّة تصحّيها',
      desc_ar: 'نايمة وشاشتها باهتة، تتمطع لفوق وتتاوب بفم مفتوح، ترمش وتفتح عينيها بالراحة، وتبتسم بلمعة صغيرة.',
      at: t => {
        const stretch = bump(t, 0.18, 0.5), awake = ramp(t, 0.5, 0.6) * (1 - ramp(t, 0.92, 1));
        const yawn = bump(t, 0.2, 0.48);
        return {
          y: 10 * (1 - awake) - 26 * stretch, sy: 1 + 0.08 * stretch - 0.04 * bump(t, 0.48, 0.56), sx: 1 - 0.04 * stretch + 0.04 * bump(t, 0.48, 0.56),
          eye: awake > 0.5 ? 'oval' : 'closed', openL: awake > 0.5 ? Math.min(1, 0.35 + awake) * blink(t, 0.66) : 1, openR: awake > 0.5 ? Math.min(1, 0.35 + awake) * blink(t, 0.66) : 1,
          mouth: yawn > 0.15 ? 'open' : awake > 0.5 ? 'grin' : 'small', mouthOpen: 1.3 * yawn,
          screenDim: 0.4 * (1 - awake), ringGlow: 0.5 + 0.6 * awake, ringPhase: t * 0.8,
          lookY: -0.25 * stretch, tilt: 4 * Math.sin(t * Math.PI * 2) * awake,
          fx: { sparkle: t > 0.62 && t < 0.86 ? (t - 0.62) / 0.24 : 0, zzz: awake < 0.3 && t < 0.2 ? t * 3 : null }
        };
      }
    },
    Dizzy: {
      title_ar: 'الدوخة', role_ar: 'لما المستخدم يحدفها من طرف الشاشة للطرف التاني أو يهز الموبايل جامد',
      desc_ar: 'جسمها بيلف في دواير صغيرة ويتمايل، عيونها لولب بيلف، فمها متموج، ونجوم صغيرة بتلف فوق راسها، وبعدين تفوق وترجع مكانها.',
      at: t => {
        const env = bump(t, 0.02, 0.86) > 0 ? Math.min(1, bump(t, 0.02, 0.86) * 1.6) : 0;
        const a = t * Math.PI * 6;
        const dz = t > 0.06 && t < 0.8;
        return {
          x: 22 * Math.cos(a) * env, y: 10 * Math.sin(a) * env, tilt: 13 * Math.sin(a) * env, lookX: 0.25 * Math.sin(a) * env,
          eye: dz ? 'spiral' : 'oval', eyeSpin: t * 1080, mouth: dz ? 'wavy' : 'smile', openL: blink(t, 0.9), openR: blink(t, 0.9),
          ringTilt: 10 * Math.sin(a * 0.5) * env, ringPhase: t * 2,
          fx: { dizzy: dz ? t : null, dizzyAmt: Math.min(1, env * 1.4) }
        };
      }
    },
    Giggle: {
      title_ar: 'الضحك', role_ar: 'نكتة، أو رد ظريف من المستخدم',
      desc_ar: 'نطات صغيرة سريعة مع ضحكة، عيون فرحانة ^^، الفم بيفتح ويقفل، وبتتهز يمين وشمال من الضحك.',
      at: t => {
        const env = bump(t, 0.05, 0.9) > 0 ? Math.min(1, bump(t, 0.05, 0.9) * 1.5) : 0;
        const hop = Math.abs(Math.sin(t * Math.PI * 8)) * env;
        return {
          y: -16 * hop, sy: 1 - 0.03 * (1 - hop) * env, sx: 1 + 0.03 * (1 - hop) * env, tilt: 6 * Math.sin(t * Math.PI * 4) * env,
          eye: env > 0.2 ? 'happy' : 'oval', mouth: 'grin', mouthOpen: 0.5 * hop, ringPhase: t * 1.5,
          fx: { blush: 0.6 * env }
        };
      }
    },
    Peek: {
      title_ar: 'البصبصة', role_ar: 'إشعار جديد وصل — Vee بتبص عليه بفضول',
      desc_ar: 'تميل على جنب كأنها بتبص من ورا حيطة، عيونها تضيق بفضول، ترمش، وبعدين تتعدل وتبتسم.',
      at: t => {
        const lean = bump(t, 0.06, 0.82) > 0 ? Math.min(1, bump(t, 0.06, 0.82) * 1.5) : 0;
        return Object.assign(breathe(t), {
          x: 40 * lean, tilt: 22 * lean, lookX: 0.85 * lean, lookY: -0.1 * lean,
          lid: -0.25 * lean, eyeScale: 1 - 0.1 * lean, openL: blink(t, 0.45), openR: blink(t, 0.45),
          mouth: lean > 0.5 ? 'small' : 'smile', eye: t > 0.84 ? 'happy' : 'oval', ringPhase: t
        });
      }
    },
    Spin: {
      title_ar: 'اللفة', role_ar: 'احتفال كبير: هدف اتحقق، أو أول مرة تلبس طقم جديد',
      desc_ar: 'تنط ولفة كاملة حوالين نفسها (الشاشة تختفي ورا وترجع من الناحية التانية)، والحلقات بتميل معاها، وتنزل بلمعة.',
      at: t => {
        const turn = ease(ramp(t, 0.12, 0.7));
        const up = bump(t, 0.08, 0.74);
        return {
          spin: turn % 1, y: -50 * up + 8 * bump(t, 0.74, 0.86), sy: 1 - 0.05 * bump(t, 0.04, 0.12) + 0.03 * up, sx: 1 + 0.05 * bump(t, 0.04, 0.12),
          ringTilt: 14 * up, ringPhase: t * 3, eye: t > 0.72 ? 'happy' : 'oval', mouth: 'grin',
          fx: { sparkle: t > 0.7 && t < 0.96 ? (t - 0.7) / 0.26 : 0 }
        };
      }
    },
    Shy: {
      title_ar: 'الكسوف', role_ar: 'لما المستخدم يمدحها جامد أو يقولها بحبك',
      desc_ar: 'تبص لتحت وعلى جنب، خدود وردي، تتمايل بخجل، تبص بصة سريعة لفوق وترجع تتكسف تاني.',
      at: t => {
        const shy = Math.min(1, bump(t, 0.04, 0.94) * 1.6);
        const glance = bump(t, 0.42, 0.58);
        return Object.assign(breathe(t), {
          lookY: (0.35 - 0.45 * glance) * shy, lookX: -0.35 * shy, tilt: (-8 + 3 * Math.sin(t * Math.PI * 6)) * shy,
          eye: shy > 0.3 && glance < 0.5 ? 'happy' : 'oval', eyeScale: 1 - 0.15 * shy, openL: blink(t, 0.5), openR: blink(t, 0.5),
          mouth: shy > 0.3 ? 'cat' : 'smile', mouthW: 0.8, ringGlow: 1 - 0.2 * shy, ringPhase: t,
          fx: { blush: shy }
        });
      }
    },
    Dance: {
      title_ar: 'الرقص', role_ar: 'وأنت بتشغل مزيكا (ولو لابسة السماعة بتنبض مع الإيقاع)',
      desc_ar: '٤ نبضات على الإيقاع: تنط وتميل يمين وشمال، عيون فرحانة، نوتات مزيكا بتطلع، والحلقة بتنور مع كل نبضة.',
      at: t => {
        const beat = Math.pow(Math.abs(Math.cos(t * Math.PI * 4)), 6);
        return {
          y: -18 * Math.abs(Math.sin(t * Math.PI * 4)), tilt: 11 * Math.sin(t * Math.PI * 4), lookX: 0.3 * Math.sin(t * Math.PI * 4),
          sy: 1 - 0.035 * beat, sx: 1 + 0.035 * beat, eye: 'happy', mouth: 'grin', mouthOpen: 0.3 * beat,
          ringGlow: 0.8 + 0.5 * beat, ringScale: 1 + 0.04 * beat, ringPhase: t * 2, beat,
          fx: { notes: t }
        };
      }
    },
    LowBattery: {
      title_ar: 'البطارية الضعيفة', role_ar: 'البطارية أقل من ١٥٪',
      desc_ar: 'تعبانة ومهدلة لتحت، عيون نص مقفولة، بطارية حمرا بتنبض على الشاشة، الحلقة بترعش، وتاخد نفس طويل.',
      at: t => {
        const sigh = bump(t, 0.4, 0.66);
        const flick = 0.35 + 0.15 * Math.sin(t * Math.PI * 14) + 0.1 * Math.sin(t * Math.PI * 34);
        return {
          y: 12 + 4 * Math.sin(t * Math.PI * 2) - 6 * sigh, sy: 0.97 + 0.04 * sigh, sx: 1.02 - 0.02 * sigh,
          lookY: 0.25, eye: 'oval', openL: 0.45 * blink(t, 0.8, 0.12), openR: 0.45 * blink(t, 0.8, 0.12), lid: 0.3,
          screenDim: 0.25, ringGlow: flick, ringPhase: t * 0.4,
          fx: { battery: 0.12, batteryColor: '#FF5A6A', batteryPulse: t * 2 }
        };
      }
    },
    Waiting: {
      title_ar: 'الانتظار', role_ar: 'مستنية رد المستخدم أو تأكيده',
      desc_ar: 'تبص للمستخدم، وبدل الفم تلات نقط بتنط زي «بيكتب…»، وتلف عينيها لفوق وترجع، وترمش بصبر.',
      at: t => {
        const roll = bump(t, 0.45, 0.7);
        return Object.assign(breathe(t), {
          eyeY: -26 * roll, eyeX: 30 * Math.sin(roll * Math.PI), openL: blink(t, 0.2) * (1 - 0.15 * roll), openR: blink(t, 0.2) * (1 - 0.15 * roll),
          tilt: 4 * Math.sin(t * Math.PI * 2), ringPhase: t,
          fx: { dots: t, battery: null }, mouth: 'none'
        });
      }
    }
  });

  // idle loop used by the live preview (seconds-based)
  function idleAt(sec) {
    const t = (sec % 6) / 6;
    const bl = Math.min(blink(t, 0.35, 0.03), blink(t, 0.83, 0.03));
    return { y: Math.sin(sec * 1.3) * 8, sy: 1 + Math.sin(sec * 1.3) * 0.008, ringPhase: sec / 5, openL: bl, openR: bl };
  }

  /** viewBox for the classic 640x360 gesture frame with face centre (320,180) and diameter `d` px. */
  function gestureViewBox(d) {
    d = d || 200;
    const scale = (2 * C.r) / d; // world units per pixel
    const w = 640 * scale, h = 360 * scale;
    return `${f(C.x - w / 2)} ${f(C.y - h / 2)} ${f(w)} ${f(h)}`;
  }

  return {
    SPEC, ACCESSORIES, EXPRESSIONS, GESTURES,
    LAYERS: ['shadow', 'ring', 'ears', 'shell', 'screen', 'face', 'highlight', 'acc', 'fx'],
    defaultPose, pose, render, idleAt, gestureViewBox, mix, earPos,
    GESTURE_FRAME: { width: 640, height: 360, frames: 30, frame_ms: 100, face_cx: 320, face_cy: 180, face_diameter: 200 },
    // building blocks, used by tools/rive_kit.js to export clean layers for Rive
    _parts: { eyeShape, mouthShape, particles, screenFx, ellipsePoint, ringArc, RINGS, C, EYE, MOUTH, SCREEN, EAR }
  };
});
