// Turns the recording from demo.mjs into Docs/media/veracity-teaser.gif (about 40 s, under 8 MB) and veracity-demo.mp4.
//   node e2e/demo-convert.mjs          (FFMPEG=/path/to/ffmpeg if it is not on PATH)
import { execFileSync } from "node:child_process";
import fs from "node:fs"; import path from "node:path"; import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(here, ".demo-out"), MEDIA = path.resolve(here, "../../Docs/media");
const FFMPEG = process.env.FFMPEG || "ffmpeg";
const TARGET_S = 40, MAX_BYTES = 8_000_000;
const src = path.join(OUT, "demo.webm");
const { scenes } = JSON.parse(fs.readFileSync(path.join(OUT, "timeline.json"), "utf8"));
const run = (args) => execFileSync(FFMPEG, ["-v", "error", "-y", ...args], { stdio: "inherit" });

// Parts kept in the teaser, per scene: [from, to] in seconds after the scene starts; negative values count back from its end.
// Everything else (page loads, model latency, long holds) is cut. Check these against the frames after a new recording.
const KEEP = {
    home: [[8.2, 11.2]],
    search: [[0.2, 4.2]],
    overview: [[2, 3], [4.8, 8.8]],
    evidence: [[0.7, 3.2]],
    financials: [[0.8, 2.6], [4.4, 6.4]],
    research: [[1.6, 2.4], [3.6, 6.6], [-7.5, -5.5], [-3.5, -1.5]],
    formula: [[1.2, 4.2]],
    ask: [[1.8, 3.4], [-9.4, -7.4], [-6.4, -2.4]],
    india: [[2.7, 5.2]],
    compare: [[2.4, 4.6], [-2, 0]]
};
const segments = scenes.flatMap((s) => (KEEP[s.name] || []).map(([a, b]) => [a < 0 ? s.end + a : s.start + a, b <= 0 ? s.end + b : s.start + b]));
const kept = segments.reduce((t, [a, b]) => t + b - a, 0);
const speed = Math.max(1, kept / TARGET_S);

const cut = segments.map(([a, b], i) => `[s${i}]trim=${a.toFixed(2)}:${b.toFixed(2)},setpts=PTS-STARTPTS[c${i}]`).join(";");
const graph = `[0:v]split=${segments.length}${segments.map((_, i) => `[s${i}]`).join("")};${cut};${segments.map((_, i) => `[c${i}]`).join("")}concat=n=${segments.length}:v=1,setpts=PTS/${speed.toFixed(4)}`;

const gif = path.join(MEDIA, "veracity-teaser.gif");
let fitted = false;
for (const [width, fps, colors] of [[960, 12, 128], [960, 10, 64], [854, 10, 64], [854, 8, 64], [720, 8, 64]]) {
    run(["-i", src, "-filter_complex", `${graph},fps=${fps},scale=${width}:-1:flags=lanczos,split[x][y];[x]palettegen=max_colors=${colors}:stats_mode=full[p];[y][p]paletteuse=dither=none`, "-loop", "0", gif]);
    const bytes = fs.statSync(gif).size;
    console.log(`teaser ${width}px ${fps}fps ${colors} colours: ${(bytes / 1048576).toFixed(2)} MB, ${(kept / speed).toFixed(1)} s (${speed.toFixed(2)}x)`);
    if (bytes < MAX_BYTES) { fitted = true; break; }
}
if (!fitted) { console.error("teaser is still over 8 MB"); process.exit(1); }

// Full demo: the whole run at real speed, minus the first page load.
const mp4 = path.join(MEDIA, "veracity-demo.mp4");
run(["-ss", String(Math.max(0, scenes[0].start + 8)), "-i", src, "-c:v", "libx264", "-preset", "slow", "-crf", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", mp4]);
console.log(`mp4: ${(fs.statSync(mp4).size / 1048576).toFixed(2)} MB`);
