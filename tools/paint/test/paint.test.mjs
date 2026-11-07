// Node tests for the paint tool: piece finding against independent counts, and 3MF exports sliced by Bambu Studio.
// Run: node test/paint.test.mjs   (needs Bambu Studio installed; writes into a temp folder)
import { readFileSync, writeFileSync, mkdtempSync, existsSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { gunzipSync } from 'node:zlib';
import { findPieces, pieceCentres } from '../pieces.js';
import { build3mf, splitBySlot, applyFilamentLines } from '../export3mf.js';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const BAMBU = '/Applications/BambuStudio.app/Contents/MacOS/BambuStudio';
const tmp = mkdtempSync(join(tmpdir(), 'paint-test-'));
let failed = 0;
const check = (ok, msg) => { console.log((ok ? 'PASS ' : 'FAIL ') + msg); if (!ok) failed++; };

function stl(path) {
  let b = readFileSync(join(ROOT, path));
  if (path.endsWith('.gz')) b = gunzipSync(b);
  const dv = new DataView(b.buffer, b.byteOffset, b.byteLength), n = dv.getUint32(80, true), pos = new Float32Array(n * 9);
  for (let t = 0; t < n; t++) for (let k = 0; k < 9; k++) pos[t * 9 + k] = dv.getFloat32(84 + t * 50 + 12 + k * 4, true);
  return pos;
}
const template = fam => JSON.parse(readFileSync(join(ROOT, `data/bambu-templates/${fam}.json`), 'utf8'));

// 1. piece counts must equal trimesh's split() counts measured independently on 2026-10-29
const expected = [
  ['assets/print-prototypes/CC_11_red_floor.stl', 25], ['assets/print-prototypes/CC_2_red_floor.stl', 80],
  ['assets/print-prototypes/CC_2_plaque_body.stl', 1], ['media/bookmarks/meshes/ichigo-e1.stl', 46],
  ['media/bookmarks/meshes/byakuya-e1.stl', 79], ['cases/iphone-14-pro-max/build/IH1_fibonacci_plate_assembled.stl', 1],
];
for (const [p, n] of expected) {
  const pos = stl(p), t0 = performance.now(), r = findPieces(pos), ms = performance.now() - t0;
  check(r.count === n, `${p.split('/').pop()}: ${r.count} pieces (expected ${n}), ${pos.length / 9} triangles, ${ms.toFixed(0)} ms`);
  const c = pieceCentres(pos, r.triPiece, r.count);
  check(c.every(Number.isFinite), `  piece centres finite (${r.count})`);
}

function slice(file) {
  const out = join(tmp, 'slice-' + file.split('/').pop());
  mkdirSync(out, { recursive: true });   // the Bambu CLI writes nothing if the output folder does not exist
  try { execFileSync(BAMBU, ['--datadir', join(tmp, 'bambu-data'), '--slice', '0', '--outputdir', out, file], { stdio: 'ignore' }); } catch { /* rc read from result.json */ }
  const rp = join(out, 'result.json');
  if (!existsSync(rp)) return { return_code: 'no result.json' };
  const r = JSON.parse(readFileSync(rp, 'utf8')), pl = (r.sliced_plates || [{}])[0];
  return { return_code: r.return_code, error: (r.error_string || '').trim(), warning: pl.warning_message || '',
           grams: (pl.filaments || []).map(f => +f.total_used_g.toFixed(2)), ids: (pl.filaments || []).map(f => f.id), hours: +((pl.total_predication || 0) / 3600).toFixed(2) };
}

// 2. part-per-colour exports, with the limits the Bambu CLI showed on the 256 mm A1 bed (prime tower beside the print)
async function plaqueExport(label, bodyP, floorP, ncol, filamentLines = []) {
  const body = stl(bodyP), floor = stl(floorP), { triPiece } = findPieces(floor);
  const slot = new Uint8Array(triPiece.length); for (let t = 0; t < slot.length; t++) slot[t] = ncol <= 2 ? 2 : 2 + (triPiece[t] % (ncol - 1));
  const parts = [{ name: 'Plaque body', filament: 1, positions: body }, ...splitBySlot(floor, slot).map(p => ({ ...p, name: `Floor slot ${p.filament}` }))];
  try {
    const bytes = await build3mf({ parts, template: template('plaque'), colours: ['#F7D959', '#DE4343', '#FFFFFF', '#000000'], title: label, filamentLines });
    const f = join(tmp, label + '.3mf'); writeFileSync(f, bytes); return slice(f);
  } catch (e) { return { refused: e.message }; }
}
{
  const r = await plaqueExport('cc11_195_four', 'assets/signature-prototype/CC_11_plaque_body.stl', 'assets/signature-prototype/CC_11_red_floor.stl', 4);
  check(r.return_code === 0 && !r.warning, `195 mm plaque, 4 colours: slices clean (rc ${r.return_code}, ${r.hours} h) ${r.error || ''}`);
  check(r.grams?.length === 4 && r.grams.every(g => g > 0), `  all 4 filaments used: ${JSON.stringify(r.grams)} g`);
  const r2 = await plaqueExport('cc11_225_two', 'assets/print-prototypes/CC_11_plaque_body.stl', 'assets/print-prototypes/CC_11_red_floor.stl', 2);
  check(r2.return_code === 0 && r2.grams?.length === 2 && r2.grams.every(g => g > 0), `225 mm plaque, 2 colours: slices clean, ${JSON.stringify(r2.grams)} g`);
  const r4 = await plaqueExport('cc11_225_four', 'assets/print-prototypes/CC_11_plaque_body.stl', 'assets/print-prototypes/CC_11_red_floor.stl', 4);
  check(!!r4.refused, `225 mm plaque, 4 colours: refused before download (the CLI shows a tower conflict) — "${(r4.refused || '').slice(0, 60)}…"`);
  // PETG Translucent in slots 3-4: Bambu refuses PETG on the Cool Plate (rc -61), so a clean slice also proves the plate switch
  const r5 = await plaqueExport('cc11_195_petg', 'assets/signature-prototype/CC_11_plaque_body.stl', 'assets/signature-prototype/CC_11_red_floor.stl', 4, [null, null, 'PETG Translucent', 'PETG Translucent']);
  check(r5.return_code === 0 && !r5.warning && r5.grams?.length === 4 && r5.grams.every(g => g > 0), `195 mm plaque, PLA + PETG Translucent: slices clean (rc ${r5.return_code}, ${r5.hours} h), ${JSON.stringify(r5.grams)} g ${r5.error || ''}`);
  const ps = JSON.parse(JSON.stringify(template('plaque').project_settings)); applyFilamentLines(ps, template('plaque'), [null, 'PETG Translucent']);
  check(JSON.stringify(ps.filament_type) === '["PLA","PETG","PLA","PLA"]' && ps.nozzle_temperature[1] === '245' && ps.curr_bed_type === 'Textured PEI Plate',
        `  PETG slot gets its own settings: ${ps.filament_type}, ${ps.nozzle_temperature} °C, ${ps.curr_bed_type}`);
  let refused = ''; try { applyFilamentLines(JSON.parse(JSON.stringify(template('case').project_settings)), template('case'), ['PETG Translucent']); } catch (e) { refused = e.message; }
  check(!!refused, `  PETG on a case template is refused: "${refused}"`);
}

// 3. colour painting on a one-piece part: the IH1 plate painted in four stripes by x position
{
  const plate = stl('cases/iphone-14-pro-max/build/IH1_fibonacci_plate.stl');   // print orientation: relief up
  const n = plate.length / 9; let minX = Infinity, maxX = -Infinity;
  for (let i = 0; i < plate.length; i += 3) { minX = Math.min(minX, plate[i]); maxX = Math.max(maxX, plate[i]); }
  const paint = new Uint8Array(n);
  for (let t = 0; t < n; t++) { const x = (plate[t * 9] + plate[t * 9 + 3] + plate[t * 9 + 6]) / 3; paint[t] = 1 + Math.min(3, Math.floor((x - minX) / (maxX - minX) * 4)); }
  const bytes = await build3mf({ parts: [{ name: 'Back plate', filament: 1, positions: plate, paint }], template: template('case'),
                                 colours: ['#90FF1A', '#000000', '#FFFFFF', '#ED0000'], title: 'IH1 plate painted' });
  const f = join(tmp, 'ih1_plate_painted.3mf'); writeFileSync(f, bytes);
  const r = slice(f);
  check(r.return_code === 0 && !r.warning, `painted plate export slices clean (rc ${r.return_code}, ${r.hours} h) ${r.error} ${r.warning}`);
  check(r.grams?.length === 4 && r.grams.every(g => g > 0), `  paint_color honoured, all 4 filaments used: ${JSON.stringify(r.grams)} g`);
}
// 4. paint code -> filament mapping: paint the middle band with only filament k; exactly filament k (and 1) may be used
{
  const plate = stl('cases/iphone-14-pro-max/build/IH1_fibonacci_plate.stl'), n = plate.length / 9;
  let minY = Infinity, maxY = -Infinity; for (let i = 1; i < plate.length; i += 3) { minY = Math.min(minY, plate[i]); maxY = Math.max(maxY, plate[i]); }
  for (const k of [2, 3, 4]) {
    const paint = new Uint8Array(n);
    for (let t = 0; t < n; t++) { const y = (plate[t * 9 + 1] + plate[t * 9 + 4] + plate[t * 9 + 7]) / 3; if (y > minY + (maxY - minY) * 0.4 && y < minY + (maxY - minY) * 0.6) paint[t] = k; }
    const cols = ['#90FF1A', '#000000', '#FFFFFF', '#ED0000'];
    const f = join(tmp, `map_${k}.3mf`);
    writeFileSync(f, await build3mf({ parts: [{ name: 'Back plate', filament: 1, positions: plate, paint }], template: template('case'), colours: cols, title: `map ${k}` }));
    const r = slice(f), g = r.grams || [];
    const used = (r.ids || []).filter((id, i) => g[i] > 0);     // filament ids as Bambu reports them (unused ones are left out)
    check(r.return_code === 0 && used.includes(1) && used.includes(k) && used.every(u => u === 1 || u === k), `paint code ${k} -> filament ${k} only: used ${JSON.stringify(used)}, ${JSON.stringify(g)} g`);
  }
}
console.log(`\n${failed ? failed + ' FAILED' : 'all passed'} · outputs in ${tmp}`);
process.exit(failed ? 1 : 0);
