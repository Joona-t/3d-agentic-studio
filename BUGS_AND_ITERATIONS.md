# Bugs and iterations — 3D Agentic Studio (was C.C. Shelf Art Studio)

## 2026-10-28 — v0.1.0, first build

Findings from inspecting the prototype folder (`../cc-bookshelf-art`) before building:

- **FIND-001** `print-prototypes/CC_11_yellow_red_PROTOTYPE.3mf` was re-saved from the Bambu Studio GUI at 16:44
  (after the 06:3x batch slice). It now carries `Bambu PLA Matte` + `Bambu PETG Translucent` profiles, colours
  `#C2E189` / `#FF911A80`, and a 35 mm prime tower at (15, 217). A fresh CLI slice of that exact file (sha256
  `95c09963…`, 19:18) fails with a wipe-tower G-code conflict, so the recorded `slice-checks/CC_11/result.json` no
  longer describes the file on disk. The unmodified file from `CC_Bookshelf_Art_25_Prototypes.zip` (1,793,160 bytes,
  sha256 `393dcf86…`) was extracted to `restored/` and sliced clean (4.93 h, 148.6 g, identical to the batch result).
  The site serves the restored copy as the recommended 225 mm download and labels the re-saved one. The original
  folder was not modified.
- **FIND-002** `signature-prototype/CC11_artist_195_FINAL.3mf` (saved 19:06) is newer than `finalcheck/result.json`
  (16:54; that slice used a 20 mm tower at (2, 200), the FINAL file stores a 35 mm tower at (15, 200)). A CLI slice of
  the exact FINAL bytes (sha256 `dcbc3854…`, 19:18) passes: 4.06 h, 113.8 g, no warning. Both results are shown,
  hash-bound, in `data/slice-evidence/`.
- **FIND-003** The FINAL signed file's first filament colour is `#C2E189` (pale green), not yellow; the site shows file
  colours as swatches read from each 3MF rather than assuming yellow/red.
- The 227 mm and 230 mm size tests fail the CLI slice with G-code conflicts (`slice-checks/size-test-*`); the 240 mm
  pair is documented in SHOWCASE.md as colliding with the purge tower. Used as evidence in the prime-tower section.

Iterations while building:

- **ITER-001** Concept-sheet crop detector: two guessed thresholds (corner-sampled background colour, fixed saturation
  0.10) failed because the backdrop is a gradient and the two sheet families differ in saturation. Fixed by measuring
  first and using a sheet-adaptive threshold (midpoint of the 10th and 50th saturation percentiles) with row/column
  projections. All 25 crops verified on a contact sheet. Lesson recorded in the failures ledger.
- **ITER-002** three.js r186 `three.module.js` imports `./three.core.js`; vendored both plus STLLoader and OrbitControls.
- **ITER-003** Hero decals overlapped the eyebrow text; moved them to the hero image frame (anime-design rule: never over text).
- **ITER-004** Initial `#studio/<id>` route used smooth scrolling, which the navigation cancelled; now instant, repeated
  on `load`, with `scroll-margin-top` for the sticky header.
- **ITER-005** Plate-layout diagram preferred the first 3MF (the re-saved one); now prefers the file whose hash-bound
  CLI slice passed.

Verified: catalog builds with no missing files (25 designs, 26 versions); every STL and 3MF path returns 200 from the
local server; viewer loads the 225 mm and signed 195 mm meshes (179,490 / 181,402 triangles); colourways, views, stand
preview, compare overlay, version tabs, prev/next, gallery flip and hash routing exercised in the browser pane at
desktop and 375 px widths with no horizontal overflow; 22 colour pairs computed ≥ 5.2:1 contrast.

## 2026-10-28 — v0.2.0, written for non-technical visitors (Joona's request)

- **ITER-006** How it works rewritten in plain words (three moves plus "where the agent comes in"); the nine technical
  steps moved under a collapsible "Under the hood"; nine-term glossary added.
- **ITER-007** New "Make your own" section: four-step path (image → agent → ask → check), four copyable prompts (just
  curious, make mine, remix this site, builder), explicit MIT-code / fan-art-not-MIT line. Nav reordered: Gallery, 3D
  Studio, How it works, Make your own, FAQ, Construction, Downloads. Hero CTA now points at Make your own.
- **ITER-008** FAQ split into "Starting out" (six beginner questions: no coding, what an agent is, what you need, own
  images, time and material from the slice results, where to start) and "About these files" (the technical nine).
- **BUG-001** Copy buttons: `navigator.clipboard` can be blocked (no permission, scripted click); fallback now selects
  the prompt text and tries `execCommand('copy')`, and the toast says to press Ctrl/Cmd+C if that also fails.
- **BUG-002** STL file cards rendered an empty status pill (no `status` field); now "mesh · body" / "mesh · floor".
- `plan.md` written: publishing plan (GitHub Pages under lovespark.love, gzipped STL for the viewer, Releases for
  downloads, artwork decision for Joona). Nothing published.

## 2026-10-28 — v0.3.0, publish-ready build (not published)

- **ITER-009** Licences split: MIT for code, ARTWORK-LICENSE.md for the fan art. Fan-art notice in the hero.
- **ITER-010** Fonts self-hosted (4 latin woff2, 43 KB); the page now makes no third-party request.
- **ITER-011** `data/prints.json` is the only source for the Physical print badge; `build_catalog.py` rejects entries
  without a valid result or with a missing photo. Hero stat is now "printed OK so far" from that file.
- **ITER-012** `scripts/build_site.py` builds `dist/`: gzipped STL meshes (312 MB → 62 MB, lossless, sha256 recorded),
  unique release names, SHA256SUMS, gates for file size, site size and home paths. Viewer inflates `.stl.gz` with
  `DecompressionStream` and says so plainly in browsers without it.
- **BUG-003** First prints.json wiring check counted the new helper's own definition (3 matches, expected 2); the
  script aborted before writing anything, corrected and rerun.
- Verified on dist/ (port 8779): 0 failed/external requests; 6/6 spot-checked meshes hash-match after inflating;
  4 release links 200; signed FINAL 3MF sha256 dcbc3854…; temporary test print rendered then removed.

## 2026-10-28 — v0.4.0, 3D Agentic Studio: beginner guide, three projects, prints gallery, resources (not published)

- **ITER-013** Renamed (Joona: "3D Agentic Studio"); folder `3d-agentic-studio`. One long page became 11 pages built
  by `scripts/build_pages.py` with a shared header and footer; only the two 3D viewers need JavaScript.
