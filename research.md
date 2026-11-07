# Research — turning the C.C. site into a beginner's 3D art guide

2026-10-28. Joona: "I don't think it should be called CC Art Studio ... 3D Art Studio or something ... I own nothing
here. Showcase some of my models. I have the phone concepts as well ... the Bambu Studio bookmarks from Bleach ... I
really just want this more to be a guide for non-technical people than for me ... have like a gallery section for my
prints that I've printed as well. That we can add to."

## What exists (checked on disk today)

| Project | Where | What is there | Strongest evidence |
|---|---|---|---|
| **C.C. shelf plaques** | `Art/cc-bookshelf-art` | 25 concepts, stencils, STL + 3MF, slice results | 25/25 CLI slice clean; no physical print |
| **Phone cases (iPhone 14 Pro Max, TPU)** | `Art/iphone-14-pro-max-concepts` and archived copy `forge-print-archive/projects/iphone-14-pro-max-tpu-concepts` | 20 concept images (10 "original", 10 neon-green), 10 anime-character neon concepts, revisions V1–V6 plus anime-engraved V6, STLs for 3 selected cases | V1 **was printed: too tight**, phone does not seat (v2-fit-trial/README.md:5). V2–V6 slice clean, fit unverified. Photos of the V1 print are mentioned but not found on disk [unverified] |
| **Bleach bookmarks** | `forge-print-archive/projects/bleach-bookmarks` | Ichigo, Hollow, Byakuya two-colour bookmarks (40 × 150 × 1.6 mm), engraved Kenpachi trio, Espada concepts, SVG sources and build scripts | **Physically printed**: 4 real photos (`makerworld-first-trio/media/IMG_97*.jpg`). **Already public on MakerWorld**: makerworld.com/en/models/3373993 (STATUS.md, verified 2026-09-30) |
| Harribel silhouette stands (not named by Joona) | `forge-print-archive/projects/harribel-silhouette` | 3 stands, 3MF/STL | **Physically printed**: 6 photos (`upload-prep/photos-20260929/`) |

Other archive projects (Sakura Wave stand, atom sculpture, calculator stand, laptop stand, …) exist but were not
mentioned and are mostly unprinted; left out unless Joona asks.

## Ownership (Joona: "I own nothing here")

- Fan art of other people's characters: all C.C./Lelouch plaques, all Bleach bookmarks and Harribel, and the 10
  "anime-neon" phone concepts (Neliel, Tatsumaki, C.C., Zoro, Midoriya, Piccolo, Spike, Senku, Cell, Eva).
- **Not fan art:** the 20 original phone-case concepts (The Forge, Null Gate, Spacetime, Noether, Automaton, …,
  Neon Labyrinth, Cyber Scarab, Fibonacci Bloom). Joona's own designs, AI-generated with image_gen. They are the
  safest "showcase" material and the best example for a beginner guide (no licensing question).
- The archive README already words fan art as "not official or licensed merchandise"; MakerWorld uses the Standard
  Digital File License, no commercial reuse. Same stance fits the site.

## What this changes in the current site

- The site is one long page built around 25 near-identical plaques. A beginner guide needs the opposite order: learn
  first, then a few varied examples (flat plaque, flexible case, thin bookmark), then "make your own".
- The data model is plaque-specific (225/195 mm versions, red floor, prime tower). Phone cases and bookmarks have
  different facts: TPU fit, flex, tassel hole, two-colour relief on 0.16 mm layers. Each project needs its own small
  adapter that reads its own files, with shared badge stages.
- `data/prints.json` already drives the Physical print badge; it generalises into the "My prints" gallery.
- Size: bookmarks folder 378 MB, phone 336 MB, Harribel 207 MB. Only a small curated subset is needed online.

## Overlooked before publishing (checked 2026-10-28, after "do research for things I may have overlooked")

