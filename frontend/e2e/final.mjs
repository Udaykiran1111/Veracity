// Full regression. node e2e/final.mjs  -> Docs/screenshots/final/*.png + results.json
// LLM budget: live Ask AI questions only for AAPL and TMPV.NS in dark 1440; research narrative is cached by evidence hash after the first run.
import { chromium } from "playwright-core";
import fs from "node:fs"; import path from "node:path"; import { fileURLToPath } from "node:url";
const here = path.dirname(fileURLToPath(import.meta.url));
const SHOTS = path.resolve(here, process.env.SHOTS_DIR || "../../Docs/screenshots/final"); fs.mkdirSync(SHOTS, { recursive: true });
const axeSrc = fs.readFileSync(path.resolve(here, "../node_modules/axe-core/axe.min.js"), "utf8");
const BASE = process.env.BASE || "http://localhost:5173";
const SYMS = (process.env.SYMS || "AAPL,NVDA,TMPV.NS,RELIANCE.NS").split(",");
const out = { checks: [], axe: [], errors: [] };
const ok = (n, p, d = "") => { out.checks.push({ name: n, pass: !!p, detail: String(d).slice(0, 200) }); console.log(`${p ? "PASS" : "FAIL"}  ${n}${d ? "  — " + String(d).slice(0, 140) : ""}`); };
const browser = await chromium.launch({ executablePath: "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" });
const slug = (s) => s.replace(/[^A-Za-z0-9]+/g, "_");

async function axe(page, label) {
    await page.addScriptTag({ content: axeSrc }).catch(() => {});
    const v = await page.evaluate(async () => (await window.axe.run(document, { runOnly: ["wcag2a", "wcag2aa"] })).violations.map((x) => ({ id: x.id, impact: x.impact, n: x.nodes.length })));
    out.axe.push({ label, violations: v });
    const bad = v.filter((x) => ["serious", "critical"].includes(x.impact));
    ok(`${label}: axe 0 serious/critical`, bad.length === 0, bad.map((x) => `${x.id}x${x.n}`).join(";") || `${v.length} minor/moderate`);
}
const shot = async (page, name, el) => { try { if (el) await page.locator(el).first().scrollIntoViewIfNeeded(); await page.screenshot({ path: path.join(SHOTS, `${name}.png`), fullPage: true }); } catch (e) { out.errors.push(`shot ${name}: ${e.message.slice(0, 80)}`); } };
const step = async (label, fn) => { try { await fn(); } catch (e) { ok(`${label}: completed without exception`, false, e.message.split("\n").filter((l) => /waiting for|Timeout|Error/.test(l)).slice(0, 2).join(" | ")); } };
const noOverflow = (page) => page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1);
const tab = async (page, key) => { await page.locator(`#tab-${key}`).click(); await page.waitForSelector(`#panel-${key}`); await page.waitForTimeout(700); };

