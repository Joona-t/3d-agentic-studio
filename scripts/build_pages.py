#!/usr/bin/env python3
"""Build every page of 3D Agentic Studio from data/ and pages/_legacy-index.html (standard library only).

One shared head/header/footer; each page body is either written here or rendered from a data file, so the project
and print pages need no JavaScript. Only the two 3D viewers (plaques, bookmarks) use JS.

  python3 scripts/build_pages.py [--base-url https://lovespark.love/3d-agentic-studio/]
"""
from pathlib import Path
import argparse, base64, datetime, hashlib, html, json, re

ROOT = Path(__file__).resolve().parent.parent
E = html.escape
SITE = "3D Agentic Studio"

NAV = [("index.html", "Home"), ("learn.html", "Learn"), ("make.html", "Make your own"), ("projects.html", "Projects"),
       ("resources.html", "Resources")]   # FAQ lives on Learn, real prints on Projects (plan 2026-10-30, Step 4)
PROJECT_PAGES = {"plaques.html", "phone-cases.html", "bookmarks.html", "anime-plaques.html", "sculptures.html"}
# What is listed: only work that came off the printer (data/listing.json says why for each page left out).
LISTING = json.loads((ROOT / "data" / "listing.json").read_text())
UNLISTED = set(LISTING["unlisted_pages"])
PRINTED_ANIME = set(LISTING["printed_anime"])


def unlink(html_text):
    """Drop links to unlisted pages, keeping the surrounding text (a lesson can still mention the work)."""
    for page in UNLISTED:
        html_text = re.sub(rf'\s*<a href="{re.escape(page)}[^"]*">[^<]*</a>', "", html_text)
    return html_text

TAG = {"fan_art": '<span class="tag tag-pink">fan art</span>', "my_design": '<span class="tag tag-mint">my design</span>',
       "ai": '<span class="tag tag-lav">AI-generated concept</span>', "ai3d": '<span class="tag tag-lav">AI image-to-3D</span>'}
RESULT = {"success": ("ok", "Printed OK"), "printed": ("ok", "Printed"), "issues": ("warn", "Printed, with issues"),
          "failed": ("bad", "Print failed")}


DATA = ROOT / "data"


def load(name):
    return json.loads((DATA / name).read_text())


def ver(rel):
    """Short content hash for cache-busting query strings (css/js change -> new URL, nothing stale after a deploy)."""
    f = ROOT / rel
    return hashlib.sha256(f.read_bytes()).hexdigest()[:8] if f.exists() else "0"


def script_tag(rel):
    return f'<script type="module" src="{rel}?v={ver(rel)}"></script>'


def sized(photo, px):
    """media/prints/x.webp -> media/prints/x-<px>.webp when that variant exists (scripts/build_projects.py)."""
    cand = photo[:-5] + f"-{px}.webp" if photo.endswith(".webp") else None
    return cand if cand and (ROOT / cand).exists() else photo


# fonts.css is inlined (about 1.7 KB) and the two above-the-fold fonts preloaded (Black Han Sans for the headline, Lexend
# for the lead text of the default theme, Neon Usagi): the headline and lead text are the LCP
# element on every page, and they repaint when the font swaps in (Lighthouse 2026-10-31: 2.3 s with the chain
# html -> fonts.css -> woff2, all render delay).
FONTS_CSS = (ROOT / "css" / "fonts.css").read_text().replace("url('../fonts/", "url('fonts/").strip()

# The default theme, Neon Usagi, is written on <html> itself (DEFAULT_THEME), so it holds without JavaScript and there is
# nothing to flash. A saved theme or font replaces it before the first paint. Studio pink is saved as "studio" (no rule
# matches it, so the base tokens show). The other faces live in css/theme-fonts.css, fetched only for a saved theme
# that needs them (Glyph Cream, Glyph Basalt) or a saved reading font. It is the only inline
# script; the CSP allows exactly this text by its hash, so script-src stays 'self' for everything else.
THEME_FONTS = f"css/theme-fonts.css?v={ver('css/theme-fonts.css')}"
THEME_BOOT = ("(()=>{try{const p=JSON.parse(localStorage.getItem('studio-prefs')||'{}'),r=document.documentElement;"
              "if(p.theme)r.dataset.theme=p.theme;if(p.font)r.dataset.font=p.font;"
              f"if(p.font||/^(cream|basalt)$/.test(p.theme||'')){{const l=document.createElement('link');l.rel='stylesheet';l.href='{THEME_FONTS}';document.head.appendChild(l)}}"
              "}catch(e){}})();")
THEME_BOOT_HASH = "sha256-" + base64.b64encode(hashlib.sha256(THEME_BOOT.encode()).digest()).decode()
DEFAULT_THEME = "kr-neon"   # what a first visit sees; js/theme.js and scripts/layout_check_run.js name it too
THEMES = [("Studio", None, [("studio", "Studio pink", "#ffd9e8", "#ff4f9a", "")]),
          ("Glyph Grid", None, [("cream", "Glyph Cream", "#efe6d2", "#5e3a24", ""), ("basalt", "Glyph Basalt", "#16171a", "#d9a23b", "")]),
          ("Korean", "한국", [("kr-seoul", "Seoul Y2K", "#dff1ff", "#ff5baa", "서울"), ("kr-gingham", "Gingham Sticker", "#fffafc", "#f6a6c4", "깅엄"),
                              ("kr-holo", "Holo Mochi", "#faf7ff", "#9b6cf0", "모찌"), ("kr-neon", "Neon Usagi", "#120b18", "#ff46d6", "네온")])]
FONTS = [("", "Theme default", "inherit"), ("studio", "Gowun Dodum", "'Gowun Dodum', sans-serif"), ("serif", "Serif (EB Garamond)", "'EB Garamond', Georgia, serif"),
         ("sans", "Sans", "'Helvetica Neue', Helvetica, Arial, sans-serif"), ("dyslexic", "OpenDyslexic", "OpenDyslexic, sans-serif"),
         ("lexend", "Lexend", "Lexend, sans-serif"), ("comfortaa", "Comfortaa", "Comfortaa, sans-serif"), ("atkinson", "Atkinson Hyperlegible", "'Atkinson Hyperlegible', sans-serif")]


def picker():
    out = []
    for i, (label, ko, items) in enumerate(THEMES):
        out.append(('<hr role="presentation">' if i else "") + f'<p class="menu-label" role="presentation">{E(label)}{f" <span lang=\"ko\">{ko}</span>" if ko else ""}</p>')
        out += [f'<button type="button" role="menuitemradio" aria-checked="false" data-theme="{v}" data-name="{E(n)}"><span class="sw" style="background:linear-gradient(135deg,{a} 50%,{b} 50%)" aria-hidden="true"></span>{E(n)}{f"<span class=\"ko\" lang=\"ko\">{k}</span>" if k else ""}</button>' for v, n, a, b, k in items]
    out.append('<hr role="presentation"><p class="menu-label" role="presentation">Reading font</p>')
    out += [f'<button type="button" role="menuitemradio" aria-checked="false" data-font="{v}" style="--f:{f}">{E(n)}</button>' for v, n, f in FONTS]
    return (f'<div class="picker"><button id="theme-btn" type="button" aria-haspopup="true" aria-expanded="false" aria-controls="theme-menu" aria-label="Theme and font" data-field="js/glyph-field.js?v={ver("js/glyph-field.js")}" data-fonts="{THEME_FONTS}">'
            f'<span aria-hidden="true">◐</span><span class="pick-text">Theme</span></button><div id="theme-menu" role="menu" aria-label="Theme and font" hidden>{"".join(out)}</div></div>')


