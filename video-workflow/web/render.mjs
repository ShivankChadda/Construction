// Frame-exact renderer for the web scenes (youtube repo film 07's, with the occlusion-aware text check of the
// October Purchase Desk tutorial): Playwright drives Chromium, seeks the
// scene's GSAP timeline to each frame time, screenshots it and pipes the frames into ffmpeg.
//
//   node web/render.mjs                                   # render every web scene -> build/scenes/<id>.mp4
//   node web/render.mjs --scenes S01_bill,S02_pump --jobs 2
//   node web/render.mjs --scenes S01_bill --stills        # PNGs at the middle and end of every beat
//   node web/render.mjs --scenes S01_bill --at 1.5,4.2    # PNGs at given scene times
//   node web/render.mjs --textcheck [--step 0.0333]       # text never overlaps text, on any frame (L10)
//
// Run from video-workflow/. Needs build/timing.json (python3 src/timeline.py).
import { chromium } from "playwright";
import { spawn } from "node:child_process";
import { once } from "node:events";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const args = Object.fromEntries(
  process.argv.slice(2).reduce((acc, a, i, all) => {
    if (a.startsWith("--")) acc.push([a.slice(2), all[i + 1] && !all[i + 1].startsWith("--") ? all[i + 1] : true]);
    return acc;
  }, [])
);

const timing = JSON.parse(fs.readFileSync(path.join(ROOT, "build/timing.json"), "utf8"));
const FPS = timing.fps;
const wanted = args.scenes ? String(args.scenes).split(",") : null;
const scenes = timing.scenes.filter((s) => s.engine === "web" && (!wanted || wanted.includes(s.id)));
if (!scenes.length) { console.error("no matching web scenes"); process.exit(1); }

const MIME = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
  ".png": "image/png", ".svg": "image/svg+xml", ".ttf": "font/ttf", ".woff2": "font/woff2", ".json": "application/json",
  ".jpg": "image/jpeg" };
const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(new URL(req.url, "http://x").pathname));
  if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "Content-Type": MIME[path.extname(p)] || "application/octet-stream" });
  fs.createReadStream(p).pipe(res);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const PORT = server.address().port;

const browser = await chromium.launch({
  args: ["--font-render-hinting=none", "--force-color-profile=srgb", "--disable-lcd-text", "--hide-scrollbars"],
});

async function openScene(s) {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  page.on("console", (m) => { if (m.type() === "error") console.error(`[${s.id}] ${m.text()}`); });
  await page.addInitScript((scene) => { window.__SCENE = scene; }, s);
  await page.goto(`http://127.0.0.1:${PORT}/web/scene.html?id=${s.id}`);
  await page.waitForFunction(() => window.__ready || window.__error, null, { timeout: 60000 });
  const err = await page.evaluate(() => window.__error);
  if (err) throw new Error(`${s.id}: ${err}`);
  const cdp = await page.context().newCDPSession(page);
  const seek = (t) => page.evaluate((tt) => window.__seek(tt), t);
  const shot = async (t, format = "png") => {
    await seek(t);
    const { data } = await cdp.send("Page.captureScreenshot",
      format === "png" ? { format: "png" } : { format: "jpeg", quality: 95, optimizeForSpeed: false });
    return Buffer.from(data, "base64");
  };
  return { page, shot, seek };
}

async function renderStills(s) {
  const { page, shot } = await openScene(s);
  let times = [];
  if (args.at) times = String(args.at).split(",").map(Number);
  else {
    times.push(0);
    for (const b of s.beats) times.push(b.start + (b.end - b.start) * 0.5, Math.max(b.start, b.end - 0.1));
    times.push(Math.max(0, s.duration - 1 / FPS));
  }
  const dir = path.join(ROOT, "build/stills", s.id);
  fs.mkdirSync(dir, { recursive: true });
  if (!args.at) for (const f of fs.readdirSync(dir)) fs.unlinkSync(path.join(dir, f));
  for (const t of times) {
    fs.writeFileSync(path.join(dir, `${s.id}_${t.toFixed(2).padStart(6, "0")}.png`), await shot(t));
  }
  await page.close();
  console.log(`[${s.id}] ${times.length} stills -> build/stills/${s.id}/`);
}

async function renderVideo(s) {
  const { page, shot } = await openScene(s);
  const cues = await page.evaluate(() => window.__cues);
  const frames = Math.round(s.duration * FPS);
  fs.mkdirSync(path.join(ROOT, "build/scenes"), { recursive: true });
  const out = path.join(ROOT, "build/scenes", `${s.id}.mp4`);
  const tmp = out.replace(/\.mp4$/, ".part.mp4");
  const ff = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(FPS), "-i", "-",
    "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-tune", "animation", "-pix_fmt", "yuv420p",
    "-r", String(FPS), "-g", String(FPS * 2), tmp], { stdio: ["pipe", "inherit", "inherit"] });
  const t0 = Date.now();
  for (let i = 0; i < frames; i++) {
    const buf = await shot(i / FPS, "jpeg");
    if (!ff.stdin.write(buf)) await once(ff.stdin, "drain");
    if (i % 300 === 0) process.stdout.write(`[${s.id}] ${i}/${frames}\n`);
  }
  ff.stdin.end();
  await once(ff, "close");
  fs.renameSync(tmp, out);   // only complete files keep the final name (L40)
  await page.close();
  const meta = { id: s.id, engine: "web", fps: FPS, frames, duration: frames / FPS, sfx: cues };
  fs.writeFileSync(path.join(ROOT, "build/scenes", `${s.id}.json`), JSON.stringify(meta, null, 1));
  console.log(`[${s.id}] ${frames} frames in ${((Date.now() - t0) / 1000).toFixed(1)}s`);
}

