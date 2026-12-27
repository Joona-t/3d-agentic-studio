import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { auditGlbBuffer } from '../js/glb-auditor.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const INSPECTOR_ROOT = path.resolve(__dirname, '..');

function pad4(bytes, padByte) {
  const rem = bytes.length % 4;
  if (rem === 0) return bytes;
  const out = new Uint8Array(bytes.length + (4 - rem));
  out.set(bytes);
  out.fill(padByte, bytes.length);
  return out;
}

/**
 * Pack a standards-compliant GLB 2.0 binary container from JSON + optional BIN bytes.
 */
function packGlb(gltfJson, binBytes = null) {
  const jsonRaw = new TextEncoder().encode(JSON.stringify(gltfJson));
  const jsonPadded = pad4(jsonRaw, 0x20); // space padding per glTF 2.0 spec
  const binPadded = binBytes ? pad4(new Uint8Array(binBytes), 0x00) : null;

  const totalLength = 12 + 8 + jsonPadded.length + (binPadded ? 8 + binPadded.length : 0);
  const out = new Uint8Array(totalLength);
  const dv = new DataView(out.buffer);

  dv.setUint32(0, 0x46546c67, true); // "glTF"
  dv.setUint32(4, 2, true); // version 2
  dv.setUint32(8, totalLength, true);

  let offset = 12;
  dv.setUint32(offset, jsonPadded.length, true);
  dv.setUint32(offset + 4, 0x4e4f534a, true); // "JSON"
  offset += 8;
  out.set(jsonPadded, offset);
  offset += jsonPadded.length;

  if (binPadded) {
    dv.setUint32(offset, binPadded.length, true);
    dv.setUint32(offset + 4, 0x004e4942, true); // "BIN\0"
    offset += 8;
    out.set(binPadded, offset);
  }
  return out;
}