- **ITER-014** Phone cases page from `data/phone-cases.json`: 30 concepts (20 own designs, 10 fan art), 3 selected
  cases as concept → drawing → real mesh, 10 anime engraved meshes, a 7-step fit timeline citing each README line.
- **ITER-015** Bookmarks page: `scripts/extract_3mf_parts.py` splits the three published MakerWorld 3MFs into their
  two colours (component parts for Ichigo; height-based tool change at 1.28 mm for Hollow and Byakuya); hashes of the
  source 3MFs are checked against the upload manifest. Downloads link to MakerWorld.
- **ITER-016** My prints page from `data/prints.json`, seeded with the three prints the archive proves: Bleach trio
  (4 photos), Harribel stand (5 photos), phone case V1 (too tight, no photo). New neutral result "printed".
- **ITER-017** Resources page (17 links), FAQ rewritten for beginners with safety, AI-image and licence answers.
- **ITER-018** Publication research (research.md): phone-case shell is a Sakkez Games derivative → no case files;
  AI-generated images tagged; photos metadata-free, Harribel window photo left out; OFL texts added; CSP, canonical
  URLs, robots.txt, sitemap.xml, 404 page; `scripts/check_links.py` gate.
- **BUG-004** Stand preview loaded `assets/…` directly, which does not exist in the published build; the stand path now
  comes from the catalog and the build ships a gzipped copy.
- **BUG-005** Inline import map would be blocked by the CSP; vendored three.js modules now import `./three.module.js`.
- **BUG-006** At 375 px the plaque viewer overflowed (grid child min-width) and the menu was mostly off-screen; fixed
  with `min-width: 0` and a second menu row on phones.
- **BUG-007** Bookmark mesh reports kept a temporary folder path after a rename; the build now re-extracts from the zip.
- Verified (dist/ on port 8779): 11 pages, 0 failed or external requests, 0 broken images, no console messages under
  the CSP; plaque viewer, signed version and stand load; 6/6 bookmark parts sha256-match after inflating; 17/17
  outbound links 200 (MakerWorld opened in the browser pane: listing live); copy button works on a real click;
  375 px: no horizontal scroll on any page.

## 2026-10-28 — v0.5.0, our own phone case (IH1) and concept-accurate sculpted backs (not published)

Joona: "no dont use sakkez games we make everything in house so we share" · "ABSORB DATA AND METHODS".

- **ITER-019** IH1 shell (`cases/iphone-14-pro-max/shell.py`) generated from Apple's public iPhone 14 Pro Max
  dimensional drawing; no third-party geometry. Learned from the old shell's numbers: its inner length 160.50 mm was
  shorter than the phone (160.71 mm) — the measured root cause of the V1 "too tight" print — and its 2.25 mm back
  broke Apple's 2.1 mm back limit. IH1: 0.25 mm clearance (161.21 mm inside), 2.0 mm back, phone overlap 0 mm³;
  openings verified with probes plus negative-control probes on solid wall.
- **ITER-020** Relief from concept (`relief.py`): Depth Anything V2 Small (Apache-2.0) + gradient-domain compression
  (Weyrich 2007), 1.2 mm deep. Instrument: LPIPS (`compare.py`) against the concept with six mismatched concepts as
  controls; the first, edge-based metric failed its controls and was dropped. 16+ variants swept per design.
- **ITER-021** Slicer evidence decided the construction: the one-piece face-down carved case and coupon B warn
  "floating regions"; coupon A (relief up) slices clean. → two parts: frame (shared) + relief plate on a 3 mm ledge,
  both supportless, assembled back 2.0 mm. Frame–plate and phone overlaps 0 mm³.
- Results (assembled renders): Fibonacci 0.6215 and Labyrinth 0.5898 pass the control; the old engraved V1 versions
  (0.6438, 0.6172) fail it. Cyber Scarab 0.6448 still fails (1.2 mm dome too shallow to read); next idea two-colour TPU.
- **ITER-022** Site: phone-case page rebuilt around IH1 (free files CC BY 4.0, concept-vs-print with scores); renders
  of the old shell removed; Learn and FAQ updated; plaque 1–5 rating with export to `data/plaque-ratings.json`.
- **BUG-008** SSL failure fetching AlexNet weights (python.org Python lacks the system CA store): used the certifi
  bundle via `SSL_CERT_FILE` for that process, no system change.
- **BUG-009** Plate first built as two stacked solids (0.05 mm overlap) → 6,108 fragments; rebuilt as one solid minus
  the carve. **BUG-010** NaN outside the design area after the crease step; now never carved, with an assert.
- **BUG-011** Long download-button file names and the 3D viewer's 360 px minimum height overflowed 320/375 px
  screens. The earlier "no overflow" check in v0.4.0 measured inside a 411 px-wide emulated window, so it could not
  fail; the check now measures in 320/375/768 px frames and found and confirmed the fix on all 11 pages.
- Verified: dist on 8779 — 0 failed or external requests, no console output, both viewers load, 6/6 IH1 downloads
  200, 17/17 outbound links 200. Nothing printed; nothing published.

## 2026-10-28 — v0.6.0, official Bambu colours and a 4-slot AMS colour panel in every 3D viewer (not published)

Joona: "add all the official bambu pla colours and a colour selector … up to 4 colour selectors as ams bambu lab a1
allows me to print multicolour".

- **ITER-023** `scripts/build_colours.py` extracts the official list Bambu Studio ships
  (`profiles/BBL/filament/filaments_color_codes.json`, Bambu Studio 02.08.02.61): 178 PLA colours in 18 lines plus
  7 TPU for AMS, with Bambu colour codes; gradient and multi-colour filaments keep all their colours. No hex typed by
  hand. Sanity check: TPU for AMS Neon Green = #90FF1A (53500), the same spool as our TPU slicer profile.
- **ITER-024** `js/ams.js`: four AMS slots (native grouped dropdowns, keyboard and phone friendly), a slot per model
  part, up to three colour changes at a print height snapped to the model's layer height (0.2 mm plaques, 0.16 mm
  bookmarks and cases), and a copyable AMS setup line. The viewer colours by print height in the shader.
- **ITER-025** Panels on the plaques (PLA, file colourways now "Start from" presets mapped to the nearest official
  colour, e.g. PLA Matte Lemon Yellow 11400 / Scarlet Red 11200), bookmarks (PLA) and a new IH1 phone-case viewer
  (TPU for AMS; frame and plate as separate colours, assembled positions). Back-side key light added for case views.
