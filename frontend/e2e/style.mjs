// Terminal style verification: fonts (only the three Plex families), no FOUT gate, axe on both themes + 360 px, screenshots.
import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
const here = path.dirname(fileURLToPath(import.meta.url));
const SHOTS = path.resolve(here, "../../Docs/screenshots/terminal");
fs.mkdirSync(SHOTS, { recursive: true });
const axeSrc = fs.readFileSync(path.resolve(here, "../node_modules/axe-core/axe.min.js"), "utf8");
const BASE = "http://localhost:5173";
const EDGE = process.env.BROWSER_PATH || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const out = { checks: [], errors: [] };
const ok = (n, p, d = "") => { out.checks.push({ name: n, pass: p, detail: d }); console.log(`${p ? "PASS" : "FAIL"}  ${n}${d ? "  — " + d : ""}`); };
const browser = await chromium.launch({ executablePath: EDGE });
const ALLOWED = ["IBM Plex Mono", "IBM Plex Sans", "IBM Plex Sans Condensed"];

async function audit(page, label) {
    await page.waitForTimeout(1500);
    const f = await page.evaluate((allowed) => {
        const fams = {};
        for (const el of document.querySelectorAll("body *")) {
            if (!el.childNodes.length || ![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
            const cs = getComputedStyle(el); if (cs.display === "none" || cs.visibility === "hidden") continue;
            const fam = cs.fontFamily.split(",")[0].replace(/["']/g, "").trim();
            (fams[fam] ||= []).push(el.tagName.toLowerCase() + (el.className && typeof el.className === "string" ? "." + el.className.split(" ")[0] : ""));
        }
        const bad = Object.entries(fams).filter(([k]) => !allowed.includes(k)).map(([k, v]) => `${k}: ${v.slice(0, 3).join(",")}`);
        const monoBad = [...document.querySelectorAll("td, .num, time")].filter((e) => e.textContent.trim() && !getComputedStyle(e).fontFamily.includes("IBM Plex Mono")).length;
        return { bad, monoBad, ready: document.documentElement.classList.contains("fonts-ready"), loaded: ["400 12px \"IBM Plex Mono\"", "400 12px \"IBM Plex Sans\"", "600 12px \"IBM Plex Sans Condensed\""].map((x) => document.fonts.check(x)), tab: document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1, counts: Object.fromEntries(Object.entries(fams).map(([k, v]) => [k, v.length])) };
    }, ALLOWED);
    ok(`${label}: only the 3 Plex families are used`, f.bad.length === 0, f.bad.join(" | ") || JSON.stringify(f.counts));
    ok(`${label}: numbers/cells are Plex Mono`, f.monoBad === 0, `${f.monoBad} offenders`);
    ok(`${label}: fonts loaded and page revealed (no FOUT gate stuck)`, f.ready && f.loaded.every(Boolean));
    ok(`${label}: no horizontal overflow`, f.tab);
    await page.addScriptTag({ content: axeSrc });
    const v = await page.evaluate(async () => (await window.axe.run(document, { runOnly: ["wcag2a", "wcag2aa"] })).violations.map((x) => ({ id: x.id, impact: x.impact, n: x.nodes.length, s: x.nodes[0]?.target?.join(" ").slice(0, 70) })));
    const bad = v.filter((x) => ["serious", "critical"].includes(x.impact));
    ok(`${label}: axe 0 serious/critical`, bad.length === 0, bad.map((x) => `${x.id}x${x.n} [${x.s}]`).join("; ") || `${v.length} minor`);
}
const routes = [["home", "/"], ["stock-overview", "/stock/AAPL"], ["stock-financials", "/stock/AAPL?tab=financials"], ["stock-news", "/stock/AAPL?tab=news"], ["stock-peers", "/stock/AAPL?tab=similar"], ["stock-tmpv", "/stock/TMPV.NS"]];
for (const [theme, w] of [["dark", 1440], ["light", 1440], ["dark", 360], ["light", 360]]) {
    const ctx = await browser.newContext({ viewport: { width: w, height: w === 360 ? 780 : 950 } });
    await ctx.addInitScript((t) => { try { localStorage.setItem("veracity.theme", t); } catch { /* */ } }, theme);
    const page = await ctx.newPage();
    page.on("pageerror", (e) => out.errors.push(e.message.slice(0, 150)));
    for (const [name, url] of routes) {
        if (w === 360 && name === "stock-peers") continue;
        await page.goto(BASE + url, { waitUntil: "networkidle" });
        await page.waitForSelector("main h1, main h2", { timeout: 30000 });
        await audit(page, `${name} ${theme} ${w}`);
        await page.screenshot({ path: path.join(SHOTS, `${name}-${theme}-${w}.png`) });
    }
    // search dropdown + shortcuts dialog
    await page.goto(BASE + "/", { waitUntil: "networkidle" });
    await page.keyboard.press("/"); await page.keyboard.type("tata", { delay: 40 }); await page.waitForSelector("[role=option]", { timeout: 15000 });
    await audit(page, `search dropdown ${theme} ${w}`); await page.screenshot({ path: path.join(SHOTS, `search-${theme}-${w}.png`) });
    await page.keyboard.press("Escape"); await page.locator("main").click({ position: { x: 5, y: 5 } }); await page.keyboard.press("?");
    await page.waitForSelector("dialog[open]", { timeout: 5000 }).catch(() => {});
    if (await page.locator("dialog[open]").count()) { await audit(page, `shortcuts ${theme} ${w}`); await page.screenshot({ path: path.join(SHOTS, `shortcuts-${theme}-${w}.png`) }); }
    await ctx.close();
}
// number keys switch tabs
{
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 950 } }); const page = await ctx.newPage();
    await page.goto(BASE + "/stock/AAPL", { waitUntil: "networkidle" }); await page.waitForSelector("[role=tab]");
    await page.locator("main").click({ position: { x: 3, y: 3 } });
    await page.keyboard.press("2"); await page.waitForTimeout(400);
    ok("key 2 switches to FINANCIALS", (await page.locator("[aria-label=Sections] [role=tab][aria-selected=true]").innerText()).toUpperCase().includes("FINANCIALS"));
    await page.keyboard.press("3"); await page.waitForTimeout(400);
    ok("key 3 switches to NEWS", (await page.locator("[aria-label=Sections] [role=tab][aria-selected=true]").innerText()).toUpperCase().includes("NEWS"));
    ok("tape and status bar present", (await page.locator("[aria-label='Index ticker tape']").count()) === 1 && (await page.locator("[aria-label='Market status and exchange clocks']").count()) === 1);
    await ctx.close();
}
await browser.close();
const failed = out.checks.filter((c) => !c.pass);
console.log(`\n${out.checks.length - failed.length}/${out.checks.length} passed; ${out.errors.length} page errors`);
fs.writeFileSync(path.join(SHOTS, "results.json"), JSON.stringify(out, null, 2));
process.exit(failed.length ? 1 : 0);
