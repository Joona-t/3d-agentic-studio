# Plan — paint tool: click any piece of a print and give it one of 4 AMS colours

Status: **plan, not implementing yet.** 2026-10-29. Waits for Joona's annotations and "implement it all".
Joona: "every print to have 4 colors … all the colors of the bamboo lab filament … click on a certain asset within the
print … change that unique piece's color … if things are connected, then let's do that".

## Already there (v0.6.0)
Four AMS slots with Bambu Studio's official list (178 PLA + 7 TPU for AMS), one slot per part, up to three colour
changes at a layer height, copyable AMS setup. Missing: choosing colour **per piece** by clicking.

## Measured (2026-10-29, connected pieces after welding shared vertices)
| Print | Part | Pieces |
|---|---|---|
| Plaques (25) | recessed floor | 9–80, median 32; smallest ≈ 2 mm² |
| Plaques | body | 1 |
| Bookmarks (3) | raised artwork | 14–79 (Hollow base also 14) |
| Phone cases | frame, relief plate | 1 each |
"Connected = one piece" is what the tool selects. One-piece parts need a brush (Step 4) or height changes (exist).

## Blocker first
Uncommitted edits made after v0.6.0 (00:34 on 2026-10-29) are in `js/viewer.js`, `js/app.js`, `css/studio.css`,
`plaques.html`, `data/catalog.json`: a third orange "stars" mesh and signed 195 mm versions for all 25 plaques. Not
made by this session. The paint tool changes the same viewer, so it starts after that work is committed.