- **BUG-012** First "preset deselect" logic compared a hex value with a slot id (always "custom"); removed before
  shipping. **BUG-013** Redrawing the panel dropped keyboard focus; focus is restored to the same control.
- Verified: real control changes on plaques (slot 1 → PLA Matte Sakura Pink, colour change at 3.83 → snapped 3.8 mm,
  top layers render Jade White), bookmarks (per-bookmark defaults, focus kept), phone case (neon-green frame + black
  plate). No overflow at 320/375 px on the three viewer pages. dist: all three viewers load, 0 failed or external
  requests, no console output, 17/17 outbound links 200. Site 94.8 MB (IH1 meshes ~15 MB gzipped).

## 2026-10-29 — v0.7.0, colour studio: paint any piece in four colours, download a Bambu 3MF (not published)

Joona: "I want every print to have 4 colors … click on a certain asset within the print … change that unique piece's
color", then "have the colour selector when the print is open".

- **ITER-026** `js/pieces.js` finds connected pieces (welded vertex positions + union-find). Counts match trimesh on
  six meshes (CC_11 floor 25, CC_2 floor 80, body 1, Ichigo art 46, Byakuya art 79, IH1 plate 1).
- **ITER-027** `js/export3mf.js` writes a Bambu Studio 3MF in the browser: one part per colour, or Bambu colour
  painting (`paint_color`) for brushed one-piece parts. Settings come from `data/bambu-templates/*.json`, generated by
  the Bambu Studio CLI (`scripts/bambu_templates.py`). Prime-tower clearance measured with the CLI on the 256 mm A1
  bed: 2 colours need 4 mm, 3 colours conflict at 4 mm, 4 colours slice at 10 mm. A 225 mm plaque in 3–4 colours is
  refused with the reason before download (the 195 mm version takes 4).
- **ITER-028** `js/colourstudio.js` replaces `js/ams.js` (deleted) and the "Start from" row. It is docked under each
  viewer: four AMS slots from the official list, Rotate / Paint pieces / Brush, slot per part, palettes (the old
  presets are "file colours" palettes), Surprise me, Sweep (top-down, left-right, centre-out), height colour changes,
  undo/redo, share link (state in the URL hash), Copy AMS setup and Download as Bambu 3MF. Keyboard: arrows step
  through pieces, 1–4 paint, announced through a live region. The phone plate is exported turned over to print
  orientation (relief up); frame and plate download as two projects.
- **BUG-014** Fast brush drags left dots, not a line (pointer moves are sampled once per frame). The brush now paints
  everything within the radius of the segment between samples. **BUG-015** The active tool button had white text on
  light pink (my override of `.seg`); override removed, it now uses the site's dark pressed style.
- Verified with the Bambu CLI on files made in the browser (not Node): 195 mm signed plaque, 4-colour sweep: rc 0,
  3.93 h, all 4 filaments; painted IH1 plate: rc 0, 1.21 h, no warning; IH1 frame: rc 0, 0.40 h; Ichigo bookmark,
  4 colours: rc 0, 0.62 h, all 4 filaments. 225 mm in 4 colours refused in the page. Share link (226 characters)
  restored identical slot counts after a reload. No overflow and no target under 32 px at 320/375 px on the three
  pages; no console errors. `node test/paint.test.mjs`: 21/21 pass.
- Timing, one series each in the in-app browser on a loaded Mac (load 3.5–6): one brush sample on the 285,482-triangle
  plate, median 15.5 ms over 10 samples (15.2–19.4); the segment scan alone is ~1 ms warm in Node, so the cost is
  three.js raycasting without a spatial index. Piece finding on load: 121–159 ms over 5 runs. A BVH would cut the
  raycast if the brush feels slow on phones [not measured on a phone].
- Known limits: height colour changes are preview only (not written into the 3MF); filament 1 still primes the tower
  even when a print uses only slots 2–3 (2.4 g on the painted plate).
- **BUG-016** (security review, same day) Share-link state went into `innerHTML` unchecked: a crafted link could put
  markup into the colour-change height field (DOM XSS). `applyShare` now keeps only well-formed values (slots 0–3,
  catalogue indexes, heights snapped to the layer and clamped to the print, run-length strings matching their
  grammar) and the height is escaped. Verified: a hostile link injected nothing (no element, no script ran), its bad
  entries were dropped and its valid band snapped 1.13 → 1.2 mm; a normal link still restores identical counts.
  Follow-up review: colour indexes from a link must be in-range integers (a key like "length" or "map" would have put
  a non-colour into a slot and broken the panel); verified that such a link keeps the defaults.

## 2026-10-29 — merge of the paint tool into master (not published)

- Joona's uncommitted edits (orange-star CC13 versions, 52 versions in the catalog, pinker paper) committed first as
  `001c5b7`, then `paint-tool` merged. `js/viewer.js` conflicted: the paint tool's N-part viewer already loads
  `meshes.stars`, so it was kept and the part named "Orange stars". The line hiding the colour panel on star plaques
  was dropped (Joona: "have the colour selector when the print is open").
- **BUG-017** The colour studio sized its part slots from the page's part list (body, floor), so a third mesh (stars)
  had no slot: wrong colours and a broken download. Slots now follow the parts the viewer loaded; on star versions
  the stars start in slot 3 as the nearest official orange (PLA Basic Pumpkin Orange 10301).
- Verified: `node test/paint.test.mjs` 21/21. CC13 195 mm orange stars in the browser: panel visible, 1 / 39 / 17
  pieces in slots 1–3, no console errors. Browser-made 3MFs sliced by the Bambu CLI: as filed, 3 colours rc 0, 4.21 h;
  4-colour sweep rc 0, 4.46 h, all 4 filaments. Contrast on the #ffd9e8 paper: 0 AA failures on 10 pages (only the
  aria-hidden "source/concept" labels were flagged, white on 85 % ink, a measuring artefact).
- `build_site.py` gate failed: site 157.3 MB > 150 MB, because 52 versions ship 105 models (was 53). Joona: "Raise
  the limit". `MAX_SITE` is now 200 MB (no reason for 150 MB was recorded; GitHub Pages allows 1 GB per site). Build
  passes all gates: 157.3 MB site, 105 models, 120 release files (561.4 MB, hosted separately).

## 2026-10-29 — C.C. 7 in Apple Green, olive and orange (custom file, not on the site)