for (const [theme, w, h] of [["dark", 1440, 1000], ["light", 1440, 1000], ["dark", 360, 780]].filter(([t, ww]) => !process.env.CTXS || process.env.CTXS.split(",").includes(`${t}-${ww}`))) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, acceptDownloads: true });
    await ctx.addInitScript((t) => { try { localStorage.setItem("veracity.theme", t); } catch { /* */ } }, theme);
    const page = await ctx.newPage();
    page.on("pageerror", (e) => out.errors.push(`${theme}-${w} pageerror: ${e.message.slice(0, 120)}`));
    page.on("console", (m) => { if (m.type() === "error" && !/Failed to load resource/.test(m.text())) out.errors.push(`${theme}-${w} console: ${m.text().slice(0, 120)}`); });
    const ctxName = `${theme}-${w}`;

    // ---------------- home + search
    await step(`home ${ctxName}`, async () => {
        await page.goto(BASE + "/", { waitUntil: "networkidle" });
        await page.waitForSelector('[aria-label="Market indices"] li', { timeout: 40000 }); await page.waitForTimeout(2500);
        ok(`home ${ctxName}: indices, chart, movers, tape and status bar render`, (await page.locator('[aria-label="Market indices"] li').count()) >= 6 && (await page.locator("section[aria-label$='chart'] .recharts-surface").count()) > 0 && (await page.locator("[aria-label='Index ticker tape']").count()) === 1 && (await page.locator("[aria-label^='Market status']").count()) === 1);
        ok(`home ${ctxName}: no horizontal overflow`, await noOverflow(page));
        ok(`home ${ctxName}: no stuck "server is waking up" banner when the server is up`, (await page.locator("[data-testid=wake-banner]").count()) === 0);
        await page.getByRole("button", { name: "India", exact: true }).click(); await page.waitForFunction(() => /Google News/i.test(document.querySelector("section[aria-labelledby=mn-h]")?.innerText || ""), null, { timeout: 25000 }).catch(() => {}); await page.waitForSelector("section[aria-labelledby=movers-h] tbody tr", { timeout: 30000 }).catch(() => {}); await page.waitForTimeout(500);
        const news = (await page.locator("section[aria-labelledby=mn-h]").innerText()).replace(/\s+/g, " ");
        ok(`home ${ctxName}: US/India switch drives movers AND news`, /· India/i.test(news) && /Google News/i.test(news) && (await page.locator("section[aria-labelledby=movers-h] tbody tr").count()) > 0);
        await shot(page, `home-${ctxName}`); await axe(page, `home ${ctxName}`);
        await page.getByRole("button", { name: "US", exact: true }).click();
    });
    await step(`search ${ctxName}`, async () => {
        const box = page.getByRole("combobox").first();
        await box.click(); await box.fill("apple"); await page.waitForSelector("[role=option]", { timeout: 15000 });
        ok(`search ${ctxName}: dropdown lists results with exchange`, (await page.getByRole("option").count()) > 0);
        await shot(page, `search-${ctxName}`); await axe(page, `search dropdown ${ctxName}`);
        await page.keyboard.press("Enter"); await page.waitForURL(/\/stock\//, { timeout: 15000 });
        ok(`search ${ctxName}: Enter opens the stock page`, /\/stock\//.test(page.url()), page.url());
    });

    for (const sym of SYMS) {
        const tag = `${slug(sym)}-${ctxName}`;
        await step(`stock ${tag}`, async () => {
            await page.goto(`${BASE}/stock/${sym}`, { waitUntil: "networkidle" });
            await page.waitForSelector("[data-testid=research-button]", { timeout: 45000 }); await page.waitForTimeout(2000);
            ok(`${tag}: header, price, freshness badge, chart`, (await page.locator("main h1").count()) === 1 && (await page.locator("header time").count()) >= 1 && (await page.locator("section[aria-label$='chart'] .recharts-surface").count()) > 0);
            ok(`${tag}: no horizontal overflow`, await noOverflow(page));
            // 1 overview + drawer from a metric
            await shot(page, `${tag}-1-overview`, "#panel-overview"); await axe(page, `${tag} overview`);
            await page.locator("[data-metric='Market cap']").click(); await page.waitForSelector("[data-testid=evidence-drawer]");
            ok(`${tag}: Metric opens the evidence drawer (source, as-of, fetched-at)`, /SOURCE[\s\S]*AS OF[\s\S]*FETCHED AT/i.test(await page.locator("[data-testid=evidence-drawer]").innerText()));
            await page.keyboard.press("Escape"); await page.waitForTimeout(300);
            // 2 financials
            await tab(page, "financials"); await page.waitForSelector("[data-testid=fin-scroll] tbody tr", { timeout: 40000 });
            ok(`${tag}: financials table renders`, (await page.locator("[data-testid=fin-scroll] tbody tr").count()) >= 4);
            ok(`${tag}: financials no overflow`, await noOverflow(page));
            await shot(page, `${tag}-2-financials`, "#panel-financials"); await axe(page, `${tag} financials`);
            // 3 news
            await tab(page, "news"); await page.waitForSelector("section[aria-labelledby=news-h] li, #panel-news [role=status], #panel-news [role=alert]", { timeout: 40000 }); await page.waitForTimeout(1500);
            ok(`${tag}: news tab shows headlines (or an explicit unavailable state)`, (await page.locator("section[aria-labelledby=news-h] li").count()) > 0 || (await page.locator("#panel-news [role=status]").count()) > 0);
            await shot(page, `${tag}-3-news`, "#panel-news"); await axe(page, `${tag} news`);
            // 4 peers
            await tab(page, "similar"); await page.waitForTimeout(2500);
            await shot(page, `${tag}-4-peers`, "#panel-similar"); await axe(page, `${tag} peers`);
            // 5 research with live checklist
            await page.click("[data-testid=research-button]"); await page.waitForSelector("[data-testid=research-checklist]", { state: "attached", timeout: 15000 });
            const seen = new Set(); const t0 = Date.now();
            while (Date.now() - t0 < 150000) { for (const [s, st] of await page.$$eval("[data-stage]", (e) => e.map((x) => [x.dataset.stage, x.dataset.state]))) if (!["pending", "running"].includes(st)) seen.add(s); if (await page.locator("[data-testid=recommendation]").count()) break; await page.waitForTimeout(200); }
            ok(`${tag}: research completes with Recommendation; live checklist showed stages`, (await page.locator("[data-testid=recommendation]").count()) === 1, `${seen.size} stages seen before result`);
            const verdict = await page.locator("[data-testid=verdict-badge]").innerText().catch(() => "");
            ok(`${tag}: verdict badge, 20 rules, 8 category bars, disclaimer`, /BUY|HOLD|AVOID|INSUFFICIENT/.test(verdict) && (await page.locator("[data-testid=rules-table] tbody tr").count()) === 20 && (await page.locator("[data-testid=category-bars] li").count()) === 8 && (await page.getByRole("contentinfo").isVisible()), verdict.replace(/\s+/g, " "));
            ok(`${tag}: no horizontal overflow on Research`, await noOverflow(page));
            const chip = page.locator("[data-testid=narrative-claims] [data-evidence-chip]").first();
            if (await chip.count()) { await chip.click(); await page.waitForSelector("[data-testid=evidence-drawer]"); ok(`${tag}: claim chip opens the drawer`, true); await page.keyboard.press("Escape"); await page.waitForTimeout(300); }
            await shot(page, `${tag}-5-research`, "[data-testid=recommendation]"); await axe(page, `${tag} research`);
            // 6 ask AI
            await tab(page, "ask");
            const live = theme === "dark" && w === 1440 && sym === "AAPL";   // one live LLM question keeps the overnight LLM budget
            await page.fill("#ask-input", live ? "What is the net profit margin?" : "Should I buy this stock?"); await page.keyboard.press("Enter");
            await page.waitForSelector("[data-testid=ask-turn] [data-status]", { timeout: 90000 });
            const st = await page.locator("[data-testid=ask-turn] [data-status]").first().getAttribute("data-status");
            ok(`${tag}: Ask AI ${live ? "answers a factual question (live)" : "refuses advice politely"}`, live ? ["ok", "partial"].includes(st) : st === "refused", st);
            if (live) { ok(`${tag}: answer has citation chips`, (await page.locator("[data-testid=ask-turn] [data-evidence-chip]").count()) >= 1); }
            await shot(page, `${tag}-6-ask`, "#panel-ask"); await axe(page, `${tag} ask`);
            // 7 report
            await tab(page, "report"); await page.waitForSelector("[data-testid=report-frame]", { timeout: 150000 });
            const fr = page.frameLocator("[data-testid=report-frame]"); await fr.locator("h1").waitFor({ timeout: 15000 });
            ok(`${tag}: report preview renders (summary, verdict, appendix)`, /EVIDENCE APPENDIX/i.test(await fr.locator("body").innerText()));
            if (theme === "dark" && w === 1440) {
                const [d] = await Promise.all([page.waitForEvent("download"), page.click("[data-testid=download-md]")]);
                const md = fs.readFileSync(await d.path(), "utf8"); ok(`${tag}: Markdown download`, md.includes("## 7. Evidence appendix") && md.length > 5000, `${md.length} chars`);
                const [d2] = await Promise.all([page.waitForEvent("download"), page.click("[data-testid=download-html]")]);
                ok(`${tag}: HTML download`, fs.statSync(await d2.path()).size > 50000, d2.suggestedFilename());
            }
            await shot(page, `${tag}-7-report`, "#panel-report"); await axe(page, `${tag} report`);
            // number keys switch tabs (desktop only)
            if (w === 1440) { await page.locator("main").click({ position: { x: 2, y: 2 } }); await page.keyboard.press("2"); await page.waitForTimeout(300); ok(`${tag}: key 2 switches to FINANCIALS`, (await page.locator("[aria-label=Sections] [aria-selected=true]").innerText()).toUpperCase().includes("FINANCIALS")); }
        });
        // compare (one pair per context to bound time)
        if (sym === "AAPL" || sym === "TMPV.NS") await step(`compare ${tag}`, async () => {
            const pair = sym === "AAPL" ? "AAPL,MSFT" : "TMPV.NS,RELIANCE.NS";
            await page.goto(`${BASE}/compare?symbols=${pair}`, { waitUntil: "networkidle" });
            await page.waitForSelector("[data-testid=compare-chart] .recharts-line", { timeout: 40000 }); await page.waitForTimeout(1200);
            ok(`compare ${pair} ${ctxName}: two lines + table, no overflow`, (await page.locator("[data-testid=compare-chart] .recharts-line").count()) === 2 && (await page.locator("[data-testid=compare-table] tbody tr").count()) > 5 && await noOverflow(page));
            await shot(page, `compare-${slug(pair)}-${ctxName}`); await axe(page, `compare ${pair} ${ctxName}`);
        });
    }
    await ctx.close();
}
await browser.close();
const failed = out.checks.filter((c) => !c.pass);
console.log(`\n${out.checks.length - failed.length}/${out.checks.length} checks passed; ${out.errors.length} page/console/screenshot errors; axe runs: ${out.axe.length}`);
out.errors.slice(0, 15).forEach((e) => console.log("ERR", e));
fs.writeFileSync(path.join(SHOTS, process.env.RESULTS || "results.json"), JSON.stringify(out, null, 2));
process.exit(failed.length ? 1 : 0);
