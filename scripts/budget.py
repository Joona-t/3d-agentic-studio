#!/usr/bin/env python3
"""Page-weight gate for 3D Agentic Studio. Standard library only. Exit 1 over budget.

For every page in a built site folder it adds up what a first visit loads before any click:
the page, its stylesheets, the fonts those stylesheets declare, every script reachable through *static* imports
(dynamic import() is a click, not a load), every string-literal fetch() in those scripts, images that are not
loading="lazy", and the favicon. It also refuses three.js on the load path, any iCloud-evicted (dataless) file under
the repo, and a site over the size cap.

  python3 scripts/budget.py [dist]            gate the built site (default: dist/)
  python3 scripts/budget.py --selftest        prove the gate can fail (known-bad fixtures)
"""
from pathlib import Path
import argparse, json, re, subprocess, sys, tempfile

ROOT = Path(__file__).resolve().parent.parent
KB = 1024
# Request counts are an upper bound: every declared font is counted, a browser fetches only the two or three it uses.
GUIDE = {"index.html": (250 * KB, 12), "learn.html": (150 * KB, 10), "make.html": (150 * KB, 10),
         "resources.html": (150 * KB, 10), "faq.html": (150 * KB, 10), "prints.html": (150 * KB, 10),
         "projects.html": (250 * KB, 12), "404.html": (150 * KB, 10)}
PROJECT = {"plaques.html": (600 * KB, 15), "phone-cases.html": (600 * KB, 15), "bookmarks.html": (600 * KB, 15),
           "anime-plaques.html": (600 * KB, 15), "sculptures.html": (600 * KB, 15)}
BUDGETS = {**GUIDE, **PROJECT}
SITE_CAP = 60e6
HEAVY = re.compile(r"vendor/three|three\.module|three\.core|three\.min")

TAG = re.compile(r"<(link|script|img)\b([^>]*)>", re.I)
ATTR = re.compile(r"""([a-zA-Z-]+)\s*=\s*("([^"]*)"|'([^']*)'|([^\s>]+))""")
STATIC_IMPORT = re.compile(r"""^\s*(?:import|export)\b[^;'"]*?from\s*['"]([^'"]+)['"]|^\s*import\s*['"]([^'"]+)['"]""", re.M)
FETCH = re.compile(r"""fetch\(\s*['"]([^'"]+)['"]""")
FONT_URL = re.compile(r"""url\(\s*['"]?([^'")]+)['"]?\s*\)""")
# A data: URI is inline (no request), and an SVG inside one can hold its own url(#id) references (a film-grain filter):
# strip quoted data URIs before looking for url() so those are not read as missing files (BUG-813).
DATA_URI = re.compile(r"""url\(\s*(["'])data:.*?\1\s*\)""", re.S)


def attrs(s):
    return {m.group(1).lower(): (m.group(3) or m.group(4) or m.group(5) or "") for m in ATTR.finditer(s)}


def resolve(base, ref):
    ref = ref.split("#")[0].split("?")[0]
    if not ref or ref.startswith(("http:", "https:", "data:", "//", "mailto:")):
        return None
    return (base.parent / ref).resolve()


def page_loads(site, page):
    """Return {path: bytes} for everything a first visit of `page` requests, plus the list of problems."""
    loads, problems = {}, []
    html = page.read_text(errors="ignore")
    loads[page] = page.stat().st_size

    def add(p, why):
        if p is None:
            return
        if not p.exists():
            problems.append(f"{page.name}: missing {p.relative_to(site) if site in p.parents else p} ({why})")
            return
        loads[p] = p.stat().st_size

    scripts = []
    for style in re.findall(r"<style[^>]*>(.*?)</style>", html, re.S | re.I):   # inlined font-face rules
        for u in FONT_URL.findall(DATA_URI.sub('', style)):
            add(resolve(page, u), "font (inline css)")
    for tag, rest in TAG.findall(html):
        a = attrs(rest)
        if tag.lower() == "link" and "stylesheet" in a.get("rel", "").lower():
            css = resolve(page, a.get("href", ""))
            add(css, "stylesheet")
            if css and css.exists():
                for u in FONT_URL.findall(DATA_URI.sub("", css.read_text(errors="ignore"))):
                    add(resolve(css, u), "font")
        elif tag.lower() == "link" and "icon" in a.get("rel", "").lower():
            add(resolve(page, a.get("href", "")), "icon")
        elif tag.lower() == "script" and a.get("src"):
            scripts.append(resolve(page, a["src"]))
        elif tag.lower() == "img" and a.get("src") and a.get("loading", "").lower() != "lazy":
            add(resolve(page, a["src"]), "image")
    seen = set()
    while scripts:
        s = scripts.pop()
        if s is None or s in seen:
            continue
        seen.add(s)
        if HEAVY.search(str(s)):
            problems.append(f"{page.name}: three.js on the load path ({s.name}); viewers must load on a click")
        add(s, "script")
        if not s.exists():
            continue
        src = s.read_text(errors="ignore")
        for m in STATIC_IMPORT.finditer(src):
            scripts.append(resolve(s, m.group(1) or m.group(2)))
        for u in FETCH.findall(src):
            add(resolve(page, u), f"fetched by {s.name}")
    return loads, problems