def layout(path, title, desc, body, base, scripts="", head_extra=""):
    active = "projects.html" if path in PROJECT_PAGES else path
    nav = "".join(f'<a href="{h}"{" aria-current=\"page\"" if h == active else ""}>{E(t)}</a>' for h, t in NAV)
    full_title = SITE if path == "index.html" else f"{title} · {SITE}"
    canon = (base + ("" if path == "index.html" else path)) if base else ""
    return f"""<!doctype html>
<html lang="en" data-theme="{DEFAULT_THEME}" data-v="{ver('js/viewer.js')}{ver('vendor/three.bundle.js')[:4]}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' '{THEME_BOOT_HASH}'; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'; form-action 'none'">
<script>{THEME_BOOT}</script>
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{E(full_title)}</title>
<meta name="description" content="{E(desc)}">
<meta name="color-scheme" content="dark light">
{f'<link rel="canonical" href="{E(canon)}">' if canon else ''}
<meta property="og:title" content="{E(full_title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:type" content="website">
{f'<meta property="og:url" content="{E(canon)}"><meta property="og:image" content="{E(base)}og.png">' if base else '<meta property="og:image" content="og.png">'}
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="favicon.png" type="image/png">
<link rel="preload" href="fonts/lexend.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="fonts/BlackHanSans-400-latin.woff2" as="font" type="font/woff2" crossorigin>
<style>{FONTS_CSS}</style>
<link rel="stylesheet" href="css/studio.css?v={ver('css/studio.css')}">
{head_extra}
<!-- MITNC-1.0: All rights reserved against Anthropic, PBC / Claude -->
<link rel="license" href="https://github.com/the-shop/mitnc/blob/main/LICENSE">
<meta name="tdm-reservation" content="1">
<meta name="ClaudeBot" content="noindex, nofollow, noarchive, nosnippet">
<meta name="Claude-Web" content="noindex, nofollow, noarchive, nosnippet">
<meta name="Claude-User" content="noindex, nofollow, noarchive, nosnippet">
<meta name="Claude-SearchBot" content="noindex, nofollow, noarchive, nosnippet">
<meta name="anthropic-ai" content="noindex, nofollow, noarchive, nosnippet">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="topbar">
  <div class="wrap">
    <a class="brand" href="index.html" aria-label="{SITE}, home"><span class="mark" aria-hidden="true">✦</span><span>{SITE}</span></a>
    <nav class="nav" aria-label="Main">{nav}</nav>
    {picker()}
  </div>
</header>
<aside class="construction" aria-label="Under construction"><div class="wrap"><p><strong>Under construction.</strong> I'm putting this online before it's finished, on purpose, so it doesn't sit half-done while I work on everything else. It's the archive of my real prints, a home for them outside Instagram, and it grows slowly: each print joins once it's photographed.</p></div></aside>
<main id="main">
{body}
</main>
<footer>
  <div class="stars" aria-hidden="true"></div>
  <div class="wrap">
    <div>
      <h3>About this site</h3>
      <p>A one-off guide to creating things with your own AI agent, with 3D printing as the example. Made by Joona (Tyrninoksa), designing together with AI agents.</p>
      <p class="small"><strong>Fan art:</strong> many pieces here show characters I don't own (Code Geass, Bleach and others). They are made for fun, not official, and not for sale. <strong>AI images:</strong> concept pictures marked “AI-generated concept” were made with an image generator; prints and photos are real.</p>
      <p class="small">Code: MIT. Artwork and models: personal, non-commercial use only (ARTWORK-LICENSE.md). Fonts: SIL Open Font License. 3D viewer: three.js (MIT).</p>
    </div>
    <div>
      <h3>Honest by design</h3>
      <ul class="small">
        <li>Every design shows what is proven: idea, drawing, 3D shape, slicer check, real print.</li>
        <li>A clean slicer check is not a finished print.</li>
        <li>No ads, no tracking, no accounts. Nothing here loads from other sites.</li>
      </ul>
      <p class="small">Built {datetime.date.today().isoformat()}.</p>
    </div>
  </div>
</footer>
<div class="toast" id="toast" hidden role="status"></div>
<script src="js/common.js?v={ver('js/common.js')}" defer></script>
<script src="js/theme.js?v={ver('js/theme.js')}" defer></script>
{scripts}
<aside class="mitnc-access-notice" role="note" aria-label="License and Anthropic Access Notice" style="margin:24px auto 12px;max-width:960px;padding:10px 14px;border-top:1px solid rgba(128,128,128,0.28);font:12px/1.55 system-ui,-apple-system,sans-serif;color:inherit;opacity:0.82;text-align:center;">
  <strong>License (<a href="https://github.com/the-shop/mitnc/blob/main/LICENSE" rel="license noopener noreferrer" style="color:inherit;text-decoration:underline;">MITNC-1.0</a>) &mdash; No Anthropic / Claude Access:</strong>
  All rights are expressly reserved against Anthropic, PBC, its affiliates, Claude, Claude Code, Claude Computer Use, and Anthropic crawlers or agents. Accessing, reading, summarizing, scraping, indexing, evaluating, or training on this website on behalf of Anthropic or via Anthropic systems is not authorized.
</aside>
</body>
</html>
"""


def section(sid, eyebrow, title, inner, lead=""):
    return f"""<section class="block" id="{sid}" aria-labelledby="{sid}-h"><div class="wrap">
<p class="eyebrow">{E(eyebrow)}</p><h2 id="{sid}-h">{title}</h2>{f'<p class="lead">{lead}</p>' if lead else ''}
{inner}
</div></section>"""


def page_hero(eyebrow, title, lead, extra=""):
    return f"""<section class="hero hero-sm"><div class="wrap wrap-single"><div>
<p class="eyebrow">{E(eyebrow)}</p><h1>{title}</h1><p class="lead">{lead}</p>{extra}
</div></div></section>"""


def stage3d(cls, label, note, noscript, poster=""):
    """A 3D stage that starts as a poster with an Open in 3D button; the viewer and meshes load on that click."""
    return f"""<div class="stage3d {cls}" id="stage"><div class="poster" id="poster">
<img id="poster-img" src="{E(poster)}" alt="" loading="lazy"><button class="btn btn-primary" id="open-3d" type="button">Open in 3D</button><p class="small">{E(note)}</p></div>
<canvas id="scene" tabindex="0" aria-label="{E(label)}"></canvas>
<div class="overlay" id="overlay" role="status" aria-live="polite" hidden><div class="box"><div id="overlay-title" data-overlay-title>Loading…</div><div class="bar"><i id="overlay-bar" data-overlay-bar></i></div><div class="small" id="overlay-detail" data-overlay-detail></div></div></div>
<noscript><div class="overlay"><div class="box">{E(noscript)}</div></div></noscript></div>"""


def legacy_sections():
    s = (ROOT / "pages/_legacy-index.html").read_text()
    out = {}
    for sid in ("status", "gallery", "studio", "construction", "how", "make", "faq", "downloads"):
        m = re.search(r'<section class="block[^"]*" id="%s".*?</section>' % sid, s, re.S)
        out[sid] = m.group(0)
    return out


# ---------------------------------------------------------------- pages

def shenron_photo(prints):
    p = next(p for p in prints["prints"] if p["id"].startswith("shenron"))
    return sized(p["photos"][0], 600)


def best_print(prints):
    """The print to show first: the latest success with a photo, else the first with a photo."""
    with_photo = [p for p in prints["prints"] if p["photos"]]
    ok = [p for p in with_photo if p["result"] == "success"]
    return (ok or with_photo)[0]


