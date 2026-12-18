// Borderless layout check. node e2e/borderless.mjs -> Docs/screenshots/borderless/after/*.png + results.json
import { chromium } from "playwright-core";
import fs from "node:fs"; import path from "node:path"; import { fileURLToPath } from "node:url";
const here = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.resolve(here, "../../Docs/screenshots/borderless/after"); fs.mkdirSync(OUT, { recursive: true });
const axeSrc = fs.readFileSync(path.resolve(here, "../node_modules/axe-core/axe.min.js"), "utf8");
const BASE = process.env.BASE || "http://localhost:5173";
const res = { checks: [], axe: [], rawNumbers: [] };
const ok = (n, p, d = "") => { res.checks.push({ name: n, pass: !!p, detail: String(d).slice(0, 200) }); console.log(`${p ? "PASS" : "FAIL"}  ${n}${d ? "  — " + String(d).slice(0, 160) : ""}`); };
const browser = await chromium.launch({ executablePath: "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" });

async function axe(page, label) {
    await page.addScriptTag({ content: axeSrc }).catch(() => {});
    const v = await page.evaluate(async () => (await window.axe.run(document, { runOnly: ["wcag2a", "wcag2aa"] })).violations.map((x) => ({ id: x.id, impact: x.impact, n: x.nodes.length, ex: x.nodes[0]?.target?.join(" ").slice(0, 80) })));
    res.axe.push({ label, v });
    const bad = v.filter((x) => ["serious", "critical"].includes(x.impact));
    ok(`${label}: axe 0 serious/critical (incl. colour contrast)`, bad.length === 0, bad.map((x) => `${x.id}x${x.n} ${x.ex}`).join(";") || `${v.length} minor`);
}
// every visible box with a non-transparent border on all four sides = an outlined box (row dividers are top/bottom only)
const outlined = (page) => page.evaluate(() => [...document.querySelectorAll("body *")].filter((e) => {
    const s = getComputedStyle(e); if (s.display === "none" || e.closest("svg") || e.closest("iframe")) return false;
    const side = (k) => parseFloat(s[`border${k}Width`]) > 0 && s[`border${k}Style`] !== "none" && !/rgba?\(\d+, \d+, \d+, 0\)/.test(s[`border${k}Color`]);
    return ["Top", "Right", "Bottom", "Left"].filter(side).length >= 3;
}).map((e) => `${e.tagName.toLowerCase()}.${String(e.className).slice(0, 40)}`).slice(0, 8));
const rawScan = (page) => page.evaluate(() => {
    const t = document.body.innerText; const hits = [];
    for (const m of t.matchAll(/(\$|₹)?\d{1,3}(,\d{3}){3,}(\.\d+)?|\b\d{8,}\b|\d+\.\d{4,}|NaN|undefined|\[object|Infinity/g)) hits.push(m[0]);
    return [...new Set(hits)].slice(0, 10);
});
const load = async (page, url, sel) => { await page.goto(BASE + url, { waitUntil: "networkidle" }); await page.waitForSelector(sel, { timeout: 45000 }); await page.waitForTimeout(2500); };

for (const theme of ["dark", "light"]) {
    for (const [w, h] of [[1920, 1080], [1440, 900], [360, 780]]) {
        const ctx = await browser.newContext({ viewport: { width: w, height: h } });
        await ctx.addInitScript((t) => { try { localStorage.setItem("veracity.theme", t); } catch { /* */ } }, theme);
        const page = await ctx.newPage(); const L = `${theme}-${w}`;
        await load(page, "/", '[aria-label="Market indices"] li');
        const gap = await page.evaluate(() => { const g = document.querySelector("main .grid") || document.querySelector(".lg\\:grid-cols-\\[minmax\\(0\\,1fr\\)_22rem\\]"); if (!g) return null; const [a, b] = g.children; const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect(); const last = (c) => Math.round(Math.max(...[...c.children].map((k) => k.getBoundingClientRect().bottom))); return { left: last(a), right: last(b), wide: rb.left > ra.left }; });
        ok(`home ${L}: columns end within 120px of each other (no dead space)`, !gap || !gap.wide || Math.abs(gap.left - gap.right) <= 100, JSON.stringify(gap));
        ok(`home ${L}: no outlined boxes`, (await outlined(page)).length === 0, (await outlined(page)).join(" | "));
        ok(`home ${L}: no raw numbers`, (await rawScan(page)).length === 0, (await rawScan(page)).join(","));
        ok(`home ${L}: "Terminal" tag gone`, (await page.locator("header").innerText()).toLowerCase().includes("terminal") === false);
        await page.screenshot({ path: path.join(OUT, `home-${L}.png`), fullPage: true });
        await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight)); await page.waitForTimeout(400);
        await page.screenshot({ path: path.join(OUT, `home-${L}-bottom.png`) });
        await axe(page, `home ${L}`);
        if (w === 1440 && h === 900 || w === 360) {
            await load(page, "/stock/AAPL", "#panel-overview");
            ok(`AAPL ${L}: no outlined boxes`, (await outlined(page)).length === 0, (await outlined(page)).join(" | "));
            ok(`AAPL ${L}: no raw numbers`, (await rawScan(page)).length === 0, (await rawScan(page)).join(","));
            const rng = await page.locator('[aria-label="Chart range"] button').allInnerTexts();
            ok(`AAPL ${L}: chart range shows MAX uppercase`, rng.includes("MAX") && !rng.includes("Max"), rng.join(","));
            await page.screenshot({ path: path.join(OUT, `AAPL-${L}-overview.png`), fullPage: true });
            await axe(page, `AAPL overview ${L}`);
            for (const k of ["financials", "news", "similar", "ask", "report"]) { await page.locator(`#tab-${k}`).click(); await page.waitForTimeout(900); ok(`AAPL ${k} ${L}: no outlined boxes`, (await outlined(page)).length === 0, (await outlined(page)).join(" | ")); await axe(page, `AAPL ${k} ${L}`); }
            await page.locator("#tab-research").click(); await page.waitForTimeout(500);
            const run = page.getByRole("button", { name: /run research|re-?run|start/i }).first();
            if (await run.count()) await run.click().catch(() => {});
            await page.waitForSelector('[data-testid="verdict-badge"]', { timeout: 120000 }).catch(() => {});
            await page.waitForTimeout(1500);
            ok(`AAPL research ${L}: no outlined boxes`, (await outlined(page)).length === 0, (await outlined(page)).join(" | "));
            ok(`AAPL research ${L}: no raw numbers`, (await rawScan(page)).length === 0, (await rawScan(page)).join(","));
            await page.screenshot({ path: path.join(OUT, `AAPL-${L}-research.png`), fullPage: true });
            await axe(page, `AAPL research ${L}`);
            await load(page, "/compare?symbols=AAPL,MSFT", '[data-testid="compare-table"]');
            const txt = await page.locator('[data-testid="compare-table"]').innerText();
            ok(`compare ${L}: market cap compact ($…T)`, /\$\d+(\.\d+)?T/.test(txt) && !/\d{1,3}(,\d{3}){3,}/.test(txt), (txt.match(/\$[\d.,]+T?/g) || []).slice(0, 6).join(" "));
            ok(`compare ${L}: no outlined boxes`, (await outlined(page)).length === 0, (await outlined(page)).join(" | "));
            ok(`compare ${L}: no raw numbers`, (await rawScan(page)).length === 0, (await rawScan(page)).join(","));
            const cr = await page.locator('[aria-label="Range"] button').allInnerTexts(); ok(`compare ${L}: MAX uppercase`, cr.includes("MAX") && !cr.includes("Max"), cr.join(","));
            await page.screenshot({ path: path.join(OUT, `compare-${L}.png`), fullPage: true });
            await axe(page, `compare ${L}`);
            await load(page, "/compare?symbols=TMPV.NS,RELIANCE.NS", '[data-testid="compare-table"]');
            const t2 = await page.locator('[data-testid="compare-table"]').innerText();
            ok(`compare India ${L}: Cr / L Cr, no raw`, /Cr/.test(t2) && !/\d{1,3}(,\d{3}){4,}/.test(t2), (t2.match(/₹[\d.,]+ ?(L Cr|Cr)?/g) || []).slice(0, 5).join(" "));
            // search dropdown + shortcuts dialog
            await page.goto(BASE + "/"); await page.waitForTimeout(1500);
            await page.locator('input[type="search"], input[role="combobox"]').first().fill("tata"); await page.waitForTimeout(1800);
            ok(`search ${L}: dropdown no outlined boxes`, (await outlined(page)).length === 0, (await outlined(page)).join(" | "));
            await page.screenshot({ path: path.join(OUT, `search-${L}.png`) });
            await axe(page, `search ${L}`);
        }
        await ctx.close();
    }
}
fs.writeFileSync(path.join(OUT, "results.json"), JSON.stringify(res, null, 2));
const bad = res.checks.filter((c) => !c.pass); console.log(`\n${res.checks.length - bad.length}/${res.checks.length} passed`);
await browser.close(); process.exit(bad.length ? 1 : 0);
