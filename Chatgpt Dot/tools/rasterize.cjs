const fs = require('fs');
const path = require('path');
const sharp = require('sharp');
const [src,out] = process.argv.slice(2);
(async () => {
 for (const f of fs.readdirSync(src).filter(f => f.endsWith('.svg'))) {
  await sharp(path.join(src,f)).png().toFile(path.join(out,f.replace('.svg','.png')));
 }
})().catch(e => {console.error(e); process.exit(1);});