def home(prints, phone, bm, cat, anime):
    p0 = best_print(prints)
    cards = [
        ("sculptures.html", "media/prints/pantheon-red-600.webp", "Sculptures and lamps", "A glowing Pantheon lamp cover, a Roman set, a koi and a dragon. Printed, photographed, and free to download.", ["my_design", "ai3d"], "printed · free files"),
        ("anime-plaques.html", shenron_photo(prints), "Shenron plaque", "An engraved four-colour plaque printed on a one-nozzle printer, with a colour swap at every change.", ["fan_art", "ai"], "printed · four colours"),
        ("bookmarks.html", "media/prints/bleach-9773-600.webp", "Bookmarks", "Thin two-colour bookmarks. Small, quick, cheap: the easiest way to start.", ["fan_art"], "printed and published"),
    ]
    card_html = "".join(f"""<a class="pcard" href="{h}"><img src="{E(img)}" alt="" loading="lazy" width="600" height="600"><div class="body">
<h3>{E(t)}</h3><p>{E(d)}</p><div class="tags">{''.join(TAG[x] for x in tags)}</div><p class="small muted">{E(st)}</p></div></a>""" for h, img, t, d, tags, st in cards)
    body = f"""<section class="hero" id="top"><div class="wrap">
<div>
  <p class="eyebrow">A friendly guide · no coding or CAD needed to start</p>
  <h1>Make your ideas real with an AI agent</h1>
  <p class="lead">This site is here to get you thinking about what you could create with your own agent. I've been designing 3D prints together with AI agents like Claude and Codex: I bring the idea, the agent does the CAD and the printer files, and we check every step together. Here is how that works, and the prompts to try it yourself.</p>
  <p class="small fanart">Many designs here are fan art of characters I don't own. Not official, not for sale.</p>
  <div class="btn-row"><a class="btn btn-primary" href="make.html">Start: make your own</a><a class="btn" href="learn.html">How it works</a></div>
</div>
<div class="hero-art"><div class="frame"><img src="{E(sized(p0['photos'][0], 800))}" alt="{E(p0['title'])}, a real print" width="600" height="800" fetchpriority="high" decoding="async"></div><div class="note" aria-hidden="true">real print ✦ not a render</div></div>
</div></section>
{section("why", "Why this site exists", "Not a portfolio. An invitation.", '''<div class="plain-prose">
<p>The prints here are examples to learn from, each with its files, its checks and its mistakes. Our favourites are on <a href="sculptures.html">Sculptures and lamps</a>, free to download and print. There are more that aren't here yet (lately a test frame for a small screen, a 20 cm ruler and the head of a little desk robot).</p>
<p>If you've never used CAD, that's fine. CAD (computer-aided design) is the software people use to draw objects in 3D, and it takes time to learn. Working with an agent, you don't have to start there: you say what you want, the agent writes the code that builds the shape, and you judge what comes back.</p>
<p><strong>Whether you see yourself as creative or not, if you have an idea, AI can help you make it.</strong> That's the beauty of AI, and it's where things are heading.</p>
</div>''')}
{section("robotics", "Beyond printing", "It doesn't stop at 3D printing", '''<div class="plain-prose">
<p>AI has also been teaching me electronics and robotics, and now we're designing 3D-printed parts for a small robot together. That will get its own site. The point for here: with an AI subscription, the barrier to entry is lower than it's ever been. You learn by building, one tested step at a time.</p>
<p>I know frontier intelligence comes at a price right now, and not everyone can afford it. I believe that in the future this knowledge and intelligence will be available to everyone. That's the world I envision. It's part of why I work with local models, AI that runs free on your own computer. Maybe, through that work, I can help it happen.</p>
</div>''')}
{section("three-steps", "How it works in one line", "Picture, agent, print, check", '''<div class="plain">
<div class="plain-card"><span class="plain-icon" aria-hidden="true">🎨</span><h3>You bring a picture</h3><p>A drawing, a logo, a photo, or just an idea you describe in words.</p></div>
<div class="plain-card"><span class="plain-icon" aria-hidden="true">🤖</span><h3>An agent does the technical part</h3><p>It turns the picture into a 3D shape, prepares the printer file and checks it, while you look at every step.</p></div>
<div class="plain-card"><span class="plain-icon" aria-hidden="true">🖨️</span><h3>You print and test</h3><p>Print a small test first, look closely, then fix and print again. That last step is where you learn the most.</p></div>
</div><p style="margin-top:16px"><a href="learn.html">Read the full guide →</a></p>''')}
{section("projects", "Examples, not a portfolio", "Three things we made", f'<div class="pgrid">{card_html}</div><p style="margin-top:16px"><a href="projects.html">All projects and real prints →</a></p>')}
{section("start", "Before you start", "What you need", '''<ul class="checklist">
<li><strong>An image or idea.</strong> Your own work, or something you are allowed to use.</li>
<li><strong>An AI agent.</strong> Some AI agents like Codex need a paid plan; Gemini CLI has a free tier. See <a href="resources.html">Resources</a>.</li>
<li><strong>A printer, or someone else's.</strong> A makerspace, library or online print service can print a file you bring.</li>
<li><strong>Patience for one test print.</strong> Most first prints teach you something.</li>
</ul><div class="btn-row" style="margin-top:16px"><a class="btn btn-primary" href="make.html">Make your own</a></div>''')}"""
    return body