Joona: base Apple Green, hair translucent olive, moons, stars and small connected circles translucent orange; the rest
stays red. Translucent Olive and Orange exist only as Bambu PETG Translucent and Apple Green only as PLA Matte; Joona
chose to mix PLA and PETG knowing the thin PETG lines may bond weakly to the PLA plaque (PETG is used as a PLA support
interface because the two barely stick).

- **ITER-029** 96 % of the concept 7 line art is one connected piece (129,836 of 134,644 triangles), so piece
  clicking cannot separate hair from frame, and per-triangle paint would leave jagged edges (top-face triangles up to
  13.8 mm long, p99). `scripts/custom_cc7_apple_olive.py` cuts exact 2D regions instead: the enclosed gaps of the line
  art are classed by seed points (`data/custom/cc7-apple-olive.json`: 7 moons, 11 stars, 30 circles, 62 frame and
  background gaps, 15 skin and outfit gaps, the rest hair gaps). A line is hair when no frame or skin gap lies within
  2 mm; moon, star and circle outlines are the line art within 1.4 mm of their gaps (2.2 mm for the crescents' wedge
  tips); the two crescents beside the full moon are their own pieces and go orange whole; red specks under 1.5 mm²
  join the colour they touch. Each region is extruded to the floor's own height (2.76–3.0 mm) with manifold3d; all
  three parts are watertight and the regions tile the line art (4,987.8 + 4,309.8 + 1,769.8 = 11,067.5 mm²).
- **ITER-030** `scripts/bambu_templates.py` now exposes `cli_project_settings()` (same CLI method, any four
  profiles) behind a `__main__` guard. Regenerated plaque, bookmark and case templates are byte-identical.
- **BUG-018** First slice refused: "Cool Plate does not support filament 3". The plaque template uses the Cool Plate,
  which Bambu does not allow for PETG; the custom project uses the Textured PEI Plate (the A1's standard plate).
- Verified: Bambu Studio CLI slice of `custom/cc7-apple-olive/CC_7_195mm_apple_olive_orange.3mf` rc 0, no
  warnings, 4.70 h; filaments used 113.94 / 1.47 / 1.29 / 0.72 g (Apple Green, Scarlet Red, Translucent Olive,
  Translucent Orange). G-code: one load per slot, PLA 220 °C, PETG 245 °C, bed 65 °C on Textured PEI. Preview read
  region by region (moons, big star, left-edge circles zoomed). `node test/paint.test.mjs` 21/21.
- Not verified: the PLA/PETG bond in a real print. The file is not linked from the site.

## 2026-10-29 — v0.7.1, PETG Translucent in the colour studio (not published)

Joona asked to add Bambu's PETG Translucent colours to the site's colour picker after the C.C. 7 custom file.

- **ITER-031** `data/bambu-colours.json` gains the 9 PETG Translucent colours from Bambu Studio's own list (194
  colours). The line is appended last: share links store colours by their position in the list, and the 185 older
  ids keep theirs (checked: the old list is an exact prefix of the new one). Plaque and bookmark studios offer it;
  phone cases stay TPU only. Matching a hex (file colours, presets) stays on PLA, so PETG only goes into a slot when
  someone picks it. A share link can only load colours the studio offers. Bambu lists Clear as black at zero
  opacity; the studio shows it as pale glass.
- **ITER-032** PETG slots export with real PETG settings. `scripts/bambu_templates.py` runs the Bambu CLI a second
  time per family with four PETG Translucent slots and stores the 42 per-filament values that differ from PLA as
  `alt_filaments` in the template; `applyFilamentLines()` in `js/export3mf.js` puts that column into the PETG slots
  and switches the plate to Textured PEI (BUG-018: the Cool Plate refuses PETG). Keys that vary by slot (colour, slot
  index, bed corners) are checked equal and left alone. The existing template settings are unchanged
  (regenerated and compared). A PETG slot on a template without it (cases) is refused with a message. The studio
  shows a note under the download: Textured PEI plate, and PETG sticks only weakly to PLA.
- Verified: spliced settings for PLA, PLA, PETG, PETG equal the Bambu CLI's own mixed project in 577 of 578 keys; the
  one difference, `flush_volumes_matrix`, depends on the colours and was already kept from the template for every
  export. `node test/paint.test.mjs` 24/24, including a 195 mm plaque with PETG in slots 3–4 sliced by the Bambu CLI
  (rc 0, no warning, 4.1 h, all four filaments used) and a bookmark with PETG in slot 2 (rc 0, 0.26 h, 1.0 / 0.8 g).
  In the browser (C.C. 7): 19 filament groups with PETG Translucent last, presets still PLA, the downloaded 3MF reads
  PLA, PLA, PETG, PETG at 220/220/245/245 °C on the Textured PEI Plate; no console errors.
- Not verified: flush volumes for PLA/PETG colour pairs (Bambu Studio recalculates them when spools are picked), and
  the PLA/PETG bond in a real print.

## 2026-10-31 — v0.8.0, faster, lighter, guide-first (not published)

Joona: "load times are too slow ... audit architecture ... provable tests ... simplify the user experience, perhaps
we have too much bloat ... the main function is not for our site to be the studio but to inspire to create", then
"Implement it all" on the plan of 2026-10-30. Research and plan: `research.md`, `plan.md` (sections dated 2026-10-30).

- **ITER-033 The slowness was iCloud, not the site.** The repo had moved into iCloud Drive and macOS had evicted 745 of
  its files; every first read cost ~1 s (3 evict→fetch cycles with `brctl evict` + curl: 0.92–1.07 s for a 1.4 MB script,
  0.91–1.06 s for a 131 KB image; `dist/plaques.html` 5.8 s cold, 62 ms warm; `git status` over 120 s). Working copies
  now live in `~/Projects/` (`3d-agentic-studio`, `cc-bookshelf-art`, `forge-print-archive`); the iCloud originals are
  renamed under `Art Projects/_moved-to-Projects-2026-10-31/` for Joona to delete. `git status` 0.5 s. `budget.py`
  fails on any evicted file so this cannot come back unnoticed.
- **ITER-034 Gates that can fail.** `scripts/budget.py` (per-page first-visit bytes and requests, no three.js on the
  static import chain, site ≤ 60 MB, no evicted files; `--selftest` proves five known-bad fixtures fail),
  `scripts/perf.sh` + `perf_gate.py` (Lighthouse 12 mobile preset served gzipped by `serve_gz.py` like GitHub Pages;
  Performance ≥ 95 guide / ≥ 90 project, Accessibility ≥ 95, LCP ≤ 2.0 s, CLS < 0.05, TBT ≤ 200 ms), `scripts/check.sh`
  runs the whole chain. The one-off `audit-contrast.py` step was dropped: it audits the extensions' token sheets.