function buildValidQuadGlb({ extraExtensions = [], meshoptBufferView = false, corruptVertex = null, degenerate = false, vrm = false } = {}) {
  const positions = degenerate
    ? new Float32Array([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
    : new Float32Array([
        -0.5, 0.0, -0.25,
        0.5, 0.0, -0.25,
        0.5, 1.2, 0.25,
        -0.5, 1.2, 0.25,
      ]);

  if (corruptVertex === 'nan') {
    positions[3] = Number.NaN;
    positions[7] = Number.POSITIVE_INFINITY;
  }

  const indices = new Uint16Array([0, 1, 2, 0, 2, 3]);
  const posBytes = new Uint8Array(positions.buffer);
  const idxBytes = new Uint8Array(indices.buffer);
  const bin = new Uint8Array(posBytes.length + idxBytes.length);
  bin.set(posBytes, 0);
  bin.set(idxBytes, posBytes.length);

  const bv0 = { buffer: 0, byteOffset: 0, byteLength: posBytes.length };
  if (meshoptBufferView) {
    bv0.extensions = {
      EXT_meshopt_compression: { buffer: 0, byteOffset: 0, byteLength: posBytes.length, byteStride: 12, count: 4, mode: 'ATTRIBUTES' },
    };
  }

  const gltf = {
    asset: { version: '2.0', generator: 'lovespark-test-suite' },
    extensionsUsed: [...extraExtensions],
    scene: 0,
    scenes: [{ nodes: [0] }],
    nodes: [
      { mesh: 0, skin: 0, name: 'TestMesh' },
      { name: 'Root', children: [2] },
      { name: 'Neck', children: [3] },
      { name: 'Head' },
    ],
    skins: [{ joints: [1, 2, 3] }],
    materials: [{ name: 'ObsidianGold', pbrMetallicRoughness: { metallicFactor: 0.8, roughnessFactor: 0.25 } }],
    textures: [{ source: 0 }],
    images: [{ mimeType: 'image/png', uri: 'data:image/png;base64,iVBORw0KGgo=' }],
    buffers: [{ byteLength: bin.byteLength }],
    bufferViews: [
      bv0,
      { buffer: 0, byteOffset: posBytes.length, byteLength: idxBytes.length },
    ],
    accessors: [
      {
        bufferView: 0,
        componentType: 5126,
        count: 4,
        type: 'VEC3',
        min: degenerate ? [0, 0, 0] : [-0.5, 0.0, -0.25],
        max: degenerate ? [0, 0, 0] : [0.5, 1.2, 0.25],
      },
      {
        bufferView: 1,
        componentType: 5123,
        count: 6,
        type: 'SCALAR',
      },
    ],
    meshes: [
      {
        name: 'CalibratedQuad',
        extras: { targetNames: ['Smile_Gentle', 'Brow_Focus'] },
        primitives: [
          {
            attributes: { POSITION: 0 },
            indices: 1,
            material: 0,
            targets: [{ POSITION: 0 }, { POSITION: 0 }],
          },
        ],
      },
    ],
  };

  if (vrm) {
    gltf.extensionsUsed.push('VRMC_vrm');
    gltf.extensions = { VRMC_vrm: { specVersion: '1.0' } };
  }

  return packGlb(gltf, bin);
}

test('Valid GLB 2.0 passes full L3 binary audit with accurate topology, bounds, bones, and morphs', () => {
  const glb = buildValidQuadGlb();
  const report = auditGlbBuffer(glb, 'hero-bust.glb');

  assert.equal(report.ok, true);
  assert.equal(report.status, 'PASS');
  assert.equal(report.format, 'GLB 2.0');
  assert.equal(report.metrics.triangles, 2);
  assert.equal(report.metrics.vertices, 4);
  assert.equal(report.metrics.meshes, 1);
  assert.equal(report.metrics.materials, 1);
  assert.equal(report.metrics.textures, 1);
  assert.equal(report.metrics.bones, 3);
  assert.equal(report.metrics.morphTargets, 2);
  assert.deepEqual(report.metrics.morphTargetNames, ['Smile_Gentle', 'Brow_Focus']);
  assert.equal(report.metrics.nonFiniteVertices, 0);
  assert.equal(report.metrics.bounds.valid, true);
  assert.equal(report.metrics.bounds.w, 1.0);
  assert.equal(report.metrics.bounds.h, 1.2);
  assert.equal(report.metrics.bounds.d, 0.5);
  assert.equal(report.extensions.hasMeshoptCompression, false);
  assert.equal(report.warnings.length, 0);
  assert.equal(report.errors.length, 0);
});

test('EXT_meshopt_compression flagged GLB raises WARN with explicit warning code', () => {
  const glb = buildValidQuadGlb({
    extraExtensions: ['EXT_meshopt_compression'],
    meshoptBufferView: true,
  });
  const report = auditGlbBuffer(glb, 'compressed-character.glb');

  assert.equal(report.ok, true);
  assert.equal(report.status, 'WARN');
  assert.equal(report.extensions.hasMeshoptCompression, true);
  assert.ok(report.warnings.some((w) => w.code === 'MESHOPT_COMPRESSION_DETECTED'));
  const meshoptCheck = report.checks.find((c) => c.id === 'meshopt');
  assert.equal(meshoptCheck.status, 'WARN');
});

test('VRM 2.0 GLB detects VRMC_vrm format cleanly', () => {
  const vrm = buildValidQuadGlb({ vrm: true });
  const report = auditGlbBuffer(vrm, 'avatar.vrm');

  assert.equal(report.ok, true);
  assert.equal(report.format, 'VRM 2.0');
  assert.equal(report.extensions.hasVrm, true);
});

test('Non-finite NaN / Infinity vertices fail L3 audit (negative control)', () => {
  const corrupt = buildValidQuadGlb({ corruptVertex: 'nan' });
  const report = auditGlbBuffer(corrupt, 'nan-vertices.glb');

  assert.equal(report.ok, false);
  assert.equal(report.status, 'FAIL');
  assert.ok(report.metrics.nonFiniteVertices >= 2);
  assert.ok(report.errors.some((e) => e.code === 'NON_FINITE_VERTICES'));
});

test('Degenerate zero-volume geometry fails L3 audit (negative control)', () => {
  const degen = buildValidQuadGlb({ degenerate: true });
  const report = auditGlbBuffer(degen, 'collapsed.glb');

  assert.equal(report.ok, false);
  assert.equal(report.status, 'FAIL');
  assert.ok(report.errors.some((e) => e.code === 'DEGENERATE_BOUNDS'));
});

test('Corrupt binary GLB containers fail cleanly without throwing', () => {
  // 1. Truncated buffer
  const rTrunc = auditGlbBuffer(new Uint8Array([0x67, 0x6c, 0x54, 0x46, 2, 0, 0, 0]), 'tiny.glb');
  assert.equal(rTrunc.ok, false);
  assert.equal(rTrunc.errors[0].code, 'TRUNCATED_HEADER');

  // 2. Bad magic
  const badMagic = new Uint8Array(24);
  badMagic.set([0x4e, 0x4f, 0x50, 0x45], 0);
  const rMagic = auditGlbBuffer(badMagic, 'nope.glb');
  assert.equal(rMagic.ok, false);
  assert.equal(rMagic.errors[0].code, 'INVALID_MAGIC');

  // 3. Unsupported version
  const badVer = new Uint8Array(24);
  const dvVer = new DataView(badVer.buffer);
  dvVer.setUint32(0, 0x46546c67, true);
  dvVer.setUint32(4, 1, true);
  dvVer.setUint32(8, 24, true);
  const rVer = auditGlbBuffer(badVer, 'v1.glb');
  assert.equal(rVer.ok, false);
  assert.equal(rVer.errors[0].code, 'UNSUPPORTED_VERSION');

  // 4. Truncated chunk length
  const badChunk = new Uint8Array(28);
  const dvCh = new DataView(badChunk.buffer);
  dvCh.setUint32(0, 0x46546c67, true);
  dvCh.setUint32(4, 2, true);
  dvCh.setUint32(8, 28, true);
  dvCh.setUint32(12, 9999, true);
  dvCh.setUint32(16, 0x4e4f534a, true);
  const rChunk = auditGlbBuffer(badChunk, 'bad-chunk.glb');
  assert.equal(rChunk.ok, false);
  assert.equal(rChunk.errors[0].code, 'TRUNCATED_CHUNK');

  // 5. Malformed JSON chunk
  const brokenJson = new TextEncoder().encode('{bad json   ');
  const badJsonGlb = new Uint8Array(20 + brokenJson.length);
  const dvJ = new DataView(badJsonGlb.buffer);
  dvJ.setUint32(0, 0x46546c67, true);
  dvJ.setUint32(4, 2, true);
  dvJ.setUint32(8, badJsonGlb.length, true);
  dvJ.setUint32(12, brokenJson.length, true);
  dvJ.setUint32(16, 0x4e4f534a, true);
  badJsonGlb.set(brokenJson, 20);
  const rJson = auditGlbBuffer(badJsonGlb, 'corrupt-json.glb');
  assert.equal(rJson.ok, false);
  assert.equal(rJson.errors[0].code, 'INVALID_JSON_CHUNK');

  // 6. Empty scene (zero meshes)
  const emptyGlb = packGlb({ asset: { version: '2.0' }, meshes: [] });
  const rEmpty = auditGlbBuffer(emptyGlb, 'empty.glb');
  assert.equal(rEmpty.ok, false);
  assert.ok(rEmpty.errors.some((e) => e.code === 'EMPTY_GEOMETRY'));
});

test('Zero external CDN links, zero private home paths, and zero secrets across inspector/', () => {
  const CDN_PATTERNS = [
    /https?:\/\/[^\s"'`)]*(unpkg\.com|cdn\.jsdelivr\.net|cdnjs\.cloudflare\.com|fonts\.googleapis\.com|fonts\.gstatic\.com|esm\.sh|skypack\.dev|threejs\.org)/i,
    /<script[^>]+src=["']https?:\/\//i,
    /<link[^>]+href=["']https?:\/\//i,
    /url\(\s*["']?https?:\/\//i,
    /import\s+[^;]*from\s+["']https?:\/\//i,
  ];
  const SECRET_OR_PRIVATE_PATTERNS = [
    /\/Users\/[^/"'\s]+\//,
    /\/home\/[^/"'\s]+\//,
    /AIza[0-9A-Za-z\-_]{35}/,
    /sk-[A-Za-z0-9]{20,}/,
    /ghp_[A-Za-z0-9]{30,}/,
    /-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----/,
    /@gmail\.com/i,
  ];

  const authoredFiles = [];
  function walk(dir, relPrefix = '') {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      const rel = relPrefix ? `${relPrefix}/${entry.name}` : entry.name;
      if (entry.isDirectory()) {
        if (entry.name === 'vendor' || entry.name === '__pycache__') continue;
        walk(full, rel);
      } else if (/\.(html|css|js|mjs|py|json)$/i.test(entry.name)) {
        authoredFiles.push({ full, rel });
      }
    }
  }
  walk(INSPECTOR_ROOT);
  assert.ok(authoredFiles.length >= 9, `Expected >= 9 authored files, got ${authoredFiles.length}`);

  for (const { full, rel } of authoredFiles) {
    const content = fs.readFileSync(full, 'utf8');
    // Skip regex pattern definitions inside this test file itself
    if (rel === 'tests/glb-auditor.test.mjs') continue;

    for (const rx of CDN_PATTERNS) {
      assert.equal(rx.test(content), false, `Found external CDN pattern ${rx} in inspector/${rel}`);
    }
    if (rel === 'index.html' || rel.startsWith('css/') || rel.startsWith('js/')) {
      assert.equal(/https?:\/\//i.test(content), false, `Unexpected external HTTP(S) URL in inspector/${rel}`);
    }
    for (const rx of SECRET_OR_PRIVATE_PATTERNS) {
      assert.equal(rx.test(content), false, `Found private path or secret pattern ${rx} in inspector/${rel}`);
    }
  }

  // Also ensure vendored Three.js files exist locally for 100% offline execution
  for (const v of [
    'vendor/three.module.min.js',
    'vendor/GLTFLoader.js',
    'vendor/BufferGeometryUtils.js',
    'vendor/SkeletonUtils.js',
    'vendor/meshopt_decoder.module.js',
  ]) {
    assert.equal(fs.existsSync(path.join(INSPECTOR_ROOT, v)), true, `Missing vendored asset inspector/${v}`);
  }
});
