// Step 0 polish verification (Playwright). Run: node e2e/stepzero.mjs  (servers on :5000 and :5173)
// The browser is deliberately set to Pacific/Auckland so any "browser-local time" leak is visible.
import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const SHOTS = path.resolve(here, "../../Docs/screenshots");
const BASE = "http://localhost:5173";
const EDGE = process.env.BROWSER_PATH || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const out = { checks: [], errors: [] };
const ok = (name, pass, detail = "") => { out.checks.push({ name, pass, detail }); console.log(`${pass ? "PASS" : "FAIL"}  ${name}${detail ? "  — " + detail : ""}`); };
const browser = await chromium.launch({ executablePath: EDGE });

async function open(theme, width, height = 900) {
    const ctx = await browser.newContext({ viewport: { width, height }, timezoneId: "Pacific/Auckland", locale: "en-US" });
    await ctx.addInitScript((t) => { try { localStorage.setItem("veracity.theme", t); } catch { /* */ } }, theme);
    const page = await ctx.newPage();
    page.on("pageerror", (e) => out.errors.push("pageerror: " + e.message.slice(0, 160)));
    page.on("console", (m) => { if (m.type() === "error" && !/Failed to load resource/.test(m.text())) out.errors.push("console: " + m.text().slice(0, 160)); });
    return { ctx, page };
}
const settle = (page, ms = 2500) => page.waitForTimeout(ms);
const txt = async (loc) => (await loc.innerText()).replace(/\s+/g, " ");

// ---------------------------------------------------------------- 1. exchange time zones (browser is on Auckland time)
{
    const { ctx, page } = await open("dark", 1440, 1000);
    for (const [sym, zone, abbr] of [["AAPL", "America/New_York", "ET"], ["TMPV.NS", "Asia/Kolkata", "IST"]]) {
        await page.goto(`${BASE}/stock/${sym}`, { waitUntil: "networkidle" });
        await page.waitForSelector("header time", { timeout: 30000 });
        await settle(page, 2500);
        const t = page.locator("header time").first();
        const shown = (await t.innerText()).trim();
        const iso = await t.getAttribute("datetime");
        const expectHM = new Date(iso).toLocaleTimeString("en-US", { timeZone: zone, hour: "numeric", minute: "2-digit" });
        ok(`${sym}: header "Last quote" is exchange time with ${abbr}`, shown === `${expectHM} ${abbr}`, `shown="${shown}" expected="${expectHM} ${abbr}"`);
        const local = new Date(iso).toLocaleTimeString("en-US", { timeZone: "Pacific/Auckland", hour: "numeric", minute: "2-digit" });
        ok(`${sym}: not the browser-local (Auckland) time`, local !== expectHM && !shown.startsWith(local), `auckland would be ${local}`);
        // chart tooltip
        const box = await page.locator("section[aria-label$='chart'] .recharts-surface").first().boundingBox();
        await page.mouse.move(box.x + box.width * 0.5, box.y + box.height * 0.5); await settle(page, 600);
        const tip = await page.locator(".recharts-tooltip-wrapper").innerText().catch(() => "");
        ok(`${sym}: chart tooltip time carries ${abbr}`, new RegExp(`\\b${abbr}\\b`).test(tip), tip.split("\n")[0]);
        const foot = await txt(page.locator("section[aria-label$='chart']"));
        ok(`${sym}: chart footer states the time zone`, new RegExp(`times in ${abbr}`).test(foot));
        // news times
        await page.getByRole("tab", { name: "News" }).click(); await settle(page, 5000);
        const first = await txt(page.locator("section[aria-labelledby=news-h] li").first());
        ok(`${sym}: news time carries ${abbr}`, new RegExp(`\\b${abbr}\\b`).test(first), first.slice(-90));
    }
    await ctx.close();
}