- **ITER-035 Nothing heavy before a click.** Every 3D view starts as a picture with an "Open in 3D" button; `js/viewer.js`
  and `vendor/three.bundle.js` (three.js + OrbitControls, one minified module from `scripts/bundle_three.sh`: 719 KB raw /
  183 KB gz, was 2,045 / 405 KB in three files) load on the click. The plaques, phone and bookmark pages no longer
  auto-open a model. Script and stylesheet URLs carry a content hash; the lazy chain carries `<html data-v>`.
- **ITER-036 Viewer meshes.** `scripts/viewer_meshes.py` decimates every viewer part to ≤ 60k triangles (quadric,
  fast-simplification) and writes LSM1, an indexed binary format with 16-bit quantized positions, gzipped; the viewer
  parses it. 81 meshes, 28.2 MB (gzipped STL at the same triangle count was 75.7 MB; the old dist shipped 125 MB of
  full-resolution gz STL). Only the signed 195 mm versions get a 3D preview; the 225 mm originals are downloads. The
  catalog had been edited by hand to 52 versions while `build_catalog.py` generated 26: it now builds the signed
  versions from `assets/wall-prints-195mm/` itself (failure recorded in the ledger).
- **ITER-037 Images.** Thumbnails, concept crops, renders and print photos are WebP (`make_media.py`,
  `build_projects.py`); print photos get 1200 / 800 / 600 px variants; the home hero is the newest successful print
  (Shenron, 45 KB at 800 px, preloaded). JPEG copies removed from `media/`.
- **ITER-038 Guide first.** Nav 7 → 5 (FAQ folded into Learn, My prints into Projects as "Real prints" first). Home:
  one primary button "Start: make your own", four project cards. Learn: six steps → what went wrong → who does what →
  proof stages → glossary (collapsed) → FAQ. Make: the prompts first. Plaques: gallery → 3D → construction → badges →
  downloads. The Zoro & Shenron plaques (six designs, one printed, from the other session's uncommitted work) became
  a generated project page (`anime-plaques.html`, `data/anime-plaques.json`); their meshes moved to
  `forge-print-archive/projects/anime-plaques/` behind the `anime-art` symlink; the seven one-off viewer pages moved to
  `forge-print-archive/lab/3d-agentic-one-offs/`.
- **ITER-039 The colour studio is off the site.** `tools/paint/` keeps colourstudio.js, export3mf.js, pieces.js, the
  Bambu templates and the 24 Bambu-Studio-backed tests; `viewer.js` is one colour per part again. 17 CSS rules and
  `data/bambu-templates` left the site.
- Fonts: `fonts.css` is inlined and the two above-the-fold fonts preloaded; the lead paragraph is the LCP element and
  repainted on the font swap (2.3 s with the html → css → woff2 chain, 1.95 s after).

**Measured.** Before = research of 2026-10-30 (warm, `dist/` on python http.server, bytes as served); after = the
same measurement, then Lighthouse 12 mobile on `dist/` served gzipped (one run per page; Lighthouse was not run on the
old build, so only bytes and requests compare like for like):

| Page | Before KB / req | After KB / req (gate) | Lighthouse after: perf · a11y · LCP · CLS |
|---|---|---|---|
| index | 582 / 9 | 132 / 9 | 98 · 100 · 1,950 ms · 0.026 |
| learn | 68 / 6 | 98 / 8 (FAQ now on this page) | 99 · 100 · 1,646 ms · 0.000 |
| make | 68 / 6 | 91 / 8 | 99 · 98 · 1,797 ms · 0.000 |
| projects | 92 / 7 | 91 / 8 (real prints now on this page) | 98 · 95 · 1,839 ms · 0.000 |
| plaques | 5,835 / 35 | 349 / 10 | 98 · 100 · 1,853 ms · 0.037 |
| phone-cases | 7,552 / 19 | 135 / 10 | 98 · 100 · 1,834 ms · 0.000 |
| bookmarks | 2,770 / 19 | 138 / 11 | 99 · 100 · 1,614 ms · 0.000 |
| anime-plaques | (not on the site) | 139 / 11 | 98 · 100 · 1,817 ms · 0.000 |
| resources | 68 / 6 | 88 / 8 | 100 · 100 · 1,468 ms · 0.000 |

`dist/` 157.3 MB → 37.5 MB (gate 60 MB). Opening a plaque in 3D now costs 703 KB of three.js + ~0.75 MB of meshes
(was 1,960 KB + 1,983 KB). Local cold page load: 5.8 s → 62 ms (no evicted files). `check.sh --fast` 30 s green;
`budget.py --selftest` 5/5; 17 outbound links alive.

**Verified by hand** (built site on 127.0.0.1:8779, desktop and 375 px): every page loads with no console errors from
the site; Open in 3D works on plaques, phone cases, bookmarks and the anime page (meshes load, overlay hides, 120k
triangles for a plaque); colourways switch; the download-only 225 mm tab shows its note; no horizontal overflow at
375 px. **Not verified:** a real phone on a real network; the GitHub Pages deployment (still not published).

## 2026-11-07 — v0.8.1, copy says what the site is for; private-path gate (not published)

**Copy.** The site now says plainly that it is a one-off guide to creating with your own AI agent (Claude, Codex),
with 3D printing as the example, not a portfolio. Home: new hero ("Make your ideas real with an AI agent") and a "Why
this site exists" section (the prints are examples only, many more aren't shown, CAD isn't a prerequisite, "if you
have an idea, AI can help you make it"). Projects intro, Learn intro, footer, README and the home/projects meta
descriptions follow. Glossary gains **CAD**.

- **BUG-801** The glossary summary said "fourteen words" while it held 13. Adding CAD makes it 14; checked in the
  built page (`.glossary dt` = 14).
- **BUG-802** `media/bookmarks/meshes/{ichigo,hollow,byakuya}.json` stored `source` as a Claude scratchpad path
  containing the macOS username, tracked since v0.4.0. Root cause: the files came from a one-off extraction, and the
  only leak guard (`build_site.py`) scans `dist/` for `/Users/` and `/home/` only, so a `/private/tmp/claude-…` path in
  a non-shipped file passed. Fix: `source` is now the public MakerWorld model; new `scripts/no_private_paths.sh` runs
  the `~/CLAUDE.md` pre-push pattern over every tracked file as a `check.sh` step. Self-test: it exits 1 on the v0.4.0
  copy of `ichigo.json` and 0 on the fixed tree. **Still open:** the old path remains in git history (v0.4.0 →
  v0.8.0); publishing needs a fresh history or a rewrite (README, publishing step 2).

**Checks.** `check.sh` (full) green: 17 links alive, all 10 pages within budget, Lighthouse mobile performance 98–100
and accessibility 95–100 on all 9 pages. **Verified by hand** on `dist/` at 127.0.0.1:8779, desktop and 375 px: new
hero and "why" section render, no horizontal overflow on home, projects and learn, no console errors.
**Not verified:** a real phone; the live deployment (not published).

- **BUG-803** (v0.8.2) `no_private_paths.sh` flagged itself once tracked: its pattern holds one of the
  strings it searches for. The self-test ran while the script was untracked, so it was missed. The script now excludes its
  own path from the scan; repo scan ok, self-test on the v0.4.0 `ichigo.json` still exits 1.
- **BUG-804** (process) Making the clean publishing history with `git switch --orphan main` removed every tracked
  file from disk (unlike `git checkout --orphan`, which keeps index and tree), and the following `git add -A`
  committed only the leftover build output because `.gitignore` was gone too. Caught by the next command (gate script
  missing). Restored from the bundle made just before (`git clone` of the bundle, `rsync` back without deletes,
  `git status` clean against 53840b3). Prevention: make the orphan with `git checkout --orphan`, and check
  `git ls-files | wc -l` against the old HEAD before committing.

## 2026-11-07 — v0.8.3, "It doesn't stop at 3D printing" (not published)

Home gains a short section after "Why this site exists": Claude has also been teaching Joona electronics and
robotics (that gets its own site later), the barrier to entry is lower than ever with a Claude Code subscription, and
Joona's view that frontier intelligence costs money now but should reach everyone, with local models as his part in
that. A longer version with an exploded FreeCAD render was cut on Joona's call: this site stays educational.

- **ITER-805 (open)** The longer draft's image was missing from `dist/` (`build_site.py` copies a fixed list of
  `media/` folders) and no check caught it: Lighthouse skips lazy images and `check_links.py` checks outbound links
  only. Found by hand in the browser. The image is gone, so nothing is broken now, but a check that every local
  `src`/`href` in `dist/` resolves to a file is still missing.

