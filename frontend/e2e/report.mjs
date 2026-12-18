// Report tab verification: preview, downloads, print CSS. node e2e/report.mjs SYMBOL...
import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
const here = path.dirname(fileURLToPath(import.meta.url));
const SHOTS = path.resolve(here, "../../Docs/screenshots/m5"); fs.mkdirSync(SHOTS, { recursive: true });
const BASE = process.env.BASE || "http://localhost:5173";
const EDGE = process.env.BROWSER_PATH || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const out = { checks: [] };
const ok = (n, p, d = "") => { out.checks.push({ name: n, pass: p, detail: d }); console.log(`${p ? "PASS" : "FAIL"}  ${n}${d ? "  — " + d : ""}`); };
const browser = await chromium.launch({ executablePath: EDGE });
for (const sym of process.argv.slice(2)) {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 }, acceptDownloads: true });
    const page = await ctx.newPage();
    await page.goto(`${BASE}/stock/${sym}?tab=report`, { waitUntil: "networkidle" });
    await page.waitForSelector("[data-testid=report-frame]", { timeout: 120000 });
    const frame = page.frameLocator("[data-testid=report-frame]");
    await frame.locator("h1").waitFor({ timeout: 10000 });
    const txt = (await frame.locator("body").innerText()).replace(/\s+/g, " ");
    ok(`${sym}: preview shows summary, verdict, evidence appendix, disclaimer`, /1\. SUMMARY/i.test(txt) && /2\. VERDICT/i.test(txt) && /EVIDENCE APPENDIX/i.test(txt) && /not financial advice/i.test(txt));
    const fam = await frame.locator("h1").evaluate((e) => getComputedStyle(e).fontFamily);
    ok(`${sym}: report uses Plex typography (embedded)`, /IBM Plex Sans Condensed/.test(fam), fam.slice(0, 60));
    const [dMd] = await Promise.all([page.waitForEvent("download"), page.click("[data-testid=download-md]")]);
    const md = fs.readFileSync(await dMd.path(), "utf8");
    ok(`${sym}: Markdown download (${dMd.suggestedFilename()})`, md.includes("## 1. Summary") && md.includes("## 7. Evidence appendix") && md.length > 5000, `${md.length} chars`);
    const [dHtml] = await Promise.all([page.waitForEvent("download"), page.click("[data-testid=download-html]")]);
    const html = fs.readFileSync(await dHtml.path(), "utf8");
    ok(`${sym}: HTML download is print-ready (A4 @page, no script)`, /@page \{ size: A4/.test(html) && !/<script/i.test(html), dHtml.suggestedFilename());
    await page.screenshot({ path: path.join(SHOTS, `report-${sym.replace(".", "_")}.png`) });
    // print-ready check: render the downloaded HTML to PDF with A4 and make sure it paginates
    const pp = await ctx.newPage(); await pp.setContent(html); const pdf = await pp.pdf({ preferCSSPageSize: true, printBackground: true });
    fs.writeFileSync(path.join(SHOTS, `report-${sym.replace(".", "_")}.pdf`), pdf);
    const pages = (pdf.toString("latin1").match(/\/Type\s*\/Page[^s]/g) || []).length;
    ok(`${sym}: prints to A4 PDF (${pages} pages)`, pages >= 3 && pdf.length > 20000);
    await ctx.close();
}
await browser.close();
const failed = out.checks.filter((c) => !c.pass);
console.log(`\n${out.checks.length - failed.length}/${out.checks.length} passed`);
process.exit(failed.length ? 1 : 0);