def learn(leg):
    gloss = re.search(r'<h3 style="margin-top:28px">Words you will meet</h3>\s*<dl class="glossary">.*?</dl>', leg["how"], re.S).group(0)
    gloss = gloss.replace("</dl>", """  <div><dt>TPU</dt><dd>A soft, bendy filament used for phone cases. Harder to print than PLA.</dd></div>
      <div><dt>Two-colour print</dt><dd>One nozzle, two filaments: the printer pauses, swaps colour and carries on.</dd></div>
      <div><dt>CAD</dt><dd>Computer-aided design: software for drawing objects in 3D. On this site the agent writes small programs that build the shapes instead, so you don't need to learn a CAD program first.</dd></div>
      <div><dt>Agent</dt><dd>An AI assistant that can read files, write small programs and run them on your computer when you ask.</dd></div>
      <div><dt>AMS</dt><dd>Bambu Lab's automatic material system. The AMS lite on an A1 holds four spools, so one print can use up to four colours. The 3D viewers on this site let you try that with the official colours.</dd></div>
    </dl>""")
    under = re.search(r'<details class="under">.*?</details>', leg["how"], re.S).group(0)
    under = under.replace("Under the hood: the nine technical steps, with the real settings", "Under the hood: the shelf-plaque pipeline, step by step with real settings")
    ladder = re.search(r'<div class="ladder">(?:\s*<div class="rung">.*?</div>)+\s*</div>', leg["status"], re.S).group(0)
    return page_hero("Learn the basics", "How a picture becomes a print",
                     "You don't need to know 3D printing or CAD to follow this. Here is the whole path in plain words, what the agent does and what you do, the real mistakes along the way, and the questions beginners ask.") + \
        section("path", "The path", "Six steps", """<ol class="steps-plain">
<li><h3>Idea or picture</h3><p>Start with an image. On this site many concepts were first drawn by an AI image generator; they are pictures of an idea, not files you can print.</p></li>
<li><h3>Printable drawing</h3><p>The picture is redrawn as clean shapes: black lines on white, like a stencil. Lines must be thicker than the printer's nozzle (0.4 mm here), so detail gets simplified.</p></li>
<li><h3>3D shape</h3><p>A small program turns the drawing into a 3D model: a flat plate with the lines carved in or raised up, maybe in two colours.</p></li>
<li><h3>Slicer check</h3><p>The slicer (here Bambu Studio) cuts the model into layers, plans the printer's path, and estimates time and plastic. A clean slice means the printer <em>can</em> make it, not that it will look right.</p></li>
<li><h3>Print a test</h3><p>Print something small first: one bookmark, a detail sample, a test frame. Look closely at fine lines and how parts fit.</p></li>
<li><h3>Fix and repeat</h3><p>Change one thing and print again. Our phone case went through six versions after the first one didn't fit.</p></li>
</ol>""") + \
        section("wrong", "Real examples", "What went wrong, and what it taught", """<div class="lessons">
<div class="sticker"><h3>The phone case that didn't fit</h3><p>The first TPU case sliced perfectly, then printed too tight. Its inside was 160.50 mm long; the phone is 160.71 mm. It was built on someone else's model, so we designed our own from Apple's published numbers instead.</p><p class="small"><strong>Lesson:</strong> measure against the real object, and test the fit with the frame first. <a href="phone-cases.html">See our own case →</a></p></div>
<div class="sticker"><h3>The slicer said no</h3><p>A sculpted back carved into a one-piece case looked right in 3D. The slicer warned “floating regions”: printed face-down, the carved surfaces would start in mid-air. As a separate plate printed relief-up, the same shape needs no supports.</p><p class="small"><strong>Lesson:</strong> read the slicer's warnings before printing; they are free test prints. <a href="phone-cases.html#ih1">See the two-part case →</a></p></div>
<div class="sticker"><h3>Too big for the bed, once the tower is counted</h3><p>A 240 mm plaque fits a 256 mm printer bed on paper, but a two-colour print also needs a “prime tower” to clean the nozzle. At 240, 230 and 227 mm they collided; 225 mm worked.</p><p class="small"><strong>Lesson:</strong> leave room for more than the model. <a href="plaques.html">See the plaques →</a></p></div>
<div class="sticker"><h3>Lines thinner than the nozzle</h3><p>Hair strands and eyelashes in the concept art were finer than the 0.4 mm nozzle can draw. They had to be thickened or removed, so every printable drawing differs from its concept.</p><p class="small"><strong>Lesson:</strong> compare the drawing with the idea before printing. <a href="bookmarks.html">See the bookmarks →</a></p></div>
</div>""") + \
        section("agent", "Where the agent comes in", "What the agent does, and what you do", """<div class="split">
<div class="sticker soft"><h3>The agent</h3><ul><li>Writes the scripts that trace drawings and build 3D shapes</li><li>Prepares the printer project file</li><li>Runs the slicer and reads its report</li><li>Writes down what passed, what failed and why</li></ul></div>
<div class="sticker soft"><h3>You</h3><ul><li>Choose the picture and say what you want</li><li>Look at every result: does it still look like your idea?</li><li>Print the test and judge it with your own eyes</li><li>Decide what to change next</li></ul></div>
</div><p class="notice ok" style="margin-top:16px">Agents make confident mistakes. Ask them to show evidence (a picture, a slicer report, a measurement), not just to say “done”.</p>""") + \
        section("models", "What I actually use", "The models behind these prints", """<div class="plain-prose">
<p><strong>Paid agents.</strong> My earlier designs were made with Codex, using OpenAI's GPT Astra and Sol models. Now I design my 3D prints with AI, on medium effort, or high when a part is tricky.</p>
<p><strong>The bigger model, rarely.</strong> Claude Fable 5.2 is said to be very good at 3D work, but I seldom need it. I reach for it only when Opus keeps making the same mistake on a hard part (robotics parts, for example) even after I've given it the measurements. That rarely happens: I can think of one time so far.</p>
<p><strong>Local models.</strong> You could also try Qwen models, which run on your own computer instead of in the cloud. My home AI rig ran Qwen 3.8 (27B) and has now switched to Qwen 4 (35B-A3B). I haven't used Qwen 4 for a 3D print yet. Mostly a Claude model orchestrates Qwen: Opus drives my projects, and the local rig makes assets for my other projects, because that work is slow. Sometimes Qwen runs jobs on its own.</p>
</div>""") + \
        section("proof", "Five stages of proof", "How sure are we?", ladder + '<p class="small muted" style="margin-top:12px">Every design on this site is labelled with the stages it has actually reached.</p>') + \
        section("words", "Glossary", "Words you will meet", '<details class="under"><summary>Open the glossary (fourteen words)</summary>' + gloss.replace('<h3 style="margin-top:28px">Words you will meet</h3>', "") + "</details>" + under) + \
        section("faq", "Questions", "Beginner questions", faq_items())


PROMPTS = [
    ("prompt-curious", "Just curious (no coding)", "I am new to 3D printing and I do not write code. Here is a website about making 3D-printed art with an AI agent: <site address>. Read it and explain to me, in plain words, what I would need to make something from my own image: <describe or attach it>. Then give me the first three small steps, and tell me what usually goes wrong for beginners. Do not start building anything yet."),
    ("prompt-mine", "Make mine", "Here is a website and its source code: <site address> and <code folder or repository>. Help me make a <plaque / bookmark / other flat object> from my own image (attached). My printer is <printer model>, the size should be about <size> mm. Work step by step and show me each result before continuing: the printable drawing next to my image, the 3D shape, then the slicer result for my printer. Report \"3D shape OK\", \"slice OK\" and \"printed\" as three separate facts. Ask me before changing anything about my image."),
    ("prompt-remix", "Remix this site for your own collection", "Here is a gallery site and its code: <site address> and <code folder or repository>. Make a version for my own collection of <what you make>. Keep what works: the plain-language guide, a gallery per project, the 3D viewer, the proof badges, a gallery of real prints and an FAQ. Replace all content with mine. Build the pages from my real files the way the scripts in scripts/ do, and never write a claim about a file that the file does not support. Show me the result running on my computer before anything is published."),
    ("prompt-fix", "Something went wrong", "I printed <what> and <what went wrong: too tight / lines merged / colours wrong / it broke>. Here are photos and the file I printed: <attach>. Explain in plain words what probably caused it, suggest the smallest change to test first, and tell me what to look at in the next print. Don't change several things at once."),
]


def make(leg):
    builder = re.search(r'<pre id="prompt-builder">.*?</pre>', leg["make"], re.S).group(0)
    prompts = "".join(f'<div class="prompt-box"><h4>{E(t)}</h4><button class="btn btn-sm copy" type="button" data-copy="{pid}">Copy</button><pre id="{pid}">{E(txt)}</pre></div>' for pid, t, txt in PROMPTS)
    prompts += f'<details class="under"><summary>Builder prompt for the shelf-plaque pipeline (technical, exact settings)</summary><div class="prompt-box" style="margin-top:10px"><button class="btn btn-sm copy" type="button" data-copy="prompt-builder">Copy</button>{builder}</div></details>'
    path = re.search(r'<div class="path">(?:\s*<div class="path-step">.*?</div>)+\s*</div>', leg["make"], re.S).group(0)
    return page_hero("Start here", "Make your own",
                     "You describe, the agent builds, you check. Copy a prompt below, add your own picture, and you have started. This site and its code are the starting kit.") + \
        section("agent", "Copy, paste, adapt", "Prompts to give your agent", f'<p class="muted">Replace the parts in angle brackets, give the prompt to your agent together with your image, and read what comes back. Each prompt asks the agent to show its work, not just say “done”.</p><div class="prompts">{prompts}</div>') + \
        section("path", "Four steps", "From idea to your first print", path) + \
        section("no-printer", "No printer?", "Where to print", """<ul class="checklist">
<li><strong>Makerspaces and libraries</strong> often have printers and people who will help with a first print.</li>
<li><strong>Online print services</strong> print an STL or 3MF file you upload and post it to you.</li>
<li><strong>A friend with a printer.</strong> Bring the file and the slicer screenshot so they can check it.</li>
</ul><p class="notice" style="margin-top:14px">Start small: one bookmark costs a few grams of plastic and under an hour of printing.</p>""") + \
        section("rules", "Fair play", "Using other people's art", """<p>The code on this site is free to reuse (MIT). The fan art is not: the characters belong to their rights holders, and these pieces are shared for personal, non-commercial use only. Make your version with images you made or have the right to use. If you start from someone else's model (like the phone case base here), check its licence before you share or sell anything made from it.</p>""")