def dataless(root):
    """Files iCloud has evicted: they cost ~1 s each on first read (measured 2026-10-30)."""
    out = subprocess.run(["find", str(root), "-type", "f", "-not", "-path", "*/.git/*", "-not", "-path", "*/.venv/*",
                          "-not", "-path", "*/node_modules/*", "-exec", "ls", "-lO", "{}", "+"],
                         capture_output=True, text=True).stdout
    # ls -lO: perms links user group flags size month day time name; the name may contain spaces
    hits = []
    for line in out.splitlines():
        parts = line.split(None, 9)
        if len(parts) == 10 and "dataless" in parts[4]:
            hits.append(parts[9])
    return hits


def gate(site, repo=None, budgets=BUDGETS, site_cap=SITE_CAP, quiet=False):
    failures, rows = [], []
    for name, (max_bytes, max_req) in budgets.items():
        page = site / name
        if not page.exists():
            continue
        loads, problems = page_loads(site, page)
        total, n = sum(loads.values()), len(loads)
        ok = total <= max_bytes and n <= max_req and not problems
        rows.append((name, n, max_req, total, max_bytes, ok))
        if not ok:
            failures.append(f"{name}: {n} requests (max {max_req}), {total/KB:.0f} KB (max {max_bytes/KB:.0f} KB)")
            failures += problems
    site_bytes = sum(p.stat().st_size for p in site.rglob("*") if p.is_file() and not p.is_symlink()
                     and "release" not in p.relative_to(site).parts)
    if site_bytes > site_cap:
        failures.append(f"site {site_bytes/1e6:.1f} MB over the {site_cap/1e6:.0f} MB cap")
    if repo:
        ev = dataless(repo)
        if ev:
            failures.append(f"{len(ev)} iCloud-evicted files under {repo} (first: {ev[0]})")
    if not quiet:
        print(f"{'page':18s} {'req':>7s} {'KB':>12s}  ok")
        for name, n, mr, t, mb, ok in rows:
            print(f"{name:18s} {n:3d}/{mr:<3d} {t/KB:6.0f}/{mb/KB:<5.0f}  {'ok' if ok else 'OVER'}")
        print(f"site {site_bytes/1e6:.1f} MB (cap {site_cap/1e6:.0f} MB)")
        for f in failures:
            print("FAIL", f)
    return failures


def selftest():
    """The gate must fail on each known-bad fixture and pass on a good one (ledger E3: a check that cannot fail is no check)."""
    bad = 0
    with tempfile.TemporaryDirectory() as td:
        site = Path(td)
        (site / "css").mkdir(); (site / "js").mkdir(); (site / "vendor").mkdir()
        (site / "css/a.css").write_text("body{}")
        (site / "vendor/three.module.js").write_text("export const x=1;")
        (site / "js/viewer.js").write_text("import * as T from '../vendor/three.module.js';")
        (site / "js/lazy.js").write_text("export async function open(){ await import('./viewer.js'); }")
        (site / "js/eager.js").write_text("import './viewer.js';")
        (site / "js/fetching.js").write_text("fetch('data/big.json')")
        (site / "data").mkdir(); (site / "data/big.json").write_bytes(b"0" * (700 * KB))
        head = '<!doctype html><link rel="stylesheet" href="css/a.css">'
        (site / "learn.html").write_text(head + '<script type="module" src="js/lazy.js"></script>')
        (site / "make.html").write_text(head + '<script type="module" src="js/eager.js"></script>')
        (site / "plaques.html").write_text(head + '<script type="module" src="js/fetching.js"></script>')
        for i in range(10):
            (site / f"js/i{i}.png").write_bytes(b"\x89PNG")
        (site / "faq.html").write_text(head + "".join(f'<img src="js/i{i}.png">' for i in range(10)))
        grain = """body::after{background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'/%3E%3Crect filter='url(%23n)'/%3E%3C/svg%3E")}"""
        (site / "css/grain.css").write_text(grain)
        (site / "resources.html").write_text('<!doctype html><link rel="stylesheet" href="css/grain.css">')
        (site / "prints.html").write_text('<!doctype html><link rel="stylesheet" href="css/gone.css">')
        cases = [("learn.html", False, "lazy import of three.js passes"),
                 ("make.html", True, "static import chain reaching three.js fails"),
                 ("plaques.html", True, "fetch() of a 700 KB file over a 600 KB budget fails"),
                 ("faq.html", True, "12 requests over a budget of 10 fails"),
                 ("resources.html", False, "url(#id) inside a data: URI is not a missing file (BUG-813)"),
                 ("prints.html", True, "a stylesheet that does not exist fails")]
        for name, should_fail, label in cases:
            fails = gate(site, budgets={name: BUDGETS[name]}, quiet=True)
            failed = bool(fails)
            print(("PASS " if failed == should_fail else "FAIL ") + label)
            bad += failed != should_fail
        fails = gate(site, budgets={}, site_cap=100 * KB, quiet=True)
        print(("PASS " if fails else "FAIL ") + "site over the cap fails")
        bad += not fails
    total = len(cases) + 1
    print(f"selftest: {total - bad}/{total} passed")
    return bad == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("site", nargs="?", default=str(ROOT / "dist"))
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--no-dataless", action="store_true", help="skip the iCloud eviction check")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(0 if selftest() else 1)
    site = Path(a.site).resolve()
    if not site.exists():
        sys.exit(f"no site at {site}: run scripts/build_site.py first")
    failures = gate(site, repo=None if a.no_dataless else ROOT)
    print("budget: " + ("ok" if not failures else f"{len(failures)} failure(s)"))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
