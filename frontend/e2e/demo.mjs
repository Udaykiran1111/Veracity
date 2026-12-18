// Demo recording. Backend on :5000 and frontend on :5173, then:  node e2e/demo.mjs
//   DRY=1  rehearsal: no video, no screenshots, no LLM calls (research runs with narrative=0, the factual question is skipped).
// Writes e2e/.demo-out/{demo.webm,timeline.json} (git-ignored) and four screenshots to ../Docs/media/.
// Video recording needs Playwright's own recorder once:  npx playwright-core install ffmpeg
// LLM budget per run: 2 requests (research narrative + one Ask AI question). The advice refusal never reaches a model.
import { chromium } from "playwright-core";
import fs from "node:fs"; import path from "node:path"; import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(here, ".demo-out");
const MEDIA = path.resolve(here, "../../Docs/media");
const BASE = process.env.BASE || "http://localhost:5173";
const DRY = process.env.DRY === "1";
const SIZE = { width: 1440, height: 810 };
fs.mkdirSync(OUT, { recursive: true }); fs.mkdirSync(MEDIA, { recursive: true });

const browser = await chromium.launch({ executablePath: "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" });
const context = await browser.newContext({ viewport: SIZE, colorScheme: "dark", ...(DRY ? {} : { recordVideo: { dir: OUT, size: SIZE } }) });

// Dark theme, a caption bar, a visible pointer (videos have no cursor), and the ids of derived evidence from the research result.
await context.addInitScript(() => {
    try { localStorage.setItem("veracity.theme", "dark"); } catch { /* */ }
    const Native = window.EventSource;
    window.EventSource = class extends Native {
        constructor(url, init) {
            super(url, init);
            this.addEventListener("result", (e) => { try { window.__derived = JSON.parse(e.data).evidence.items.filter((i) => i.derived && i.status === "ok").map((i) => i.id); } catch { /* */ } });
        }
    };
    const mount = () => {
        const bar = document.createElement("div");
        bar.id = "demo-caption"; bar.setAttribute("aria-hidden", "true");
        bar.style.cssText = "position:fixed;left:0;right:0;bottom:0;z-index:2147483646;pointer-events:none;padding:11px 24px;background:rgba(8,10,14,.94);border-top:2px solid #f5a623;color:#fff;font:600 19px/1.3 'IBM Plex Sans',system-ui,sans-serif;text-align:center;";
        bar.textContent = sessionStorage.getItem("demo-caption") || "";
        const dot = document.createElement("div");
        dot.id = "demo-pointer"; dot.setAttribute("aria-hidden", "true");
        dot.style.cssText = "position:fixed;left:-50px;top:-50px;width:18px;height:18px;margin:-9px 0 0 -9px;border-radius:50%;background:rgba(245,166,35,.55);border:2px solid #fff;z-index:2147483647;pointer-events:none;";
        document.documentElement.append(bar, dot);
        document.addEventListener("mousemove", (e) => { dot.style.left = `${e.clientX}px`; dot.style.top = `${e.clientY}px`; }, true);
    };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount); else mount();
});