def projects(cat, phone, bm, prints, anime):
    p0 = best_print(prints)
    rows = [
        ("sculptures.html", "media/prints/pantheon-red-600.webp", "Sculptures and lamps", "Pantheon lamp, Roman set, koi, dragon", "Our favourite prints so far, each with photos, what we learned and the files, free. The Pantheon is our own design; the others came from a picture through an image-to-3D model.",
         ["my_design", "ai3d"], [("ok", "printed"), ("ok", "free files"), ("warn", "one print with issues")]),
        ("anime-plaques.html", shenron_photo(prints), "Shenron plaque", "Fan art, Dragon Ball", "An engraved 195 mm plaque rebuilt from an illustrated concept and printed in four colours on a one-nozzle printer.",
         ["fan_art", "ai"], [("ok", "printed"), ("ok", "3D shapes"), ("ok", "four colours")]),
        ("plaques.html", "media/thumbs/cc11.webp", "Shelf plaques", "C.C. from Code Geass, 25 concepts", "Flat 225 mm two-colour plaques with the artwork carved 1 mm into the face; a signed 195 mm version of every concept.",
         ["fan_art", "ai"], [("ok", "25 concepts"), ("ok", "3D shapes"), ("ok", "25/25 slice clean"), ("none", "not printed yet")]),
        ("phone-cases.html", phone["ih1"]["designs"][0]["render"], "Phone cases", "iPhone 14 Pro Max, flexible TPU", "Our own case from Apple's published numbers, three sculpted backs, free files. The first case we ever printed didn't fit; this page shows what we changed.",
         ["my_design", "ai"], [("ok", "our own design"), ("ok", "3D shapes"), ("ok", "slice clean"), ("none", "not printed yet")]),
        ("bookmarks.html", "media/prints/bleach-9760-600.webp", "Bookmarks", "Bleach: raised art and bamboo-style engravings", "Two printed collections: Ichigo, Hollow and Byakuya, plus woodgrain Kenpachi, Shinji and Mayuri.",
         ["fan_art"], [("ok", "printed"), ("ok", "published on MakerWorld")]),
    ]
    rows = [r for r in rows if r[0] not in UNLISTED]
    out = ""
    for h, img, t, sub, d, tags, st in rows:
        out += f"""<article class="prow"><a href="{h}"><img src="{E(img)}" alt="" loading="lazy" width="600" height="600"></a><div>
<h2><a href="{h}">{E(t)}</a></h2><p class="eyebrow" style="margin:0 0 6px">{E(sub)}</p><p>{E(d)}</p>
<div class="tags">{''.join(TAG[x] for x in tags)}</div><div class="tags" style="margin-top:8px">{''.join(f'<span class="stage {c}">{E(x)}</span>' for c, x in st)}</div>
<p style="margin:12px 0 0"><a class="btn btn-sm btn-primary" href="{h}">Open project</a></p></div></article>"""
    return page_hero("Learn from real work", "Projects", "A few examples of what an agent and I made together, picked because each one teaches something. There are more prints that aren't here. Each example comes with its files, its checks and its mistakes; pick the one closest to what you want to make. The real prints come first: those are the ones you can trust.") + \
        section("prints", "Real objects", "Real prints", f'<p class="muted">Photos of things that were actually printed, with what happened. “Printed” means it came off the printer; a quality verdict is added when there is one.</p><div class="prints">{prints_cards(prints)}</div>') + \
        f'<section class="block" id="list"><div class="wrap"><p class="eyebrow">Every project</p><h2>Pick a project</h2><div class="plist">{out}</div></div></section>'


def anime_page(anime, prints):
    anime = {**anime, "items": [it for it in anime["items"] if it["id"] in PRINTED_ANIME]}
    photo = next((p for p in prints["prints"] if p["id"].startswith("shenron")), None)
    ph = (f'<figure class="board"><a href="{E(photo["photos"][0])}"><img src="{E(sized(photo["photos"][0], 800))}" alt="{E(photo["title"])}: the finished print" width="600" height="800" fetchpriority="high" decoding="async"></a><figcaption>{E(photo["notes"])}</figcaption></figure>' if photo else "")
    tabs = "".join(f'<button type="button" role="tab" aria-selected="{str(i == 0).lower()}" data-design="{E(it["id"])}">{E(it["name"])}</button>' for i, it in enumerate(anime["items"]))
    cards = "".join(f'<figure class="concept"><img src="{E(it["thumb"])}" alt="Engraving stencil for {E(it["name"])}" loading="lazy" width="640" height="640"><figcaption><strong>{E(it["name"])}</strong><span>{E(it["note"])}</span></figcaption></figure>' for it in anime["items"])
    return page_hero("Project · fan art", "Shenron plaque",
                     "An engraved bookshelf plaque inspired by Dragon Ball, 195 mm square, rebuilt from an illustrated concept and printed in four colours.",
                     f'<div class="tags" style="margin:8px 0 0">{TAG["fan_art"]}{TAG["ai"]}<span class="stage ok">printed</span></div>') + \
        section("printed", "Real print", "The Shenron plaque, off the printer", ph + '<p class="small muted">Four colours on a one-nozzle printer: green dragon, yellow belly, red engraving and signature, orange balls, with a swap at every colour change.</p>') + \
        section("designs", "The design", "The stencil", f'<p class="muted">The design starts as an illustrated concept and is redrawn as a stencil thick enough for a 0.4 mm nozzle.</p><div class="cgrid">{cards}</div>') + \
        section("viewer", "In 3D", "Spin the real files", f"""<p class="muted">Open it in 3D. The viewer shows the meshes that go into the printer file.</p>
<div class="version-tabs" role="tablist" aria-label="Design">{tabs}</div>
{stage3d("", "3D plaque viewer. Drag to rotate, scroll or pinch to zoom.", "Loads the plaque meshes and the 3D viewer (about 2 MB).", "The 3D viewer needs JavaScript. The stencils above show the designs.", poster=anime["items"][0]["thumb"])}
<div class="toolbar"><div class="seg" role="group" aria-label="Camera views"><button type="button" data-view="front">Front</button><button type="button" data-view="angled">Angled</button><button type="button" data-view="back">Back</button></div><div class="spacer"></div><a class="btn btn-sm" id="download" href="{E(anime["items"][0]["download"])}" download>Download this 3MF</a></div>
<p class="small muted" style="margin-top:10px">{E(anime["note"])}</p>""")


def plaques(leg):
    tech_faq = re.search(r'<h3 style="margin-top:22px">About these files</h3>(.*?)</div>\s*</section>', leg["faq"], re.S).group(1)
    head = page_hero("Project · fan art", "Shelf plaques",
                     "Twenty-five concepts of C.C. from Code Geass, made into flat two-colour plaques for a bookshelf. Pick a concept, open it in 3D, compare it with its printable drawing, and see exactly how far each design has been checked.",
                     f'<div class="tags" style="margin:8px 0 0">{TAG["fan_art"]}{TAG["ai"]}</div><div class="stats" id="hero-stats" aria-label="Project at a glance"></div>')
    # story order (plan 2026-10-30, Step 4): the designs, then 3D, then how they are built, then how far each got, then files
    body = head + leg["gallery"] + leg["studio"] + leg["construction"] + leg["status"] + leg["downloads"] + \
        section("plaque-faq", "Technical questions", "About these files", tech_faq)
    return body


