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

The site has one light theme and its own fonts, so width is the only axis.

## Run it

1. `python3 scripts/build_site.py && cp scripts/layout_check.js dist/_layout_check.js`
2. `python3 scripts/serve_gz.py dist 8779`, open http://localhost:8779/ and paste `layout_check_run.js` into the console
   (it loads each page in a hidden frame of each width, as tall as the page, and runs the check as a same-origin
   script, which the site's CSP allows; `eval` is blocked).
3. Pass = `total: 0`. The same run repeats the self-tests below; each must report problems.

## Proof it can fail (2026-12-03)

| Self-test | Problems |
|---|---|
| BUG-011 undone (download buttons without wrapping, phone-cases at 320 px) | 6 |
| Sculptures: no gap under the video box (`.piece-info` margin 0, the defect this check first missed) | 1 |
| Anime plaques: caption touching the photo board (`.board + p` margin 0, found by this check) | 1 |
| Heading pulled over the lead text | 2 |
