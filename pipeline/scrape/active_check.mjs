// Still-active check: visits each Maps place, flags permanently/temporarily closed. Resumable.
import { chromium } from 'playwright';
import fs from 'fs';
const [inF, outF, workers='3', limit] = process.argv.slice(2);
let items = JSON.parse(fs.readFileSync(inF));
const done = new Set(fs.existsSync(outF) ? fs.readFileSync(outF,'utf8').trim().split('\n').filter(Boolean).map(l=>JSON.parse(l).i) : []);
items = items.filter(x => x.maps_url && !done.has(x.i)); if (limit) items = items.slice(0, +limit);
const b = await chromium.launch();
async function one(p, x) {
  await p.goto(x.maps_url + (x.maps_url.includes('?') ? '&' : '?') + 'hl=es', { waitUntil: 'domcontentloaded', timeout: 45000 });
  await p.waitForTimeout(3000);
  const base = await p.evaluate(() => {
    const t = document.querySelector('div[role="main"]')?.innerText || document.body.innerText;
    return { title: document.querySelector('h1')?.textContent?.trim() || '',
      perm: /Cerrado permanentemente|Permanently closed/i.test(t), temp: /Cerrado temporalmente|Temporarily closed/i.test(t) };
  });
  return base;
}
let k = 0; const total = items.length;
async function worker() {
  const ctx = await b.newContext({ locale: 'es-ES', viewport: { width: 1280, height: 900 } }); const p = await ctx.newPage();
  while (items.length) { const x = items.shift();
    let r; try { r = await one(p, x); } catch (e) { r = { error: e.message.slice(0, 60) }; }
    fs.appendFileSync(outF, JSON.stringify({ i: x.i, name: x.name, ...r }) + '\n');
    if (++k % 25 === 0) console.log(new Date().toISOString(), k, '/', total);
  }
  await ctx.close();
}
await Promise.all(Array.from({ length: +workers }, worker)); await b.close();
