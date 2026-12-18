// Run any browser e2e script against ANOTHER API (for example the Python backend) without changing app behaviour:
//   API_URL=http://localhost:5001 node e2e/with-api.mjs final.mjs [args...]      (optional: PORT=5174, SHOTS_DIR=../../Docs/screenshots/py-final)
// It starts a second Vite dev server on PORT with VITE_API_URL=API_URL, runs e2e/<script> with BASE pointing at it, then stops ONLY that dev server (by PID).
// The API must allow the dev server's origin (CORS_ORIGINS=http://localhost:5173,http://localhost:5174).
import { spawn, spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const [script = "final.mjs", ...args] = process.argv.slice(2);
const API_URL = process.env.API_URL;
if (!API_URL) { console.error("Set API_URL, e.g. API_URL=http://localhost:5001"); process.exit(2); }
const PORT = process.env.PORT || "5175";
try { await fetch(`http://localhost:${PORT}`); console.error(`Port ${PORT} is already in use: set PORT to a free port that the API allows in CORS_ORIGINS`); process.exit(2); } catch { /* free */ }
const vite = spawn(process.execPath, [path.join(root, "node_modules/vite/bin/vite.js"), "--port", PORT, "--strictPort", "--host", "127.0.0.1"], { cwd: root, env: { ...process.env, VITE_API_URL: API_URL }, stdio: "ignore" });
const stop = () => { try { if (process.platform === "win32") spawnSync("taskkill", ["/pid", String(vite.pid), "/T", "/F"], { stdio: "ignore" }); else vite.kill(); } catch { /* already gone */ } };
process.on("exit", stop); process.on("SIGINT", () => { stop(); process.exit(130); });
const base = `http://localhost:${PORT}`;
for (let i = 0; i < 60; i++) { try { if ((await fetch(base)).ok) break; } catch { /* not ready */ } await new Promise((r) => setTimeout(r, 500)); }
console.log(`[with-api] ${script} against API ${API_URL} via ${base}`);
const r = spawnSync(process.execPath, [path.join(here, script), ...args], { cwd: root, env: { ...process.env, BASE: base }, stdio: "inherit" });
stop();
process.exit(r.status ?? 1);