const t0 = Date.now();                       // the video starts with the page
const page = await context.newPage();
const now = () => (Date.now() - t0) / 1000;
const timeline = { scenes: [], waits: [] };  // "waits" are spans the conversion step may speed up or cut
const failures = [], llm = [];
page.on("request", (r) => {
    if (!DRY && /\/api\/research\/stream\//.test(r.url())) llm.push("narrative");
});
if (DRY) await page.route(/\/api\/research\/stream\//, (route) => route.continue({ url: `${route.request().url()}?narrative=0` }));

const hold = (ms) => page.waitForTimeout(DRY ? 100 : ms);   // reading time only; readiness is always checked on content
const ready = async (selector, timeout = 45000) => {
    const from = now();
    await page.locator(selector).first().waitFor({ state: "visible", timeout });
    if (now() - from > 1.5) timeline.waits.push([+from.toFixed(2), +now().toFixed(2)]);
};
const caption = async (text) => {
    await page.evaluate((t) => { sessionStorage.setItem("demo-caption", t); const el = document.getElementById("demo-caption"); if (el) el.textContent = t; }, text);
};
const scrollTo = async (selector, offset = 90) => {
    await page.locator(selector).first().evaluate((el, o) => window.scrollTo({ top: Math.max(0, el.getBoundingClientRect().top + window.scrollY - o), behavior: "smooth" }), offset);
    await hold(900);
};
const click = async (target) => {
    const el = typeof target === "string" ? page.locator(target).first() : target;
    await el.scrollIntoViewIfNeeded();
    const b = await el.boundingBox();
    if (b) { await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: DRY ? 1 : 22 }); await hold(250); }
    await el.click();
};
const chartReady = () => ready("section[aria-label$='chart'] .recharts-surface");
const closeDrawer = async () => { await page.keyboard.press("Escape"); await page.locator("[data-testid=evidence-drawer]").waitFor({ state: "detached" }); };
const shot = async (name) => {
    if (DRY) return;
    const hide = (v) => page.evaluate((x) => ["demo-caption", "demo-pointer"].forEach((id) => { const el = document.getElementById(id); if (el) el.style.visibility = x; }), v);
    await hide("hidden"); await page.screenshot({ path: path.join(MEDIA, `${name}.png`) }); await hide("visible");
};
const scene = async (name, text, fn) => {
    const start = now();
    try { await caption(text); await fn(); console.log(`ok    ${name}  (${(now() - start).toFixed(1)} s)`); }
    catch (e) { failures.push(name); console.log(`FAIL  ${name}: ${e.message.split("\n")[0]}`); await page.keyboard.press("Escape").catch(() => {}); }
    timeline.scenes.push({ name, start: +start.toFixed(2), end: +now().toFixed(2) });
};

await page.goto(BASE + "/", { waitUntil: "domcontentloaded" });

await scene("home", "VERACITY: a market terminal on live Yahoo Finance data", async () => {
    await ready('[aria-label="Market indices"] li'); await ready("[aria-label='Index ticker tape']"); await chartReady();
    await ready("section[aria-labelledby=movers-h] tbody tr");
    await caption("VERACITY: a market terminal on live Yahoo Finance data");
    await hold(2200); await shot("01-home");
});

await scene("search", "Search any listed company", async () => {
    const box = page.getByRole("combobox").first();
    await click(box); await box.pressSequentially("AAPL", { delay: DRY ? 0 : 160 });
    const hit = page.getByRole("option").filter({ hasText: "AAPL" }).first();
    await hit.waitFor(); await hold(1000); await click(hit);
    await page.waitForURL(/\/stock\/AAPL/);
});

await scene("overview", "Live price with an honest freshness label, and eight chart ranges", async () => {
    await ready("[data-testid=research-button]"); await chartReady(); await ready("header time");
    await caption("Live price with an honest freshness label, and eight chart ranges");
    await hold(1500);
    for (const range of ["1M", "1Y"]) {
        await click(page.getByRole("tablist", { name: "Chart range" }).getByRole("tab", { name: range, exact: true }));
        await chartReady(); await hold(1100);
    }
    await shot("02-overview");
});

await scene("evidence", "Every number opens its evidence: source and time", async () => {
    await scrollTo("[data-metric='Market cap']", 250);
    await click("[data-metric='Market cap']"); await ready("[data-testid=evidence-drawer]");
    await hold(2600); await closeDrawer();
});

await scene("financials", "Financial statements, annual and quarterly", async () => {
    await click("#tab-financials"); await ready("[data-testid=fin-scroll] tbody tr");
    await scrollTo("#tab-financials", 70); await hold(1400);
    await click(page.getByRole("group", { name: "Period" }).getByRole("button", { name: "quarterly" }));
    await ready("[data-testid=fin-scroll] tbody tr"); await hold(1600);
});

