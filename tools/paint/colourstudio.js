// Colour studio: the colour tools docked under an open print. Four AMS slots chosen from Bambu Lab's official colour
// list (data/bambu-colours.json), a slot per part, click-to-paint connected pieces, a brush for one-piece parts,
// palettes, surprise and sweep, height colour changes, undo/redo, a share link and a printable Bambu 3MF download.
import { build3mf, splitBySlot } from './export3mf.js';

const E = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const toast = m => window.studioToast?.(m);

let catalogue = null;
export async function loadColours() {
  if (catalogue) return catalogue;
  const r = await fetch('data/bambu-colours.json');
  if (!r.ok) throw new Error('colour list missing: HTTP ' + r.status);
  catalogue = await r.json();
  catalogue.byId = new Map();
  for (const line of catalogue.lines) for (const c of line.colours) {
    // Bambu lists Clear as black at zero opacity: show it as pale glass, not as black
    const colors = c.alpha?.[0] === 0 ? ['#E6EEF0'] : c.colors;
    catalogue.byId.set(`${line.type}|${c.code}`, { ...c, colors, line: line.type, id: `${line.type}|${c.code}` });
  }
  catalogue.ids = [...catalogue.byId.keys()];
  return catalogue;
}
function nearest(hex, lines) {
  const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const [r, g, b] = rgb(hex);
  let best = null, bd = 1e9;
  for (const c of catalogue.byId.values()) {
    if (lines && !lines.includes(c.line)) continue;
    const [R, G, B] = rgb(c.colors[0]), d = (r - R) ** 2 + (g - G) ** 2 + (b - B) ** 2;
    if (d < bd) { bd = d; best = c.id; }
  }
  return best;
}
const byName = (line, name) => [...catalogue.byId.values()].find(c => c.line === line && c.name === name)?.id;

// Palettes by official names (resolved against the list at runtime; a palette with a missing colour is skipped).
const PALETTES = [
  ['Sakura', [['PLA Matte', 'Sakura Pink'], ['PLA Matte', 'Scarlet Red'], ['PLA Matte', 'Ivory White'], ['PLA Matte', 'Lilac Purple']]],
  ['Persimmon', [['PLA Basic', 'Pumpkin Orange'], ['PLA Matte', 'Mandarin Orange'], ['PLA Basic', 'Sunflower Yellow'], ['PLA Matte', 'Dark Brown']]],
  ['Neon night', [['PLA Basic', 'Magenta'], ['PLA Basic', 'Cyan'], ['PLA Basic', 'Bright Green'], ['PLA Basic', 'Black']]],
  ['Crimson gold', [['PLA Matte', 'Dark Red'], ['PLA Basic', 'Gold'], ['PLA Basic', 'Black'], ['PLA Matte', 'Ivory White']]],
  ['Ocean', [['PLA Matte', 'Ice Blue'], ['PLA Matte', 'Marine Blue'], ['PLA Matte', 'Dark Blue'], ['PLA Matte', 'Bone White']]],
  ['Silk treasure', [['PLA Silk+', 'Gold'], ['PLA Silk+', 'Rose Gold'], ['PLA Silk+', 'Champagne'], ['PLA Silk+', 'Titan Gray']]],
  ['TPU pop', [['TPU for AMS', 'Neon Green'], ['TPU for AMS', 'Black'], ['TPU for AMS', 'White'], ['TPU for AMS', 'Red']]],
  ['TPU calm', [['TPU for AMS', 'Blue'], ['TPU for AMS', 'White'], ['TPU for AMS', 'Gray'], ['TPU for AMS', 'Yellow']]],
];

