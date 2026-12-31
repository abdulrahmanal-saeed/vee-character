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
      ringPhase: 0, ringGlow: 1, ringColor: null, ringTilt: 0, ringComet: true,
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

  function ellipsePoint(ring, ang, extraRot) {
    const a = (ring.rot + extraRot) * Math.PI / 180;
    const px = ring.rx * Math.cos(ang), py = ring.ry * Math.sin(ang);
    return [C.x + px * Math.cos(a) - py * Math.sin(a), C.y + (ring.dy || 0) + px * Math.sin(a) + py * Math.cos(a), Math.sin(ang)];
  }
  function ringArc(ring, extraRot, front) {
    // front half = local angles 0..PI (lower half of the ellipse, crossing in front)
    const pts = [];
    const a0 = front ? 0 : Math.PI, a1 = front ? Math.PI : Math.PI * 2;
    for (let i = 0; i <= 48; i++) {
      const [x, y] = ellipsePoint(ring, lerp(a0, a1, i / 48), extraRot);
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

  /** Where an ear sits for a pose (used by the ears and by ear accessories). */
  function earPos(p, side) {
    const s = side === 'L' ? -1 : 1;
    const toward = s * p.lookX > 0; // ear on the side the face turns to
    const k = toward ? 1 - 0.45 * Math.abs(p.lookX) : 1;
    const cx = C.x + s * EAR.dx * (toward ? 1 + 0.06 * Math.abs(p.lookX) : 1 - 0.12 * Math.abs(p.lookX)) + p.lookX * 24;
    return { cx, cy: C.y + p.lookY * 20, k, s };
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
      slot: 'face', title_ar: 'نضارة القراءة', when_ar: 'وضع القراءة / الملخصات',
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
    beanie: {
      slot: 'head', title_ar: 'طاقية صوف', when_ar: 'برد / الشتا',
      draw: () => `<g>
          <path d="M262,342 C255,182 380,140 500,140 C620,140 745,182 738,342 Z" fill="#E9A23B"/>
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
      slot: 'face', title_ar: 'نضارة شمس', when_ar: 'صيف / شمس قوية',
      draw: (p, ids) => `<g>
          <defs><linearGradient id="${ids}lens" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5b3f9e"/><stop offset=".55" stop-color="#2a1d52"/><stop offset="1" stop-color="#e26aa0"/></linearGradient></defs>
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
      slot: 'ears', title_ar: 'سماعة مزيكا', when_ar: 'بتشغل مزيكا أو بودكاست',
      draw: p => {
        const L = earPos(p, 'L'), R = earPos(p, 'R');
        const cup = e => `<rect x="${f(e.cx - (EAR.rx + 22) * e.k)}" y="${f(e.cy - 112)}" width="${f(2 * (EAR.rx + 22) * e.k)}" height="224" rx="${f(40 * e.k)}" fill="#2b2840"/>
          <rect x="${f(e.cx - (EAR.rx + 6) * e.k)}" y="${f(e.cy - 90)}" width="${f(2 * (EAR.rx + 6) * e.k)}" height="180" rx="${f(32 * e.k)}" fill="none" stroke="${mix(p.accent, '#ffffff', 0.35)}" stroke-width="8"/>`;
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
      const g = mix('#3ddc97', SPEC.charge, 0.15);
      s += `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="14" fill="none" stroke="${SPEC.eye}" stroke-width="7" opacity=".85"/>`;
      s += `<rect x="${x + w + 4}" y="${y + 15}" width="10" height="20" rx="4" fill="${SPEC.eye}" opacity=".85"/>`;
      s += `<rect x="${x + 9}" y="${y + 9}" width="${f((w - 18) * lv)}" height="${h - 18}" rx="7" fill="${g}" filter="url(#${ids}glow)"/>`;
      s += `<path transform="translate(${C.x} ${y + h / 2}) scale(.9)" d="M6,-22 L-14,4 L0,4 L-6,22 L14,-4 L0,-4 Z" fill="#ffffff" opacity="${f(0.6 + 0.4 * Math.sin((fx.batteryPulse || 0) * Math.PI * 2))}"/>`;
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
    const ringCol = p.ringColor || mix(A, '#ffffff', 0.7);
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
        RINGS.map(r => `<path d="${ringArc(r, p.ringTilt, false)}" fill="none" stroke="${ringCol}" stroke-width="4"/>`).join('') + `</g>`;
    }
    // ears (behind the shell edge, follow the look direction)
    const ear = (side) => {
      const { cx, cy, k, s } = earPos(p, side);
      return `<g id="${ids}L-ear-${side}">
        <ellipse cx="${f(cx)}" cy="${f(cy)}" rx="${f(EAR.rx * k)}" ry="${EAR.ry}" fill="url(#${ids}silver)"/>
        <ellipse cx="${f(cx + s * 10 * k)}" cy="${f(cy)}" rx="${f(EAR.rx * 0.55 * k)}" ry="${f(EAR.ry * 0.78)}" fill="none" stroke="#9c9ca8" stroke-width="4" opacity=".7"/>
        <ellipse cx="${f(cx - s * 14 * k)}" cy="${f(cy - 40)}" rx="${f(8 * k)}" ry="38" fill="#fff" opacity=".8"/></g>`;
    };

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

    if (on('ears')) body += ear('L') + ear('R');

    // screen + face
    if (on('screen') || on('face') || on('acc')) {
      const sdx = p.lookX * 72, sdy = p.lookY * 52;
      const ssx = 1 - 0.12 * Math.abs(p.lookX), ssy = 1 - 0.1 * Math.abs(p.lookY);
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
      body += `<g id="${ids}L-screen" transform="${sT}">${scr}</g>`;
    }

    // ring front + comet
    if (on('ring')) {
      let rf = `<g id="${ids}L-ring-front" filter="url(#${ids}glow)" opacity="${f(clamp(p.ringGlow, 0, 1.3))}">`;
      rf += RINGS.map(r => `<path d="${ringArc(r, p.ringTilt, true)}" fill="none" stroke="${ringCol}" stroke-width="5" stroke-linecap="round"/>`).join('');
      if (p.ringComet) {
        RINGS.forEach((r, i) => {
          const ang = (p.ringPhase + i * 0.5) * Math.PI * 2;
          const [x, y, z] = ellipsePoint(r, ang, p.ringTilt);
          if (z > 0) rf += `<circle cx="${f(x)}" cy="${f(y)}" r="9" fill="#fff"/>`;
        });
      }
      rf += `</g>`;
      // comet behind the body
      let rb = '';
      if (p.ringComet) RINGS.forEach((r, i) => {
        const ang = (p.ringPhase + i * 0.5) * Math.PI * 2;
        const [x, y, z] = ellipsePoint(r, ang, p.ringTilt);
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
    Focus: { title_ar: 'تركيز', pose: { eye: 'line', mouth: 'flat', ringGlow: 0.5, screenDim: 0.15 } },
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
          ringPhase: t * 3, ringGlow: 1.1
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
    GESTURE_FRAME: { width: 640, height: 360, frames: 30, frame_ms: 100, face_cx: 320, face_cy: 180, face_diameter: 200 }
  };
});