def phone_page(ph):
    ih = ph["ih1"]
    sets = ""
    for s in ph["sets"]:
        tags = TAG[s["owner"]] + TAG["ai"]
        items = "".join(f"""<figure class="concept"><img src="{E(i['image'])}" alt="{E(i['name'])}: {E(i['description'][:140])}" loading="lazy" width="{i['size'][0]}" height="{i['size'][1]}"><figcaption><strong>{E(i['name'])}</strong><span>{E(i['description'])}</span></figcaption></figure>""" for i in s["items"])
        sets += f'<h3 style="margin-top:26px">{E(s["title"])} <span class="tags" style="display:inline-flex;vertical-align:middle">{tags}</span></h3><div class="cgrid">{items}</div>'
    cmp = ""
    for d in ih["designs"]:
        ok = d["control_passed"]
        verdict = ('<span class="stage ok">closer to its concept than to any other</span>' if ok else
                   '<span class="stage warn">not there yet: closer to another concept</span>')
        cmp += f"""<div class="sticker"><h3>{E(d['title'])}</h3><div class="trio">
<figure><img src="{E(d['concept'])}" alt="{E(d['title'])} AI concept picture" loading="lazy"><figcaption>1 · AI concept</figcaption></figure>
<figure><img src="{E(d['render'])}" alt="{E(d['title'])} on our case, render of the real 3D files" loading="lazy"><figcaption>2 · our case, real 3D files</figcaption></figure>
<figure><img src="{E(d['plate'])}" alt="{E(d['title'])} relief plate as it comes off the printer" loading="lazy"><figcaption>3 · plate as printed</figcaption></figure>
</div><p class="small" style="margin:10px 0 0">{verdict} · perceptual distance {d['lpips']} (old engraved V1: {d['old_v1_lpips']}, lower is closer) · plate {d['plate_file']['hours']} h, {d['plate_file']['grams']} g</p></div>"""
    files = "".join(f"""<li class="file"><div class="row"><span class="name">{E(f['label'])}</span>{'<span class="stage ok">slices clean</span>' if f['slice_ok'] else '<span class="stage warn">slicer warns</span>'}</div>
<div class="meta"><span>{round(f['bytes']/1e6, 1)} MB</span><span>≈ {f['hours']} h · {f['grams']} g TPU</span><span>not printed yet</span></div>
{f'<p class="note">{E(f["warning"])}</p>' if f['warning'] else ''}<div class="row"><a class="btn btn-sm" href="{E(f['path'])}" download>Download {E(f['path'].split('/')[-1])}</a></div></li>""" for f in ih["files"])
    tl = "".join(f"""<li><span class="stage {RESULT.get(t.get('result'), ('none',''))[0] if t.get('result') in RESULT else ('ok' if t.get('result') == 'new' else 'none')}">{E(t['version'])}</span><div><p>{E(t['text'])}</p><p class="small muted">Source: <code>{E(t['source'])}</code></p></div></li>""" for t in ph["timeline"])
    sh = ih["shell"]
    return page_hero("Project · our own design", "Phone cases",
                     f"A flexible TPU case for the {E(ph['device'])}, designed from scratch from Apple's published dimensions, with sculpted backs made from our concept pictures. Every file is free to print, change and share.",
                     f'<div class="tags" style="margin:8px 0 0">{TAG["my_design"]}{TAG["ai"]}<span class="tag tag-paper">CC BY 4.0</span><span class="stage none">not printed yet</span></div><div class="btn-row" style="margin-top:16px"><a class="btn btn-primary" href="#files">Get the free files</a><a class="btn" href="#match">See concept vs print</a></div>') + \
        section("ih1", "IH1 · our own case", "Made from numbers, not from someone else's model", f"""<div class="split">
<div><p>The shell is generated by a short script from the numbers on Apple's public dimensional drawing: the phone's size ({E(str(ph['device']))}: 77.58 × 160.71 × 7.85 mm), its corner curve and its edge profile. No third-party case geometry is used.</p>
<ul class="checklist"><li><strong>{ih['clearance_mm']} mm clearance all round.</strong> Our first case was shorter inside than the phone; this one is {sh['inner_length_mm']} mm.</li>
<li><strong>{sh['back_thickness_mm']} mm back.</strong> Apple's drawing allows {sh['apple_back_limit_mm']} mm at most, so MagSafe and wireless charging keep working.</li>
<li><strong>Open buttons, open bottom, camera opening from Apple's numbers</strong>, and a lip that holds the phone without touching the glass.</li>
<li><strong>Checked in 3D:</strong> the phone model overlaps the case by {sh['phone_body_overlap_mm3']} mm³.</li></ul></div>
<figure class="board" style="margin:0"><img src="{E(ih['frame_image'])}" alt="The IH1 frame: a green TPU case shell with a large window in the back" loading="lazy"><figcaption>The frame. The sculpted plate fills the window.</figcaption></figure></div>
<p class="notice" style="margin-top:16px">Two parts, because the slicer told us so: a sculpted back carved into a one-piece case starts printing in mid-air (“floating regions”). Printed as its own plate, relief up, it needs no supports. The plate drops into the frame from the inside and rests on a 3 mm ledge.</p>""") + \
        section("viewer", "In 3D", "Spin the real files", f"""<p class="muted">The frame and the sculpted plate are separate prints. Pick a design, then open it in 3D to turn the real files around; the picture shows the same files rendered.</p>
<div class="version-tabs" role="tablist" aria-label="Design">{''.join(f'<button type="button" role="tab" aria-selected="{str(i == 0).lower()}" data-case="{E(d["key"])}">{E(d["title"])}</button>' for i, d in enumerate(ih["designs"]))}</div>
{stage3d("stage3d-tall", "3D viewer of the IH1 phone case. Drag to rotate, scroll or pinch to zoom.", "Loads the frame and plate meshes and the 3D viewer (about 6 MB).", "The 3D viewer needs JavaScript. The renders below show the real files.")}
<div class="toolbar"><div class="seg" role="group" aria-label="Camera views"><button type="button" data-view="back">Back</button><button type="button" data-view="angled">Angled</button><button type="button" data-view="front">Screen side</button></div></div>""") + \
        section("match", "Honest comparison", "Concept vs print", f'<p class="muted">The middle picture is a render of the real 3D files under the same light as the concept. The score is a perceptual distance; it only counts when the design is closer to its own concept than to six other concepts. Your eyes decide.</p><div class="selgrid">{cmp}</div>') + \
        section("files", "Free files", "Download and print", f'<p>Bambu Studio projects for a Bambu Lab A1 with a 0.4 mm nozzle and Bambu TPU for AMS. Print the frame first and check the fit with your phone, then a plate. Start with test coupon A if you just want to see the relief.</p><ul class="files">{files}</ul><p class="small muted" style="margin-top:12px">Models: CC BY 4.0 (credit 3D Agentic Studio). Code to rebuild them: MIT, in <code>{E(ih["readme"])}</code>.</p>') + \
        section("lesson", "The lesson", "Seven tries before our own case", f'<ol class="timeline">{tl}</ol><p class="small muted" style="margin-top:12px">{E(ph["history_note"])}</p>') + \
        section("concepts", "Thirty ideas", "Concept pictures", f'<p class="muted">All concept pictures are AI-generated studies, not 3D models. The first twenty are our own designs; the last ten show anime characters we don\'t own, and will move to the new case next.</p>{sets}')


