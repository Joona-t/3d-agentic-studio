// Record 3D Agentic Studio (the built site in ../dist) and the promo's caption cards with headless Chrome over the
// DevTools protocol. No dependencies: Node's built-in http, WebSocket and the installed Chrome.
// Ported from the fleet dashboard promo (~/fleet-dashboard/promo/capture.mjs, 2026-11-12): one page per shot, its own
// static server for dist/, and concat lists with paths relative to the list, so the frames can be rendered on another
// machine (the Forge) after an rsync.
//
//   node capture.mjs <out-dir> <shot ...>            shots: see SHOTS below; each makes <out-dir>/<shot>/ + <shot>.txt
//   node capture.mjs --png <url> <out.png> <w> <h>   one transparent PNG of a page (caption cards)
//   VIEW=reel (432x768 @2.5 = 1080x1920, default) | wide (960x540 @2 = 1920x1080)
//
// A fresh Chrome profile is a first visit: empty localStorage, so the site shows its default theme (Neon Usagi).
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { mkdirSync, writeFileSync, rmSync, readFileSync, existsSync, statSync } from "node:fs";
import { join, resolve, extname, dirname } from "node:path";
import { tmpdir } from "node:os";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const DIST = resolve(HERE, "..", "dist");
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const PORT = 9300 + process.pid % 600;              // one Chrome per run, so runs can go in parallel
const sleep = ms => new Promise(r => setTimeout(r, ms));

const HIDE = `::-webkit-scrollbar{display:none} html{scrollbar-width:none} .construction{display:none!important}`;
const VIEW = { reel: { w: 432, h: 768, dpr: 2.5 }, wide: { w: 960, h: 540, dpr: 2 } };

// Each shot: [page, setup js, ...steps]. Steps: [ms, js] lets the page run for ms (real time) then runs js;
// {glide: <js giving a y>, s} is an eased scroll over s seconds, drawn frame by frame at 30 fps.
const at = sel => `(document.querySelector(${JSON.stringify(sel)}).getBoundingClientRect().top + scrollY - 70)`;
const preload = `await (async () => { for (const i of document.images) i.loading = "eager";
  await Promise.all([...document.images].map(i => i.decode().catch(() => 0))); })()`;
const SHOTS = {
  hero:   ["index.html", `scrollTo(0, 0)`, [900, ""], { glide: `${at(".hero-art")} + 10`, s: 2.0 }, [1300, ""]],
  prints: ["sculptures.html", `${preload}; scrollTo(0, ${at("#pantheon")})`, [700, ""],
           { glide: at("#roman"), s: 2.4 }, [500, ""], { glide: at("#koi"), s: 2.4 }, [500, ""], { glide: at("#dragon"), s: 2.4 }, [700, ""]],
  viewer: ["anime-plaques.html", `scrollTo(0, ${at("#stage")} + 50); document.getElementById("open-3d").click()`,
           [0, `await (async () => { for (let i = 0; i < 120 && !document.getElementById("stage").dataset.triangles; i++) await new Promise(r => setTimeout(r, 250)); })();
                await new Promise(r => setTimeout(r, 600))`], [300, ""], { drag: "#scene", dx: 0.16, s: 4.6 }, [400, ""]],
  learn:  ["learn.html", `${preload}; scrollTo(0, ${at("#path")})`, [600, ""], { glide: at("#wrong"), s: 3.2 }, [700, ""]],
  models: ["learn.html", `scrollTo(0, ${at("#models")})`, [600, ""], { glide: `${at("#models")} + 260`, s: 2.4 }, [800, ""]],
  make:   ["make.html", `scrollTo(0, ${at("#agent")})`, [600, ""], { glide: `${at("#agent")} + 520`, s: 2.6 }, [700, ""]],
  themes: ["index.html", `scrollTo(0, 0)`,
           ...["kr-holo", "cream", "kr-gingham", "basalt", "studio", "kr-neon"].map(t => [1150, `document.documentElement.dataset.theme = "${t}"`]), [900, ""]],
};