1. **Phone-case geometry is a derivative of a third-party model.** `revisions/v1-engraved/README.md:47`: the fit shell
   comes from `iphone dimensions.3mf`, metadata *Sakkez Games, "Iphone 14 Pro Max - Cover Case Hexagon design",
   Standard Digital File License*; "consult the reference terms before any public redistribution". → The site shows
   phone-case concept art and preview renders with credit, but **does not serve case STL/3MF files or load them in the
   viewer** (serving the mesh to a browser is redistribution). Joona can revisit with Sakkez Games' permission.
2. **AI-generated imagery must be labelled.** The C.C. concept sheets and all 30 phone-case concepts were generated with
   ChatGPT image generation (`concept-briefs.json` "purpose"). → Every such image gets an "AI-generated concept" tag
   and the Learn page says so.
3. **Photo privacy.** All converted print photos carry no EXIF/GPS (checked with Pillow; the raw `IMG_*.jpg` files are
   HEIC-in-disguise originals and are never used). Harribel photo 02 shows the view out of a window, 03 a radiator and
   room. → 02 left out by default; the rest are close-ups of the prints. Joona can add it back in `data/prints.json`.
4. **Font licence.** SIL OFL 1.1 requires the licence text to travel with the font files → `fonts/OFL.txt`.
5. **Identity links.** The site ties together Tyrninoksa (signature), the LoveSpark maker mark on the bookmarks and the
   MakerWorld handle @The_Null_Path (linked for downloads). Flagged for Joona; nothing else personal is published.
6. **Bleach downloads** already exist on MakerWorld under the Standard Digital File License (no redistribution).
   → Bookmark downloads link to that listing instead of re-hosting, so the files have one licence and one home.
7. **Beginner safety.** Non-technical readers need: hot nozzle and bed, ventilation, keep away from children and pets,
   a TPU case is not tested drop protection, PLA is not food-safe as printed. → FAQ "Is 3D printing safe at home?"
   linking the Bambu Lab Wiki and Prusa Knowledge Base.
8. **Web basics for publishing:** 404 page, robots.txt, sitemap.xml, per-page titles/descriptions/canonical URLs,
   a `<noscript>` note (viewer needs JavaScript), a Content-Security-Policy meta tag, alt text on every image,
   link checker for the Resources page, total size gates (already in build_site.py).
9. **Paid-plan honesty.** Claude Code and Codex need paid plans to use; the guide must not imply the agents are free.
   Gemini CLI has a free tier; courses listed are free.
10. **Excluded on purpose:** `Shinji_*.gcode.3mf` in the bookmark exports (not part of the trio; provenance unclear),
    concept prompts that contain local paths (`concept-briefs.json` reference path), third-party reference photos.

## Concept accuracy: why the printed designs lose the concepts (2026-10-28)

Joona, on the Fibonacci Blossom concept / drawing / mesh comparison: "we can definitely make the concept into a real
print if the design is correct so let's work on the concepts being accurate and improve everything before publishing".

### What our own files already say
- Anime cases audit (`iphone-14-pro-max-concepts/anime-print-development/CONCEPT_VS_MESH_AUDIT.md`): "do **not**
  reproduce the concepts' sculpted depth and contrast … mostly uniform 1.0 mm-deep thin contour grooves on a flat back".
- V3 notes: the cases "preserve an engraved interpretation rather than reproducing the generated concepts' smooth
  sculpted raised bodies and overlapping petals".
- **Root cause is a manufacturing choice, not a drawing mistake.** V1 research: the case prints with the decorated
  back face-down on the bed ("Avoid a raised decorative base that would suspend broad TPU surfaces over air"). Raised
  relief cannot touch the bed without the back floating above it, so relief was replaced by grooves. Any accurate
  version has to solve orientation first.

### Measurement attempt (negative result, kept)
`scripts/fidelity.py` scored concept-vs-print edge structure (F1 of Sobel edges after aligning bounding boxes) and
compared each pair with a *mismatched* concept as a control. It failed its own control: matched pairs beat mismatched
ones in only 2/3 selected cases, 5/10 anime cases and 8/25 plaques (`data/fidelity.json`). Outline-based scoring is
dominated by the case silhouette and lighting, so it is **not** evidence of anything. A usable instrument must render
the new geometry under the concept's lighting and use a perceptual metric, and must pass the same control.

