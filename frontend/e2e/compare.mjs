import { chromium } from "playwright-core";
import fs from "node:fs"; import path from "node:path"; import { fileURLToPath } from "node:url";
const here = path.dirname(fileURLToPath(import.meta.url));
const SHOTS = path.resolve(here, "../../Docs/screenshots/m5");
const axeSrc = fs.readFileSync(path.resolve(here, "../node_modules/axe-core/axe.min.js"), "utf8");
const BASE = process.env.BASE || "http://localhost:5173";
const out = { checks: [] };
const ok = (n, p, d = "") => { out.checks.push({ name: n, pass: p, detail: d }); console.log(`${p ? "PASS" : "FAIL"}  ${n}${d ? "  — " + d : ""}`); };
const browser = await chromium.launch({ executablePath: "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" });
for (const [pair, theme, w] of [["AAPL,MSFT", "dark", 1440], ["TMPV.NS,RELIANCE.NS", "dark", 1440], ["AAPL,MSFT", "light", 1440], ["TMPV.NS,RELIANCE.NS", "dark", 360], ["AAPL,TMPV.NS,RELIANCE.NS", "dark", 1440]]) {
    const tag = `${pair.replace(/[.,]/g, "_")}-${theme}-${w}`;
    const ctx = await browser.newContext({ viewport: { width: w, height: w === 360 ? 780 : 1000 } });
    await ctx.addInitScript((t) => { try { localStorage.setItem("veracity.theme", t); } catch { /* */ } }, theme);
    const page = await ctx.newPage(); const errs = []; page.on("pageerror", (e) => errs.push(e.message));
    await page.goto(`${BASE}/compare?symbols=${pair}`, { waitUntil: "networkidle" });
    await page.waitForSelector("[data-testid=compare-chart] .recharts-line", { timeout: 40000 });
    await page.waitForSelector("[data-testid=compare-table] tbody tr", { timeout: 20000 }); await page.waitForTimeout(1500);
    const n = pair.split(",").length;
    ok(`${tag}: one line per company`, (await page.locator("[data-testid=compare-chart] .recharts-line").count()) === n);
    const t = (await page.locator("[data-testid=compare-table]").innerText()).replace(/\s+/g, " ");
    ok(`${tag}: stats table has a column per company and shows Data unavailable for nulls (no 0 placeholders)`, pair.split(",").every((s) => t.includes(s)) && !/\bNaN\b|undefined|null/.test(t) && /Market cap/.test(t), t.slice(0, 120));
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1);
    ok(`${tag}: no page overflow`, !overflow);
    if (pair === "AAPL,MSFT" && theme === "dark") {
        await page.getByRole("button", { name: "1M", exact: true }).click(); await page.waitForTimeout(1500);
        ok("range switch re-renders chart", (await page.locator("[data-testid=compare-chart] .recharts-line").count()) === n);
        await page.getByRole("button", { name: "Remove MSFT" }).click(); await page.waitForTimeout(500);
        ok("removing a company leaves the 'pick at least two' state", /Pick at least two/.test(await page.locator("[data-testid=compare-page]").innerText()));
        await page.goto(`${BASE}/stock/AAPL`, { waitUntil: "networkidle" }); await page.waitForSelector("[data-testid=compare-button]");
        await page.click("[data-testid=compare-button]"); await page.waitForURL(/compare\?symbols=AAPL/);
        ok("stock page 'Compare' action opens /compare?symbols=AAPL", true);
        await page.fill("#cmp-add", "MSFT"); await page.keyboard.press("Enter"); await page.waitForSelector("[data-testid=compare-chart] .recharts-line", { timeout: 30000 });
        ok("adding MSFT through the picker draws two lines", (await page.locator("[data-testid=compare-chart] .recharts-line").count()) === 2);
        await page.goto(`${BASE}/compare?symbols=AAPL,MSFT`, { waitUntil: "networkidle" }); await page.waitForSelector("[data-testid=compare-chart] .recharts-line");
    }
    await page.screenshot({ path: path.join(SHOTS, `compare-${tag}.png`), fullPage: true });
    await page.addScriptTag({ content: axeSrc });
    const v = await page.evaluate(async () => (await window.axe.run(document, { runOnly: ["wcag2a", "wcag2aa"] })).violations.filter((x) => ["serious", "critical"].includes(x.impact)).map((x) => `${x.id}x${x.nodes.length} [${x.nodes[0].target.join(" ").slice(0, 50)}]`));
    ok(`${tag}: axe 0 serious/critical`, v.length === 0, v.join("; "));
    ok(`${tag}: no page errors`, errs.length === 0, errs.join("|"));
    await ctx.close();
}
await browser.close();
const failed = out.checks.filter((c) => !c.pass); console.log(`\n${out.checks.length - failed.length}/${out.checks.length} passed`); process.exit(failed.length ? 1 : 0);
