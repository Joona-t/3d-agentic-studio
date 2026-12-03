# 3D Agentic Studio

A one-off guide to creating things with your own AI agent (Claude, Codex or similar), with 3D printing as the
example. It is not a portfolio: the prints are examples Joona and an agent designed together, picked because each one
teaches something. The point is to show non-technical people that CAD and 3D printing are within reach: if you have an
idea, an agent can help you make it. Static site, no tracking, nothing loaded from other sites. **Live at <https://lovespark.love/3d-agentic-studio/>.**

## Run it locally

```bash
cd ~/Projects/3d-agentic-studio && python3 -m http.server 8778 --bind 127.0.0.1
```

Open <http://127.0.0.1:8778/>. Pages must be served over HTTP (the 3D viewers use ES modules and fetch).
The working copy lives outside iCloud Drive on purpose: iCloud evicts files, and every evicted file costs about a
second on first read (measured 2026-10-30; `scripts/budget.py` fails on any evicted file).

## Pages

| Page | Built from |
|---|---|
| `index.html`, `learn.html` (with the FAQ), `make.html`, `projects.html` (with the real prints), `resources.html`, `404.html` | `scripts/build_pages.py` (text) |
| `plaques.html` | `pages/_legacy-index.html` sections + `data/catalog.json` (viewer: `js/app.js`); **unlisted** until printed |
| `anime-plaques.html` | `data/anime-plaques.json` (viewer: `js/anime.js`) |
| `phone-cases.html` | `data/phone-cases.json` (viewer: `js/phone.js`); **unlisted** until printed |
| `sculptures.html` | `data/sculptures.json` |
| `bookmarks.html` | `data/bookmarks.json` (viewer: `js/bookmarks.js`) |

Every 3D view starts as a picture with an **Open in 3D** button; `js/viewer.js` and `vendor/three.bundle.js`
(three.js, one minified module from `scripts/bundle_three.sh`) load only after that click. Viewer meshes are
decimated, gzipped copies in `media/viewer/` (`scripts/viewer_meshes.py`); the print-resolution files are the downloads.