## Step 0 — confirm what Bambu Studio can read (half a day)
- Per-part filaments in a 3MF: already proven by our own files (2 parts → 2 extruders).
- Per-triangle colour painting (Bambu Studio's own "Color Painting" tool): the 3MF attribute name and format are
  [unverified]. Paint a test plate in Bambu Studio, save, read the XML, slice it with the CLI. Step 4 only if it works.

## Step 1 — the paint tool (core)
1. **Find the pieces in the browser:** weld vertices by position, union-find over triangles → a piece id per triangle.
   Works on any STL, no extra files. Measure the time on the largest mesh (Fibonacci plate, 285k triangles).
2. **Colour per piece:** a vertex-colour buffer; painting rewrites only that piece's vertices.
3. **Pick:** click or tap → raycast → triangle → piece. Hover glow on the piece under the cursor.
4. **Tools bar:** Rotate | Paint mode; four slot chips (the AMS slots) as brushes; "fill this whole part";
   undo/redo; reset to file colours; live count of pieces per slot.
5. **Keyboard:** arrow keys step through pieces (highlighted, announced "Piece 12 of 32, slot 2"), 1–4 paints.
6. **Rules shown, not hidden:** a painted piece keeps its colour; height colour changes still apply above their
   height, as on the printer.

## Step 2 — creative extras
- **Palettes from official colours:** one click fills the 4 slots (e.g. Sakura: PLA Matte Sakura Pink, Scarlet Red,
  Ivory White, Lilac Purple; Persimmon; Neon Night; Code Geass red/gold). All names from Bambu's list.
- **Surprise me:** random slot per piece (seeded, so it can be repeated).
- **Sweep:** colour pieces by position (top to bottom, centre outwards): sunset or spiral looks from 4 colours.
- **Share link:** the whole scheme lives in the URL after `#` (no server, no tracking) and in this browser only.

## Step 3 — download your colours as a printable 3MF
In the browser: pieces grouped by slot become separate parts, each on its own filament, with the project settings
of the existing Bambu file; zip written in JS. Shows the honest cost: colours on the same layer mean filament swaps
and purge waste (a one-layer plaque floor in 4 colours = up to 3 extra swaps on that layer only).
Verified by a test script that exports sample schemes and slices them with the Bambu Studio CLI.

## Step 4 — brush for one-piece parts (only if Step 0 works)
Paint faces on the plaque body, case plate or frame with a round brush, saved as Bambu colour painting in the 3MF.

## Acceptance
- Clicking the centre of every piece of 3 test models selects the right piece (automated, 100 %).
- Piece finding on the 285k-triangle plate under 1 s on this Mac, measured; painting a piece without a visible
  stall.
- Exported 3MFs for 3 designs with 4 colours open and slice clean in the Bambu Studio CLI, 4 filaments listed.
- Keyboard-only painting works; tap painting works at 375 px; no horizontal scroll.
- Frontier reference: Bambu Studio's per-object filament and Color Painting tools — compared side by side on one
  plaque before calling it done.

---

# Plan — make the printed designs match their concepts (before publishing)

Status: **implemented up to the gates only Joona can pass** (2026-10-28, "Implement it all"). Done: IH1 shell, relief pipeline, two-part frame + plates for three designs, coupons, scores with controls, site. Open: Joona's ratings (≥ 4/5), printed coupon/frame photos, Scarab (fails its control), anime designs on IH1. Not published.


## Amendment 2026-10-28 (Joona: "no dont use sakkez games we make everything in house so we share")
- **No Sakkez Games geometry anywhere.** The case shell is designed in-house from Apple's published iPhone 14 Pro Max
  dimensions; the old shell file is never opened by the new pipeline. Result: case files we can share.
- What carries over from V1–V6 is knowledge, not geometry: V1 printed too tight; open buttons, open bottom and
  rounded lower bumpers were the useful changes. These become parameters of the new shell.
- The site stops showing meshes or renders built on the old shell; the V1–V6 history stays as text.
- Step 1 gains a **fit-test frame**: the bare in-house shell perimeter (about 1 h, ~15 g TPU) to print before any
  decorated case.

## Goal and acceptance
A printed design should read as *the concept*, not as a line drawing of it. Concrete criteria for the pilot
(Fibonacci Blossom):
1. Side by side with the concept, Joona rates the rendered new mesh **≥ 4/5** (his eye decides; the metric only helps).
2. A perceptual score (DreamSim, MIT, or LPIPS, BSD-2, run locally) between the concept and the new mesh rendered with
   matched camera and light beats the old engraved V6 mesh **and** beats a mismatched-concept control for all three
   selected cases. If the metric fails its control, it is dropped, as the edge score was.
3. A 40 × 40 mm coupon of the petal centre prints without supports on the A1 in TPU, and its photo goes into
   `data/prints.json` before any full case is printed.

## Step 1 — decide how a sculpted back can be printed (coupons, ~1 h of printing)
The concept's petals are raised relief; the current case prints back-down, which is why relief became grooves.
Print two 40 × 40 mm coupons of the same petal centre and compare:
- **A. Relief skin (recommended):** the sculpted relief is a separate thin TPU panel printed relief-up with its flat
  back on the bed, so no supports and a clean top surface like the concept; then bonded into a shallow pocket on a
  flat-backed case. Adds about 2–3 mm. Open question: a bond that holds on TPU [unverified, needs a test].
- **B. Sunken sculpted relief:** the same shapes carved into the back with smooth depth up to ~1.6 mm, printed
  back-down in one piece. No assembly, but the carved slopes print as overhangs over the bed side; surface quality
  unknown.
Decision after Joona looks at both coupons.

## Step 2 — build accurate geometry from the concept (pilot: Fibonacci Blossom)
1. **Rectify:** crop the case back out of the concept image and map it to the real case-back outline (camera bump as
   the anchor).
2. **Layers:** split the design into petals with SAM 2 (Apache-2.0), checked and corrected by eye; petal order (which
   lies on top) from Depth Anything V2 Small (Apache-2.0) plus manual fixes.
3. **Height:** per-petal smooth dome profiles guided by the depth map, then gradient-domain compression to the
   printable depth (Weyrich 2007) so detail survives in 2–3 mm. Minimum feature 0.8 mm, minimum gap 0.6 mm for a
   0.4 mm nozzle.
4. **Mesh:** height field → watertight solid (manifold3d), joined to the case as skin (A) or carved (B); existing fit
   cavity, buttons and camera opening untouched.
5. **Check:** watertight, Bambu CLI slice clean, Blender render matched to the concept's camera and light, side-by-
   side page for Joona with the concept, old V6 and new mesh, plus the perceptual score.

## Step 3 — scale up
- The other two selected cases (Neon Labyrinth, Cyber Scarab), then the ten anime cases with the same pipeline.
- Shelf plaques: the plaque concept sheets are renders of the stencils, so their gap is smaller. Add a 1–5 rating per
  plaque to the compare panel; only stencils Joona rates ≤ 3 get redrawn.
- Bookmarks: already printed and published; no change unless Joona wants one.

## Step 4 — site, then publish
- Each design shows concept, printable version and print photo side by side, with Joona's rating and the metric.
- The Learn page gains the real lesson: why the first cases became grooves, and how the coupons settled it.
- Then the publishing steps in Appendix A, after Joona's go-ahead.

## Needs Joona's OK
1. Install `transformers` and download Depth Anything V2 Small (~100 MB, Apache-2.0) and SAM 2 (Apache-2.0) on this Mac.
2. Print two TPU coupons (A and B, about 5 g and 30–40 min each).
3. ~~Optional original fit shell~~ now part of this plan (amendment above).

## Not doing
Paid image-to-3D services; non-commercial models (Depth Anything V2 Base/Large); claiming the new design matches the
concept without Joona's rating and a printed coupon.

---

## Earlier plan (site rework, implemented as v0.4.0)

# Plan — beginner's 3D art guide with a project showcase and a prints gallery

Status: **implemented, publish-ready, not published.** 2026-10-28: Joona: "finish the site get it ready for publication do research for things i may have overlooked then implement it all". Open questions 2–4 had no answer; the stated defaults were used (anime concepts and Harribel included, fan-art downloads kept for personal use, resources as listed). Overlooked-item research: research.md.
The earlier publishing plan is kept below as Appendix A; publishing still waits for the test prints.
Findings behind this plan: research.md.

## 1. Name — decided

**3D Agentic Studio** (Joona, 2026-10-28). Replaces "C.C. Shelf Art Studio" in the title, header, OpenGraph tags and
README. Local folder and repo become `3d-agentic-studio` (local only, nothing breaks); a future public repo would be
`Joona-t/3d-agentic-studio`.

## 2. New shape: guide first, work second

Multi-page static site, same look and tech (vanilla JS, vendored three.js, no build service):

| Page | Purpose |
|---|---|
| **Home** | "Turn a picture into something you can hold." One line on what 3D printing is, three example objects (plaque, phone case, bookmark) with real photos where they exist, two buttons: Learn the basics / See what I've printed. |
| **Learn** | The plain-language How it works, generalised: picture → printable drawing → 3D shape → slicer → print → test. Glossary. A short "what can go wrong" with real examples from these projects (phone case too tight, plaque vs prime tower, fine lines merging). |
| **Make your own** | Agent prompts (existing four, made project-neutral: plaque, case, bookmark), the four-step path, where to print without owning a printer. |
| **Projects** | One page per project, each with its gallery, the 3D viewer, evidence badges and downloads. |
| **My prints** | Photo gallery of real printed objects, fed by `data/prints.json`. Joona adds a photo and a line; the page updates. |
| **FAQ** | Beginner questions first, technical ones after. |
| **Resources** | Official and free places to learn more about agents and 3D printing (section 3b). Linked from Learn, Make your own and the footer. |

## 3. Projects to showcase (Joona confirms)

- **Phone cases** — the 20 original concepts (Joona's own designs, no licensing question), the 3 selected printable
  cases in the viewer (STLs exist), and the honest story: V1 printed too tight, V2–V6 are fit trials. This is the best
  teaching example of "test, learn, revise". The 10 anime-character phone concepts: show or leave out? (fan art)
- **Bleach bookmarks** — Ichigo, Hollow, Byakuya with the 4 real print photos and a link to the live MakerWorld page
  for downloads (already public there) instead of re-hosting the files.
- **C.C. shelf plaques** — trimmed to a curated set: gallery of all 25 as images, viewer and downloads kept, but no
  longer the whole site.
- **Harribel stands** (not mentioned, but 6 real photos exist) — include in My prints? Joona decides.

## 3b. Resources page (Joona, 2026-10-28: "add official resources ... links and resources for Claude Code and OpenAI and some free resources that are credible on how to get started")

Grouped by "where to start", each link with one plain sentence on who it is for and whether it is free. Official
sources first. Every link below returned HTTP 200 on 2026-10-28 (checked with curl; titles read where a redirect
happened). The build re-checks all links and fails on a dead one.

**Start here: what agents are and how to talk to them**
- Anthropic, *Building effective AI agents* — https://www.anthropic.com/research/building-effective-agents (free article)
- OpenAI, *A practical guide to building agents* — https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf (free PDF)
- Claude prompt engineering guide — https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/overview (free)
- OpenAI prompt engineering guide — https://developers.openai.com/api/docs/guides/prompt-engineering (free)

**Official coding agents**
- Claude Code docs — https://code.claude.com/docs/en/overview (needs a Claude plan to use; docs free)
- OpenAI Codex docs — https://developers.openai.com/codex (needs a ChatGPT plan to use; docs free; scripted
  requests redirect to learn.chatgpt.com, recheck in a browser before publishing) [unverified in browser]
- Gemini CLI (Google, open source, free tier) — https://github.com/google-gemini/gemini-cli

**Free courses**
- Claude Academy — https://academy.claude.com/ (formerly anthropic.com/learn; free)
- Anthropic Courses — https://anthropic.skilljar.com/ (free, includes Claude Code courses)
- OpenAI Academy — https://academy.openai.com/ (free)
- Hugging Face AI Agents Course — https://huggingface.co/learn/agents-course (free, certificate)
- DeepLearning.AI short courses — https://www.deeplearning.ai/courses (many free)
- Andrej Karpathy, *Neural Networks: Zero to Hero* — https://karpathy.ai/zero-to-hero.html (free, for the curious who
  want to know how the models work underneath)

