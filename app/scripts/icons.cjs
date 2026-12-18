// Génère les icônes PNG de l'appli à partir de dessins SVG, avec le navigateur de Playwright.
// Usage : node scripts/icons.cjs (depuis app/). Les PNG produits sont commités.
const { chromium } = require('playwright');
const path = require('path');

const out = path.join(__dirname, '..', 'public', 'icons');
const svg = (rounded, scale) => `
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect width="512" height="512" rx="${rounded ? 112 : 0}" fill="#1f4e8c"/>
  <g transform="translate(256 256) scale(${scale}) translate(-256 -256)">
    <text x="256" y="352" font-size="290" text-anchor="middle" fill="#f4c542"
      font-family="DejaVu Sans, Arial, sans-serif" font-weight="700">F</text>
  </g>
</svg>`;

const targets = [
  { file: 'icon-192.png', size: 192, rounded: true, scale: 1 },
  { file: 'icon-512.png', size: 512, rounded: true, scale: 1 },
  // « maskable » : fond plein, dessin dans la zone sûre centrale (Android découpe l'icône)
  { file: 'icon-maskable-512.png', size: 512, rounded: false, scale: 0.75 },
  { file: 'apple-touch-icon.png', size: 180, rounded: false, scale: 0.85 },
];

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  for (const t of targets) {
    await page.setViewportSize({ width: t.size, height: t.size });
    await page.setContent(`<html><body style="margin:0">${svg(t.rounded, t.scale).replace('<svg ', `<svg width="${t.size}" height="${t.size}" `)}</body></html>`);
    await page.screenshot({ path: path.join(out, t.file), omitBackground: true });
    console.log(t.file);
  }
  await browser.close();
})();