// ---------------------------------------------------------------- 2. indices are points, never currency
{
    const { ctx, page } = await open("dark", 1440, 1000);
    await page.goto(`${BASE}/`, { waitUntil: "networkidle" });
    await page.waitForSelector("section[aria-label$='chart'] .recharts-surface", { timeout: 30000 }); await settle(page, 3000);
    const home = await txt(page.locator("section[aria-label$='chart']"));
    ok("home index chart footer has no currency symbol and says points", !/[$₹€£¥]/.test(home) && /Index points/.test(home), home.slice(0, 120));
    const cards = await txt(page.locator('[aria-label="Market indices"]'));
    ok("index cards show no currency symbol", !/[$₹€£¥]/.test(cards));
    for (const sym of ["^GSPC", "^NSEI"]) {
        await page.goto(`${BASE}/stock/${encodeURIComponent(sym)}`, { waitUntil: "networkidle" });
        await page.waitForSelector("header h1", { timeout: 30000 }); await settle(page, 3000);
        const head = await txt(page.locator("h1").first().locator("xpath=ancestor::header[1]")), ks = await txt(page.locator("section[aria-labelledby=ks-h]")), ch = await txt(page.locator("section[aria-label$='chart']"));
        ok(`${sym}: header, key stats and chart show no currency symbol`, !/[$₹€£¥]/.test(head + ks + ch), `${head.slice(0, 90)}`);
        ok(`${sym}: header says "points"`, /points/.test(head));
        const tip = await (async () => { const b = await page.locator("section[aria-label$='chart'] .recharts-surface").first().boundingBox(); await page.mouse.move(b.x + b.width * 0.5, b.y + b.height * 0.5); await settle(page, 500); return page.locator(".recharts-tooltip-wrapper").innerText().catch(() => ""); })();
        ok(`${sym}: chart tooltip has no currency symbol`, !/[$₹€£¥]/.test(tip), tip.replace(/\s+/g, " ").slice(0, 80));
    }
    await ctx.close();
}

// ---------------------------------------------------------------- 3 + 4. negative earnings, Indian numbers
{
    const { ctx, page } = await open("dark", 1440, 1000);
    for (const [sym, cur] of [["TMPV.NS", "₹"], ["RIVN", "$"]]) {
        await page.goto(`${BASE}/stock/${sym}`, { waitUntil: "networkidle" });
        await page.waitForSelector("section[aria-labelledby=ks-h]", { timeout: 30000 }); await settle(page, 2500);
        const ks = await txt(page.locator("section[aria-labelledby=ks-h]"));
        ok(`${sym}: P/E shows "N/M (negative earnings)", not Data unavailable`, /P\/E ratio \(TTM\) N\/M \(negative earnings\)/.test(ks), (ks.match(/P\/E ratio \(TTM\)[^F]{0,40}/) || [""])[0]);
        ok(`${sym}: negative EPS is -${cur}x.xx (sign before symbol)`, new RegExp(`EPS \\(TTM\\) −\\${cur}\\d`).test(ks) && !new RegExp(`\\${cur}[−-]\\d`).test(ks), (ks.match(/EPS \(TTM\)[^B]{0,20}/) || [""])[0]);
        ok(`${sym}: footnote no longer claims "Yahoo returned no value"`, !/Yahoo Finance returned no value/.test(ks) && /N\/M/.test(ks));
        await page.getByRole("button", { name: /N\/M \(negative earnings\)/ }).click();
        const pop = await txt(page.locator("section[aria-labelledby=ks-h] [role=note]"));
        ok(`${sym}: N/M tooltip explains why`, /Not meaningful: trailing EPS is −/.test(pop), pop.slice(0, 120));
        if (sym === "TMPV.NS") {
            ok("TMPV.NS: market cap uses ₹ … Cr / L Cr, Indian scheme", /Market cap ₹[\d,.]+ (L Cr|Cr)/.test(ks), (ks.match(/Market cap[^P]{0,24}/) || [""])[0]);
            ok("TMPV.NS: no unscaled ₹17330.00 Cr style amounts", !/₹\d{4,}(\.\d+)? Cr/.test(ks) && !/₹\d{6,}/.test(ks));
            ok("TMPV.NS: volumes use L / Cr", /Volume [\d,.]+( L| Cr)?/.test(ks) && !/Volume \d{1,3}(,\d{3}){2,}M/.test(ks), (ks.match(/Volume[^A]{0,16}/) || [""])[0]);
            await page.getByRole("tab", { name: "Financials" }).click(); await settle(page, 3000);
            const fin = await txt(page.locator("section[aria-labelledby=fin-h]"));
            ok("TMPV.NS financials: Cr / L Cr amounts, no ₹-", /₹[\d,.]+ (Cr|L Cr)/.test(fin) && !/₹[−-]\d/.test(fin) && !/₹\d{5,}/.test(fin), (fin.match(/₹[^ ]+ (L Cr|Cr)/) || [""])[0]);
        }
    }
    await ctx.close();
}

