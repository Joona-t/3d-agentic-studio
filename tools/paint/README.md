# Paint tool (off the site since 2026-10-31)

The colour studio: click-to-paint connected pieces, a brush, height colour changes, share links and a Bambu Studio
3MF export with real filament settings (`bambu-templates/`). It was 40% of the site's JavaScript and served
re-printing our exact files in other colours, which is not what the site is for (plan 2026-10-30, Step 4).

Kept here for Joona's own prints. `colourstudio.js` expects the old `viewer.js` API (vertex-colour slots,
`setMode`, `onPick`); that viewer is in git history before this date (`git show f9d3cce:js/viewer.js`).
`test/paint.test.mjs` needs Bambu Studio installed. `bambu_templates.py` regenerates the templates with the Bambu CLI.
