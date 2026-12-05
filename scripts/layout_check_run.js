// Paste into the console on the served dist/ (see layout_check.md), or run it with scripts/layout_check.sh.
// Every page at 1280/768/375/320 in every theme, then every reading font at 1280/375 in the default and one dark theme.
// Prints {runs, total, selftests, "page@width theme font": problems}. Each self-test puts back a real past defect and
// must report at least one problem.
(async () => {
  let k = 0;
  // window.__layoutOpts can narrow a run (a quick sample): {themes, fonts, pages, widths, fontThemes}
  const O = window.__layoutOpts || {};
  const THEMES = O.themes || ["studio", "cream", "basalt", "kr-seoul", "kr-gingham", "kr-holo", "kr-neon"];
  const FONTS = O.fonts || ["studio", "serif", "sans", "dyslexic", "lexend", "comfortaa", "atkinson"];
  const run = (url, w, theme = "studio", font = "", css = "") => new Promise((res) => {
    const f = document.createElement("iframe");
    f.style.cssText = `position:absolute;left:-9000px;top:0;width:${w}px;height:900px;border:0`;
    f.onload = async () => {
      const d = f.contentDocument, r = d.documentElement;
      r.dataset.theme = theme;   // always set: the page itself carries the default (kr-neon) on <html>
      if (font) r.dataset.font = font; else delete r.dataset.font;
      if (theme !== "studio" || font) { const l = d.createElement("link"); l.rel = "stylesheet"; l.href = "/css/theme-fonts.css"; d.head.appendChild(l); await new Promise((ok) => { l.onload = ok; l.onerror = ok; }); }
      if (css) { const s = d.createElement("style"); s.textContent = css; d.head.appendChild(s); }
      await d.fonts.ready; await new Promise((ok) => setTimeout(ok, 350));
      f.style.height = r.scrollHeight + "px";
      await new Promise((ok) => setTimeout(ok, 250));
      const sc = d.createElement("script");
      sc.src = "/_layout_check.js?n=" + k++;
      sc.onload = () => { const out = f.contentWindow.__layout; f.remove(); res(out); };
      sc.onerror = () => { f.remove(); res({ problems: ["check script failed to load"] }); };
      d.body.appendChild(sc);
    };
    f.src = url + (url.includes("?") ? "&" : "?") + "k=" + k++;
    document.body.appendChild(f);
  });
  const pages = O.pages || ["index", "learn", "make", "projects", "resources", "bookmarks", "anime-plaques", "sculptures", "404"];
  const WIDTHS = O.widths || [1280, 768, 375, 320];
  const out = {}; let total = 0, runs = 0;
  const note = (key, r) => { runs++; if (r.problems.length) { out[key] = r.problems; total += r.problems.length; } };
  for (const t of THEMES) for (const p of pages) for (const w of WIDTHS) note(`${p}@${w} ${t}`, await run(`/${p}.html`, w, t));
  for (const t of (O.fontThemes || ["studio", "basalt"])) for (const fo of FONTS) for (const p of pages) for (const w of [1280, 375]) note(`${p}@${w} ${t} ${fo}`, await run(`/${p}.html`, w, t, fo));
  const selftests = {};
  for (const [label, url, w, t, fo, css] of [
    ["long download names unwrapped (BUG-011 class)", "/sculptures.html", 320, "studio", "", ".files li{overflow-wrap:normal !important;white-space:nowrap !important}"],
    ["no gap under the video box (BUG-808)", "/sculptures.html", 1280, "studio", "", ".piece-info{margin:18px 0 0 !important}"],
    ["caption touching the board (BUG-809)", "/anime-plaques.html", 1280, "studio", "", ".board + p{margin-top:0 !important}"],
    ["heading over the lead", "/sculptures.html", 1280, "studio", "", ".hero h1{margin-bottom:-70px !important}"],
    ["pressed tab keeps #fff text in Glyph Basalt (BUG-812)", "/anime-plaques.html", 1280, "basalt", "", ".version-tabs button[aria-selected=true]{color:#fff !important}"],
    ["notice takes the theme ink in Neon Usagi (BUG-812)", "/sculptures.html", 1280, "kr-neon", "", ".notice,.notice :is(p,li,strong){color:var(--ink) !important}"],
    ["OpenDyslexic headings at the base line-height (BUG-814)", "/index.html", 375, "studio", "dyslexic", ":root[data-font=dyslexic] :is(h1,h2,h3,h4){line-height:1.12 !important;margin-bottom:.4em !important} :root[data-font=dyslexic] .eyebrow{margin-bottom:revert !important}"],
    ["logo mark takes the theme ink in Glyph Cream (BUG-812)", "/index.html", 1280, "cream", "", ".brand .mark{color:var(--ink) !important}"],
    ["OpenDyslexic brand at full size on a phone (BUG-818)", "/index.html", 375, "studio", "dyslexic", ":root[data-font=dyslexic] .brand{font-size:1.25rem !important;letter-spacing:normal !important}"],
    ["hero sticker takes the theme ink in Neon Usagi (BUG-812)", "/index.html", 1280, "kr-neon", "", ".hero-art .note{color:var(--ink) !important}"],
  ]) selftests[label] = (await run(url, w, t, fo, css)).problems.length;
  const result = { runs, total, selftests, ...out };
  window.__layoutResult = result;
  console.log(JSON.stringify(result, null, 1));
  return result;
})();
