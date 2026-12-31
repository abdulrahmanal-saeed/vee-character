#!/usr/bin/env node
/*
 * Textures for the 3D Vee, drawn from rig/vee-rig.js:
 *   3d/textures/face.png              default screen (used inside vee.glb)
 *   3d/textures/face-<Expression>.png one per expression (for apps that swap textures)
 *   3d/textures/shadow.png            soft floor shadow
 * The screen texture covers the screen rectangle of the rig: x 271..729, y 331..669 (458 x 338 world units).
 * Run from the repo root (needs @resvg/resvg-js):  node "Claude Duet/tools/textures_3d.js"
 */
const fs = require('fs');
const path = require('path');
const { Resvg } = require('@resvg/resvg-js');
const ROOT = path.resolve(__dirname, '..');
const V = require(path.join(ROOT, 'rig', 'vee-rig.js'));
const OUT = path.join(ROOT, '3d', 'textures');
fs.mkdirSync(OUT, { recursive: true });

const SCREEN_VB = '271 331 458 338';
const W = 1024, H = Math.round(1024 * 338 / 458);
function faceSvg(pose) {
  // the 3D model turns and moves by itself, so the face is drawn front-on and centred
  const p = Object.assign({}, pose, { x: 0, y: 0, tilt: 0, sx: 1, sy: 1, lookX: 0, lookY: 0, spin: null });
  p.acc = (p.acc || []).filter(a => V.ACCESSORIES[a] && V.ACCESSORIES[a].slot === 'face');
  return V.render(p, { id: 'tex', layers: ['screen', 'face', 'acc'], viewBox: SCREEN_VB, width: W, height: H });
}
const png = svg => new Resvg(svg, { fitTo: { mode: 'width', value: W } }).render().asPng();

fs.writeFileSync(path.join(OUT, 'face.png'), png(faceSvg({})));
for (const [k, e] of Object.entries(V.EXPRESSIONS)) fs.writeFileSync(path.join(OUT, `face-${k}.png`), png(faceSvg(e.pose)));
const shadow = `<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512"><defs><radialGradient id="s" cx=".5" cy=".5" r=".5">
  <stop offset="0" stop-color="#3a3550" stop-opacity=".55"/><stop offset=".6" stop-color="#3a3550" stop-opacity=".2"/><stop offset="1" stop-color="#3a3550" stop-opacity="0"/></radialGradient></defs>
  <rect width="512" height="512" fill="url(#s)"/></svg>`;
fs.writeFileSync(path.join(OUT, 'shadow.png'), new Resvg(shadow).render().asPng());
module.exports = { faceSvg, SCREEN_VB, W, H };
console.log('3D textures written to 3d/textures (face + ' + Object.keys(V.EXPRESSIONS).length + ' expressions + shadow)');
