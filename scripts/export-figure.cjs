// Export a self-contained SVG, either standalone or embedded in an HTML design.
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const sharp = require('sharp');

async function run() {
  const [source, prefix, mm, resolution='300'] = process.argv.slice(2);
  const dpi = Number(resolution), width = Math.ceil(Number(mm) * dpi / 25.4);
  if (!prefix || !Number.isFinite(width) || width < 1 || !Number.isInteger(dpi) || dpi < 300)
    throw Error('Usage: node export-figure.cjs input.svg|html output-stem width-mm [dpi>=300]');
  const vector = prefix + '.svg', raster = prefix + '.png';
  const same = path.resolve(source) === path.resolve(vector);
  if ((!same && fs.existsSync(vector)) || fs.existsSync(raster))
    throw Error('Choose a new output stem to preserve existing files.');
  let svg;
  if (path.extname(source).toLowerCase() === '.svg') {
    svg = fs.readFileSync(source,'utf8');
  } else {
    const {chromium} = require('playwright');
    const executablePath = [process.env.CHROME_PATH,chromium.executablePath(),
      'C:/Program Files/Google/Chrome/Application/chrome.exe',
      'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find(x => x && fs.existsSync(x));
    const browser = await chromium.launch({executablePath});
    try {
      const page = await browser.newPage({offline:true, javaScriptEnabled:false});
      await page.goto(pathToFileURL(path.resolve(source)).href);
      const figure = page.locator('svg[data-figure]');
      if (await figure.count() !== 1) throw Error('Mark exactly one self-contained SVG with data-figure.');
      svg = await figure.evaluate(el => new XMLSerializer().serializeToString(el));
    } finally { await browser.close(); }
  }
  if (!/\bviewBox\s*=/.test(svg) || /<(?:script|foreignObject)\b|\b(?:href|src)\s*=\s*["'](?!#|data:image\/(?:png|jpeg);base64,)|@import|url\(\s*["']?(?:https?:|file:|\/\/)/i.test(svg))
    throw Error('Use a static SVG with a viewBox and self-contained assets.');
  const data = Buffer.from(svg);
  const meta = await sharp(data).metadata();
  if (meta.format !== 'svg' || !meta.width) throw Error('Expected a scalable SVG.');
  const density = Math.ceil(72 * width / meta.width);
  const png = await sharp(data,{density:Math.max(72,density)}).resize({width})
    .withMetadata({density:dpi}).png().toBuffer();
  if (!same) fs.writeFileSync(vector, data, {flag:'wx'});
  fs.writeFileSync(raster, png, {flag:'wx'});
  console.log(`${width} px at ${dpi} dpi`);
}
run().catch(err => {console.error(err.message); process.exitCode=1;});
