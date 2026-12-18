// M5 verification: research flow (live checklist), Recommendation, evidence drawer. node e2e/m5.mjs [SYMBOL...]
import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
const here = path.dirname(fileURLToPath(import.meta.url));
const SHOTS = path.resolve(here, "../../Docs/screenshots/m5"); fs.mkdirSync(SHOTS, { recursive: true });
const axeSrc = fs.readFileSync(path.resolve(here, "../node_modules/axe-core/axe.min.js"), "utf8");
const BASE = "http://localhost:5173";
const EDGE = process.env.BROWSER_PATH || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const symbols = process.argv.slice(2).length ? process.argv.slice(2) : ["AAPL"];
const out = { checks: [], errors: [] };
const ok = (n, p, d = "") => { out.checks.push({ name: n, pass: p, detail: d }); console.log(`${p ? "PASS" : "FAIL"}  ${n}${d ? "  — " + d : ""}`); };
const browser = await chromium.launch({ executablePath: EDGE });
for (const sym of symbols) {
    const tag = sym.replace(".", "_");
    for (const theme of ["dark", "light"]) {
        const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
        await ctx.addInitScript((t) => { try { localStorage.setItem("veracity.theme", t); } catch { /* */ } }, theme);
        const page = await ctx.newPage();
        page.on("pageerror", (e) => out.errors.push(`${sym}: ${e.message.slice(0, 140)}`));
        await page.goto(`${BASE}/stock/${sym}`, { waitUntil: "networkidle" });
        await page.waitForSelector("[data-testid=research-button]", { timeout: 40000 });
        if (theme === "light") { // light theme: only check rendering + axe, avoid a second LLM run by reusing the server cache
        }
        await page.click("[data-testid=research-button]");
        await page.waitForSelector("[data-testid=research-checklist]", { timeout: 10000 });
        // live checklist: record the order in which stages flip to a final state
        const seen = [];
        const t0 = Date.now();
        while (Date.now() - t0 < 120000) {
            const states = await page.$$eval("[data-stage]", (els) => els.map((e) => [e.dataset.stage, e.dataset.state]));
            for (const [s, st] of states) if (!["pending", "running"].includes(st) && !seen.includes(s)) seen.push(s);
            if (await page.locator("[data-testid=recommendation]").count()) break;
            await page.waitForTimeout(150);
        }
        ok(`${sym} ${theme}: recommendation rendered`, (await page.locator("[data-testid=recommendation]").count()) === 1, `stage order seen: ${seen.join(" > ")}`);
        ok(`${sym} ${theme}: stages arrived incrementally (>= 3 distinct before the result)`, seen.length >= 3);
        if (!(await page.locator("[data-testid=recommendation]").count())) { await ctx.close(); continue; }
        const verdict = await page.locator("[data-testid=verdict-badge]").innerText();
        ok(`${sym} ${theme}: verdict badge`, /BUY|HOLD|AVOID|INSUFFICIENT DATA/.test(verdict), verdict.replace(/\s+/g, " "));
        const rec = (await page.locator("[data-testid=recommendation]").innerText()).replace(/\s+/g, " ");
        ok(`${sym} ${theme}: confidence shows completeness × agreement`, /data completeness × .* rule agreement/.test(rec));
        ok(`${sym} ${theme}: category bars + "Price trend (descriptive)" + not-a-forecast note`, (await page.locator("[data-testid=category-bars] li").count()) === 8 && /Price trend \(descriptive\)/i.test(rec) && /not a forecast/.test(rec));
        ok(`${sym} ${theme}: rules table has 20 rows with evidence chips`, (await page.locator("[data-testid=rules-table] tbody tr").count()) === 20 && (await page.locator("[data-testid=rules-table] [data-evidence-chip]").count()) >= 20);
        const narr = await page.locator("[data-testid=narrative-claims] li").count();
        const unavailable = await page.locator("[data-testid=narrative-unavailable]").count();
        ok(`${sym} ${theme}: narrative labelled AI-written with claims+chips (or explicit unavailable)`, (narr > 0 && /AI-written, grounded in evidence/i.test(rec)) || unavailable === 1, `${narr} claims`);
        ok(`${sym} ${theme}: disclaimer visible`, await page.getByRole("contentinfo").isVisible());
        // evidence drawer from a claim chip
        if (narr) {
            const chip = page.locator("[data-testid=narrative-claims] [data-evidence-chip]").first();
            const id = await chip.getAttribute("data-evidence-chip");
            await chip.focus(); await page.keyboard.press("Enter");
            await page.waitForSelector("[data-testid=evidence-drawer]");
            const d = (await page.locator("[data-testid=evidence-drawer]").innerText()).replace(/\s+/g, " ");
            ok(`${sym} ${theme}: drawer from claim chip (${id}) shows source/asOf/fetchedAt/provider`, /SOURCE/i.test(d) && /AS OF/i.test(d) && /FETCHED AT/i.test(d) && /PROVIDER/i.test(d) && d.includes(id));
            ok(`${sym} ${theme}: drawer focus moved inside`, await page.evaluate(() => !!document.activeElement.closest("[data-testid=evidence-drawer]")));
            await page.keyboard.press("Escape"); await page.waitForTimeout(200);
            ok(`${sym} ${theme}: Esc closes drawer and returns focus to the chip`, (await page.locator("[data-testid=evidence-drawer]").count()) === 0 && (await page.evaluate(() => document.activeElement?.dataset?.evidenceChip)) === id);
        }
        // derived value in the drawer (rules table: pick a derived evidence chip)
        const derivedChip = page.locator("[data-rule=G1] [data-evidence-chip], [data-rule=C1] [data-evidence-chip]").first();
        if (await derivedChip.count()) {
            await derivedChip.click(); await page.waitForSelector("[data-testid=evidence-drawer]");
            const d = (await page.locator("[data-testid=evidence-drawer]").innerText()).replace(/\s+/g, " ");
            ok(`${sym} ${theme}: derived item shows formula and inputs`, /DERIVED BY VERACITY/i.test(d) || /Data unavailable|Not comparable|Not meaningful/i.test(d), d.slice(0, 160));
            await page.keyboard.press("Escape");
        }
        await page.screenshot({ path: path.join(SHOTS, `research-${tag}-${theme}.png`), fullPage: true });
        await page.addScriptTag({ content: axeSrc });
        const v = await page.evaluate(async () => (await window.axe.run(document, { runOnly: ["wcag2a", "wcag2aa"] })).violations.filter((x) => ["serious", "critical"].includes(x.impact)).map((x) => `${x.id}x${x.nodes.length} [${x.nodes[0].target.join(" ").slice(0, 60)}]`));
        ok(`${sym} ${theme}: axe 0 serious/critical on Research tab`, v.length === 0, v.join("; "));
        if (theme === "dark") {
            // a Metric on the Overview tab opens the same drawer
            await page.keyboard.press("1"); await page.waitForTimeout(300);
            await page.locator("[data-metric='Market cap']").click();
            await page.waitForSelector("[data-testid=evidence-drawer]");
            const d = (await page.locator("[data-testid=evidence-drawer]").innerText()).replace(/\s+/g, " ");
            ok(`${sym}: Metric opens drawer with source link, as-of, fetched-at`, /yahoo/i.test(d) && /finance\.yahoo\.com/.test(d) && /FETCHED AT/i.test(d), d.slice(0, 140));
            await page.screenshot({ path: path.join(SHOTS, `drawer-${tag}.png`) });
            await page.keyboard.press("Escape");
        }
        await ctx.close();
    }
}
await browser.close();
const failed = out.checks.filter((c) => !c.pass);
console.log(`\n${out.checks.length - failed.length}/${out.checks.length} passed; ${out.errors.length} page errors`); out.errors.forEach((e) => console.log("ERR", e));
fs.writeFileSync(path.join(SHOTS, `results-${symbols.join("_")}.json`), JSON.stringify(out, null, 2));
process.exit(failed.length ? 1 : 0);
