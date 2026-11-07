#!/usr/bin/env python3
"""Check every external link on the built pages (dist/ or the project root). Exit 1 if any is dead.

Links marked "browser_only" in data/resources.json (sites that block scripted requests, e.g. MakerWorld) are reported
as SKIPPED, not failed: open them by hand before publishing.

  python3 scripts/check_links.py [DIR]
"""
from pathlib import Path
import json, re, sys, urllib.request, urllib.error

ROOT = Path(__file__).resolve().parent.parent
d = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT
browser_only = {i["url"] for g in json.loads((ROOT / "data/resources.json").read_text())["groups"] for i in g["items"] if i.get("browser_only")}
browser_only |= {u for u in ["https://makerworld.com/en/models/3373993-bleach-bookmarks-ichigo-hollow-byakuya"]}
SELF = "https://lovespark.love/3d-agentic-studio/"  # the site's own address: not live until published
urls = sorted({u for f in d.glob("*.html") for u in re.findall(r'<a [^>]*href="(https?://[^"]+)"', f.read_text()) if not u.startswith(SELF)})
bad = []
for u in urls:
    if u in browser_only:
        print("SKIPPED (open in a browser)", u); continue
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (link check; 3D Agentic Studio)"}, method="GET")
        with urllib.request.urlopen(req, timeout=25) as r:
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception as e:  # DNS, TLS, timeout
        code = f"error {type(e).__name__}"
    ok = code == 200
    print("OK  " if ok else "DEAD", code, u)
    if not ok:
        bad.append(u)
print(f"{len(urls)} links, {len(bad)} dead")
sys.exit(1 if bad else 0)
