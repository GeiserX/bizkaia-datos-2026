// Headless browser test of the dashboard: loads it from a static server, drives the
// interactions, checks that no figure appears outside a numbers.json button or a
// pipeline-table element, and saves screenshots.
//
//   python3 -m http.server 8765 --bind 127.0.0.1 --directory site/dashboard &
//   node site/dashboard/tools/test_dashboard.mjs http://127.0.0.1:8765/ entregas/a-dashboard/screens
//
// Playwright comes from PLAYWRIGHT_DIR (default: node_modules in the repo root; `npm install playwright`).
import { createRequire } from 'node:module';
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';

const require = createRequire(import.meta.url);
const pwDir = process.env.PLAYWRIGHT_DIR || join(process.cwd(), 'node_modules');
const { chromium } = require(join(pwDir, 'playwright'));

const BASE = process.argv[2] || 'http://127.0.0.1:8765/';
const OUT = process.argv[3] || 'entregas/a-dashboard/screens';
mkdirSync(OUT, { recursive: true });

const failures = [];
// Section screenshots: unstick the header and park the pointer so neither paints over the content.
async function shot(page, sel, file) {
  await page.mouse.move(2, 2);
  await page.addStyleTag({ content: '.top{position:static!important}' });
  await page.evaluate(() => { const t = document.getElementById('tip'); if (t) t.hidden = true; });
  await page.locator(sel).screenshot({ path: join(OUT, file) });
}
const check = (ok, msg) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}`); if (!ok) failures.push(msg); };

// Finds digits in visible text that is not a numbers.json button or a pipeline-table element.
function strayDigits() {
  const SKIP = 'svg, .num, [data-src], table, .tip, #q-list, code, a, script, style, noscript, .chip, .lb, output, .pop, option, #legend-tix, title';
  const ALLOW = [/(?<!\d)(19|20)\d\d(?!\d)/g, /\bA\d{2,4}\b/g, /\bAV111\b/g, /Bidai 50 \/ 70 \/ Oro|Gazte 70 \/ Gazte Oro|Bidai 50|Bidai 70|Gazte 70/g, /= 100\b/g, /\bD3(?!\d)/g];
  const out = [];
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = w.nextNode())) {
    const el = n.parentElement;
    if (!el || el.closest(SKIP)) continue;
    if (el.closest('[hidden]')) continue;
    let s = n.textContent;
    ALLOW.forEach((re) => { s = s.replace(re, ''); });
    if (/\d/.test(s)) out.push(n.textContent.trim().slice(0, 120));
  }
  return out;
}

const browser = await chromium.launch();
try {
  // ---------- desktop ----------
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, colorScheme: 'dark', deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  const errors = []; const external = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('request', (r) => { const u = new URL(r.url()); if (!['127.0.0.1', 'localhost'].includes(u.hostname) && u.protocol !== 'data:') external.push(r.url()); });
  await page.goto(BASE, { waitUntil: 'networkidle' });
  await page.waitForSelector('html[data-ready="1"]', { timeout: 15000 });
  await page.waitForTimeout(2500); // let entry animations finish before screenshots
  check(errors.length === 0, `no console or page errors (${errors.join(' | ')})`);
  check(external.length === 0, `no request leaves the local server (${external.join(', ')})`);

  const nums = await page.$$eval('.num[data-n]', (els) => els.map((e) => e.dataset.n));
  const ids = new Set(await page.evaluate(async () => (await (await fetch('data/numbers.json')).json()).map((e) => e.id)));
  check(nums.length > 50 && nums.every((n) => ids.has(n)), `${nums.length} figures in the text, all ids found in numbers.json`);

  // positive control: the stray-digit check must catch a planted number
  const planted = await page.evaluate((fn) => {
    const p = document.createElement('p'); p.id = 'planted'; p.textContent = 'Hay 123 viajes'; document.querySelector('#main').append(p);
    const r = new Function(`return (${fn})()`)(); p.remove(); return r;
  }, strayDigits.toString());
  check(planted.some((s) => s.includes('123')), 'stray-digit check fires on a planted "123" (positive control)');
  const stray = await page.evaluate((fn) => new Function(`return (${fn})()`)(), strayDigits.toString());
  check(stray.length === 0, `no figure outside numbers.json or a pipeline table, ES (${JSON.stringify(stray)})`);

  check((await page.textContent('h1')).includes('Más viajes'), 'Spanish title');
  check(await page.$eval('#card', (el) => el.textContent.includes('A3136')), 'default line card shows A3136');
  check(await page.$$eval('#c-map path.route', (p) => p.length) === 210, 'map draws 210 route paths');
  check(await page.$$eval('#t-lines tbody tr', (r) => r.length) > 90, 'line table has the lines');
  await page.screenshot({ path: join(OUT, 'desktop-full.png'), fullPage: true });
  await page.screenshot({ path: join(OUT, 'desktop-hero.png') });

  // keyboard: skip link first, popover on a number
  await page.keyboard.press('Tab');
  check(await page.evaluate(() => document.activeElement.classList.contains('skip')), 'first Tab lands on the skip link');
  await page.focus('.deck .num');
  await page.keyboard.press('Enter');
  check(await page.isVisible('#pop'), 'Enter on a figure opens its source popover');
  check(await page.$('#pop a[href="data/numbers.json"]') !== null, 'popover links the numbers.json entry');
  check(await page.$('#pop a[href^="https://www.opendatabizkaia.eus/"]') !== null, 'popover links the ODB dataset by name');
  await page.locator('.deck').screenshot({ path: join(OUT, 'desktop-popover-context.png') });
  await page.screenshot({ path: join(OUT, 'desktop-popover.png') });
  await page.keyboard.press('Escape');
  check(!(await page.isVisible('#pop')) && await page.evaluate(() => document.activeElement.matches('.deck .num')), 'Escape closes the popover and returns focus');

  // search by municipio with the keyboard
  await page.fill('#q', 'sestao');
  await page.keyboard.press('Enter');
  await page.waitForTimeout(900);
  check(await page.$eval('#card', (el) => /Sestao/i.test(el.textContent)), 'searching "sestao" + Enter selects the municipio');
  check(await page.$$eval('#card .linelist .chip', (c) => c.length) > 1, 'card lists the lines that stop in Sestao');
  check(await page.evaluate(() => location.hash.includes('municipio=SESTAO')), 'selection is in the URL hash');
  await shot(page, '#linea', 'desktop-tu-linea-sestao.png');

  // year slider and playback
  await page.$eval('#year', (el) => { el.value = '2021'; el.dispatchEvent(new Event('input', { bubbles: true })); });
  await page.waitForTimeout(700);
  check((await page.textContent('#year-out')).trim() === '2021', 'year slider moves the map to 2021');
  await shot(page, '#linea', 'desktop-mapa-2021.png');
  await page.click('#play-years');
  await page.waitForTimeout(2800);
  check(Number((await page.textContent('#year-out')).trim()) > 2021, 'year playback advances');
  await page.click('#play-years');

  // map coloured by riders change: year controls switch off, legend changes, back again
  await page.click('[data-mapmode="chg"]');
  await page.waitForTimeout(700);
  check(await page.$eval('#year', (e) => e.disabled), 'change mode disables the year slider');
  await shot(page, '#linea', 'desktop-mapa-cambio.png');
  await page.click('[data-mapmode="rpt"]');
  await page.waitForTimeout(300);
  check(!(await page.$eval('#year', (e) => e.disabled)), 'per-trip mode re-enables the year slider');

  // heatmap: one cell per line and year, a click selects the line
  const cells = await page.$$eval('#c-heat svg rect', (r) => r.length);
  check(cells >= 94 * 5, `heatmap draws a cell per line and year (${cells} rects)`);
  await page.locator('#c-heat').scrollIntoViewIfNeeded();
  const before = await page.evaluate(() => location.hash);
  const hb = await page.locator('#c-heat').boundingBox();
  await page.mouse.click(hb.x + hb.width * 0.9, hb.y + hb.height * 0.6);
  await page.waitForTimeout(900);
  const after = await page.evaluate(() => location.hash);
  check(after !== before && /linea=A3[5-9]/.test(after), `heatmap click selects the line under the pointer (${before} -> ${after})`);
  check(await page.$eval('#c-heat .heat-sel', (r) => r.getAttribute('opacity') === '1'), 'the selected line is ringed in the heatmap');
  await shot(page, '#red', 'desktop-red.png');
  await page.click('.chip[data-pick="muni:SESTAO"]');
  await page.waitForTimeout(900);

  // hover a route on the map
  const box = await page.locator('#c-map path.route.sel').first().boundingBox();
  if (box) { await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2); await page.waitForTimeout(200); }

  // ticket mix modes and month playback
  await page.click('[data-mode="stack"]');
  await page.waitForTimeout(900);
  check(await page.$$eval('#c-months svg path', (p) => p.length) >= 8, 'stacked view draws one area per ticket family');
  const mb = await page.locator('#c-months').boundingBox();
  await page.mouse.move(mb.x + mb.width * 0.82, mb.y + mb.height * 0.5);
  await page.waitForTimeout(200);
  check(await page.isVisible('#tip'), 'hovering the month chart shows a tooltip');
  await shot(page, '#meses', 'desktop-titulos.png');
  await page.click('[data-mode="share"]');
  await page.waitForTimeout(900);
  await shot(page, '#meses', 'desktop-titulos-pct.png');
  await page.click('[data-mode="total"]');
  await page.click('#play-months');
  await page.waitForTimeout(3000);
  check(await page.$eval('#clip-months rect', (r) => Number(r.getAttribute('width')) > 10 && Number(r.getAttribute('width')) < 1200), 'month playback reveals the chart progressively');
  await page.mouse.move(2, 2);
  await page.locator('#meses').screenshot({ path: join(OUT, 'desktop-meses-reproduciendo.png') });
  await page.click('#play-months');

  // scatter click selects a line
  await page.locator('#puntos').scrollIntoViewIfNeeded();
  await page.selectOption('#grp', 'A31');
  await page.waitForTimeout(300);
  await shot(page, '#puntos', 'desktop-puntos-a31.png');

  // context callout and the scatter's direct labels
  check(await page.$$eval('#c-scatter text.dlabel', (t) => t.length) >= 4, 'scatter labels the extreme lines directly');
  check(await page.$$eval('#contexto a', (a) => a.length) === 2, 'context callout cites its two press sources');
  await shot(page, '#contexto', 'desktop-contexto.png');

  // table sort
  await page.click('th button[data-sort="riders_per_trip_2025"]');
  const firstRow = await page.textContent('#t-lines tbody tr th');
  check(firstRow.trim() === 'A3915', `sorting by riders per trip puts A3915 first (got ${firstRow.trim()})`);
  await shot(page, '#metodo', 'desktop-metodo.png');

  // Basque
  await page.click('.lang button[data-lang="eu"]');
  await page.waitForTimeout(800);
  check((await page.textContent('h1')).includes('Bidaia gehiago'), 'Basque toggle switches the title');
  check(await page.evaluate(() => document.documentElement.lang === 'eu'), 'html lang="eu"');
  const strayEu = await page.evaluate((fn) => new Function(`return (${fn})()`)(), strayDigits.toString());
  check(strayEu.length === 0, `no figure outside numbers.json or a pipeline table, EU (${JSON.stringify(strayEu)})`);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: join(OUT, 'desktop-euskara.png') });
  check(errors.length === 0, `still no errors after all interactions (${errors.join(' | ')})`);
  await ctx.close();

  // ---------- phone ----------
  const m = await browser.newContext({ viewport: { width: 390, height: 844 }, colorScheme: 'dark', deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const mp = await m.newPage();
  const merr = [];
  mp.on('pageerror', (e) => merr.push(String(e)));
  await mp.goto(`${BASE}#linea=A3136`, { waitUntil: 'networkidle' });
  await mp.waitForSelector('html[data-ready="1"]', { timeout: 15000 });
  await mp.waitForTimeout(2500);
  // innerWidth grows past 390 on a phone when any element is too wide (the layout viewport widens and
  // the page is scaled down), so scrollWidth - innerWidth alone stays 0: compare against 390 itself.
  const overflow = await mp.evaluate(() => Math.max(document.documentElement.scrollWidth, window.innerWidth) - 390);
  check(overflow <= 0, `no horizontal overflow at 390 px (${overflow} px)`);
  check(merr.length === 0, `no errors on phone (${merr.join(' | ')})`);
  await mp.screenshot({ path: join(OUT, 'movil-390-full.png'), fullPage: true });
  await mp.screenshot({ path: join(OUT, 'movil-390-hero.png') });
  await shot(mp, '#linea', 'movil-390-tu-linea.png');
  await m.close();
} finally {
  await browser.close();
}
console.log(failures.length ? `\n${failures.length} FAILED` : '\nALL PASS');
process.exit(failures.length ? 1 : 0);
