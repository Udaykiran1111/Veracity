// Real-browser verification (Playwright + axe-core). Run: node e2e/verify.mjs  (servers on :5000 and :5173)
import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const SHOTS = path.resolve(here, "../../Docs/screenshots");
const axeSrc = fs.readFileSync(path.resolve(here, "../node_modules/axe-core/axe.min.js"), "utf8");
const BASE = "http://localhost:5173";
const EDGE = process.env.BROWSER_PATH || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const out = { checks: [], axe: [], errors: [] };
const ok = (name, pass, detail = "") => { out.checks.push({ name, pass, detail }); console.log(`${pass ? "PASS" : "FAIL"}  ${name}${detail ? "  — " + detail : ""}`); };

const browser = await chromium.launch({ executablePath: EDGE });
const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
const page = await ctx.newPage();
page.on("pageerror", (e) => out.errors.push("pageerror: " + e.message.slice(0, 160)));
page.on("console", (m) => { if (m.type() === "error" && !/Failed to load resource.*(40[0-9]|50[0-9])/.test(m.text())) out.errors.push("console: " + m.text().slice(0, 160)); });
const settle = (ms = 2500) => page.waitForTimeout(ms);
const shot = (name) => page.screenshot({ path: path.join(SHOTS, name + ".png"), fullPage: false });
async function axe(label) {
    await page.addScriptTag({ content: axeSrc });
    const r = await page.evaluate(async () => (await window.axe.run(document, { runOnly: ["wcag2a", "wcag2aa"] })).violations.map((v) => ({ id: v.id, impact: v.impact, n: v.nodes.length, help: v.help, sample: v.nodes[0]?.target?.join(" ").slice(0, 80) })));
    out.axe.push({ label, violations: r });
    const serious = r.filter((v) => v.impact === "serious" || v.impact === "critical");
    ok(`axe (${label}): no serious/critical violations`, serious.length === 0, serious.map((v) => `${v.id}×${v.n} [${v.sample}]`).join("; ") || `${r.length} minor`);
}

// ---------------- HOME ----------------
await page.goto(BASE + "/", { waitUntil: "networkidle", timeout: 90000 });
await page.waitForSelector('[aria-label="Market indices"] li', { timeout: 30000 });
await settle(4000);
const cards = await page.locator('[aria-label="Market indices"] li').count();
ok("home: indices strip renders", cards >= 8, `${cards} index cards`);
const sparks = await page.locator('[aria-label="Market indices"] .recharts-area-curve').count();
ok("home: real mini-charts drawn for indices", sparks >= 6, `${sparks} sparklines`);
ok("home: disclaimer bar visible", await page.getByRole("contentinfo").isVisible());
ok("home: market chart renders", (await page.locator("section[aria-label$='chart'] .recharts-surface").count()) > 0);
const usRows = await page.locator("section[aria-labelledby=movers-h] tbody tr").count();
ok("home: US movers table has rows", usRows > 0, `${usRows} rows`);
await shot("home-dark-us");
await page.getByRole("button", { name: "India", exact: true }).click(); await settle(3500);
const inRows = await page.locator("section[aria-labelledby=movers-h] tbody tr").count();
const basis = await page.locator("section[aria-labelledby=movers-h]").innerText();
ok("home: India movers (Nifty-based) with disclosed basis", inRows > 0 && /not an official NSE list/.test(basis), `${inRows} rows`);
await page.getByRole("tab", { name: "Losers" }).click(); await settle(1500);
await page.getByRole("tab", { name: "Most active" }).click(); await settle(1500);
ok("home: India most-active tab works", (await page.locator("section[aria-labelledby=movers-h] tbody tr").count()) > 0);
await shot("home-dark-india");
await axe("home dark");

