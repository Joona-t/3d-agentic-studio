// Headless layout check: serves dist/, opens it in headless Chrome over the DevTools protocol, runs
// scripts/layout_check_run.js (every page x width x theme, every reading font) and prints the result.
// Exit 1 when any page has a problem or any self-test reports none (a self-test that cannot fail proves nothing).
//
//   node scripts/layout_check.mjs                 full matrix (~500 page loads)
//   node scripts/layout_check.mjs '{"themes":["studio"],"fonts":[],"fontThemes":[]}'   a narrowed run (window.__layoutOpts)
//
// Why headless: in the desktop app's browser pane a hidden tab throttles timers and the matrix crawls (2026-12-04).
import { spawn } from "node:child_process";
import { copyFileSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const DIST = join(ROOT, "dist");
const PORT = 8790 + Math.floor(Math.random() * 100), CDP = PORT + 200;
const CHROME = process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const opts = process.argv[2] ? JSON.parse(process.argv[2]) : {};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

copyFileSync(join(ROOT, "scripts/layout_check.js"), join(DIST, "_layout_check.js"));
copyFileSync(join(ROOT, "scripts/layout_check_run.js"), join(DIST, "_layout_check_run.js"));
const server = spawn("python3", [join(ROOT, "scripts/serve_gz.py"), DIST, String(PORT)], { stdio: "ignore" });
const profile = mkdtempSync(join(tmpdir(), "layout-chrome-"));
const chrome = spawn(CHROME, ["--headless=new", `--remote-debugging-port=${CDP}`, `--user-data-dir=${profile}`, "--no-first-run",
  "--no-default-browser-check", "--hide-scrollbars", "--window-size=1400,1000", "about:blank"], { stdio: "ignore" });
// the two check scripts are removed again on the way out, so they never reach a published dist/
const done = (code) => { chrome.kill(); server.kill(); for (const f of [profile, join(DIST, "_layout_check.js"), join(DIST, "_layout_check_run.js")]) { try { rmSync(f, { recursive: true, force: true }); } catch {} } process.exit(code); };
for (const sig of ["SIGINT", "SIGTERM"]) process.on(sig, () => done(130));   // a killed run leaves no 180 MB profile behind

let target;
for (let i = 0; i < 60 && !target; i++) {
  await sleep(250);
  try { target = (await (await fetch(`http://127.0.0.1:${CDP}/json/list`)).json()).find((t) => t.type === "page"); } catch {}
}
if (!target) { console.error("headless Chrome did not start"); done(2); }
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
let id = 0; const waiting = new Map();
ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && waiting.has(d.id)) { waiting.get(d.id)(d); waiting.delete(d.id); } };
const send = (method, params = {}) => new Promise((r) => { const n = ++id; waiting.set(n, r); ws.send(JSON.stringify({ id: n, method, params })); });

for (let i = 0; i < 40; i++) { try { if ((await fetch(`http://127.0.0.1:${PORT}/index.html`)).ok) break; } catch {} await sleep(250); }
await send("Page.enable");
await send("Page.navigate", { url: `http://127.0.0.1:${PORT}/index.html` });
await sleep(1500);
const t0 = Date.now();
const res = await send("Runtime.evaluate", {
  awaitPromise: true, returnByValue: true, timeout: 3_600_000,
  expression: `new Promise((ok) => { window.__layoutOpts = ${JSON.stringify(opts)}; window.__layoutResult = null;
    const s = document.createElement("script"); s.src = "/_layout_check_run.js?r=" + Date.now(); document.body.append(s);
    const i = setInterval(() => { if (window.__layoutResult) { clearInterval(i); ok(window.__layoutResult); } }, 500); })`,
});
const r = res.result?.result?.value;
if (!r) { console.error("no result", JSON.stringify(res).slice(0, 500)); done(2); }
console.log(JSON.stringify(r, null, 1));
const dead = Object.entries(r.selftests).filter(([, n]) => n === 0).map(([k]) => k);
console.error(`layout check: ${r.runs} runs in ${Math.round((Date.now() - t0) / 1000)} s, ${r.total} problems; self-tests ${Object.keys(r.selftests).length - dead.length}/${Object.keys(r.selftests).length} can fail${dead.length ? " (cannot fail: " + dead.join("; ") + ")" : ""}`);
done(r.total || dead.length ? 1 : 0);