const TYPES = { ".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
  ".webp": "image/webp", ".png": "image/png", ".jpg": "image/jpeg", ".svg": "image/svg+xml", ".woff2": "font/woff2", ".ico": "image/x-icon",
  ".mp4": "video/mp4", ".gz": "application/gzip", ".bin": "application/octet-stream", ".lsm": "application/octet-stream", ".stl": "model/stl" };
function serve() {
  return new Promise(ok => {
    const srv = createServer((req, res) => {
      let p = decodeURIComponent(new URL(req.url, "http://x").pathname); if (p.endsWith("/")) p += "index.html";
      const f = resolve(DIST, "." + p);
      if (!f.startsWith(DIST) || !existsSync(f) || statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
      res.writeHead(200, { "content-type": TYPES[extname(f)] || "application/octet-stream" }); res.end(readFileSync(f));
    });
    srv.listen(0, "127.0.0.1", () => ok(srv));
  });
}

async function chrome(w, h) {
  const dir = join(tmpdir(), `studio-promo-chrome-${process.pid}`);
  const proc = spawn(CHROME, ["--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${dir}`,
    "--hide-scrollbars", "--force-color-profile=srgb", "--disable-gpu-vsync", "--enable-unsafe-swiftshader", `--window-size=${w},${h}`, "about:blank"],
    { stdio: "ignore" });
  let ver;
  for (let i = 0; i < 50 && !ver; i++) { await sleep(200); ver = await fetch(`http://127.0.0.1:${PORT}/json/version`).then(r => r.json()).catch(() => null); }
  if (!ver) throw new Error("Chrome did not start");
  const ws = new WebSocket(ver.webSocketDebuggerUrl);
  await new Promise((ok, bad) => { ws.onopen = ok; ws.onerror = bad; });
  let id = 0; const wait = new Map(), on = [];
  ws.onmessage = e => { const m = JSON.parse(e.data);
    if (m.id && wait.has(m.id)) { const [ok, bad] = wait.get(m.id); wait.delete(m.id); m.error ? bad(new Error(m.error.message)) : ok(m.result); }
    else on.forEach(f => f(m)); };
  const send = (method, params = {}, sessionId) => new Promise((ok, bad) => {
    const i = ++id; wait.set(i, [ok, bad]); ws.send(JSON.stringify({ id: i, method, params, sessionId })); });
  const { targetId } = await send("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
  const page = (m, p) => send(m, p, sessionId);
  await page("Page.enable"); await page("Runtime.enable");
  const close = () => { try { ws.close(); } catch {} proc.kill(); try { rmSync(dir, { recursive: true, force: true }); } catch {} };
  return { page, on, close };
}

const js = async (c, expr) => {
  const r = await c.page("Runtime.evaluate", { expression: `(async () => { ${expr}; })()`, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(`page js failed: ${r.exceptionDetails.exception?.description || r.exceptionDetails.text}`);
  return r;
};
const value = async (c, expr) => (await c.page("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true })).result.value;

async function open(c, url, v, transparent = false) {
  await c.page("Emulation.setDeviceMetricsOverride", { width: v.w, height: v.h, deviceScaleFactor: v.dpr, mobile: v.w < 600 });
  if (transparent) await c.page("Emulation.setDefaultBackgroundColorOverride", { color: { r: 0, g: 0, b: 0, a: 0 } });
  const loaded = new Promise(r => { const f = m => { if (m.method === "Page.loadEventFired") { c.on.splice(c.on.indexOf(f), 1); r(); } }; c.on.push(f); });
  await c.page("Page.navigate", { url });
  await loaded;
  await js(c, `const s = document.createElement("style"); s.textContent = ${JSON.stringify(HIDE)}; document.head.appendChild(s)`);
  await sleep(2500);                                     // fonts, the glyph field's first frames
}

async function shot(c, base, name, outDir, v) {
  const [path, setup, ...steps] = SHOTS[name];
  const dir = resolve(outDir, name); rmSync(dir, { recursive: true, force: true }); mkdirSync(dir, { recursive: true });
  await open(c, base + path, v);
  const frames = [];                                     // [file name, seconds on screen]
  const snap = async () => {
    const { data } = await c.page("Page.captureScreenshot", { format: "jpeg", quality: 90, optimizeForSpeed: true });
    const f = String(frames.length).padStart(5, "0") + ".jpg"; writeFileSync(join(dir, f), Buffer.from(data, "base64"));
    return f;
  };
  const live = async ms => {                             // each frame holds until the next one was taken
    const end = Date.now() + ms; let prev = null;
    while (Date.now() < end) { const t = Date.now(); const f = await snap();
      if (prev) prev[1] = (t - prev[2]) / 1000; prev = [f, 0, t]; frames.push(prev); }
    if (prev) prev[1] = (end - prev[2]) / 1000;
  };
  await js(c, setup); await sleep(400);
  for (const step of steps) {
    if (Array.isArray(step)) { await live(step[0]); if (step[1]) await js(c, step[1]); continue; }
    if (step.drag) {                                   // a visitor turning the model: mouse down, eased drag, mouse up
      const r = await value(c, `(() => { const b = document.querySelector(${JSON.stringify(step.drag)}).getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; })()`);
      const y = r[1] + r[3] / 2, x0 = r[0] + r[2] * (0.5 - step.dx / 2), n = Math.round(step.s * 30);
      const mouse = (type, x, buttons = 1) => c.page("Input.dispatchMouseEvent", { type, x, y, button: "left", buttons, clickCount: 1 });
      await mouse("mousePressed", x0);
      for (let i = 1; i <= n; i++) { const k = i / n, e = k < .5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
        await mouse("mouseMoved", x0 + r[2] * step.dx * e); frames.push([await snap(), 1 / 30]); }
      await mouse("mouseReleased", x0 + r[2] * step.dx, 0);
      continue;
    }
    const [a, b] = await value(c, `[scrollY, ${step.glide}]`), n = Math.round(step.s * 30);
    for (let i = 1; i <= n; i++) { const k = i / n, e = k < .5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2;
      await js(c, `scrollTo(0, ${a + (b - a) * e})`); frames.push([await snap(), 1 / 30]); }
  }
  const theme = await value(c, `document.documentElement.dataset.theme || "(none)"`);
  const lines = ["ffconcat version 1.0"];
  for (const [f, d] of frames) lines.push(`file '${name}/${f}'`, `duration ${Math.max(0.001, d).toFixed(4)}`);
  if (frames.length) lines.push(`file '${name}/${frames.at(-1)[0]}'`);
  writeFileSync(join(outDir, name + ".txt"), lines.join("\n") + "\n");
  console.log(`${name}: ${frames.length} frames, ${frames.reduce((t, f) => t + f[1], 0).toFixed(1)} s, theme at the end ${theme}`);
}

const args = process.argv.slice(2);
if (args[0] === "--png") {
  const [, url, out, w, h] = args;
  const c = await chrome(+w, +h);
  try {
    await open(c, url, { w: +w, h: +h, dpr: 1 }, true);
    const { data } = await c.page("Page.captureScreenshot", { format: "png" });
    writeFileSync(out, Buffer.from(data, "base64"));
  } finally { c.close(); }
} else {
  const [outDir, ...names] = args;
  const v = VIEW[process.env.VIEW || "reel"];
  const srv = await serve();
  const c = await chrome(v.w, v.h);
  try { for (const n of names) await shot(c, `http://127.0.0.1:${srv.address().port}/`, n, outDir, v); }
  finally { c.close(); srv.close(); }
}
process.exit(0);