### Literature and tools (primary sources where found)
- **Bas-relief from 3D/depth:** Weyrich, Deng, Barnes, Rusinkiewicz, Finkelstein, *Digital Bas-Relief from 3D Scenes*,
  SIGGRAPH 2007 / ACM TOG 26(3) (https://gfx.cs.princeton.edu/pubs/Weyrich_2007_DBF/relief.pdf): compress a height
  field in the gradient domain (tone-mapping-style, multi-scale) and solve a Poisson equation, so a deep scene fits a
  shallow relief while keeping detail. Established method, widely cited.
- **Bas-relief from a single image:** Ji, Sun, Ma et al., *Normal Image Manipulation for Bas-relief Generation with
  Hybrid Styles* (arXiv 1804.06092; journal version *Graphical Models* 114, 2021): from an RGB image plus sketch lines,
  solved as a screened Poisson problem with a smooth base surface for layered shapes. Yang et al., *Human Bas-Relief
  Generation From a Single Photograph* (IEEE TVCG 2021/22) report that off-the-shelf depth and pose estimation often
  fail on such images and use guide models instead. → Depth estimation alone is not expected to be enough; layer
  structure (which petal is on top) needs explicit segmentation or drawing.
- **Local models and licences (monetised use must be allowed):** Depth Anything V2 **Small: Apache-2.0**;
  Base/Large/Giant: CC-BY-NC-4.0, not allowed (official README, mirrored at
  https://cdn.jsdelivr.net/gh/depthanything/depth-anything-v2@main/README.md). Marigold depth v1-1: CreativeML Open
  RAIL++-M (https://huggingface.co/prs-eth/marigold-depth-v1-1), commercial use allowed with use-based restrictions.
  SAM 2 checkpoints: Apache-2.0 per the project README (https://github.com/facebookresearch/segment-anything-2;
  LICENSE file not read) [partly unverified]. Practitioner tools already chain Depth Anything V2 Small into
  heightmap-to-STL reliefs (DepthForge for Blender; mcp_3d_relief), so the route is proven in practice, without print
  guidance. → Use Depth Anything V2 Small + SAM 2 locally; no paid API.
- **TPU printing:** no official Bambu overhang/bridge numbers found by search; secondary guides only (slow speeds,
  keep TPU dry, supports are hard to remove). → Orientation must avoid supports; settle it with test coupons, not
  with search results.
- **Fit shell licence:** the case shell derives from Sakkez Games' model (Standard Digital File License). A more
  accurate back design does not change that; only an original fit shell would make the cases shareable.

### Available here
Torch 2.10 with Apple GPU (MPS) in python3.13, Blender (`/opt/homebrew/bin/blender`), Bambu Studio CLI, manifold3d.
Not installed: `transformers`, Depth Anything V2 Small weights (~100 MB), SAM 2.

### Findings while building (2026-10-28)
- Apple's drawing, note 8: "CASE THICKNESS ON BACKSIDE OF PRODUCT: 2.1 mm MAX TO ENSURE FULL FUNCTIONALITY". This rules
  out a relief panel added on top of a case back, and the old shell's 2.25 mm back already exceeded it.
- The drawing is Apple proprietary ("not to reproduce or copy it"): numbers used, PDF kept out of git and the site.
- Bambu Studio's own check is decisive for orientation: a carved back printed face-down has "floating regions";
  the same relief printed as a separate plate, relief up, slices clean with no supports.
- LPIPS with six mismatched concepts as controls separates matched from mismatched renders for 2 of 3 new designs
  and 0 of 3 old ones; an edge-F1 metric did not separate them at all.

---

# Research — load times, architecture and bloat (2026-10-30)

Joona: "load times are too slow, find optimizations ... audit architecture ... provable tests ... simplify the user
experience, perhaps we have too much bloat ... the main function is not for our site to be the studio but to inspire
to create." Everything below was measured on this machine today; numbers are from the runs named, not from memory.
Not implementing yet.

## 1. The slowness Joona sees is iCloud, not the site

The repo now lives in iCloud Drive (`~/Library/Mobile Documents/com~apple~CloudDocs/Art Projects/`), and macOS has
evicted most of it ("Optimize Mac Storage"). `ls -lO` shows the `dataless` flag on **745 files**: 268 in `dist/`,
127 in `media/`, 13 of 16 `js/`, all 6 `vendor/`, all 7 `fonts/`, both `css/`, 7 html pages. Every first read of an
evicted file blocks until iCloud fetches it.

| Measurement (python http.server, curl, 3 evict→fetch cycles via `brctl evict`) | Cold | Warm |
|---|---|---|
| `vendor/three.core.js` 1,403,455 B | 0.92–1.07 s | 2–4 ms |
| `dist/media/thumbs/cc9.jpg` 130,912 B | 0.91–1.06 s | – |
| `dist/plaques.html` full page in the browser (31 requests, 5.6 MB) | load 5,770 ms; 5 thumbnails at 4.3 s each | load 62 ms |
| `git status` on the repo | >120 s (backgrounded) | – |

The cost is ~1 s per file whatever its size: it is a round trip to iCloud, serialised through the browser's 6
connections. A page with 50 evicted thumbnails is a multi-second page. Machine load during the runs was 45 on 8
cores (other sessions), so absolute times are inflated; the cold/warm ratio (≥300×) is not. `~/Documents` is not
synced (0 of 380 sampled files dataless), which is why the site felt fine before the move on 2026-10-29.

**Consequence:** no code change in the site fixes this. The fix is where the working copy lives (plan, Step 0).

## 2. What the published site actually weighs (warm, bytes are deterministic)

Per page on `dist/` after the cache was warm, from `performance.getEntriesByType('resource')`:

| Page | Requests | KB | Time at 10 Mbit/s (arithmetic) | What it is |
|---|---|---|---|---|
| learn, make, faq, resources, prints | 6 | 68 | 0.05 s | html + css 35 KB + fonts 17 KB + common.js |
| projects | 7 | 92 | 0.07 s | + one photo |
| index | 9 | 582 | 0.5 s | hero photo 358 KB (1129×1600 JPEG shown ~600 px wide) |
| bookmarks | 19 | 2,770 | 2.2 s | three.js 1,960 KB + first bookmark meshes 598 KB, auto-opened |
| plaques | 35 | 5,835 | 4.7 s | three.js 1,960 KB + version 1 meshes 1,983 KB auto-opened + catalog 179 KB + 25 thumbs ×~130 KB + concepts |
| phone-cases | 19 | 7,552 | 6.0 s | three.js 1,960 KB + Fibonacci plate 5,212 KB + frame 150 KB, auto-opened |

Three pages carry 94% of all bytes, and each of them loads a 3D model and the whole three.js library before the
visitor has clicked anything (`js/app.js:196` `openVersion(versions[0].id)`, `js/phone.js:66` and
`js/bookmarks.js:65` `boot()`). Not one request leaves the origin on any page (CSP `default-src 'self'` holds).

Where the code weight is (raw → gzip): `vendor/three.core.js` 1,403 → 279 KB and `three.module.js` 603 → 118 KB
(unminified builds; the site imports only `three.module`, `STLLoader`, `OrbitControls`), `app.js` 28 → 10,
`colourstudio.js` 28 → 9, `viewer.js` 19 → 7, `export3mf.js` 11 → 4, `studio.css` 36 → 8 (342 selectors, 38
box-shadows, 1 backdrop-filter, 3 reduced-motion blocks), `catalog.json` 183 → 15.

## 3. Repository and build

| Folder | Size | Files | Role | Shipped? |
|---|---|---|---|---|
| `cases/` | 349 MB | 161 | IH1 case sources, `build/` outputs | 4 meshes + photos |
| `anime-art/` | 299 MB | 104 | Zoro/Shenron/Deku experiments (untracked) | no |
| `dist/` | 157 MB | 388 | publish build; 125 MB is `models/` (105 gz meshes for 52 plaque versions) | is the site |
| `models-cache/` | 99 MB | 9 | Depth-Anything weights for `fidelity.py` | no |
| `media/` | 45 MB | 127 | photos, thumbs, concept crops, viewer meshes | 16 MB |
| site code (`js`, `css`, `fonts`, html) | 0.3 MB | 40 | the site | yes |

Git tracks 253 files; 22 are modified or untracked, including seven one-off pages in the site root
(`anime-plaques.html`, `cc18-green-orange.html`, `deku-three-colour.html`, `dragons-oath.html`, `shenron-04-*.html`,
`zoro-three-swords-four-colour.html`) with seven matching `js/` files: per-print viewers Joona used while printing,
not in the nav and not in `dist/`. `build_site.py`'s site gate was raised to 200 MB on 2026-10-29 to fit the models.

## 4. Pages against the purpose ("inspire to create", not "be the studio")

| Page | Words | Headings | Controls | Purpose fit |
|---|---|---|---|---|
| index | 481 | 3 h2 / 8 h3 | 0 | Guide: good, but two equal CTAs ("Learn the basics", "See what I've printed") and no "start now" |
| learn | 1,487 | 5 h2 / 28 h3 | 0 | Guide: the heart, but long: a 10-term glossary and 5 proof stages before the first project |
| make | 1,186 | 4 h2 / 6 h3 | 5 | Guide: the copyable prompts are the single most useful thing on the site; they sit below 500 words |
| faq | 788 | 5 h3 | 0 | Guide, short |
| resources | 522 | 4 h2 | 0 | Guide, short |
| projects | 338 | 4 h2 | 0 | Showcase, light |
| prints | 422 | 7 h3 | 0 | Showcase, light |
| plaques | 1,405 | 6 h2 / 10 h3 | 14 | Studio: 5 proof badges, gallery of 25, 3D studio, paint tool, 3MF export, construction, downloads, FAQ |
| phone-cases | 1,946 | 6 h2 / 8 h3 | 6 | Studio: viewer + paint, concept vs print, "seven tries", 30 concept pictures |
| bookmarks | 373 | 4 h2 | 6 | Studio: viewer + paint, downloads |

The guide pages are already light and fast (68 KB, 6 requests). The weight, the complexity and the maintenance
(Bambu templates, 24 paint tests that need Bambu Studio installed, 105 viewer meshes) all live in the three studio
pages, which serve one job: re-printing our exact files in your colours. That is the job Joona now says is secondary.

## 5. Tests that exist, and what is missing

Exist: `test/paint.test.mjs` (24 checks, needs Bambu Studio), `scripts/check_links.py`, `build_site.py` gates
(file ≤ 95 MB, site ≤ 200 MB, no home paths), CSP self-only. Missing: any page-weight or request budget, any
browser-measured performance gate, a contrast/a11y run recorded for this repo, a one-command check. Lighthouse is not
installed (Node 22 and Google Chrome are).

## 6. Root causes, ranked by what the visitor feels

1. Working copy on iCloud with eviction on (local only; ~1 s per file, cold).
2. Three pages auto-load three.js (2 MB raw) and a mesh (0.6–5.2 MB) on arrival.
3. Images: hero 358 KB, 25 thumbnails ×~130 KB JPEG at 640 px (a 640 px WebP is ~35 KB).
4. 125 MB of viewer meshes for 52 versions, print resolution, in `dist/`.
5. Guide text order: definitions and proof stages before the first "do this".

## Unverified

- Real-network timings for a visitor (no published site yet); the "time at 10 Mbit/s" column is bytes ÷ bandwidth.
- Whether "Optimize Mac Storage" is on in System Settings (inferred from the dataless flags; not read from settings).