function rng(seed) { return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
// run-length encoding of small integer arrays for share links: "value*count,value*count"
const rle = a => { const o = []; for (let i = 0; i < a.length;) { let j = i; while (j < a.length && a[j] === a[i]) j++; o.push(j - i > 1 ? `${a[i]}*${(j - i).toString(36)}` : `${a[i]}`); i = j; } return o.join('.'); };
const unrle = (s, n) => { const a = new Uint8Array(n); let i = 0; for (const tok of s.split('.')) { const [v, c] = tok.split('*'); const k = c ? parseInt(c, 36) : 1; a.fill(+v, i, Math.min(n, i + k)); i += k; } return a; };

/**
 * opts: { container, viewer, parts: [{label}], lines (filament lines allowed), presets: [{label, hexes: [4]}],
 *         layerHeight, maxZ, family ('plaque'|'bookmark'|'case'), exportFiles(state) -> [{filename, title, parts: [{part, name, transform?}]}],
 *         shareKey (string identifying the model in links), onChange? }
 */
export async function createColourStudio(opts) {
  const cat = await loadColours();
  const lines = opts.lines || cat.lines.map(l => l.type).filter(t => t.startsWith('PLA') || t === 'PETG Translucent');
  // matching a hex (file colours, setSlotHex) stays on PLA: PETG only goes in a slot when someone picks it
  const hexLines = lines.filter(t => !t.startsWith('PETG'));
  const V = opts.viewer;
  const root = opts.container;
  const S = {
    slots: [0, 1, 2, 3].map(i => nearest((opts.presets?.[0]?.hexes || ['#F7D959', '#DE4343', '#FFFFFF', '#000000'])[i], hexLines)),
    partSlot: opts.parts.map((_, i) => Math.min(3, i)),       // 0-based slot per part
    pieceSlot: [], triPaint: [],                                // per part: Uint8Array (0 = inherit, 1-4)
    bands: [], mode: 'none', brush: 1, radius: 3, seed: 1, focus: -1,
  };
  const undo = [], redo = [];
  const hexOf = s => cat.byId.get(S.slots[s]).colors[0];

  // ---------- state <-> viewer ----------
  // one main slot per part the viewer loaded (a plaque may have a third part, e.g. orange stars); new parts start in
  // their own slot (part i -> slot i + 1, at most slot 4), existing choices are kept
  function fitParts() {
    while (S.partSlot.length < V.parts.length) S.partSlot.push(Math.min(3, S.partSlot.length));
    S.partSlot.length = Math.max(V.parts.length, 1);
  }
  function ensureArrays() {
    fitParts();
    V.parts.forEach((p, i) => {
      if (!S.pieceSlot[i] || S.pieceSlot[i].length !== p.pieces.count) S.pieceSlot[i] = new Uint8Array(p.pieces.count);
      if (!S.triPaint[i] || S.triPaint[i].length !== p.triSlot.length) S.triPaint[i] = new Uint8Array(p.triSlot.length);
    });
  }
  function effective(i) {
    const p = V.parts[i], tp = S.triPaint[i], ps = S.pieceSlot[i], base = S.partSlot[i] + 1, out = new Uint8Array(p.triSlot.length);
    for (let t = 0; t < out.length; t++) out[t] = tp[t] || ps[p.pieces.triPiece[t]] || base;
    return out;
  }
  function pushAll() {
    if (!V.parts.length) return;
    ensureArrays();
    V.setSlotColours([0, 1, 2, 3].map(hexOf));
    V.parts.forEach((_, i) => V.setTriSlots(i, effective(i)));
    V.setBands(S.bands.map(b => ({ z: b.z, color: hexOf(b.slot) })));
    updateCounts(); updateSummary(); opts.onChange?.(S);
  }
  function snapshot() { return { slots: [...S.slots], partSlot: [...S.partSlot], pieceSlot: S.pieceSlot.map(a => a.slice()), triPaint: S.triPaint.map(a => a.slice()), bands: S.bands.map(b => ({ ...b })) }; }
  function restore(s) { S.slots = [...s.slots]; S.partSlot = [...s.partSlot]; S.pieceSlot = s.pieceSlot.map(a => a.slice()); S.triPaint = s.triPaint.map(a => a.slice()); S.bands = s.bands.map(b => ({ ...b })); render(); pushAll(); }
  function record(before) { undo.push(before); if (undo.length > 40) undo.shift(); redo.length = 0; updateUndoButtons(); }

  // ---------- painting (called by the viewer) ----------
  let strokeBefore = null;
  function onPick(ev) {
    ensureArrays();
    if (ev.kind === 'stroke-start') { strokeBefore = snapshot(); return; }
    if (ev.kind === 'stroke-end') { if (strokeBefore) record(strokeBefore); strokeBefore = null; updateCounts(); return; }
    if (ev.kind === 'brush') {
      const tp = S.triPaint[ev.part]; for (const t of ev.tris) tp[t] = ev.slot;
      V.setTrianglesSlot(ev.part, ev.tris, ev.slot); return;
    }
    if (ev.kind === 'piece') paintPiece(ev.part, ev.piece, S.brush);
  }
  function paintPiece(i, piece, slot) {
    const before = snapshot();
    S.pieceSlot[i][piece] = slot;
    const tris = V.trianglesOfPiece(i, piece), tp = S.triPaint[i];
    for (const t of tris) tp[t] = 0;                        // a piece click wins over earlier brush strokes inside it
    V.setTrianglesSlot(i, tris, slot);
    record(before); updateCounts(); updateSummary();
    announce(`${V.parts[i].label}, piece ${piece + 1} of ${V.parts[i].pieces.count}: slot ${slot}, ${cat.byId.get(S.slots[slot - 1]).name}`);
  }
  const live = document.createElement('p'); live.className = 'sr-only'; live.setAttribute('aria-live', 'polite');
  const announce = m => { live.textContent = m; };

  // keyboard painting on the canvas: arrows step through pieces, 1-4 paint, Enter paints with the active brush
  const order = () => V.parts.flatMap((p, i) => Array.from({ length: p.pieces.count }, (_, k) => [i, k]));
  opts.canvas.addEventListener('keydown', e => {
    if (S.mode !== 'piece') return;
    const list = order(); if (!list.length) return;
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') S.focus = (S.focus + 1) % list.length;
    else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') S.focus = (S.focus - 1 + list.length) % list.length;
    else if (['1', '2', '3', '4'].includes(e.key) && S.focus >= 0) { const [i, k] = list[S.focus]; paintPiece(i, k, +e.key); e.preventDefault(); return; }
    else if ((e.key === 'Enter' || e.key === ' ') && S.focus >= 0) { const [i, k] = list[S.focus]; paintPiece(i, k, S.brush); e.preventDefault(); return; }
    else return;
    e.preventDefault();
    const [i, k] = list[S.focus]; V.setHover(i, k);
    announce(`${V.parts[i].label}, piece ${k + 1} of ${V.parts[i].pieces.count}, now slot ${(S.triPaint[i].length && S.pieceSlot[i][k]) || S.partSlot[i] + 1}. Press 1 to 4 to paint.`);
  });

  // ---------- creative tools ----------
  function piecedParts() { return V.parts.map((p, i) => [p, i]).filter(([p]) => p.pieces.count > 1); }
  function surprise() {
    const before = snapshot(); S.seed = (S.seed * 48271) % 2147483647 || 7; const r = rng(S.seed);
    for (const [p, i] of piecedParts()) for (let k = 0; k < p.pieces.count; k++) S.pieceSlot[i][k] = 1 + Math.floor(r() * 4);
    record(before); pushAll(); toast(`Surprise #${S.seed % 10000}: every piece got a random slot`);
  }
  function sweep(dir) {
    const before = snapshot();
    for (const [p, i] of piecedParts()) {
      const c = p.centres, n = p.pieces.count, val = new Float64Array(n);
      let cx = 0, cy = 0; for (let k = 0; k < n; k++) { cx += c[k * 3] / n; cy += c[k * 3 + 1] / n; }
      for (let k = 0; k < n; k++) val[k] = dir === 'down' ? -c[k * 3 + 1] : dir === 'across' ? c[k * 3] : Math.hypot(c[k * 3] - cx, c[k * 3 + 1] - cy);
      const sorted = [...val].sort((a, b) => a - b);
      for (let k = 0; k < n; k++) { const rank = sorted.indexOf(val[k]) / Math.max(1, n - 1); S.pieceSlot[i][k] = 1 + Math.min(3, Math.floor(rank * 4)); }
    }
    record(before); pushAll(); toast('Sweep applied: pieces coloured in four steps');
  }
  function fillPart(i, slot) {
    const before = snapshot(); S.partSlot[i] = slot - 1; S.pieceSlot[i].fill(0); S.triPaint[i].fill(0); record(before); pushAll();
  }
  function resetAll() {
    const before = snapshot();
    S.partSlot = V.parts.map((_, i) => Math.min(3, i)); S.pieceSlot.forEach(a => a.fill(0)); S.triPaint.forEach(a => a.fill(0)); S.bands = [];
    record(before); render(); pushAll();
  }

  // ---------- share link ----------
  function shareString() {
    const o = { s: S.slots.map(id => cat.ids.indexOf(id)), p: S.partSlot, b: S.bands.map(b => [b.z, b.slot]) };
    o.q = S.pieceSlot.map(a => a.some(Boolean) ? rle(a) : '');
    const brush = S.triPaint.map(a => a.some(Boolean) ? rle(a) : '');
    if (brush.join('').length < 6000) o.t = brush;
    return 'paint=' + btoa(JSON.stringify(o)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }
  function applyShare(str) {
    try {
      const m = /paint=([\w-]+)/.exec(str); if (!m) return false;
      const o = JSON.parse(atob(m[1].replace(/-/g, '+').replace(/_/g, '/')));
      ensureArrays();
      // a link is untrusted input: keep only well-formed values (slot 0-3, catalogue index, height on a layer)
      const slot = v => Number.isInteger(v) && v >= 0 && v <= 3 ? v : null, list = v => Array.isArray(v) ? v : [];
      const h = opts.layerHeight, rle4 = (str, n) => { if (typeof str !== 'string' || !/^[0-4](\*[0-9a-z]+)?(\.[0-4](\*[0-9a-z]+)?)*$/.test(str)) return null; return unrle(str, n); };
      S.slots = S.slots.map((id, i) => { const k = list(o.s)[i]; return Number.isInteger(k) && k >= 0 && k < cat.ids.length && lines.includes(cat.byId.get(cat.ids[k]).line) ? cat.ids[k] : id; });
      S.partSlot = S.partSlot.map((p, i) => slot(list(o.p)[i]) ?? p);
      S.bands = list(o.b).slice(0, 3).filter(b => Array.isArray(b) && Number.isFinite(b[0]) && slot(b[1]) !== null)
        .map(([z, sl]) => ({ z: +Math.min(opts.maxZ, Math.max(h, Math.round(z / h) * h)).toFixed(3), slot: sl }));
      list(o.q).forEach((str, i) => { const a = str && S.pieceSlot[i] && rle4(str, S.pieceSlot[i].length); if (a) S.pieceSlot[i] = a; });
      list(o.t).forEach((str, i) => { const a = str && S.triPaint[i] && rle4(str, S.triPaint[i].length); if (a) S.triPaint[i] = a; });
      render(); pushAll(); toast('Colours loaded from the link'); return true;
    } catch { toast('That colour link could not be read'); return false; }
  }

  // ---------- download ----------
  let templates = {};
  async function download() {
    const btn = root.querySelector('[data-download]'); btn.disabled = true; btn.textContent = 'Building 3MF…';
    try {
      if (!templates[opts.family]) { const r = await fetch(`data/bambu-templates/${opts.family}.json`); if (!r.ok) throw new Error('printer settings missing'); templates[opts.family] = await r.json(); }
      ensureArrays();
      const colours = [0, 1, 2, 3].map(hexOf);
      for (const file of opts.exportFiles(S)) {
        const parts = [];
        for (const fp of file.parts) {
          const p = V.parts[fp.part], src = p.geo.getAttribute('position').array;
          const pos = fp.transform ? fp.transform(src) : src;
          const eff = effective(fp.part), base = S.partSlot[fp.part] + 1;
          if (S.triPaint[fp.part].some(Boolean)) {
            // brushed: keep the part whole and store the brush as Bambu colour painting
            const paint = new Uint8Array(eff.length); for (let t = 0; t < eff.length; t++) paint[t] = eff[t] === base ? 0 : eff[t];
            parts.push({ name: fp.name, filament: base, positions: pos, paint });
          } else {
            for (const sp of splitBySlot(pos, eff)) parts.push({ name: sp.filament === base ? fp.name : `${fp.name} · slot ${sp.filament}`, filament: sp.filament, positions: sp.positions });
          }
        }
        const bytes = await build3mf({ parts, template: templates[opts.family], colours, title: file.title, filamentLines: S.slots.map(id => cat.byId.get(id).line) });
        const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([bytes], { type: 'model/3mf' })); a.download = file.filename;
        document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
        await new Promise(r => setTimeout(r, 400));   // several files: browsers drop clicks that come too close together
      }
      toast('3MF ready: open it in Bambu Studio and pick your real spools');
      root.querySelector('[data-download-msg]').textContent = 'Downloaded. Height colour changes are not in the file: add them with the layer slider in Bambu Studio.';
    } catch (e) {
      root.querySelector('[data-download-msg]').textContent = e.message;
      toast('Could not build the 3MF');
    } finally { btn.disabled = false; btn.textContent = 'Download as Bambu 3MF'; }
  }

  // ---------- UI ----------
  const optionsHtml = lines.map(t => {
    const line = cat.lines.find(l => l.type === t); if (!line) return '';
    return `<optgroup label="${E(t)}">${line.colours.map(c => `<option value="${E(t)}|${E(c.code)}">${E(c.name)}${c.kind !== 'single' ? ' (' + c.kind + ')' : ''} · ${E(c.code)}</option>`).join('')}</optgroup>`;
  }).join('');
  const palettes = PALETTES.map(([name, cols]) => [name, cols.map(([l, n]) => byName(l, n))]).filter(([, ids]) => ids.every(id => id && lines.includes(cat.byId.get(id).line)));
  const swatchBg = id => { const c = cat.byId.get(id); return c.colors.length > 1 ? `linear-gradient(135deg, ${c.colors.join(', ')})` : c.colors[0]; };
  const slotOptions = n => [0, 1, 2, 3].map(i => `<option value="${i}"${i === n ? ' selected' : ''}>Slot ${i + 1}</option>`).join('');

  function render() {
    const a = document.activeElement, keep = a && root.contains(a) ? [...a.attributes].find(x => x.name.startsWith('data-')) : null;
    const pieced = V.parts.some(p => p.pieces.count > 1), single = V.parts.some(p => p.pieces.count === 1);
    root.innerHTML = `
      <div class="cs-head"><h3>🎨 Colour studio</h3><span class="small muted">Four AMS slots, every official Bambu Lab colour. Click a piece to paint it.</span></div>
      <div class="cs-row cs-modes">
        <div class="seg" role="group" aria-label="Tool">
          <button type="button" data-mode="none" aria-pressed="${S.mode === 'none'}">✋ Rotate</button>
          <button type="button" data-mode="piece" aria-pressed="${S.mode === 'piece'}" ${pieced ? '' : 'disabled'}>🎯 Paint pieces</button>
          <button type="button" data-mode="brush" aria-pressed="${S.mode === 'brush'}">🖌️ Brush</button>
        </div>
        ${S.mode === 'brush' ? `<label class="cs-inline">Size <input type="range" min="1" max="12" step="0.5" value="${S.radius}" data-radius aria-label="Brush size in mm"> <span>${S.radius} mm</span></label>` : ''}
        <span class="cs-spacer"></span>
        <button type="button" class="btn btn-sm" data-undo aria-label="Undo">↶ Undo</button>
        <button type="button" class="btn btn-sm" data-redo aria-label="Redo">↷ Redo</button>
        <button type="button" class="btn btn-sm btn-ghost" data-reset>Reset</button>
      </div>
      <p class="small cs-hint">${S.mode === 'piece' ? 'Click or tap a piece to give it the chosen slot. Drag to rotate. Keyboard: focus the model, arrow keys step through pieces, 1–4 paint.' : S.mode === 'brush' ? 'Drag on the model to paint. Right-drag or two fingers rotate. Works best on finely detailed parts like the case plates.' : 'Pick a tool to colour the print. Every colour is a real Bambu Lab filament.'}</p>
      <div class="cs-slots" role="radiogroup" aria-label="Brush colour (AMS slot)">${S.slots.map((id, i) => `
        <div class="cs-slot${S.brush === i + 1 ? ' on' : ''}">
          <button type="button" class="cs-swatch" role="radio" aria-checked="${S.brush === i + 1}" data-brush="${i + 1}" style="background:${swatchBg(id)}" aria-label="Use slot ${i + 1} as the brush: ${E(cat.byId.get(id).name)}"><span>${i + 1}</span></button>
          <div class="cs-slot-body"><select data-slot="${i}" aria-label="Filament in AMS slot ${i + 1}">${optionsHtml}</select><span class="small muted" data-count="${i}"></span></div>
        </div>`).join('')}</div>
      <div class="cs-row cs-parts">${V.parts.map((p, i) => `
        <label class="cs-inline"><span><strong>${E(p.label)}</strong> <span class="muted small">${p.pieces.count > 1 ? p.pieces.count + ' pieces' : 'one piece'}</span></span>
          <select data-part="${i}" aria-label="Main slot for ${E(p.label)}">${slotOptions(S.partSlot[i])}</select></label>`).join('')}</div>
      <div class="cs-row">
        <label class="cs-inline">Palette <select data-palette aria-label="Fill the four slots from a palette"><option value="">Choose…</option>
          ${(opts.presets || []).map((p, k) => `<option value="preset:${k}">${E(p.label)} (file colours)</option>`).join('')}
          ${palettes.map(([n], k) => `<option value="pal:${k}">${E(n)}</option>`).join('')}</select></label>
        ${pieced ? `<button type="button" class="btn btn-sm" data-surprise>🎲 Surprise me</button>
        <label class="cs-inline">Sweep <select data-sweep aria-label="Colour pieces in four steps"><option value="">Choose…</option><option value="down">Top to bottom</option><option value="across">Left to right</option><option value="out">Centre outwards</option></select></label>` : ''}
      </div>
      <details class="cs-more"${S.bands.length ? ' open' : ''}><summary>Change colour at a height</summary>
        ${S.bands.map((b, k) => `<div class="cs-row"><label class="cs-inline">From <input type="number" min="${opts.layerHeight}" max="${opts.maxZ}" step="${opts.layerHeight}" value="${E(b.z)}" data-band-z="${k}" aria-label="Height in mm for colour change ${k + 1}"> mm</label>
          <label class="cs-inline">use <select data-band-slot="${k}" aria-label="Slot for colour change ${k + 1}">${slotOptions(b.slot)}</select></label>
          <button type="button" class="btn btn-sm btn-ghost" data-band-del="${k}">Remove</button></div>`).join('')}
        ${S.bands.length < 3 ? '<button type="button" class="btn btn-sm" data-band-add>Add a colour change</button>' : ''}
        <p class="small muted">Snaps to the ${opts.layerHeight} mm layers. Height 0 is the side on the bed; this print is ${opts.maxZ} mm tall.</p>
      </details>
      <div class="cs-row cs-out">
        <button type="button" class="btn btn-sm btn-primary" data-download>Download as Bambu 3MF</button>
        <button type="button" class="btn btn-sm" data-share>Copy share link</button>
        <button type="button" class="btn btn-sm btn-ghost" data-copy-ams>Copy AMS setup</button>
      </div>
      <p class="small" data-download-msg aria-live="polite"></p>
      ${petgNote()}
      <p class="small" data-summary></p>
      <p class="small muted">${E(cat.note)}${single ? ' One-piece parts can be painted with the brush.' : ''}</p>`;
    root.appendChild(live);
    root.querySelectorAll('[data-slot]').forEach(s => { s.value = S.slots[+s.dataset.slot]; });
    if (keep) root.querySelector(`[${keep.name}="${CSS.escape(keep.value)}"]`)?.focus();
    wire(); updateCounts(); updateSummary(); updateUndoButtons();
  }
  function wire() {
    const q = s => root.querySelectorAll(s);
    q('[data-mode]').forEach(b => b.addEventListener('click', () => { S.mode = b.dataset.mode; V.setMode(S.mode, { slot: S.brush, radius: S.radius }); render(); }));
    q('[data-brush]').forEach(b => b.addEventListener('click', () => { S.brush = +b.dataset.brush; V.setMode(S.mode, { slot: S.brush, radius: S.radius }); render(); }));
    q('[data-slot]').forEach(s => s.addEventListener('change', () => { const before = snapshot(); S.slots[+s.dataset.slot] = s.value; record(before); render(); pushAll(); }));
    q('[data-part]').forEach(s => s.addEventListener('change', () => fillPart(+s.dataset.part, +s.value + 1)));
    q('[data-radius]').forEach(r => r.addEventListener('input', () => { S.radius = +r.value; r.nextElementSibling.textContent = S.radius + ' mm'; V.setMode(S.mode, { radius: S.radius }); }));
    q('[data-palette]').forEach(s => s.addEventListener('change', () => {
      const [kind, k] = s.value.split(':'); if (!kind) return;
      const before = snapshot();
      S.slots = kind === 'preset' ? opts.presets[+k].hexes.map(h => nearest(h, hexLines)) : [...palettes[+k][1]];
      record(before); render(); pushAll(); opts.onPreset?.(kind === 'preset' ? opts.presets[+k] : null);
    }));
    q('[data-surprise]').forEach(b => b.addEventListener('click', surprise));
    q('[data-sweep]').forEach(s => s.addEventListener('change', () => { if (s.value) sweep(s.value); s.value = ''; }));
    q('[data-undo]').forEach(b => b.addEventListener('click', () => { const s = undo.pop(); if (s) { redo.push(snapshot()); restore(s); } }));
    q('[data-redo]').forEach(b => b.addEventListener('click', () => { const s = redo.pop(); if (s) { undo.push(snapshot()); restore(s); } }));
    q('[data-reset]').forEach(b => b.addEventListener('click', resetAll));
    q('[data-band-add]').forEach(b => b.addEventListener('click', () => {
      const before = snapshot(), h = opts.layerHeight, last = S.bands.length ? S.bands[S.bands.length - 1].z : 0;
      S.bands.push({ z: +Math.min(opts.maxZ, Math.max(h, Math.round((last + (opts.maxZ - last) / 2) / h) * h)).toFixed(3), slot: Math.min(3, S.bands.length + 2) });
      record(before); render(); pushAll();
    }));
    q('[data-band-z]').forEach(inp => inp.addEventListener('change', () => {
      const k = +inp.dataset.bandZ, h = opts.layerHeight, z = Math.min(opts.maxZ, Math.max(h, Math.round(Number(inp.value) / h) * h));
      S.bands[k].z = +z.toFixed(3); inp.value = S.bands[k].z; pushAll();
    }));
    q('[data-band-slot]').forEach(s => s.addEventListener('change', () => { S.bands[+s.dataset.bandSlot].slot = +s.value; pushAll(); }));
    q('[data-band-del]').forEach(b => b.addEventListener('click', () => { S.bands.splice(+b.dataset.bandDel, 1); render(); pushAll(); }));
    q('[data-download]').forEach(b => b.addEventListener('click', download));
    q('[data-share]').forEach(b => b.addEventListener('click', async () => {
      const url = opts.shareUrl(shareString());
      try { await navigator.clipboard.writeText(url); toast('Share link copied'); } catch { window.prompt('Copy your colour link:', url); }
    }));
    q('[data-copy-ams]').forEach(b => b.addEventListener('click', async () => {
      try { await navigator.clipboard.writeText(summary()); toast('AMS setup copied'); } catch { window.prompt('Copy the AMS setup:', summary()); }
    }));
  }
  function counts() {
    const c = [0, 0, 0, 0];
    V.parts.forEach((p, i) => { if (!S.pieceSlot[i]) return; for (let k = 0; k < p.pieces.count; k++) c[(S.pieceSlot[i][k] || S.partSlot[i] + 1) - 1]++; });
    return c;
  }
  function updateCounts() {
    const c = counts(), brushed = new Set(S.triPaint.flatMap(a => [...new Set(a)]));
    root.querySelectorAll('[data-count]').forEach(el => {
      const k = +el.dataset.count, n = c[k], b = brushed.has(k + 1);
      el.textContent = n ? `${n} piece${n > 1 ? 's' : ''}${b ? ' + brush' : ''}` : b ? 'brush strokes' : 'not used yet';
    });
  }
  function used() {
    const u = new Set(S.bands.map(b => b.slot + 1));
    V.parts.forEach((_, i) => { if (S.pieceSlot[i]) for (const s of effective(i)) u.add(s); });
    return u;
  }
  function summary() {
    const u = used();
    return S.slots.map((id, i) => { const c = cat.byId.get(id); return `Slot ${i + 1}: ${c.line} ${c.name} (${c.code})${u.has(i + 1) ? '' : ' (unused)'}`; }).join('; ') +
      '. ' + V.parts.map((p, i) => `${p.label} → slot ${S.partSlot[i] + 1}`).join('; ') +
      (S.bands.length ? '; ' + [...S.bands].sort((a, b) => a.z - b.z).map(b => `from ${b.z} mm → slot ${b.slot + 1}`).join('; ') : '') + '.';
  }
  function petgNote() {
    const p = S.slots.map((id, i) => cat.byId.get(id).line.startsWith('PETG') ? i + 1 : 0).filter(Boolean);
    return p.length ? `<p class="small">PETG in slot ${p.join(' and ')}: print on the Textured PEI plate (the 3MF is set to it). PETG sticks only weakly to PLA, so print a small test piece first.</p>` : '';
  }
  function updateSummary() { const el = root.querySelector('[data-summary]'); if (el) el.textContent = summary(); }
  function updateUndoButtons() { const u = root.querySelector('[data-undo]'), r = root.querySelector('[data-redo]'); if (u) u.disabled = !undo.length; if (r) r.disabled = !redo.length; }

  render();
  return {
    state: S, onPick, render, applyShare, shareString,
    /** call after the viewer loaded a model */
    modelLoaded() { S.pieceSlot = []; S.triPaint = []; undo.length = 0; redo.length = 0; S.focus = -1; fitParts(); V.setMode(S.mode, { slot: S.brush, radius: S.radius }); render(); pushAll(); },
    setPreset(hexes) { S.slots = hexes.map(h => nearest(h, hexLines)); render(); pushAll(); },
    /** put the official colour nearest to hex into slot i (0-based) */
    setSlotHex(i, hex) { S.slots[i] = nearest(hex, hexLines); render(); pushAll(); },
  };
}
