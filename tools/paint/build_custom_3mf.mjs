// Build a Bambu 3MF from part STLs with the site's own writer (js/export3mf.js), one part per filament.
// Run: node scripts/build_custom_3mf.mjs manifest.json
//   manifest: {title, template (path to a {project_settings} JSON), colours: four '#RRGGBB', out, parts: [{name, filament, stl}]}, paths repo-relative
import { readFileSync, writeFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build3mf } from '../js/export3mf.js';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');   // manifest paths are repo-relative

function stl(path) {
  const b = readFileSync(path), dv = new DataView(b.buffer, b.byteOffset, b.byteLength), n = dv.getUint32(80, true);
  if (84 + n * 50 !== b.length) throw new Error(`${path}: not a binary STL`);
  const pos = new Float32Array(n * 9);
  for (let t = 0; t < n; t++) for (let k = 0; k < 9; k++) pos[t * 9 + k] = dv.getFloat32(84 + t * 50 + 12 + k * 4, true);
  return pos;
}

const m = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const parts = m.parts.map(p => ({ name: p.name, filament: p.filament, positions: stl(join(ROOT, p.stl)) }));
writeFileSync(join(ROOT, m.out), await build3mf({ parts, template: JSON.parse(readFileSync(join(ROOT, m.template), 'utf8')), colours: m.colours, title: m.title }));
console.log('wrote', m.out, parts.map(p => `${p.name}: ${p.positions.length / 9} tris`).join(', '));