// ---------------------------------------------------------------- 5. home news follows the US/India switch
{
    const { ctx, page } = await open("dark", 1440, 1000);
    await page.goto(`${BASE}/`, { waitUntil: "networkidle" });
    await page.waitForSelector("section[aria-labelledby=mn-h] li", { timeout: 30000 });
    const us = await txt(page.locator("section[aria-labelledby=mn-h]"));
    ok("home news (US): attributed to Yahoo Finance", /· US/.test(us) && /Yahoo Finance/.test(us) && !/Google News/.test(us.replace("Source: Yahoo", "")));
    await page.getByRole("button", { name: "India", exact: true }).click();
    await page.waitForFunction(() => /· India/.test(document.querySelector("section[aria-labelledby=mn-h] h2")?.textContent || ""), null, { timeout: 15000 });
    await page.waitForSelector("section[aria-labelledby=mn-h] li .chip", { timeout: 30000 }); await settle(page, 1000);
    const chips = await page.locator("section[aria-labelledby=mn-h] li .chip").allInnerTexts();
    const india = await txt(page.locator("section[aria-labelledby=mn-h]"));
    ok("home news (India): Google News + Web search chips, no Yahoo items", chips.includes("Google News") && !chips.includes("Yahoo Finance"), JSON.stringify([...new Set(chips)]));
    ok("home news (India): third-party / headline-only attribution shown", /Google News \(headlines and links only\)/.test(india));
    ok("home news (India): times shown in IST", /\bIST\b/.test(india));
    const g = await page.locator("section[aria-labelledby=mn-h] li", { has: page.locator(".chip", { hasText: "Google News" }) }).first().innerText();
    const gl = page.locator("section[aria-labelledby=mn-h] li", { has: page.locator(".chip", { hasText: "Google News" }) }).first();
    ok("home news (India): Google items are headline + link only (no snippet)", (await gl.locator(":scope > *").count()) === 2 && g.length > 0, g.replace(/\n/g, " | ").slice(0, 120));
    await page.screenshot({ path: path.join(SHOTS, "home-india-news-dark.png") });
    await ctx.close();
}

// ---------------------------------------------------------------- 6. financials: sticky first column, scroll, no clipping; screenshots
const matrix = [["AAPL", "dark", 1280], ["AAPL", "light", 1280], ["AAPL", "dark", 360], ["AAPL", "light", 360], ["TMPV.NS", "dark", 1280], ["TMPV.NS", "light", 1280], ["TMPV.NS", "dark", 360], ["TMPV.NS", "light", 360]];
for (const [sym, theme, width] of matrix) {
    const { ctx, page } = await open(theme, width, width === 360 ? 780 : 900);
    const tag = `${sym.replace(".", "_")}-${theme}-${width === 360 ? "360" : "desktop"}`;
    await page.goto(`${BASE}/stock/${sym}?tab=financials`, { waitUntil: "networkidle" });
    await page.waitForSelector("[data-testid=fin-scroll] tbody tr", { timeout: 45000 }); await settle(page, 1200);
    const sc = page.locator("[data-testid=fin-scroll]");
    await sc.scrollIntoViewIfNeeded();
    const m1 = await sc.evaluate((el) => ({ sw: el.scrollWidth, cw: el.clientWidth, docOverflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1 }));
    ok(`${tag}: page itself does not overflow sideways`, !m1.docOverflow);
    if (width === 360) ok(`${tag}: table scrolls horizontally (scrollWidth ${m1.sw} > ${m1.cw})`, m1.sw > m1.cw);
    const clipped = await page.evaluate(() => [...document.querySelectorAll("[data-testid=fin-scroll] td")].filter((c) => c.scrollWidth > c.clientWidth + 1).length);
    ok(`${tag}: no clipped cell values`, clipped === 0, `${clipped} clipped`);
    const hint = await page.getByText(/Swipe the table sideways/).isVisible().catch(() => false);
    ok(`${tag}: scroll hint ${width === 360 ? "visible" : "hidden"} on ${width === 360 ? "mobile" : "desktop"}`, hint === (width === 360));
    await page.screenshot({ path: path.join(SHOTS, `financials-${tag}-start.png`) });
    if (width === 360) {
        await sc.evaluate((el) => { el.scrollLeft = el.scrollWidth; }); await settle(page, 400);
        const sticky = await page.evaluate(() => { const c = document.querySelector("[data-testid=fin-scroll]").getBoundingClientRect(); const h = document.querySelector("[data-testid=fin-scroll] tbody th").getBoundingClientRect(); return { dx: Math.abs(h.left - c.left), w: h.width }; });
        ok(`${tag}: first column stays pinned while scrolled right`, sticky.dx <= 3, `offset ${sticky.dx.toFixed(1)}px, width ${sticky.w.toFixed(0)}px`);
        await page.screenshot({ path: path.join(SHOTS, `financials-${tag}-scrolled.png`) });
    }
    await ctx.close();
}

await browser.close();
const failed = out.checks.filter((c) => !c.pass);
console.log(`\n${out.checks.length - failed.length}/${out.checks.length} checks passed; ${out.errors.length} page/console errors`);
if (out.errors.length) console.log(out.errors.join("\n"));
fs.writeFileSync(path.join(SHOTS, "stepzero-results.json"), JSON.stringify(out, null, 2));
process.exit(failed.length || out.errors.length ? 1 : 0);