**3D printing basics**
- Bambu Lab Wiki — https://wiki.bambulab.com/en/home (official, free)
- Prusa Knowledge Base — https://help.prusa3d.com/ (free, printer-neutral basics)
- MakerWorld — https://makerworld.com/ (free models; blocks scripted checks, opened fine in a browser 2026-09-30)

Rules for the page: no affiliate links, no paid-course promotion, a "last checked" date on the page, and a line that
paid plans are needed to *use* Claude Code or Codex (the guide must not imply they are free).

## 4. Fan art and ownership

- Site-wide line: "Fan art of characters I don't own, made for fun. Not official, not for sale." On every fan-art
  project page and print, a small "fan art" tag; Joona's original designs get a "my design" tag.
- Downloads of fan art: keep as personal, non-commercial (current ARTWORK-LICENSE.md), or link out to MakerWorld only
  where a listing exists. Joona decides.

## 5. Data model

- `data/projects/<id>.json` built per project by small adapters in `scripts/` (one per project, each reading that
  project's own files; the plaque builder becomes one of them). Shared shape: items, versions, files, evidence stages.
- Shared badge stages stay: idea → printable drawing → 3D shape → slicer check → physical print. Each adapter only
  fills a stage when a file proves it.
- `data/prints.json` gains `project`, `title`, `photos[]`, `fan_art` and stays the single source for physical-print
  badges and the My prints page. Seed it with the real prints found on disk: the Bleach trio (4 photos), phone case
  V1 (printed, too tight, no photo on disk), Harribel if wanted.
- Media: copy and resize only what the site shows (about 30–60 MB total); originals stay where they are.

## 6. Steps (after "implement it all")

1. Rename folder/repo and site title; restructure into pages; shared header/nav/footer.
2. Project adapters: plaques (existing), phone cases, bookmarks; generalise catalog and viewer (any STL, per-project
   colours: TPU neon green, red/yellow PLA).
3. My prints page + extended `prints.json`, seeded with the verified prints and their photos.
4. Learn / Make your own / FAQ rewritten project-neutral, with the real "what went wrong" examples; Resources page
   with a link checker in the build.
5. Verify: every page at 375 px and desktop, no failed or external requests, viewer on one model per project,
   contrast check, prints gallery with a temporary entry then removed. Commit locally. Nothing published.

## 7. Acceptance criteria

- A first-time visitor can tell from the home page, without scrolling past it, what the site teaches and where to start.
- Every project page states for each item which stages are proven, from files only.
- Adding a print is: drop a photo in `media/prints/`, add one JSON entry, run one command.
- No page claims a print, fit or result that is not in a file or in prints.json.

## Questions for Joona

1. ~~Name~~ decided: 3D Agentic Studio.
2. Include the 10 anime-character phone concepts and the Harribel stands?
3. Fan-art downloads: keep on the site, or link to MakerWorld only?
4. Resources list: anything to add or drop?

---

## Appendix A — publishing plan (unchanged, still on hold)

The build pipeline in `scripts/build_site.py` (gzipped meshes, release staging, gates) carries over to the new site.
Publishing waits for the test prints and Joona's explicit go-ahead.

---

# Plan — faster, lighter, guide-first (2026-10-30)

From the research of the same date. **Implemented 2026-10-31 (v0.8.0)** on Joona's "Implement it all" with the
recommendations: Step 0 option A (repo moved to `~/Projects`), nav 7 → 5, colour studio removed from the site
(`tools/paint/`), viewer meshes for the signed versions only. Numbers in `BUGS_AND_ITERATIONS.md`. One deviation: the
viewer meshes are a compact indexed format (LSM1), not gzipped STL, because decimated STL still gzipped at
~17 B/triangle; LSM1 is ~6 B/triangle.

## Goal and acceptance (numbers, checked by the gate in Step 1)

- Guide pages (home, learn, make, faq, resources): ≤ 150 KB and ≤ 8 requests on first visit; home ≤ 250 KB.
- Project pages (plaques, phone-cases, bookmarks): ≤ 600 KB and ≤ 15 requests before any click; **no three.js and no
  mesh loads until the visitor opens the 3D view**.
- Lighthouse (mobile, simulated 4G) on `dist/`: Performance ≥ 95 on guide pages, ≥ 90 on project pages; LCP ≤ 2.0 s;
  CLS < 0.05; Accessibility ≥ 95. Before/after table goes in `BUGS_AND_ITERATIONS.md`.
- `dist/` ≤ 60 MB, site gate back to 100 MB; largest file ≤ 10 MB (print files live in GitHub Releases, as designed).
- Local: cold load of any page ≤ 300 ms, zero `dataless` files under the repo (checked by the gate).

## Step 0 — where the repo lives (the slowness Joona sees) — decision for Joona

- **Option A (recommended):** working repos move out of iCloud, e.g. `~/Projects/3d-agentic-studio` with
  `cc-bookshelf-art` and `forge-print-archive` beside it (the two symlinks keep working). Git is the sync; iCloud keeps
  finished photos, exports and the concept batches. Rebuild `launch.json` entries, README path, memory note.
- **Option B:** stay in iCloud, run `brctl download` on the folder and turn off "Optimize Mac Storage". Eviction comes
  back whenever the disk is tight (2.7 GB free was logged on 2026-10-25), so this is a patch, not a fix.
- Either way: `.venv`, `models-cache`, `dist`, `cases/*/build`, `anime-art` never sit inside an iCloud folder.

## Step 1 — the gate first (tests that can fail)

1. `scripts/budget.py`: parses every page in `dist/`, sums what loads on arrival (html, css, fonts, scripts, images
   not marked lazy, plus anything the page's JS fetches at boot, read from the catalog), prints a table and exits 1
   over budget. Includes a **self-test with a known-bad fixture** (a page that includes three.js at load must fail;
   ledger E3).
2. `scripts/perf.sh`: serves `dist/` on 8779 and runs `npx lighthouse` with a `budget.json` (LH's own budgets) for
   the six pages, mobile preset, writes `perf/<date>.json` and a markdown table. Fails under the scores above.
3. `scripts/check.sh` runs in order: build_catalog → build_pages → build_site --check-links → budget.py → perf.sh →
   `audit-contrast.py` → `node test/paint.test.mjs` if the paint tool survives Step 4. One command before every commit;
   `build_site.py` refuses to write `dist/` over budget.
4. `budget.py` also fails if any file under the repo carries the `dataless` flag (catches Step 0 regressing).

## Step 2 — stop loading what nobody asked for (no product decision needed)

- Viewers open on a click: each project page shows a real photo or a rendered poster with an "Open in 3D" button;
  only then does the page import `viewer.js`, three.js and the meshes. No auto-open of version 1.
- three.js: one bundled module (`three.module` + `STLLoader` + `OrbitControls`, minified) ≈ 0.4 MB raw instead of
  2.0 MB across three files; still vendored, still no CDN.
- Images: thumbnails and concept crops to WebP at 640 px (~35 KB each, JPEG fallback kept by `make_media.py`); hero
  to 800 px WebP ≤ 60 KB with `srcset`; `og.png` to a 100 KB JPEG. Fonts preloaded.
- `catalog.json` split: a 15 KB summary for the gallery, per-version detail fetched when a version opens.
- Expected after Step 2 (sum of the parts measured today): plaques 5.8 MB → ~0.5 MB, phone-cases 7.5 → ~0.4,
  bookmarks 2.8 → ~0.3, home 0.58 → ~0.15. Verified by the gate, not by this estimate.

## Step 3 — cut bloat from the repo and the build

- The seven one-off pages and their `js/` twins, `anime-art/` (299 MB) and `PRINT-DESIGN-RULES.md` move to
  `forge-print-archive/lab/` (or wherever Joona keeps experiments); they were never part of the site.
- `models-cache/` (99 MB) moves to `~/.cache/`; `fidelity.py` reads it from there.
- Viewer meshes: ship one recommended version per design (25 designs × 2 meshes) and decimate viewer copies to ≤ 200k
  triangles; print-resolution files stay in Releases. Estimate 125 MB → ≤ 30 MB; the gate holds the number.

## Step 4 — guide-first UX — decisions for Joona

- **Nav 7 → 5:** Home · Learn · Make your own · Projects · Resources. FAQ folds into Learn; "My prints" folds into
  Projects as a "Real prints" strip at the top.
- **Home:** one primary button, "Start: make your own" → make.html; the three projects as inspiration cards with a real
  photo each; "Honest by design" stays.
- **Learn:** the six steps first, then "What went wrong" (the honest part), then the proof stages; the ten-term glossary
  becomes a collapsed section at the end. Target ≤ 900 words above the glossary.
- **Make your own:** the copyable prompts move to the top, with "Where to print" and "Using other people's art" after.
- **Project pages become stories:** concept → print photo → what we learned → "Open in 3D" → downloads. Same template
  for all three.
- **Colour studio and 3MF export:** (a) keep behind an "Advanced: paint and export" disclosure that lazy-loads, or
  (b) remove from the site and keep the code under `tools/` for Joona's own prints. **Recommend (b):** it is 40% of
  the site's JS, needs Bambu templates and Bambu-Studio-backed tests, and serves re-printing our files, not making your
  own. The research and the ITER entries stay as the record.

## Step 5 — verify and record

`scripts/check.sh` green; Lighthouse before/after table and the budget table in `BUGS_AND_ITERATIONS.md`; `ls-check`,
contrast audit, link check; a manual pass at 360 px on every page; version bump to 0.8.0; commit and push.

## Not doing

- No framework, no bundler beyond one concatenation step, no CDN, no analytics.
- No load test against GitHub Pages: it is a static CDN, so capacity is bytes per visit; the budget is the capacity
  test.
- No change to what the site claims about prints (the five proof stages stay as data; only their placement moves).

## Needs Joona's OK

1. Step 0: Option A (move out of iCloud) or B.
2. Step 4: nav 7 → 5 and the FAQ / My prints merges.
3. Step 4: colour studio (a) hidden behind a disclosure or (b) removed from the site.
4. Step 3: shipping one version per design in the viewer (downloads keep all 52).

## Effort

Step 0 half an hour; Step 1 one session; Steps 2–3 one session; Step 4 one to two sessions depending on 3 and 4 above;
Step 5 half a session. Steps 1–3 are independent of the Step 4 decisions and can start on "implement it all".