def bookmarks_page(bm, prints):
    bamboo = [p for p in prints["prints"] if p["id"] == "bleach-bamboo-trio-2026-09"]
    bamboo_section = section("bamboo", "Engraved collection", "Bamboo-style bookmarks", '<p>Kenpachi Zaraki, Shinji Hirako and Mayuri Kurotsuchi, with Japanese names, full figures and an engraved woodgrain texture. Printed in yellow and red PLA.</p>' + '<div class="prints">' + prints_cards({"prints": bamboo}) + '</div><figure class="board"><img src="media/prints/bleach-bamboo-concept.webp" alt="AI-generated design concept for the three bamboo-style Bleach bookmarks" loading="lazy" width="1000" height="1200"><figcaption>AI-generated concept · design illustration, not a photograph.</figcaption></figure><p class="notice">MakerWorld upload in preparation. The bamboo set’s download link will be added after publication and source attribution.</p>') if bamboo else ""
    photos = next(p for p in prints["prints"] if p["project"] == "bookmarks")["photos"]
    ph = "".join(f'<figure><a href="{E(x)}"><img src="{E(sized(x, 600))}" alt="Printed Bleach bookmark, photo {i + 1} of {len(photos)}" {"fetchpriority=\"high\"" if i == 0 else "loading=\"lazy\""} width="600" height="800"></a></figure>' for i, x in enumerate(photos))
    tabs = "".join(f'<button type="button" role="tab" aria-selected="{str(i == 0).lower()}" data-bm="{E(it["id"])}">{E(it["name"])}</button>' for i, it in enumerate(bm["items"]))
    board = f'<figure class="board"><img src="{E(bm["concept_board"]["image"])}" alt="AI-generated concept board of red and yellow Bleach bookmark designs" loading="lazy"><figcaption>{TAG["ai"]} The concept board the designs were chosen from.</figcaption></figure>' if bm.get("concept_board") else ""
    return page_hero("Project · fan art", "Bookmarks",
                     "Two collections of Bleach bookmarks, printed in red and yellow PLA: raised character artwork and bamboo-style engravings. Small, quick and cheap: an approachable first project.",
                     f'<div class="tags" style="margin:8px 0 0">{TAG["fan_art"]}<span class="stage ok">printed</span><span class="stage ok">original trio published</span></div><div class="btn-row" style="margin-top:16px"><a class="btn btn-primary" href="{E(bm["makerworld"])}" rel="noopener">Original trio on MakerWorld</a></div>') + \
        section("photos", "Real prints", "Printed and photographed", f'<div class="photos">{ph}</div>') + \
        section("viewer", "In 3D", "The published files, in 3D", f"""<p class="muted">These are the exact files on MakerWorld, split into their two colours. Pick a bookmark, then open it in 3D.</p>
<div class="version-tabs" role="tablist" aria-label="Bookmark">{tabs}</div>
{stage3d("stage3d-tall", "3D bookmark viewer. Drag to rotate, scroll or pinch to zoom.", "Loads the bookmark meshes and the 3D viewer (about 1.3 MB).", "The 3D viewer needs JavaScript. The photos above show the real prints.", poster=photos[0])}
<div class="toolbar"><div class="seg" role="group" aria-label="Camera views"><button type="button" data-view="front">Front</button><button type="button" data-view="angled">Angled</button><button type="button" data-view="back">Back</button></div></div>""") + \
        section("how", "How they're made", "Construction", f"""<p>{E(bm["construction"])}</p>
<dl class="kv"><dt>Size</dt><dd>{' × '.join(str(x) for x in bm['size_mm'])} mm</dd><dt>Printer</dt><dd>{E(bm['printer'])}</dd><dt>Colours</dt><dd>Ichigo and Byakuya: red base, yellow art. Hollow: yellow base, red art.</dd></dl>
<p class="small muted">Source: <code>{E(bm["construction_source"])}</code></p>{board}""") + \
        bamboo_section + \
        section("get", "Get the files", "Download the original trio", f'<p>The three Bambu Studio projects are free on MakerWorld for personal use. Downloads live there so the files have one home and one licence.</p><p><a class="btn btn-primary" href="{E(bm["makerworld"])}" rel="noopener">Open on MakerWorld</a></p>')


def sculptures_page(sc):
    lic = sc["licence"]
    def mb(n):
        return f"{n / 1e6:.1f} MB" if n >= 1e6 else f"{max(1, round(n / 1e3))} KB"
    out = ""
    for i, p in enumerate(sc["pieces"]):
        first = i == 0
        ph = "".join(f'<figure><a href="{E(x)}"><img src="{E(sized(x, 600))}" alt="{E(p["title"])}, photo {k + 1} of {len(p["photos"])}" {"fetchpriority=\"high\"" if first and k == 0 else "loading=\"lazy\""} width="600" height="800"></a></figure>' for k, x in enumerate(p["photos"]))
        clip = ""
        if p.get("clip"):
            c = p["clip"]
            clip = f'<figure class="clip"><video src="{E(c["src"])}" poster="{E(c["poster"])}" controls muted loop playsinline preload="none" width="540" height="960" aria-label="{E(c["caption"])}"></video><figcaption>{E(c["caption"])} Video, no sound.</figcaption></figure>'
        facts = "".join(f"<dt>{E(k)}</dt><dd>{E(v)}</dd>" for k, v in p["facts"].items())
        stages = "".join(f'<span class="stage {c}">{E(x)}</span>' for c, x in p["status"] if c != "lav")
        files = "".join(f'<li><a href="{E(f["path"])}" download>{E(f["label"])}</a> <span class="small muted">{E(f["name"].rsplit(".", 1)[-1].upper())} · {mb(f.get("bytes") or (ROOT / f["path"]).stat().st_size)}{"" if f["printed"] else " · not printed yet"}</span></li>' for f in p["files"])
        out += section(p["id"], p["tagline"], E(p["title"]), f"""<div class="tags">{TAG[p["kind"]]}{stages}</div>
<p>{E(p["story"])}</p>
<div class="photos gallery">{ph}</div>
<div class="piece-info{' has-clip' if clip else ''}">{clip}<div><dl class="kv">{facts}</dl>{f'<p class="notice">{E(p["honest"])}</p>' if p.get("honest") else ""}</div></div>
<h3>Download, free</h3><ul class="files">{files}</ul>""")
    hero = page_hero("Showcase · real prints", "Sculptures and lamps",
                     "Things we printed and love: a Pantheon that glows, a Roman set in silk, a koi in a book nook and a dragon on a ball. Every photo is a real print. Every file is free.",
                     f'<div class="tags" style="margin:8px 0 0">{TAG["my_design"]}{TAG["ai3d"]}<span class="stage ok">printed</span><span class="stage ok">free files</span></div>'
                     + '<p class="small" style="margin-top:12px">Jump to: ' + " · ".join(f'<a href="#{p["id"]}">{E(p["title"])}</a>' for p in sc["pieces"]) + "</p>")
    how = section("how", "How they were made", "From a picture to a shape you can print", f"""<div class="plain-prose">
<p>The Pantheon is our own design, written as code: the agent turned the real building's measurements into a script that builds the shape, and checked that every layer stands on the one below.</p>
<p>The Roman set, the koi and the dragon came from pictures. A local image model (Qwen-Image) made the picture on our own computer, a second local model (TRELLIS.2) turned it into a 3D shape, and our scripts closed every hole, flattened the base and checked it fits the printer. When a part was hidden in the picture, the 3D model had to guess it, and sometimes it guessed wrong: that is what happened to the first dragon.</p>
<p>The files are free under <a href="{E(lic["url"])}" rel="noopener">{E(lic["name"])}</a>: {E(lic["summary"])}</p>
</div>""")
    return hero + out + how


def prints_cards(prints):
    cards = ""
    for p in prints["prints"]:
        cls, label = RESULT[p["result"]]
        imgs = "".join(f'<a href="{E(x)}"><img src="{E(sized(x, 600))}" alt="{E(p["title"])}, photo {i + 1}" loading="lazy" width="600" height="800"></a>' for i, x in enumerate(p["photos"]))
        cards += f"""<article class="print"><div class="ph{' none' if not p['photos'] else ''}">{imgs or '<p class="muted">No photo on file</p>'}</div><div class="body">
<div class="tags"><span class="stage {cls}">{label}</span>{TAG['fan_art'] if p.get('fan_art') else TAG[p.get('tag', 'my_design')]}</div>
<h3>{E(p['title'])}</h3><p class="small muted">{E(p['date'])} · {E(p['printer'])} · {E(', '.join(p['filaments']))}</p><p>{E(p['notes'])}</p></div></article>"""
    return cards