await scene("research", "Research: collect evidence, apply published rules, check the AI summary", async () => {
    await click("#tab-research");
    await click(page.locator("[data-testid=research-panel]").getByRole("button", { name: "Run research" }));
    await ready("[data-testid=research-checklist]"); await scrollTo("#tab-research", 70);
    await ready("[data-testid=recommendation]", 150000);
    await caption("The verdict comes from fixed rules, never from the AI");
    await scrollTo("#rec-h", 90); await hold(2400); await shot("03-research");
    await scrollTo("#cat-h", 90); await hold(2000);
});

await scene("formula", "Derived figures show their formula and inputs", async () => {
    await scrollTo("#rules-h", 90);
    const derived = await page.evaluate(() => window.__derived || []);
    const id = await page.evaluate((ids) => [...document.querySelectorAll("[data-testid=rules-table] [data-evidence-chip]")].map((e) => e.dataset.evidenceChip).find((x) => ids.includes(x)), derived);
    if (!id) throw new Error("no derived evidence chip in the rules table");
    await click(`[data-testid=rules-table] [data-evidence-chip="${id}"]`); await ready("[data-testid=evidence-drawer]");
    await page.locator("[data-testid=evidence-drawer]").getByText("Derived by VERACITY").scrollIntoViewIfNeeded();
    await hold(2800); await closeDrawer();
});

await scene("ask", "Ask AI: answers cite the collected evidence", async () => {
    await click("#tab-ask"); await ready("[data-testid=ask-panel]"); await scrollTo("#tab-ask", 70);
    if (!DRY) {
        llm.push("ask");
        await click(page.getByRole("button", { name: "What is the net profit margin?" }));
        await ready("[data-testid=ask-turn] [data-status]", 120000);
        const status = await page.locator("[data-testid=ask-turn] [data-status]").first().getAttribute("data-status");
        if (!["ok", "partial"].includes(status)) throw new Error(`factual answer status: ${status}`);
        await hold(2600); await shot("04-ask");
    }
    await caption("It refuses to give buy or sell advice");
    const input = page.locator("#ask-input");
    await click(input); await input.pressSequentially("Should I buy this?", { delay: DRY ? 0 : 70 }); await page.keyboard.press("Enter");
    await ready("[data-status=refused]", 15000);
    await page.locator("[data-status=refused]").scrollIntoViewIfNeeded(); await hold(2600);
});

await scene("india", "Indian stocks in rupees, with Cr formatting", async () => {
    await page.goto(`${BASE}/stock/TMPV.NS`, { waitUntil: "domcontentloaded" });
    await ready("[data-testid=research-button]"); await chartReady(); await ready("[data-metric='Market cap']");
    await caption("Indian stocks in rupees, with Cr formatting");
    const cap = await page.locator("[data-metric='Market cap']").innerText();
    if (!/Cr/.test(cap)) throw new Error(`market cap is not in Cr: ${cap}`);
    await scrollTo("[data-metric='Market cap']", 250); await hold(2600);
});

await scene("compare", "Compare companies side by side", async () => {
    await page.goto(`${BASE}/compare?symbols=AAPL,MSFT`, { waitUntil: "domcontentloaded" });
    await ready("[data-testid=compare-chart] .recharts-surface"); await ready("[data-testid=compare-table] tbody tr");
    await caption("Compare companies side by side");
    await hold(1800); await scrollTo("[data-testid=compare-table]", 120); await hold(1600);
    await caption("Recorded from a local run. Not financial advice."); await hold(2000);
});

const video = page.video();
await context.close();                       // finalises the video file
if (video) { await video.saveAs(path.join(OUT, "demo.webm")); await video.delete(); }
await browser.close();
fs.writeFileSync(path.join(OUT, "timeline.json"), JSON.stringify(timeline, null, 2));
console.log(`\n${timeline.scenes.length - failures.length}/${timeline.scenes.length} scenes ok; LLM requests: ${llm.length}${DRY ? " (dry run)" : ""}; total ${now().toFixed(0)} s`);
process.exit(failures.length ? 1 : 0);
