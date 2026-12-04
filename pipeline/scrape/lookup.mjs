// one-off: look up named businesses on Maps; prints one JSON line each (place page or first feed result)
import { chromium } from 'playwright';
const b = await chromium.launch(); const ctx = await b.newContext({ locale: 'es-CO', viewport: { width: 1280, height: 900 } }); const p = await ctx.newPage();
for (const q of process.argv.slice(2)) {
  try {
    await p.goto('https://www.google.com/maps/search/' + encodeURIComponent(q) + '?hl=es', { waitUntil: 'domcontentloaded', timeout: 45000 });
    await p.waitForTimeout(3500);
    if (await p.locator('div[role="feed"] a[href*="/maps/place/"]').count()) { await p.locator('div[role="feed"] a[href*="/maps/place/"]').first().click(); await p.waitForTimeout(3500); }
    const d = await p.evaluate(() => ({ name: document.querySelector('h1')?.textContent?.trim() || '', phone: document.querySelector('button[data-item-id^="phone:"]')?.getAttribute('data-item-id')?.replace('phone:tel:', '') || '', website: document.querySelector('a[data-item-id="authority"]')?.href || '', category: document.querySelector('button[jsaction*="category"]')?.textContent?.trim() || '' }));
    console.log(JSON.stringify({ q, ...d }));
  } catch (e) { console.log(JSON.stringify({ q, error: e.message.slice(0, 60) })); }
}
await b.close();
