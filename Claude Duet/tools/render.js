#!/usr/bin/env node
/*
 * Builds everything visual in "Claude Duet" from rig/vee-rig.js:
 *   assets/gestures/*.gif      new gestures (640x360, 30 frames x 100ms, face centre 320,180, diameter 200)
 *   concepts/*.png             concept sheets
 *   rig/vee-rig.svg            static layered SVG (default pose, every layer has an id)
 *
 * Needs: Node 18+, `npm i @resvg/resvg-js` (SVG -> PNG), and ffmpeg on PATH (PNG frames -> GIF).
 * Run from the repo root:   node "Claude Duet/tools/render.js"
 */
const fs = require('fs');
const path = require('path');
const os = require('os');
const { execFileSync } = require('child_process');
const { Resvg } = require('@resvg/resvg-js');

const ROOT = path.resolve(__dirname, '..');
const V = require(path.join(ROOT, 'rig', 'vee-rig.js'));
const ORIGINAL = path.resolve(ROOT, '..', 'Main Character', 'assets', 'base', 'vee.png');
const out = p => { const f = path.join(ROOT, p); fs.mkdirSync(path.dirname(f), { recursive: true }); return f; };

function png(svg, w, bg) {
  return new Resvg(svg, { fitTo: { mode: 'width', value: w }, background: bg || undefined }).render().asPng();
}
const inner = svg => svg.replace(/^<svg[^>]*>/, '').replace(/<\/svg>$/, '');
const cell = (svg, x, y, s = 1000) => `<g transform="translate(${x} ${y})"><svg width="${s}" height="${s}" viewBox="0 0 1000 1000">${inner(svg)}</svg></g>`;

function sheet(cells, cols, file, width, bg = '#ffffff') {
  const rows = Math.ceil(cells.length / cols);
  const body = cells.map((svg, i) => cell(svg, (i % cols) * 1000, Math.floor(i / cols) * 1000)).join('');
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${cols * 1000} ${rows * 1000}"><rect width="100%" height="100%" fill="${bg}"/>${body}</svg>`;
  fs.writeFileSync(out(file), png(svg, width));
  console.log('wrote', file);
}

// ---------------------------------------------------------------- static layered SVG
fs.writeFileSync(out('rig/vee-rig.svg'), V.render({}, { id: 'vee', width: 1000, height: 1000 }));
console.log('wrote rig/vee-rig.svg');

// ---------------------------------------------------------------- concept 1: screen-driven face on the original render
if (fs.existsSync(ORIGINAL)) {
  const S = 427 / 300, T = 800 - 500 * S; // rig world -> original 1600 canvas (shell centre 800, r 427)
  const poses = [{}, V.EXPRESSIONS.Happy.pose, V.EXPRESSIONS.Love.pose, V.EXPRESSIONS.Focus.pose,
    V.EXPRESSIONS.Worried.pose, V.EXPRESSIONS.StarStruck.pose, V.EXPRESSIONS.Charging.pose, { eyeR: 'closed', mouth: 'grin' }];
  const body = poses.map((p, i) => {
    const face = inner(V.render(p, { id: 'h' + i, layers: ['screen', 'face'] }));
    return `<g transform="translate(${(i % 4) * 1200 - 200} ${Math.floor(i / 4) * 1100 - 250})"><image href="${ORIGINAL}" width="1600" height="1600"/><g transform="translate(${T} ${T}) scale(${S})">${face}</g></g>`;
  }).join('');
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4800 2200"><rect width="100%" height="100%" fill="#ffffff"/>${body}</svg>`;
  fs.writeFileSync(out('concepts/01-screen-face-on-original.png'), png(svg, 2000));
  console.log('wrote concepts/01-screen-face-on-original.png');
}

