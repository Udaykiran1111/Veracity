// Production-mode smoke: built frontend (vite preview) + NODE_ENV=production backend. node e2e/prod.mjs  (BASE=http://localhost:4173 API=http://localhost:5002)
import { chromium } from "playwright-core";
const BASE = process.env.BASE || "http://localhost:4173", API = process.env.API || "http://localhost:5002";
const out = []; const ok = (n, p, d = "") => { out.push(p); console.log(`${p ? "PASS" : "FAIL"}  ${n}${d ? "  — " + String(d).slice(0, 150) : ""}`); };
const j = async (u, init) => { const r = await fetch(u, init); return { code: r.status, h: r.headers, body: await r.text() }; };
const h = await j(`${API}/healthz`); ok("healthz", h.code === 200 && /"env":"production"/.test(h.body), h.body);
const bad = await j(`${API}/api/stocks/AAPL/stats`, { headers: { Origin: "https://evil.example" } }); ok("CORS: unknown origin rejected", bad.code === 403, bad.code);
const good = await j(`${API}/api/stocks/AAPL/stats`, { headers: { Origin: BASE } }); ok("CORS: configured origin allowed", good.code === 200 && good.h.get("access-control-allow-origin") === BASE);
const browser = await chromium.launch({ executablePath: "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" });
for (const sym of ["AAPL", "TMPV.NS"]) {
    const page = await (await browser.newContext({ viewport: { width: 1440, height: 1000 } })).newPage(); const errs = [];
    page.on("pageerror", (e) => errs.push(e.message)); page.on("console", (m) => { if (m.type() === "error") errs.push(m.text().slice(0, 100)); });
    await page.goto(`${BASE}/stock/${sym}`, { waitUntil: "networkidle" });
    await page.waitForSelector("[data-testid=research-button]", { timeout: 60000 }); await page.waitForTimeout(4000);
    const hdr = (await page.locator("main").first().innerText()).replace(/\s+/g, " ");
    ok(`${sym}: page renders price, chart, stats from the production backend`, /Key statistics/i.test(hdr) && (await page.locator(".recharts-surface").count()) > 0, hdr.slice(0, 60));
    ok(`${sym}: live quote stream connected (freshness badge present)`, (await page.locator("header time").count()) >= 1);
    await page.click("[data-testid=research-button]"); await page.waitForSelector("[data-testid=recommendation]", { timeout: 150000 });
    ok(`${sym}: research completes in production mode`, /BUY|HOLD|AVOID|INSUFFICIENT/.test(await page.locator("[data-testid=verdict-badge]").innerText()));
    ok(`${sym}: no browser errors`, errs.length === 0, errs.join(" | "));
    await page.goto(`${BASE}/stock/${sym}?tab=report`, { waitUntil: "networkidle" }); await page.waitForSelector("[data-testid=report-frame]", { timeout: 120000 });
    ok(`${sym}: report renders`, true);
    await page.close();
}
const spa = await j(`${BASE}/stock/AAPL`); ok("SPA deep link served by the static host", spa.code === 200 && /<div id="root">/.test(spa.body));
await browser.close(); process.exit(out.every(Boolean) ? 0 : 1);
