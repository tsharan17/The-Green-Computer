// Renders the 1200x630 link-preview image (public/og-image.png) from the brand: the logo, kelly
// green on white, IBM Plex Sans, and the landing page's own words. Re-run after changing them:
//   cd frontend && node scripts/og-image.mjs
import { chromium } from "@playwright/test";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const here = path.dirname(fileURLToPath(import.meta.url));
// Embedded as data URLs: a page set from a string cannot load file:// fonts.
const font = (w) =>
  "data:font/woff2;base64," +
  readFileSync(path.join(here, `../node_modules/@fontsource/ibm-plex-sans/files/ibm-plex-sans-latin-${w}-normal.woff2`)).toString("base64");
const out = path.join(here, "../public/og-image.png");

const logo = `<svg width="88" height="88" viewBox="0 0 32 32"><rect x="1" y="1" width="30" height="30" rx="7" fill="#4cbb17"/>
<g stroke="#0b2205" stroke-width="1.6" stroke-linecap="round" fill="none"><path d="M11 6v3M16 6v3M21 6v3M11 23v3M16 23v3M21 23v3M6 11h3M6 16h3M6 21h3M23 11h3M23 16h3M23 21h3"/>
<rect x="9" y="9" width="14" height="14" rx="2.5"/></g><path d="M12 20c0-5 3-8 8-8 0 5-3 8-8 8z" fill="#0b2205"/></svg>`;

const chips = ["Speed", "Memory", "Power and energy", "Heat and throttling", "Cost and carbon", "What to change"];

const html = `<!doctype html><html><head><style>
@font-face { font-family: Plex; font-weight: 400; src: url(${font(400)}); }
@font-face { font-family: Plex; font-weight: 600; src: url(${font(600)}); }
@font-face { font-family: Plex; font-weight: 700; src: url(${font(700)}); }
* { box-sizing: border-box; margin: 0; }
body { width: 1200px; height: 630px; font-family: Plex, sans-serif; color: #13210f; background: #ffffff; overflow: hidden; }
.frame { position: absolute; inset: 0; padding: 64px 72px; display: flex; flex-direction: column;
  background: radial-gradient(900px 520px at 105% 110%, #edf7e6 0%, #ffffff 70%); border-left: 18px solid #4cbb17; }
.brand { display: flex; align-items: center; gap: 22px; font-size: 38px; font-weight: 600; }
h1 { margin-top: 54px; font-size: 66px; line-height: 1.08; font-weight: 700; letter-spacing: -0.5px; max-width: 980px; }
h1 em { display: block; font-style: normal; color: #2a7310; }
.chips { margin-top: auto; display: flex; flex-wrap: wrap; gap: 12px; max-width: 900px; }
.chip { font-size: 23px; padding: 8px 18px; border: 2px solid #c3cfbb; border-radius: 999px; color: #56634f; background: #fff; }
.tag { position: absolute; right: 72px; top: 72px; font-size: 24px; font-weight: 600; color: #0b2205; background: #4cbb17; padding: 10px 20px; border-radius: 6px; }
</style></head><body><div class="frame">
<div class="brand">${logo}<span>The Green Computer</span></div>
<div class="tag">Free while in early access</div>
<h1>Will your AI model run on your hardware? <em>Find out before you build it.</em></h1>
<div class="chips">${chips.map((c) => `<span class="chip">${c}</span>`).join("")}</div>
</div></body></html>`;

// Uses an installed Chrome or Edge when Playwright's own browser is not downloaded (OG_BROWSER=chrome|msedge).
const browser = await chromium.launch(process.env.OG_BROWSER ? { channel: process.env.OG_BROWSER } : {});
const page = await browser.newPage({ viewport: { width: 1200, height: 630 } });
await page.setContent(html, { waitUntil: "load" });
await page.evaluate(async () => {
  await document.fonts.ready;
  if (!document.fonts.check('700 66px Plex')) throw new Error("IBM Plex Sans did not load");
});
await page.screenshot({ path: out, type: "png" });
await browser.close();
console.log(`wrote ${out}`);
