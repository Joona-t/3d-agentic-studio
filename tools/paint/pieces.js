// Connected pieces of a triangle soup (STL): triangles that share a vertex position belong to the same piece.
// Pure functions, no DOM: used by the viewer and by the Node tests.

/**
 * @param {Float32Array} pos  xyz per vertex, 3 vertices per triangle (non-indexed, as STLLoader returns)
 * @returns {{triPiece: Uint32Array, count: number, sizes: Uint32Array}} piece id per triangle, pieces sorted largest first
 */
export function findPieces(pos) {
  const nTri = pos.length / 9;
  // 1. weld identical positions to vertex ids (exact float match: STL vertices of shared corners are bit-identical)
  const ids = new Uint32Array(nTri * 3);
  const map = new Map();
  const f = new Float32Array(1), u = new Uint32Array(f.buffer);
  const key = i => { f[0] = pos[i]; const a = u[0]; f[0] = pos[i + 1]; const b = u[0]; f[0] = pos[i + 2]; return a + ',' + b + ',' + u[0]; };
  for (let v = 0; v < nTri * 3; v++) {
    const k = key(v * 3);
    let id = map.get(k);
    if (id === undefined) { id = map.size; map.set(k, id); }
    ids[v] = id;
  }
  // 2. union-find over vertex ids, joining each triangle's three corners
  const parent = new Uint32Array(map.size);
  for (let i = 0; i < parent.length; i++) parent[i] = i;
  const find = x => { while (parent[x] !== x) { parent[x] = parent[parent[x]]; x = parent[x]; } return x; };
  for (let t = 0; t < nTri; t++) {
    const a = find(ids[t * 3]), b = find(ids[t * 3 + 1]), c = find(ids[t * 3 + 2]);
    if (a !== b) parent[b] = a;
    const a2 = find(a);
    if (a2 !== c) parent[c] = a2;
  }
  // 3. label pieces, then renumber largest-first so piece 0 is the biggest
  const rootLabel = new Map();
  const raw = new Uint32Array(nTri);
  for (let t = 0; t < nTri; t++) {
    const r = find(ids[t * 3]);
    let l = rootLabel.get(r);
    if (l === undefined) { l = rootLabel.size; rootLabel.set(r, l); }
    raw[t] = l;
  }
  const count = rootLabel.size;
  const rawSizes = new Uint32Array(count);
  for (let t = 0; t < nTri; t++) rawSizes[raw[t]]++;
  const order = [...rawSizes.keys()].sort((x, y) => rawSizes[y] - rawSizes[x]);
  const remap = new Uint32Array(count);
  order.forEach((old, i) => { remap[old] = i; });
  const triPiece = new Uint32Array(nTri), sizes = new Uint32Array(count);
  for (let t = 0; t < nTri; t++) { triPiece[t] = remap[raw[t]]; sizes[triPiece[t]]++; }
  return { triPiece, count, sizes };
}

/** Centre (mean of triangle centroids) of every piece: used for keyboard stepping and tests. */
export function pieceCentres(pos, triPiece, count) {
  const c = new Float64Array(count * 3), n = new Uint32Array(count);
  for (let t = 0; t < triPiece.length; t++) {
    const p = triPiece[t], o = t * 9;
    c[p * 3] += (pos[o] + pos[o + 3] + pos[o + 6]) / 3;
    c[p * 3 + 1] += (pos[o + 1] + pos[o + 4] + pos[o + 7]) / 3;
    c[p * 3 + 2] += (pos[o + 2] + pos[o + 5] + pos[o + 8]) / 3;
    n[p]++;
  }
  for (let p = 0; p < count; p++) for (let k = 0; k < 3; k++) c[p * 3 + k] /= Math.max(n[p], 1);
  return c;
}