// ---------------- SEARCH ----------------
await page.keyboard.press("/");
ok('search: "/" focuses the search box', await page.evaluate(() => document.activeElement?.getAttribute("role") === "combobox"));
await page.keyboard.type("tata motors", { delay: 25 }); await settle(2500);
const hint = await page.getByRole("note").filter({ hasText: "TMPV" }).count();
const opts = await page.getByRole("option").allInnerTexts();
ok("search: Tata Motors hint + TMPV/TMCV results with exchange & currency", hint > 0 && opts.some((t) => /TMPV\.NS/.test(t) && /NSE/.test(t) && /INR/.test(t)), opts.slice(0, 2).join(" | ").replace(/\s+/g, " "));
await shot("search-tata");
await page.keyboard.press("ArrowDown"); await page.keyboard.press("Enter"); await page.waitForURL(/\/stock\//, { timeout: 15000 });
ok("search: keyboard select navigates to a stock page", /\/stock\/TM/.test(page.url()), page.url());

// ---------------- STOCK PAGES ----------------
const RANGES = ["1D", "5D", "1M", "6M", "YTD", "1Y", "5Y", "MAX"];
for (const sym of ["AAPL", "NVDA", "TMPV.NS", "RELIANCE.NS"]) {
    await page.goto(`${BASE}/stock/${sym}`, { waitUntil: "networkidle", timeout: 90000 });
    await page.waitForSelector("h1", { timeout: 30000 }); await settle(3500);
    const header = (await page.locator("header.panel").innerText()).replace(/\s+/g, " ");
    ok(`${sym}: header shows price, change with arrow, freshness badge, last quote time`, /[$₹]\d/.test(header) && /[▲▼–]/.test(header) && /(Live|Delayed|Closed)/.test(header) && /Last quote/.test(header), header.slice(0, 190));
    ok(`${sym}: "Research this company" disabled, labelled Coming soon`, await page.getByRole("button", { name: /Research this company/ }).isDisabled() && /Coming soon/.test(header));
    // every range renders a chart without an error state
    const bad = [];
    for (const r of RANGES) {
        await page.getByRole("tab", { name: r, exact: true }).click(); await settle(1400);
        const hasChart = (await page.locator("section[aria-label$='chart'] .recharts-surface").count()) > 0;
        const err = await page.locator("section[aria-label$='chart'] [role=alert]").count();
        const bars = await page.locator("section[aria-label$='chart'] .recharts-bar-rectangle").count();
        if (!hasChart || err) bad.push(`${r}(chart=${hasChart},err=${err})`);
        if (sym === "AAPL" && r === "1D") ok("AAPL: 1D chart has volume bars", bars > 5, `${bars} bars`);
    }
    ok(`${sym}: all 8 chart ranges render`, bad.length === 0, bad.join(" "));
    await page.getByRole("tab", { name: "1D", exact: true }).click(); await settle(1000);
    await page.getByRole("button", { name: "candle" }).click(); await settle(1000);
    const candles = await page.locator("section[aria-label$='chart'] .recharts-bar-rectangle path, section[aria-label$='chart'] .recharts-bar-rectangle line").count();
    ok(`${sym}: candlestick mode draws candles`, candles > 5, `${candles} shapes`);
    await page.getByRole("button", { name: "line", exact: true }).click();
    // crosshair tooltip
    const box = await page.locator("section[aria-label$='chart'] .recharts-surface").first().boundingBox();
    await page.mouse.move(box.x + box.width * 0.55, box.y + box.height * 0.5); await settle(500);
    ok(`${sym}: crosshair tooltip shows OHLC`, (await page.locator(".recharts-tooltip-wrapper").innerText().catch(() => "")).includes("Close"));
    // key stats
    const stats = (await page.locator("section[aria-labelledby=ks-h]").innerText()).replace(/\s+/g, " ");
    ok(`${sym}: key stats grid renders (null = em dash)`, /Market cap/.test(stats) && /52-week range/.test(stats), stats.slice(0, 260));
    ok(`${sym}: key stats contain no "0.00"/NaN/undefined placeholders`, !/NaN|undefined|null|\$0\.00|₹0\.00/.test(stats));
    await shot(`stock-${sym.replace(".", "_")}-dark`);
    // financials
    await page.getByRole("tab", { name: "Financials" }).click(); await settle(2500);
    const fin = async () => (await page.locator("section[aria-labelledby=fin-h]").innerText()).replace(/\s+/g, " ");
    let f = await fin();
    ok(`${sym}: income statement annual (EBITDA + EPS rows)`, /EBITDA/.test(f) && /EPS/.test(f) && /FY 20\d\d/.test(f), f.slice(0, 200));
    await shot(`financials-${sym.replace(".", "_")}-annual`);
    await page.getByRole("button", { name: "quarterly" }).click(); await settle(2500); f = await fin();
    ok(`${sym}: income statement quarterly`, /EBITDA/.test(f) && !/NaN|undefined/.test(f));
    const epsCell = await page.locator("tr", { has: page.getByRole("rowheader", { name: "EPS" }) }).first().innerText();
    ok(`${sym}: quarterly EPS row shows reported EPS or em dash`, /[\d]/.test(epsCell) || /—/.test(epsCell), epsCell.replace(/\s+/g, " "));
    await page.getByRole("tab", { name: "Balance sheet" }).click(); await settle(2000);
    ok(`${sym}: balance sheet`, /Total assets/.test(await fin()));
    await page.getByRole("tab", { name: "Cash flow" }).click(); await settle(2000);
    { const t = await fin(); ok(`${sym}: cash flow (data, or explicit unavailable reason)`, /Operating cash flow/.test(t) || /Statements unavailable/.test(t), /Statements unavailable/.test(t) ? "unavailable (Yahoo has no quarterly cash flow for this company)" : "data"); }
    // about / news / similar
    await page.getByRole("tab", { name: "Overview" }).click(); await settle(500);
    await page.getByRole("tab", { name: "News" }).click(); await settle(5000);
    const news = (await page.locator("section[aria-labelledby=news-h], [role=tabpanel]").first().innerText()).replace(/\s+/g, " ");
    const newsItems = await page.locator("[role=tabpanel] ul li").count();
    ok(`${sym}: news tab (items or explicit unavailable)`, newsItems > 0 || /unavailable/i.test(news), `${newsItems} items`);
    await page.getByRole("tab", { name: "Similar companies" }).click(); await settle(3000);
    const simRows = await page.locator("[role=tabpanel] tbody tr").count();
    ok(`${sym}: similar companies (same-industry peers)`, simRows >= 3, `${simRows} rows`);
    await shot(`similar-${sym.replace(".", "_")}`);
    await page.getByRole("tab", { name: "Overview" }).click(); await settle(2500);
    ok(`${sym}: about panel`, /About/.test(await page.locator("[role=tabpanel]").innerText()));
}

// keyboard + watchlist
await page.goto(`${BASE}/stock/AAPL`, { waitUntil: "networkidle" }); await settle(2500);
await page.keyboard.press("3"); await settle(1200);
ok('keyboard: "3" selects 1M', (await page.getByRole("tab", { name: "1M", exact: true }).getAttribute("aria-selected")) === "true");
await page.keyboard.press("]"); await settle(500);
ok('keyboard: "]" moves to next tab', (await page.getByRole("tab", { name: "Financials" }).getAttribute("aria-selected")) === "true");
await page.keyboard.press("w"); await settle(500);
ok('watchlist: "w" adds AAPL (localStorage only)', JSON.parse(await page.evaluate(() => localStorage.getItem("veracity.watchlist.v1")) || "[]").some((x) => x.symbol === "AAPL"));
await page.goto(`${BASE}/stock/TMPV.NS`, { waitUntil: "networkidle" }); await settle(2000);
await page.getByRole("button", { name: /Watch$/ }).click(); await settle(500);
await page.goto(BASE + "/", { waitUntil: "networkidle" }); await settle(3500);
const wl = (await page.locator("section[aria-labelledby=wl-h]").innerText()).replace(/\s+/g, " ");
ok("watchlist panel on home lists AAPL and TMPV.NS with prices", /AAPL/.test(wl) && /TMPV\.NS/.test(wl) && /[$₹]\d/.test(wl), wl.slice(0, 150));
await page.reload({ waitUntil: "networkidle" }); await settle(2500);
ok("watchlist persists across reload", /AAPL/.test(await page.locator("section[aria-labelledby=wl-h]").innerText()));
ok("no backend watchlist/sign-in UI visible (flags off)", !(await page.getByText(/sign in/i).count()));
await page.keyboard.press("g"); await page.keyboard.press("h");

// unknown ticker
await page.goto(`${BASE}/stock/ZZZZQQ`, { waitUntil: "networkidle" }); await settle(1500);
ok("unknown ticker: friendly not-found state", /No data found/.test(await page.locator("main").innerText()));

// themes
await page.goto(`${BASE}/stock/NVDA`, { waitUntil: "networkidle" }); await settle(3000);
await page.keyboard.press("t"); await settle(800);
ok('theme: "t" switches to light and persists', (await page.evaluate(() => document.documentElement.getAttribute("data-theme"))) === "light" && (await page.evaluate(() => localStorage.getItem("veracity.theme"))) === "light");
await shot("stock-NVDA-light"); await axe("stock light");
await page.goto(BASE + "/", { waitUntil: "networkidle" }); await settle(4500);
ok("theme persists after navigation (light)", (await page.evaluate(() => document.documentElement.getAttribute("data-theme"))) === "light");
await shot("home-light");
await page.goto(`${BASE}/stock/TMPV.NS`, { waitUntil: "networkidle" }); await settle(3500);
await page.getByRole("tab", { name: "Financials" }).click(); await settle(2500);
await shot("financials-TMPV_NS-light");
await page.keyboard.press("t"); await settle(500);
await page.goto(`${BASE}/stock/RELIANCE.NS`, { waitUntil: "networkidle" }); await settle(3500);
await axe("stock dark");
await page.keyboard.press("?"); await settle(500);
ok('shortcuts dialog opens with "?"', await page.getByRole("dialog").isVisible());
await shot("shortcuts"); await page.keyboard.press("Escape");

// responsive 360px
await page.setViewportSize({ width: 360, height: 800 });
await page.goto(BASE + "/", { waitUntil: "networkidle" }); await settle(4000);
const overflowHome = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
ok("360px: home has no horizontal page overflow", overflowHome <= 1, `overflow ${overflowHome}px`);
await shot("home-360");
await page.goto(`${BASE}/stock/TMPV.NS`, { waitUntil: "networkidle" }); await settle(4000);
const overflowStock = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
ok("360px: stock page has no horizontal page overflow", overflowStock <= 1, `overflow ${overflowStock}px`);
await shot("stock-360");
await page.getByRole("tab", { name: "Financials" }).click(); await settle(2500);
await shot("financials-360");

out.finishedAt = new Date().toISOString();
fs.writeFileSync(path.join(SHOTS, "verify-results.json"), JSON.stringify(out, null, 1));
const failed = out.checks.filter((c) => !c.pass);
console.log(`\n${out.checks.length - failed.length}/${out.checks.length} checks passed; page/console errors: ${out.errors.length}`);
if (out.errors.length) console.log([...new Set(out.errors)].slice(0, 8).join("\n"));
await browser.close();
process.exit(failed.length ? 1 : 0);
