// Paste into the console on the served dist/ (see layout_check.md). Prints {total, selftests, page@width: problems}.
(async () => {
  let k = 0;
  const run = (url, w, css) => new Promise((res) => {
    const f = document.createElement("iframe");
    f.style.cssText = `position:absolute;left:-9000px;top:0;width:${w}px;height:900px;border:0`;
    f.onload = async () => {
      const d = f.contentDocument;
      if (css) { const s = d.createElement("style"); s.textContent = css; d.head.appendChild(s); }
      await new Promise((r) => setTimeout(r, 400));
      f.style.height = d.documentElement.scrollHeight + "px";
      await new Promise((r) => setTimeout(r, 300));
      const sc = d.createElement("script");
      sc.src = "/_layout_check.js?n=" + k++;
      sc.onload = () => { const r = f.contentWindow.__layout; f.remove(); res(r); };
      sc.onerror = () => { f.remove(); res({ problems: ["check script failed to load"] }); };
      d.body.appendChild(sc);
    };
    f.src = url + (url.includes("?") ? "&" : "?") + "k=" + k++;
    document.body.appendChild(f);
  });
  const pages = ["index", "learn", "make", "projects", "resources", "plaques", "phone-cases", "bookmarks", "anime-plaques", "sculptures", "404"];
  const out = {}; let total = 0;
  for (const p of pages) for (const w of [1280, 768, 375, 320]) {
    const r = await run(`/${p}.html`, w);
    if (r.problems.length) { out[`${p}@${w}`] = r.problems; total += r.problems.length; }
  }
  const selftests = {};
  for (const [label, url, w, css] of [
    ["BUG-011 undone", "/phone-cases.html", 320, ".file .btn{white-space:nowrap !important;overflow-wrap:normal !important;max-width:none !important}"],
    ["no gap under the video box", "/sculptures.html", 1280, ".piece-info{margin:18px 0 0 !important}"],
    ["caption touching the board", "/anime-plaques.html", 1280, ".board + p{margin-top:0 !important}"],
    ["heading over the lead", "/sculptures.html", 1280, ".hero h1{margin-bottom:-70px !important}"],
  ]) selftests[label] = (await run(url, w, css)).problems.length;
  console.log(JSON.stringify({ total, selftests, ...out }, null, 1));
  return { total, selftests, ...out };
})();