// ---------------------------------------------------------------- concept 2: layered rig, exploded
const layerCells = [
  V.render({}, { id: 'x0', layers: ['shadow'] }),
  V.render({}, { id: 'x1', layers: ['ring'] }),
  V.render({}, { id: 'x2', layers: ['shell'] }),
  V.render({}, { id: 'x3', layers: ['ears'] }),
  V.render({}, { id: 'x4', layers: ['screen'] }),
  V.render({}, { id: 'x5', layers: ['face'] }).replace('</defs>', '</defs><rect x="250" y="310" width="500" height="380" rx="150" fill="#2a2640"/>'),
  V.render({}, { id: 'x6', layers: ['highlight'] }).replace('</defs>', '</defs><circle cx="500" cy="500" r="300" fill="#8f84c4"/>'),
  V.render({ acc: ['headset'] }, { id: 'x7', layers: ['acc'] }),
  V.render({ acc: ['headset'] }, { id: 'x8' })
];
sheet(layerCells, 9, 'concepts/02-layered-rig.png', 2250, '#f4f2f8');

// ---------------------------------------------------------------- concept 3: face language
const exprNames = Object.keys(V.EXPRESSIONS);
sheet(exprNames.map((n, i) => V.render(V.EXPRESSIONS[n].pose, { id: 'e' + i })), 4, 'concepts/03-face-language.png', 1600);

// ---------------------------------------------------------------- concept 4: wardrobe
const accNames = Object.keys(V.ACCESSORIES);
sheet(accNames.map((a, i) => V.render({ acc: [a], eye: a === 'nightcap' ? 'closed' : 'oval', screenDim: a === 'nightcap' ? 0.3 : 0 }, { id: 'a' + i })), 3, 'concepts/04-wardrobe.png', 1500);

// ---------------------------------------------------------------- concept 5: colour themes (5 current + 2 proposed)
const themeNames = Object.keys(V.SPEC.themes);
sheet(themeNames.map((k, i) => V.render({ accent: V.SPEC.themes[k] }, { id: 't' + i })), 7, 'concepts/05-themes.png', 2100);

// ---------------------------------------------------------------- new gestures -> GIF
const G = V.GESTURE_FRAME;
const vb = V.gestureViewBox(G.face_diameter);
let ffmpegOk = true;
try { execFileSync('ffmpeg', ['-version'], { stdio: 'ignore' }); } catch (e) { ffmpegOk = false; console.warn('ffmpeg not found: GIFs skipped'); }
const contact = [];
for (const [name, g] of Object.entries(V.GESTURES)) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'vee-' + name + '-'));
  for (let i = 0; i < G.frames; i++) {
    const svg = V.render(g.at(i / G.frames), { id: 'g', viewBox: vb, width: G.width, height: G.height, bg: 'studio' });
    fs.writeFileSync(path.join(dir, `f${String(i).padStart(2, '0')}.png`), png(svg, G.width));
    if ([0, 7, 13, 19, 25].includes(i)) contact.push({ name, i, svg });
  }
  if (ffmpegOk) {
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', String(1000 / G.frame_ms), '-i', path.join(dir, 'f%02d.png'),
      '-vf', 'split[a][b];[a]palettegen=max_colors=256:stats_mode=full[p];[b][p]paletteuse=dither=sierra2_4a',
      '-loop', '0', out(`assets/gestures/${name}.gif`)]);
    console.log('wrote', `assets/gestures/${name}.gif`);
  }
  fs.rmSync(dir, { recursive: true, force: true });
}

// contact sheet of the new gestures: 5 frames per gesture
{
  const names = Object.keys(V.GESTURES);
  const W = 640, H = 360;
  const body = contact.map((c, k) => {
    const row = names.indexOf(c.name), col = [0, 7, 13, 19, 25].indexOf(c.i);
    return `<g transform="translate(${col * W} ${row * H})"><svg width="${W}" height="${H}" viewBox="${vb}">${inner(c.svg.replace(/id="g-/g, `id="k${k}-`).replace(/url\(#g-/g, `url(#k${k}-`))}</svg></g>`;
  }).join('');
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${5 * W} ${names.length * H}">${body}</svg>`;
  fs.writeFileSync(out('concepts/06-new-gestures-frames.png'), png(svg, 1600));
  console.log('wrote concepts/06-new-gestures-frames.png');
}
