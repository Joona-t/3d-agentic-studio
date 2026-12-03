# Layout check (`layout_check.js`)

Finds what a person would see as broken, on every page at 1280, 768, 375 and 320 px:

| Code | Meaning |
|---|---|
| `hscroll` | the page scrolls sideways |
| `offright` | an element sticks out past the window (overflow inside a scroll box is fine as long as the box fits) |
| `clipped` | text cut off inside its own box |
| `overlap` | two pieces of text drawn over each other (text inside a scroll box is measured where it is visible) |
| `covered` | another element painted over a line of text (hit test along each line) |
| `cramped` | a line of text under 4 px from a bordered or hard-shadowed box it is not part of; tag pills are exempt |
| `topbar` | the theme button wrapped onto its own row under the logo |
| `contrast` | text below WCAG AA against what is behind it (4.5:1, or 3:1 for large text); translucent fills are composited, a gradient counts as its worst stop, text over a photo is skipped |

Axes: every page at 1280, 768, 375 and 320 px in all 7 themes (Studio, Glyph Cream, Glyph Basalt, Seoul Y2K, Gingham
Sticker, Holo Mochi, Neon Usagi), then every reading font in the Studio and Glyph Basalt themes at 1280 and 375 px.
Themes are where contrast breaks (BUG-812) and fonts are where headings collide (BUG-814).

## Run it

`node scripts/layout_check.mjs` (a step in `check.sh`). It serves `dist/`, opens headless Chrome over the DevTools
protocol, loads `layout_check_run.js` as a same-origin script (the CSP blocks `eval`), which opens each page in a frame
of each width, as tall as the page, and runs `layout_check.js` in it. It prints
`{runs, total, selftests, "page@width theme font": [problems]}` and exits 1 when `total` is not 0 or a self-test
reports 0. The two scripts it copies into `dist/` are removed on exit. A narrowed run:
`node scripts/layout_check.mjs '{"themes":["basalt"],"fonts":[],"fontThemes":[],"pages":["index"]}'`.

Why headless: in the desktop app's browser pane a hidden tab throttles timers and the matrix crawled (2026-12-04).

## Proof it can fail

Each self-test puts a real past defect back with a CSS override and must report problems.

| Self-test | Problems |
|---|---|
| long download names unwrapped (BUG-011 class) | 14 |
| no gap under the video box (BUG-808) | 1 |
| caption touching the board (BUG-809) | 1 |
| heading over the lead | 2 |
| pressed tab keeps #fff text in Glyph Basalt (BUG-812) | 1 |
| notice takes the theme ink in Neon Usagi (BUG-812) | 3 |
| OpenDyslexic headings at the base line-height (BUG-814) | 3 |
| logo mark takes the theme ink in Glyph Cream (BUG-812) | 1 |
| hero sticker takes the theme ink in Neon Usagi (BUG-812) | 1 |
| OpenDyslexic brand at full size on a phone (BUG-818) | 1 |

Older counts (2026-12-03, one theme): BUG-011 6, BUG-808 1, BUG-809 1, heading 2. BUG-011 now counts 14 because it runs
against the sculptures page's longer file names.