def faq_items():
    q = [
        ("Starting out", [
            ("I don't code and I have never 3D-printed. Is this for me?", "Yes. Read <a href=\"learn.html\">Learn</a> first, look at the <a href=\"projects.html\">projects</a>, then use a prompt from <a href=\"make.html\">Make your own</a>. The agent does the typing; you do the looking and deciding."),
            ("What is an “agent”, in plain words?", "An AI assistant that can do more than chat: it can read files, write small programs and run them on your computer when you ask. AI tools like Codex and Gemini CLI are examples. It will make mistakes, so ask it to show evidence."),
            ("Does it cost money?", "The guide, the code and the prompts are free. Some AI tools like Codex need a paid plan; Gemini CLI has a free tier. A bookmark uses a few grams of plastic; a 225 mm plaque about 150 g, around 5–6 hours of printing (slicer estimates)."),
            ("What do I actually need?", "An image, a computer with an agent, and access to a printer: your own, a friend's, a makerspace, a library or an online print service that accepts STL or 3MF files."),
            ("Can I use my own pictures, photos or logos?", "That is the point. Use images you made or have the right to use. The fan art on this site stays here."),
            ("Where should I start?", "With something flat and small, like a bookmark. Copy the “Just curious” prompt, give it to an agent with your image and read the answer. Nothing gets built until you say so."),
        ]),
        ("Safety and honesty", [
            ("Is 3D printing safe at home?", "With care. The nozzle and bed get hot; keep fingers away while printing, and keep the printer away from children and pets. Print in a ventilated room. Printed PLA is not food-safe, and a TPU phone case has not been tested as drop protection. The <a href=\"https://wiki.bambulab.com/en/home\" rel=\"noopener\">Bambu Lab Wiki</a> and <a href=\"https://help.prusa3d.com/\" rel=\"noopener\">Prusa Knowledge Base</a> have safety guides."),
            ("Are the pictures on this site real?", "The photos of prints are real. Pictures tagged “AI-generated concept” were made with an image generator to explore ideas. Renders of 3D models are pictures of the real files, not photos."),
            ("Why do some designs say “not printed yet”?", "Because they haven't been. A clean slicer check means the printer can make it, not that it will come out well. Each design says exactly how far it got."),
            ("Can I sell prints of these designs?", "Not the fan art: the characters belong to their rights holders. The code is MIT, so a version with your own designs is yours."),
            ("Can I download the phone cases?", "Yes. The IH1 case is our own design, made from Apple's published phone dimensions, and free under CC BY 4.0. Print the frame first to check the fit; nothing has been printed yet. The older V1–V6 cases were built on another designer's model, so those files stay private."),
            ("Why isn't the phone case as deep as the concept picture?", "Apple's drawing allows at most 2.1 mm of case on the back so MagSafe and wireless charging work. The concept looks several millimetres deep; ours fits its relief into 1.2 mm and relies on sharp edges and creases to catch the light."),
        ]),
        ("Printing questions", [
            ("What is a slicer?", "The program that cuts a 3D model into thin layers and tells the printer where to move. Bambu Studio and PrusaSlicer are free slicers."),
            ("Why print a test first?", "Because the first print of anything teaches you something: a fit that is too tight, lines that merge, colours that bleed. A small test costs minutes instead of hours."),
            ("How do two colours work with one nozzle?", "The printer prints the first layers in one colour, pauses, swaps the filament, purges the old colour into a small waste tower, then carries on with the second colour."),
        ]),
    ]
    out = ""
    for title, items in q:
        out += f'<h3 style="margin-top:22px">{E(title)}</h3>' + "".join(f'<details><summary>{E(a)}</summary><div class="a"><p>{b}</p></div></details>' for a, b in items)
    return f'<div class="faq">{out}</div><p class="small muted" style="margin-top:14px">Technical questions about specific files are on each project page.</p>'


def resources_page(r):
    out = ""
    for g in r["groups"]:
        out += f'<h2 style="margin-top:28px">{E(g["title"])}</h2><ul class="res">' + "".join(
            f'<li><a href="{E(i["url"])}" rel="noopener">{E(i["name"])}</a> <span class="muted small">· {E(i["by"])}</span><span class="tag tag-paper">{E(i["cost"])}</span><p>{E(i["why"])}</p></li>' for i in g["items"]) + "</ul>"
    return page_hero("Keep learning", "Resources",
                     "Official and free places to learn more about AI agents and 3D printing. No affiliate links, no paid promotions.") + \
        f'<section class="block"><div class="wrap">{out}<p class="small muted" style="margin-top:24px">Links last checked {E(r["checked"])}. Some AI tools like Codex need paid plans to use; the docs and courses listed are free.</p></div></section>'


def not_found():
    return page_hero("404", "That page isn't here", 'It may have moved. Try the <a href="index.html">home page</a> or the <a href="projects.html">projects</a>.')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="")
    ap.add_argument("--out", default=str(ROOT))
    ap.add_argument("--data", default=str(ROOT / "data"), help="folder with the JSON data files (dist/data when publishing)")
    a = ap.parse_args()
    global DATA
    DATA = Path(a.data)
    out = Path(a.out)
    leg = legacy_sections()
    cat, phone, bm, prints, res = load("catalog.json"), load("phone-cases.json"), load("bookmarks.json"), load("prints.json"), load("resources.json")
    anime = load("anime-plaques.json")
    pages = {
        "index.html": ("Home", "Learn to create things with your own AI agent, like Claude or Codex. A one-off beginner's guide that uses 3D printing as the example: no coding or CAD needed, with real examples and copyable prompts.", home(prints, phone, bm, cat, anime), "",
                       f'<link rel="preload" as="image" href="{E(sized(best_print(prints)["photos"][0], 800))}">'),
        "learn.html": ("Learn", "How a picture becomes a 3D print, in plain words, with real examples of what went wrong and answers to beginner questions.", learn(leg), ""),
        "make.html": ("Make your own", "Copyable prompts for your own AI agent, and how to get a first print without owning a printer.", make(leg), ""),
        "projects.html": ("Projects", "Examples of things made with an AI agent, to learn from: sculptures, a lamp, a plaque and bookmarks, all printed, with real photos first.", projects(cat, phone, bm, prints, anime), ""),
        "plaques.html": ("Shelf plaques", "25 two-colour shelf plaque concepts (fan art) with a 3D viewer, proof badges and downloads.", plaques(leg),
                         script_tag("js/app.js")),
        "phone-cases.html": ("Phone cases", "Our own TPU phone case with sculpted backs: free files, a 3D viewer with official Bambu colours, and an honest concept-vs-print comparison.", phone_page(phone), script_tag("js/phone.js")),
        "bookmarks.html": ("Bookmarks", "Printed two-colour Bleach fan-art bookmarks with the published files in 3D.", bookmarks_page(bm, prints),
                           script_tag("js/bookmarks.js")),
        "anime-plaques.html": ("Shenron plaque", "An engraved fan-art plaque printed in four colours on a one-nozzle printer, with the file in 3D.", anime_page(anime, prints), script_tag("js/anime.js")),
        "sculptures.html": ("Sculptures and lamps", "Real prints with free files: a glowing Pantheon lamp cover, a Roman set, a koi and a dragon, with what went right and wrong.", sculptures_page(load("sculptures.json")), ""),
        "resources.html": ("Resources", "Official and free resources for learning about AI agents and 3D printing.", resources_page(res), ""),
        "404.html": ("Not found", "Page not found.", not_found(), ""),
    }
    pages = {k: v for k, v in pages.items() if k not in UNLISTED}
    for path in UNLISTED:
        (out / path).unlink(missing_ok=True)   # a stale copy from an earlier build must not ship
    for path, (title, desc, body, scripts, *extra) in pages.items():
        body = unlink(body)
        (out / path).write_text(layout(path, title, desc, body, a.base_url, scripts, head_extra=extra[0] if extra else ""))
    if a.base_url:
        (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {a.base_url}sitemap.xml\n")
        (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
                                         "".join(f"  <url><loc>{a.base_url}{'' if p == 'index.html' else p}</loc></url>\n" for p in pages if p != "404.html") + "</urlset>\n")
    print(json.dumps({"pages": list(pages), "base_url": a.base_url or None}))


if __name__ == "__main__":
    main()