**Only printed work is listed.** `data/listing.json` names the pages and anime items that stay off the site until they
have been printed and photographed (checked against the printer's history in Bambu Studio). The build drops links to
unlisted pages, skips their release files and filters the viewers' data. To list one, take it out of that file.

**Themes and reading fonts** (top-bar menu, `js/theme.js`): Studio, Glyph Cream, Glyph Basalt and four Korean themes;
seven reading fonts including Atkinson Hyperlegible and OpenDyslexic. Kept in `localStorage`, applied before first
paint by an inline script whose hash is in the CSP (`THEME_BOOT` in `build_pages.py`: change the script and the hash
follows). The extra fonts (`css/theme-fonts.css`) load only after a non-default pick. Colours are tokens in
`css/studio.css` (`--frame`, `--shade`, `--tag-ink`, …): a new theme sets every token, then passes the layout check.

## Sources (symlinks, never edited)

- `assets -> ../cc-bookshelf-art` — the C.C. plaque prototype (STL, 3MF, slice checks)
- `archive -> ../forge-print-archive/projects` — phone cases, Bleach bookmarks, Harribel stand
- `anime-art -> ../forge-print-archive/projects/anime-plaques` — the Zoro & Shenron plaques

## Rebuild after a source changes

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # once
scripts/check.sh --fast
```

`check.sh` runs, in order: the budget self-test, `build_catalog.py`, `viewer_meshes.py`, `build_catalog.py` again
(now pointing at the viewer meshes), `build_projects.py`, `build_pages.py`, `build_site.py --check-links`,
`budget.py dist`, the headless layout and contrast check (`layout_check.mjs`: every page × 4 widths × 7 themes, every
reading font, self-tests that must fail), and (without `--fast`) `perf.sh` (Lighthouse, mobile, on `dist/`).
`make_media.py` (plaque thumbnails and concept crops, WebP) runs only when the concept sheets or stencils change.

## Gates (all must pass before a commit)

- `scripts/budget.py dist`: per-page first-visit budget (guide pages ≤ 150 KB, project pages ≤ 600 KB, no
  three.js or mesh before a click), site ≤ 60 MB, no iCloud-evicted file in the repo. `--selftest` proves it can fail.
- `scripts/perf.sh`: Lighthouse mobile, Performance ≥ 95 (guide) / ≥ 90 (project), Accessibility ≥ 95,
  LCP ≤ 2.0 s, CLS < 0.05, TBT ≤ 200 ms. Reports in `perf/<stamp>/`.
- `node scripts/layout_check.mjs`: no sideways scroll, clipped, overlapping, covered or cramped text and WCAG AA
  contrast on every page, width, theme and font; `total: 0` and every self-test above 0 (`scripts/layout_check.md`).
- `scripts/build_site.py --check-links`: every outbound link alive (MakerWorld must be opened by hand), no home
  paths, file ≤ 95 MB.

## Recording a print

Put a photo in `media/prints/` and add an entry to `data/prints.json` (`project`, optional `version` such as
`cc11-195-signed`, `title`, `date`, `printer`, `filaments`, `result` = success | issues | failed | printed, `notes`,
`photos`, `fan_art`, `source`). Run `scripts/check.sh --fast`. The build re-saves every photo as a 1200 px WebP
without metadata and points `prints.json` at it. The newest successful print with a photo becomes the home-page hero.

## Publish-ready build

`scripts/build_site.py --check-links` writes `dist/` (pages, WebP media, viewer meshes, robots.txt, sitemap.xml for
`https://lovespark.love/3d-agentic-studio/`) and stages the download files in `dist/release/` with SHA256SUMS.
Preview: `python3 -m http.server 8779 --bind 127.0.0.1 --directory dist`.

## Publishing (live since 2026-11-08)

- **Site:** `dist/` without `release/` is copied into the `3d-agentic-studio/` folder of `Joona-t/Joona-t.github.io`
  (GitHub Pages, `lovespark.love`).
- **Print files:** GitHub Release `v0.8.3` on this repo (175 files). Pages link there.

**To ship an update** (for example new print photos):

1. `scripts/check.sh`: must end "check: all green".
2. If any print file changed, make a new release tag and upload the changed `dist/release/*` files; otherwise keep the last tag.
   The sculptures downloads (`data/sculptures.json`) are read from the `3d-prints` worktrees that sit beside this repo
   (`../forge-print-archive`, `../3dp-koi`, `../3dp-pantheon`) and from `downloads/` (git-ignored); the build stops if one is missing.
3. `python3 scripts/build_site.py --check-links --release-base https://github.com/Joona-t/3d-agentic-studio/releases/download/<tag>/`
   (system `python3`: the venv's Python failed every HTTPS request in the link check on 2026-11-08).
4. Copy `dist/` (no `release/`) over `3d-agentic-studio/` in `Joona-t.github.io` on a branch (from a worktree on
   `origin/main`: its main checkout is often on another session's branch), commit, run the `~/CLAUDE.md` pre-push grep,
   run its `scripts/verify_site.py --runs 3`, open a PR and merge with its `scripts/merge_pr.sh <pr>` (it refuses without a
   passing run on that commit). Wait for the Pages build, then check the live pages on desktop and at 375 px.
5. Commit and push this repo, and add a line to the Shipped list in `~/NOW.md`.

## Tools kept out of the site

`tools/paint/`: the colour studio (click-to-paint, brush, height colour changes, Bambu 3MF export with real filament
settings) and its Bambu-Studio-backed tests. Taken off the site on 2026-10-31; see its README.

## Licences

Code: MIT (`LICENSE`). Artwork and models: fan art, personal non-commercial use (`ARTWORK-LICENSE.md`); the IH1 phone
case is our own design, CC BY 4.0. three.js: MIT (`vendor/THREE-LICENSE.txt`). Fonts: SIL OFL 1.1 (`fonts/OFL-*.txt`).