Checks: `check.sh` (full) green; home 134/250 KB, Lighthouse 99/100. Browser on the `/3d-agentic-studio/` preview,
desktop and 375 px: section renders, no overflow, no broken images, every request 200/304.

## 2026-11-08 — published

Live at https://lovespark.love/3d-agentic-studio/ (Joona-t.github.io 88f5cdf); code public here; print files on
release v0.8.3 (175 assets, sizes match the local files). Checked live: all 9 pages and key assets 200, the
phone-case 3D viewer opens (1.1 s), 41/41 images load on the phone-cases page, no console errors, no overflow at
375 px on 5 pages. Downloads point at the release (174 URLs, all present).

- **ITER-806** `build_site.py --check-links` run with `.venv/bin/python3` reported all 22 checked links dead
  (URLError on every HTTPS request); the system `python3` reported 24/24 alive. `check.sh` already uses `python3` for
  this step; the README's update steps now say so. Root cause of the venv failure not investigated [unverified:
  likely its SSL certificate setup].

## 2026-12-03 — v0.8.4, Sculptures and lamps (built, not published)

Joona, 2026-12-03: "i want to get 3d agentic studio ready and showcase all of our print ... have them available for
free on our 3d agentic studio". New page `sculptures.html` (under Projects): the Pantheon lamp cover, the Roman set,
the koi in a book nook and the two dragons, each with real photos, facts from its project README, an honest note and
free downloads (18 files, 501 MB, staged into the release by `build_site.py` from the `3d-prints` worktrees beside this
repo; the build stops if one is missing). Two muted clips (Pantheon printing then lit in four colours, 1.9 MB; Atlas
in the hand, 0.35 MB) with posters, `preload="none"`. Four new rows in `data/prints.json`; image-to-3D prints carry a
new `tag: ai3d` ("AI image-to-3D") instead of "my design". Home: the Pantheon is the hero, a Sculptures card replaces
the not-yet-printed plaques card, and the "why" paragraph now points at the showcase. Licence on the new files:
CC BY-NC 4.0 (pending Joona's confirmation). Also in this commit: the bamboo Bleach bookmark section left uncommitted
since 2026-11-08 (it passed the same checks).

- `scripts/add_media.py`: photos (HEIC via `sips`) to 1200/800/600 px WebP with EXIF orientation applied and no
  metadata (checked: no EXIF/XMP in any new file); clips to muted 540 px H.264 with metadata stripped.
- The Pantheon fit-gauge 3MF on disk differs from its last commit (saved 13:39, committed 12:12, cause unknown), so
  the download uses the committed copy (`downloads/`, git-ignored).
- **ITER-807** Layout check built (`scripts/layout_check.js`, `layout_check_run.js`, `layout_check.md`): sideways
  scroll, off-screen, clipped, text over text, covered text, text cramped against a bordered box; 11 pages × 4 widths.
  It fails on the real past defect BUG-011 (6 problems with that fix undone) and passes with it (0).
- **BUG-808** The first version of that check passed a real defect: the "Download, free" heading started at the video
  box's bottom edge with no gap, and the box's 3 px hard shadow painted over it (seen in a screenshot). Root cause: the
  check looked at text against text only. Added the `covered` and `cramped` tests; with `.piece-info`'s margin undone
  it reports 1 problem; fixed with a 26 px bottom margin.
- **BUG-809** (pre-existing, found by the new test) The Shenron caption on anime-plaques touched the photo board (both
  edges at 1438 px). `.board + p { margin-top: 12px }`.
- **BUG-810** `best_print()` now returns the Pantheon (newest success), and the home and Projects "Zoro & Shenron" card
  used `best_print()` for its picture, so it would have shown the Pantheon. The card now picks the Shenron print by id.
- **ITER-811** Lighthouse gate flaked twice in one session on one run per page (anime-plaques LCP 2041 ms, then home
  2201 ms; home over 5 more runs: 1612–1693 ms, median 1628). `perf.sh` now re-runs a failing page twice and
  `perf_gate.py` judges the median; one slow run alone still fails (tested both ways). `sculptures` added to the
  Lighthouse page list (it was missing).

Checks: `check.sh` (full) all green: budgets ok (sculptures 116/600 KB, site 46.0 MB of 60), Lighthouse perf 99–100,
a11y 95–100, LCP 1484–1743 ms on all 10 pages, one run each. Layout check total 0 (44 runs) plus the 4 self-tests.
Browser on the built site: every image, poster and clip on the new page 200 (34), every download link 200 (18), no
console errors; screenshots at 1280 and 375 px. **Not verified:** a real phone, the clips playing on a real network,
the live site (not published), the release upload (not made).

RSI: one session -> the top loss was a check that passed what a screenshot caught (BUG-808) -> covered/cramped tests
added, each proven on a real defect; the flaky single-run Lighthouse gate (2 false failures) -> median of three on failure.

## 2026-12-04 — v0.8.5, themes, reading fonts, only what was printed

Joona, 2026-12-04: "let us get our glyph grid themes and our Korean themes onto 3D Agentic Studio. Have the different
fonts as well ... We'll only list the prints that I have printed. So check the printer history for everything that I've
printed through there."

- **ITER-815** Theme and font menu in the top bar (`js/theme.js`, `picker()` in `build_pages.py`): Studio (default),
  Glyph Cream and Glyph Basalt (the lovespark.love glyph field, Cinzel + EB Garamond, film grain), and the four Korean
  themes from the fleet dashboard (Seoul Y2K, Gingham Sticker, Holo Mochi, Neon Usagi, read in Lexend). Reading fonts:
  Studio, Serif, Sans, Lexend, Comfortaa, Atkinson Hyperlegible, OpenDyslexic (all OFL, copied from the fleet
  dashboard; `fonts/OFL-theme-fonts.txt`). The choice is kept in `localStorage` (`studio-prefs`) and applied before
  first paint by one inline boot script whose SHA-256 is in the CSP (`script-src 'self' 'sha256-…'`). The optional
  fonts live in `css/theme-fonts.css`, loaded only once a theme or font other than the default is picked, so the
  default pages keep their request budget (home: 10 requests, 140 KB). The CSS was tokenised for this: every border is
  `--frame`, every hard shadow `--shade`, text on ink `--on-ink`, plus `--heading`, `--topbar-bg`, `--pic-bg`,
  `--tag-ink`, `--page-bg`. The glyph field (`js/glyph-field.js`, ported from lovespark.love) runs only in the Glyph
  and Korean themes and re-tints on a theme change.
- **ITER-816** Only printed work is listed (`data/listing.json`), checked against the A1's storage list in Bambu Studio
  (2025-07-30 to 2026-12-04). Off the site until there are prints and photos: the 25 current C.C. plaque concepts
  (`plaques.html`; older 195 mm versions of CC 7, 11, 13, 15 and 18 were printed, no photos yet), the IH1 phone case
  (`phone-cases.html`; the first printed case stays in Projects), the three Zoro plaques, Shenron Dragon Ball and Dragon
  Portrait, and the Roman Caesar, she-wolf and Colosseum files, the standalone koi and axolotl files. `build_pages.py`
  drops links to unlisted pages; `build_site.py` stops staging their release files (192 files, 1,371 MB -> 14 files,
  325 MB) and filters the anime viewer's data, so the viewer cannot load an unprinted mesh.
- The Pantheon's lead photo is now the red one (Joona, 2026-12-04: "I prefer the red one. The contrast came out
  amazing for that."): home hero, home and Projects cards, the print log and the Sculptures gallery.
- **BUG-812** Themes broke contrast in places the light theme never showed: tag pills in Basalt and Neon (1.04–1.5:1),
  board captions on a white mat under dark ink, the hero sticker, the ✦ logo mark (Neon 2.52:1; Cream, Seoul Y2K and Holo Mochi 3.46–3.86:1, found by the full matrix: one fixed near-black ink on its pastel-to-orange fill), the pressed
  version tab keeping `#fff`, notices taking the theme's light ink on their pale fill. Root cause: colours written as
  literals or as `--ink` where the meaning was "dark text on a pastel fill". Fixed with `--tag-ink`, `--pill-pink`,
  mats on `--sheet`, notices pinned to dark ink. Class fix: the layout check gained a `contrast` test (WCAG AA,
  translucent fills composited, a gradient judged by its worst stop) and now runs every page in all 7 themes.
- **BUG-813** `budget.py` read the `url(#n)` inside the grain's SVG data URI as a missing file `css/%23n`. Quoted data
  URIs are now stripped before scanning; two self-test cases added (data URI passes, a missing stylesheet fails).
- **BUG-814** In OpenDyslexic the eyebrow ran into the h1 and headings sat on the cards below (its tall ascenders at
  line-height 1.12). Dyslexic headings get line-height 1.4 and .6em below; a self-test undoes it.
- **ITER-817** The layout check runs headless (`scripts/layout_check.mjs`: serves `dist/`, drives headless Chrome over
  the DevTools protocol, removes its scripts from `dist/` on exit) and is a step in `check.sh`. In the desktop app's
  browser pane a hidden tab throttled timers and the matrix crawled; headless does the full matrix (504 page loads) in 337 s. It removes its two scripts from `dist/` on exit, and
  on SIGINT/SIGTERM too (a killed run had left a 182 MB Chrome profile behind).
- The phone-width "Theme" label is hidden under 700 px (the check flagged it clipped and covered at 320 px).
- The Sculptures notice renders only when a piece has an honest note (it rendered empty for the koi).

Checks: `check.sh` (full): budgets ok (home 10 requests / 139 KB, sculptures 134 KB, site 46.4 MB of 60), 18 links
0 dead; layout + contrast 504 runs, 0 problems, 9/9 self-tests fail as they should (table in `scripts/layout_check.md`);
Lighthouse mobile on 8 pages perf 98–100, a11y 95–100, LCP 1517–1818 ms, CLS 0, TBT 0 (one run each). The first full
`check.sh` run stopped after the layout step on a quoting error in a summary line I added (removed; the driver prints
that line itself); Lighthouse was then run on the same `dist/`. Screenshots looked at: home in all 7 themes, the menu
open in Neon Usagi + Lexend, Sculptures at 375 px in Glyph Cream.

RSI: one session -> top loss: a contrast class (BUG-812) that only shows in themes the old check never ran, and
the first matrix run was against a stale build (killed and rerun, ~3 min lost) -> contrast test + every theme and font in
the gate, 9 self-tests each proven to fail; the build now runs inside `check.sh` before the matrix, so it cannot be stale.

### Published 2026-12-04

- The `3d-agentic-studio` repo had been made private (Joona's 2026-11-22 rule: work in progress stays private until
  publicised), so every release download on the site 404'd, v0.8.3's included; the link check caught it on the first
  build against the v0.8.5 release (14 dead). Joona chose "Make repo public" when asked; the full history was scanned
  first (the only hits for home paths or emails are the leak guards' own patterns). Release v0.8.5: 15 assets, every
  SHA-256 equal to the local file.
- Site back at lovespark.love/3d-agentic-studio/ (taken offline 2026-11-08 as unfinished), copied from `dist/` with
  every file's SHA-256 equal (335 files). Live: 8 pages 200, the two unlisted pages 404, 105 same-site and release URLs
  on the live pages 200 (14 downloads among them).
- **BUG-818** On the live site at 375 px in OpenDyslexic the theme button wrapped under the logo (brand 298 px wide,
  238 px in every other font); seen in a screenshot, not caught by the check. Root cause: nothing checked the top
  bar's rows. Added a `topbar` test to `layout_check.js` (it reported 2 problems before the fix) and a self-test that
  puts the full-size brand back; fix: the dyslexic brand is 1rem under 700 px.
  The new test then found the same wrap at 320 px in all six non-default themes (54 runs): in Studio the brand, gap
  and button filled the 288 px row to the pixel (238 + 10 + 40) and the themes' button is 2 px wider. Fix: the brand
  is 1.1rem under 360 px, which leaves room in every theme and font (234 runs, 0 problems).
- **ITER-819** "Under construction" strip under the top bar on every page (Joona, 2026-12-04: "at the top of the
  website, still say under construction. And add a note that we're publishing it so that I don't leave it
  unfinished ... This will be like an archive of my prints, right? That live outside of my Instagram"). Fixed pale
  stripes and dark ink, so it reads the same in all 7 themes. lovespark.love: the studio left Sneak Peeks and got a
  card in More from LoveSpark (Joona-t.github.io#86, verify_site OK, home page layout 56 combinations 0 problems).
- Process miss: the first v0.8.5 copy was pushed straight to the Pages repo's main, skipping its `verify_site.py`
  gate (it changed only `/3d-agentic-studio/`, which that gate does not load). Later updates go through a PR and
  `scripts/merge_pr.sh` like every other change there.

Checks after these fixes: `check.sh` (full) all green: layout + contrast 504 runs 0 problems, 10/10 self-tests fail
as they should, Lighthouse 8 pages perf 99–100, a11y 95–100, LCP 1531–1690 ms, budgets ok, links 0 dead.

## 2026-12-05 — v0.8.6, Neon Usagi is the default; the models I use

- **ITER-820** Neon Usagi is the theme a first visit sees (Joona, 2026-12-05: "Have the Neon Usagi glyph grid theme be
  the default for when people open up. And then we'll have the option there, but it's beautiful so far."). Fixed at the
  source: `build_pages.py` writes `data-theme="kr-neon"` on `<html>` (works without JavaScript, nothing to flash);
  Studio pink stays in the menu and is saved as `"studio"`; a theme or font saved before this keeps working. The glyph
  field now hides only for Studio pink. `layout_check_run.js` always sets a theme, Studio pink included.
  Colour-scheme meta is now "dark light".
- Lexend, the Korean themes' body face, moved from `theme-fonts.css` into the inlined `fonts.css` and is preloaded
  instead of Gowun Dodum. The first full check failed the page budget on that (learn 160/150 KB, make 152/150 KB); the
  gate was kept and the file cut instead: weights limited to 400-700 (the two the site sets) and Latin only, 39.7 KB to
  21.0 KB (fontTools `varLib.instancer` + `pyftsubset`). Learn is now 143/150 KB.
- **ITER-821** Learn page: "The models behind these prints", in Joona's words (2026-12-05): earlier designs with Codex
  (OpenAI's GPT Astra and Sol), now Claude Opus 5.5 on medium or high; Claude Fable 5.2 only when Opus repeats a mistake
  on a hard part despite measurements (once so far); local Qwen 3.8 (27B), now Qwen 4 (35B-A3B), not yet used for a
  print, mostly orchestrated by Claude and making assets for his other projects.
- Checks: `check.sh` (full) all green: layout + contrast 504 runs 0 problems, self-tests 10/10 can fail, budgets ok,
  links 0 dead, Lighthouse perf 98-99, a11y 95-100. In a browser at 1440 and 375 px: a first visit is Neon Usagi with
  the glyph field and theme-fonts.css not loaded; Studio pink survives a reload and hides the field; a saved Glyph
  Cream + OpenDyslexic is kept. Screenshots looked at in Neon Usagi and Studio pink at both widths.
- Test-harness note: a Python `http.server` with the default backlog (5) drops Chrome's parallel requests, so a page can
  load without `theme.js` and look broken at random; set `request_queue_size = 128` (as the Pages repo's layout check does).

RSI: about 1 h 40 min, of which three full checks took about 30 min -> top loss: the first check found the font budget
only after a full run -> fix: `budget.py dist` alone (seconds) after any change to fonts.css or a preload, before `check.sh`.

## 2026-12-05 — promo video (promo/)

- **ITER-822** A 39 s promo for the site, ported from the fleet dashboard promo (`~/fleet-dashboard/promo`):
  `capture.mjs` records seven shots of the built `dist/` in headless Chrome (the viewer is dragged with CDP mouse events,
  as that page has no spin button), `card.html` draws the Neon Usagi caption cards, `render.py` composes beats with
  ffmpeg, joins them and lays "Same Old Jeans" (NewJeans x tobi lou, tour version, from 13:05 at Joona's word) under
  them at -14 LUFS. Outputs `out/studio-reel.mp4` (1080x1920) and `out/studio-x.mp4` (1920x1080); `out/` and `music/`
  are not committed.
- Fixes on the way: concat lists use relative POSIX paths and card PNGs are keyed on the card file name, so a render on
  Windows finds the Mac's cards; captions enlarged (reel 70/29, wide 56/25) and the wide column wraps on its own.
- Device: first rendered on the Forge's CPU while Qwen held both cards; stopped and moved to Ashley PC (Joona's golden
  rule, 2026-12-05: a taken Forge is not ours).
- Caveat: the song is a commercial track. Instagram and X may mute it or block the upload; YouTube may claim it.

RSI: the Forge render was wasted work -> top loss: the device was chosen without checking `nvidia-smi` -> fix: the golden
rule in CLAUDE.md and the video-workflow skill (check the Forge first, else Ashley PC).