// ---------------------------------------------------------------- text never overlaps text (L10)
// A text box counts only where it can be seen: the topmost opaque thing at its centre must be the text itself
// (elementsFromPoint honours clipping; covers that are transparent or faded hide nothing).
const found = [];
async function textcheck(s) {
  const { page, seek } = await openScene(s);
  await page.addStyleTag({ content: "* { pointer-events: auto !important; }" });
  const step = Number(args.step || 1 / 10);
  for (let t = 0; t < s.duration; t += step) {
    await seek(t);
    const hits = await page.evaluate(() => {
      const eff = (e) => { let o = 1; for (; e && e !== document.body; e = e.parentElement) { const cs = getComputedStyle(e);
        if (cs.display === "none" || cs.visibility === "hidden") return 0; o *= Number(cs.opacity); } return o; };
      const opaque = (e) => {
        const cs = getComputedStyle(e);
        const m = /rgba?\(([^)]+)\)/.exec(cs.backgroundColor);
        const a = m ? (m[1].split(",")[3] === undefined ? 1 : Number(m[1].split(",")[3])) : 0;
        return (a > 0.9 || cs.backgroundImage !== "none" || e.tagName === "IMG") && eff(e) > 0.9;
      };
      const seen = (el, x, y) => {
        for (const e of document.elementsFromPoint(x, y)) {
          if (e === el || el.contains(e)) return true;
          if (e.contains(el)) continue;
          if (opaque(e)) return false;
        }
        return false;
      };
      const boxes = [];
      const walker = document.createTreeWalker(document.getElementById("stage"), NodeFilter.SHOW_TEXT);
      for (let n = walker.nextNode(); n; n = walker.nextNode()) {
        if (!n.textContent.trim()) continue;
        const el = n.parentElement;
        if (eff(el) < 0.08) continue;
        const r = document.createRange();
        r.selectNodeContents(n);
        for (const b of r.getClientRects()) {
          if (b.width < 2 || b.height < 2) continue;
          if (b.right < 0 || b.bottom < 0 || b.left > 1920 || b.top > 1080) continue;
          const cx = Math.min(1919, Math.max(0, (b.left + b.right) / 2)), cy = Math.min(1079, Math.max(0, (b.top + b.bottom) / 2));
          if (!seen(el, cx, cy)) continue;
          const shrink = b.height * 0.18;
          boxes.push({ el, l: b.left + 1, r: b.right - 1, t: b.top + shrink, b: b.bottom - shrink, s: n.textContent.trim().slice(0, 30) });
        }
      }
      const out = [];
      for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
        const A = boxes[i], B = boxes[j];
        if (A.el === B.el || A.el.contains(B.el) || B.el.contains(A.el)) continue;
        if (A.l < B.r && B.l < A.r && A.t < B.b && B.t < A.b) out.push(`"${A.s}" x "${B.s}"`);
      }
      // text cut by the frame's edge
      for (const A of boxes) if (A.l < -2 || A.r > 1922 || A.t < -2 || A.b > 1082) out.push(`edge: "${A.s}"`);
      return out;
    });
    for (const h of hits) found.push({ scene: s.id, t, h });
  }
  await page.close();
  console.log(`[${s.id}] checked`);
}

const jobs = Number(args.jobs || 2);
const queue = [...scenes];
let failed = false;
await Promise.all(Array.from({ length: Math.min(jobs, queue.length) }, async () => {
  while (queue.length) {
    const s = queue.shift();
    try {
      if (args.textcheck) await textcheck(s);
      else if (args.stills || args.at) await renderStills(s);
      else await renderVideo(s);
    } catch (e) { failed = true; console.error(e.message || e); }
  }
}));
await browser.close();
server.close();

if (args.textcheck) {
  const groups = new Map();
  for (const f of found) {
    const k = `${f.scene} | ${f.h}`;
    const g = groups.get(k) || { t0: f.t, t1: f.t };
    g.t0 = Math.min(g.t0, f.t); g.t1 = Math.max(g.t1, f.t);
    groups.set(k, g);
  }
  for (const [k, g] of groups) console.log(`${g.t0.toFixed(2)}-${g.t1.toFixed(2)}s  ${k}`);
  console.log(`${groups.size} overlapping or cut text runs`);
  if (groups.size) failed = true;
}
process.exit(failed ? 1 : 0);
