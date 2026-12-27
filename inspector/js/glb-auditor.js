/**
 * LoveSpark 3D Inspector — Offline Binary GLB 2.0 & Three.js Scene L3 Auditor.
 *
 * Pure ESM with zero external dependencies so it runs identically in WebGL2 browsers
 * and Node.js automated test suites.
 */

const GLB_MAGIC = 0x46546c67; // "glTF" little-endian
const CHUNK_JSON = 0x4e4f534a; // "JSON"
const CHUNK_BIN = 0x004e4942; // "BIN\0"

const TYPE_COMPONENTS = {
  SCALAR: 1,
  VEC2: 2,
  VEC3: 3,
  VEC4: 4,
  MAT2: 4,
  MAT3: 9,
  MAT4: 16,
};

const COMPONENT_BYTES = {
  5120: 1, // BYTE
  5121: 1, // UNSIGNED_BYTE
  5122: 2, // SHORT
  5123: 2, // UNSIGNED_SHORT
  5125: 4, // UNSIGNED_INT
  5126: 4, // FLOAT
};

function toUint8Array(input) {
  if (input instanceof Uint8Array) return input;
  if (input instanceof ArrayBuffer) return new Uint8Array(input);
  if (ArrayBuffer.isView(input)) {
    return new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
  }
  throw new TypeError('Expected ArrayBuffer or TypedArray');
}

function emptyMetrics() {
  return {
    triangles: 0,
    vertices: 0,
    meshes: 0,
    primitives: 0,
    materials: 0,
    textures: 0,
    bones: 0,
    morphTargets: 0,
    morphTargetNames: [],
    nonFiniteVertices: 0,
    bounds: { w: 0, h: 0, d: 0, min: [0, 0, 0], max: [0, 0, 0], valid: false },
  };
}

function triangleCountForPrimitive(prim, accessors) {
  const mode = prim.mode === undefined ? 4 : prim.mode;
  let count = 0;
  if (prim.indices !== undefined && accessors[prim.indices]) {
    count = accessors[prim.indices].count || 0;
  } else if (prim.attributes && prim.attributes.POSITION !== undefined && accessors[prim.attributes.POSITION]) {
    count = accessors[prim.attributes.POSITION].count || 0;
  }
  if (mode === 4) return Math.floor(count / 3); // TRIANGLES
  if (mode === 5 || mode === 6) return Math.max(0, count - 2); // TRIANGLE_STRIP / FAN
  return 0;
}

function inspectPositionAccessor(accessor, gltf, binBytes) {
  const result = {
    nonFinite: 0,
    scanned: false,
    min: [Infinity, Infinity, Infinity],
    max: [-Infinity, -Infinity, -Infinity],
    hasBounds: false,
  };

  if (!accessor || accessor.type !== 'VEC3') return result;

  // Check declared accessor min/max first (catches non-finite values even on compressed accessors)
  if (Array.isArray(accessor.min) && accessor.min.length >= 3 && Array.isArray(accessor.max) && accessor.max.length >= 3) {
    let allFinite = true;
    for (let i = 0; i < 3; i++) {
      const lo = accessor.min[i];
      const hi = accessor.max[i];
      if (!Number.isFinite(lo) || !Number.isFinite(hi)) {
        allFinite = false;
        result.nonFinite += 1;
      }
    }
    if (allFinite) {
      result.min = [accessor.min[0], accessor.min[1], accessor.min[2]];
      result.max = [accessor.max[0], accessor.max[1], accessor.max[2]];
      result.hasBounds = true;
    }
  }

  // Direct BIN float32 scan when uncompressed bufferView is available
  if (
    binBytes &&
    accessor.componentType === 5126 &&
    accessor.bufferView !== undefined &&
    Array.isArray(gltf.bufferViews) &&
    gltf.bufferViews[accessor.bufferView]
  ) {
    const bv = gltf.bufferViews[accessor.bufferView];
    const hasMeshoptBv = Boolean(bv.extensions && bv.extensions.EXT_meshopt_compression);
    if (!hasMeshoptBv && (bv.buffer === undefined || bv.buffer === 0)) {
      const bvOffset = bv.byteOffset || 0;
      const accOffset = accessor.byteOffset || 0;
      const stride = bv.byteStride || 12;
      const count = accessor.count || 0;
      const start = bvOffset + accOffset;
      const neededEnd = count > 0 ? start + (count - 1) * stride + 12 : start;

      if (stride >= 12 && start >= 0 && neededEnd <= binBytes.byteLength) {
        const dv = new DataView(binBytes.buffer, binBytes.byteOffset, binBytes.byteLength);
        let minX = Infinity;
        let minY = Infinity;
        let minZ = Infinity;
        let maxX = -Infinity;
        let maxY = -Infinity;
        let maxZ = -Infinity;
        let finiteCount = 0;

        for (let i = 0; i < count; i++) {
          const pos = start + i * stride;
          const x = dv.getFloat32(pos, true);
          const y = dv.getFloat32(pos + 4, true);
          const z = dv.getFloat32(pos + 8, true);
          if (!Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(z)) {
            result.nonFinite += 1;
          } else {
            finiteCount += 1;
            if (x < minX) minX = x;
            if (y < minY) minY = y;
            if (z < minZ) minZ = z;
            if (x > maxX) maxX = x;
            if (y > maxY) maxY = y;
            if (z > maxZ) maxZ = z;
          }
        }
        result.scanned = true;
        if (finiteCount > 0) {
          result.min = [minX, minY, minZ];
          result.max = [maxX, maxY, maxZ];
          result.hasBounds = true;
        }
      }
    }
  }

  return result;
}

/**
 * Audit a parsed glTF 2.0 JSON document (with optional BIN chunk bytes).
 */
export function auditGltfJson(gltf, filename = 'asset.gltf', byteLength = 0, binBytes = null) {
  const warnings = [];
  const errors = [];
  const checks = [];
  const metrics = emptyMetrics();

  if (!gltf || typeof gltf !== 'object' || Array.isArray(gltf)) {
    errors.push({ code: 'INVALID_GLTF_ROOT', message: 'glTF JSON root must be an object.' });
    return {
      ok: false,
      status: 'FAIL',
      filename,
      byteLength,
      format: filename.toLowerCase().endsWith('.vrm') ? 'VRM' : 'glTF',
      metrics,
      extensions: { used: [], required: [], hasMeshoptCompression: false, hasDracoCompression: false, hasVrm: false },
      warnings,
      errors,
      checks: [{ id: 'container', label: 'glTF Schema', status: 'FAIL', detail: 'Invalid JSON root' }],
    };
  }

  const assetVersion = gltf.asset && typeof gltf.asset.version === 'string' ? gltf.asset.version : null;
  if (!assetVersion || !assetVersion.startsWith('2.')) {
    errors.push({
      code: 'UNSUPPORTED_GLTF_ASSET_VERSION',
      message: `Expected glTF 2.x asset.version, got "${assetVersion ?? 'missing'}".`,
    });
  }

  const extensionsUsed = Array.isArray(gltf.extensionsUsed) ? [...gltf.extensionsUsed] : [];
  const extensionsRequired = Array.isArray(gltf.extensionsRequired) ? [...gltf.extensionsRequired] : [];
  const allExt = new Set([...extensionsUsed, ...extensionsRequired]);
  const hasMeshoptBv = Array.isArray(gltf.bufferViews)
    && gltf.bufferViews.some((bv) => Boolean(bv && bv.extensions && bv.extensions.EXT_meshopt_compression));
  const hasMeshoptCompression = allExt.has('EXT_meshopt_compression') || hasMeshoptBv;
  const hasDracoCompression = allExt.has('KHR_draco_mesh_compression');
  const hasVrm = Boolean(
    allExt.has('VRM')
    || allExt.has('VRMC_vrm')
    || (gltf.extensions && (gltf.extensions.VRM || gltf.extensions.VRMC_vrm))
  );

  if (hasMeshoptCompression) {
    warnings.push({
      code: 'MESHOPT_COMPRESSION_DETECTED',
      message: 'EXT_meshopt_compression detected — decoded offline via MeshoptDecoder; re-save uncompressed if editing raw buffers in external DCC tools.',
    });
  }
  if (hasDracoCompression) {
    warnings.push({
      code: 'DRACO_COMPRESSION_DETECTED',
      message: 'KHR_draco_mesh_compression detected — offline Draco decoder is not bundled; prefer uncompressed or meshopt GLB.',
    });
  }

  const accessors = Array.isArray(gltf.accessors) ? gltf.accessors : [];
  const meshes = Array.isArray(gltf.meshes) ? gltf.meshes : [];
  const materials = Array.isArray(gltf.materials) ? gltf.materials : [];
  const textures = Array.isArray(gltf.textures) ? gltf.textures : [];
  const images = Array.isArray(gltf.images) ? gltf.images : [];
  const skins = Array.isArray(gltf.skins) ? gltf.skins : [];

  metrics.meshes = meshes.length;
  metrics.materials = materials.length;
  metrics.textures = Math.max(textures.length, images.length);

  // Unique skeleton joints across all skins
  const uniqueJoints = new Set();
  for (const skin of skins) {
    if (skin && Array.isArray(skin.joints)) {
      for (const j of skin.joints) uniqueJoints.add(j);
    }
  }
  metrics.bones = uniqueJoints.size;

  const morphNames = new Set();
  const minB = [Infinity, Infinity, Infinity];
  const maxB = [-Infinity, -Infinity, -Infinity];
  let anyBounds = false;
  let missingPositionPrims = 0;

  for (const mesh of meshes) {
    if (!mesh || !Array.isArray(mesh.primitives)) continue;
    const targetNames = mesh.extras && Array.isArray(mesh.extras.targetNames) ? mesh.extras.targetNames : [];

    for (const prim of mesh.primitives) {
      if (!prim || typeof prim !== 'object') continue;
      metrics.primitives += 1;

      const posIdx = prim.attributes ? prim.attributes.POSITION : undefined;
      if (posIdx === undefined || !accessors[posIdx]) {
        missingPositionPrims += 1;
        continue;
      }

      const posAcc = accessors[posIdx];
      if (!TYPE_COMPONENTS[posAcc.type] || !COMPONENT_BYTES[posAcc.componentType]) {
        errors.push({ code: 'INVALID_POSITION_ACCESSOR', message: `Malformed POSITION accessor #${posIdx}.` });
        continue;
      }

      metrics.vertices += posAcc.count || 0;
      metrics.triangles += triangleCountForPrimitive(prim, accessors);

      const posAudit = inspectPositionAccessor(posAcc, gltf, binBytes);
      metrics.nonFiniteVertices += posAudit.nonFinite;
      if (posAudit.hasBounds) {
        anyBounds = true;
        for (let k = 0; k < 3; k++) {
          if (posAudit.min[k] < minB[k]) minB[k] = posAudit.min[k];
          if (posAudit.max[k] > maxB[k]) maxB[k] = posAudit.max[k];
        }
      }

      if (Array.isArray(prim.targets)) {
        for (let t = 0; t < prim.targets.length; t++) {
          morphNames.add(targetNames[t] || `Morph_${t}`);
        }
      }
    }
  }

  metrics.morphTargetNames = [...morphNames];
  metrics.morphTargets = metrics.morphTargetNames.length;

  if (anyBounds) {
    metrics.bounds = {
      w: +(maxB[0] - minB[0]).toFixed(4),
      h: +(maxB[1] - minB[1]).toFixed(4),
      d: +(maxB[2] - minB[2]).toFixed(4),
      min: minB.map((v) => +v.toFixed(4)),
      max: maxB.map((v) => +v.toFixed(4)),
      valid: true,
    };
  }

  if (meshes.length === 0 || metrics.vertices === 0) {
    errors.push({ code: 'EMPTY_GEOMETRY', message: 'Asset contains zero renderable mesh vertices.' });
  }
  if (missingPositionPrims > 0) {
    errors.push({
      code: 'MISSING_POSITION_ATTRIBUTE',
      message: `${missingPositionPrims} primitive(s) missing valid POSITION accessor.`,
    });
  }
  if (metrics.nonFiniteVertices > 0) {
    errors.push({
      code: 'NON_FINITE_VERTICES',
      message: `Detected ${metrics.nonFiniteVertices} non-finite (NaN/Infinity) vertex coordinate(s).`,
    });
  }
  if (anyBounds && metrics.bounds.w === 0 && metrics.bounds.h === 0 && metrics.bounds.d === 0 && metrics.vertices > 0) {
    errors.push({
      code: 'DEGENERATE_BOUNDS',
      message: 'All vertices collapse to a single zero-volume point (0 × 0 × 0 m).',
    });
  }

  checks.push({
    id: 'container',
    label: 'glTF 2.0 Container',
    status: assetVersion && assetVersion.startsWith('2.') ? 'PASS' : 'FAIL',
    detail: assetVersion ? `glTF ${assetVersion}${hasVrm ? ' + VRM' : ''}` : 'Missing asset.version',
  });
  checks.push({
    id: 'geometry',
    label: 'Mesh Topology',
    status: metrics.vertices > 0 && missingPositionPrims === 0 ? 'PASS' : 'FAIL',
    detail: `${metrics.triangles.toLocaleString()} tris · ${metrics.vertices.toLocaleString()} verts`,
  });
  checks.push({
    id: 'finite',
    label: 'Non-Finite Vertices',
    status: metrics.nonFiniteVertices === 0 ? 'PASS' : 'FAIL',
    detail: metrics.nonFiniteVertices === 0 ? '0 NaN / Inf vertices' : `${metrics.nonFiniteVertices} corrupt vertices`,
  });
  checks.push({
    id: 'meshopt',
    label: 'EXT_meshopt_compression',
    status: hasMeshoptCompression ? 'WARN' : 'PASS',
    detail: hasMeshoptCompression ? 'Flagged (MeshoptDecoder active)' : 'Uncompressed buffers',
  });

  const status = errors.length > 0 ? 'FAIL' : warnings.length > 0 ? 'WARN' : 'PASS';
  return {
    ok: errors.length === 0,
    status,
    filename,
    byteLength,
    format: hasVrm ? 'VRM 2.0' : filename.toLowerCase().endsWith('.glb') ? 'GLB 2.0' : 'glTF 2.0',
    metrics,
    extensions: {
      used: extensionsUsed,
      required: extensionsRequired,
      hasMeshoptCompression,
      hasDracoCompression,
      hasVrm,
    },
    warnings,
    errors,
    checks,
  };
}

/**
 * Audit a raw binary GLB / VRM 2.0 buffer.
 */
export function auditGlbBuffer(buffer, filename = 'asset.glb') {
  const bytes = toUint8Array(buffer);
  const metrics = emptyMetrics();
  const baseFail = (code, message) => ({
    ok: false,
    status: 'FAIL',
    filename,
    byteLength: bytes.byteLength,
    format: 'GLB (Invalid)',
    metrics,
    extensions: { used: [], required: [], hasMeshoptCompression: false, hasDracoCompression: false, hasVrm: false },
    warnings: [],
    errors: [{ code, message }],
    checks: [
      { id: 'container', label: 'GLB Binary Header', status: 'FAIL', detail: message },
      { id: 'finite', label: 'Non-Finite Vertices', status: 'FAIL', detail: 'Skipped (invalid container)' },
      { id: 'meshopt', label: 'EXT_meshopt_compression', status: 'PASS', detail: 'N/A' },
    ],
  });

  if (bytes.byteLength < 20) {
    return baseFail('TRUNCATED_HEADER', `Buffer too small (${bytes.byteLength} bytes; minimum GLB header is 20 bytes).`);
  }

  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const magic = dv.getUint32(0, true);
  if (magic !== GLB_MAGIC) {
    return baseFail('INVALID_MAGIC', `Invalid GLB magic 0x${magic.toString(16)} (expected 0x46546c67 "glTF").`);
  }

  const version = dv.getUint32(4, true);
  if (version !== 2) {
    return baseFail('UNSUPPORTED_VERSION', `Unsupported GLB version ${version} (expected version 2).`);
  }

  const declaredLength = dv.getUint32(8, true);
  if (declaredLength > bytes.byteLength || declaredLength < 20) {
    return baseFail(
      'TRUNCATED_BUFFER',
      `Declared GLB byteLength (${declaredLength}) does not fit buffer (${bytes.byteLength} bytes).`
    );
  }

  let offset = 12;
  let jsonBytes = null;
  let binBytes = null;

  while (offset + 8 <= declaredLength) {
    const chunkLength = dv.getUint32(offset, true);
    const chunkType = dv.getUint32(offset + 4, true);
    offset += 8;
    if (offset + chunkLength > declaredLength) {
      return baseFail(
        'TRUNCATED_CHUNK',
        `Chunk at offset ${offset - 8} declares ${chunkLength} bytes exceeding GLB length ${declaredLength}.`
      );
    }
    if (chunkType === CHUNK_JSON && !jsonBytes) {
      jsonBytes = bytes.subarray(offset, offset + chunkLength);
    } else if (chunkType === CHUNK_BIN && !binBytes) {
      binBytes = bytes.subarray(offset, offset + chunkLength);
    }
    offset += chunkLength;
  }

  if (!jsonBytes) {
    return baseFail('MISSING_JSON_CHUNK', 'GLB binary contains no JSON chunk.');
  }

  let gltf;
  try {
    const text = new TextDecoder('utf-8').decode(jsonBytes).replace(/\0+$/, '');
    gltf = JSON.parse(text);
  } catch (err) {
    return baseFail('INVALID_JSON_CHUNK', `Malformed JSON chunk: ${err.message}`);
  }

  return auditGltfJson(gltf, filename, bytes.byteLength, binBytes);
}

/**
 * Audit a live Three.js Object3D hierarchy (works for both procedural reference meshes and loaded GLBs).
 */
export function auditThreeScene(root, THREE, glbAudit = null) {
  const uniqueMaterials = new Set();
  const uniqueTextures = new Set();
  const uniqueBones = new Set();
  const morphBindings = new Map();

  let triangles = 0;
  let vertices = 0;
  let meshes = 0;
  let nonFiniteVertices = 0;

  const TEXTURE_SLOTS = [
    'map',
    'normalMap',
    'roughnessMap',
    'metalnessMap',
    'aoMap',
    'emissiveMap',
    'bumpMap',
    'clearcoatMap',
    'clearcoatRoughnessMap',
    'sheenColorMap',
    'sheenRoughnessMap',
    'specularMap',
    'alphaMap',
  ];

  root.updateMatrixWorld(true);
  const box = new THREE.Box3();
  let boxInitialized = false;

  root.traverse((obj) => {
    if (obj.userData && obj.userData.isInspectorOverlay) return;
    if (obj.isBone) uniqueBones.add(obj);

    if (obj.isMesh && obj.geometry) {
      meshes += 1;
      const geom = obj.geometry;
      const pos = geom.attributes && geom.attributes.position;
      if (pos) {
        vertices += pos.count;
        const arr = pos.array;
        for (let i = 0; i < arr.length; i++) {
          if (!Number.isFinite(arr[i])) nonFiniteVertices += 1;
        }
      }
      if (geom.index) {
        triangles += Math.floor(geom.index.count / 3);
      } else if (pos) {
        triangles += Math.floor(pos.count / 3);
      }

      if (obj.isSkinnedMesh && obj.skeleton && Array.isArray(obj.skeleton.bones)) {
        for (const b of obj.skeleton.bones) uniqueBones.add(b);
      }

      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      for (const mat of mats) {
        if (!mat) continue;
        uniqueMaterials.add(mat);
        for (const slot of TEXTURE_SLOTS) {
          if (mat[slot]) uniqueTextures.add(mat[slot]);
        }
      }

      if (obj.morphTargetDictionary && obj.morphTargetInfluences) {
        for (const [name, idx] of Object.entries(obj.morphTargetDictionary)) {
          if (!morphBindings.has(name)) morphBindings.set(name, []);
          morphBindings.get(name).push({ mesh: obj, index: idx });
        }
      }

      // Expand bounds from non-helper mesh
      geom.computeBoundingBox();
      if (geom.boundingBox) {
        const meshBox = geom.boundingBox.clone().applyMatrix4(obj.matrixWorld);
        if (!boxInitialized) {
          box.copy(meshBox);
          boxInitialized = true;
        } else {
          box.union(meshBox);
        }
      }
    }
  });

  const size = new THREE.Vector3();
  if (boxInitialized) box.getSize(size);

  const bounds = {
    w: +size.x.toFixed(3),
    h: +size.y.toFixed(3),
    d: +size.z.toFixed(3),
    min: boxInitialized ? [box.min.x, box.min.y, box.min.z] : [0, 0, 0],
    max: boxInitialized ? [box.max.x, box.max.y, box.max.z] : [0, 0, 0],
    valid: boxInitialized,
  };

  const hasMeshoptCompression = Boolean(glbAudit && glbAudit.extensions && glbAudit.extensions.hasMeshoptCompression);
  const warnings = glbAudit ? [...glbAudit.warnings] : [];
  const errors = glbAudit ? [...glbAudit.errors] : [];

  if (nonFiniteVertices > 0 && !errors.some((e) => e.code === 'NON_FINITE_VERTICES')) {
    errors.push({
      code: 'NON_FINITE_VERTICES',
      message: `${nonFiniteVertices} non-finite vertex coordinate(s) in GPU geometry.`,
    });
  }
  if (meshes === 0 || vertices === 0) {
    if (!errors.some((e) => e.code === 'EMPTY_GEOMETRY')) {
      errors.push({ code: 'EMPTY_GEOMETRY', message: 'Scene contains zero renderable mesh geometry.' });
    }
  }

  const morphTargetNames = [...morphBindings.keys()];
  const status = errors.length > 0 ? 'FAIL' : warnings.length > 0 ? 'WARN' : 'PASS';

  const checks = [
    {
      id: 'topology',
      label: 'Geometry Integrity',
      status: meshes > 0 && vertices > 0 ? 'PASS' : 'FAIL',
      detail: `${triangles.toLocaleString()} tris · ${meshes} mesh${meshes === 1 ? '' : 'es'}`,
    },
    {
      id: 'finite',
      label: 'Non-Finite Vertices',
      status: nonFiniteVertices === 0 ? 'PASS' : 'FAIL',
      detail: nonFiniteVertices === 0 ? '0 NaN / Inf' : `${nonFiniteVertices} corrupt`,
    },
    {
      id: 'meshopt',
      label: 'EXT_meshopt_compression',
      status: hasMeshoptCompression ? 'WARN' : 'PASS',
      detail: hasMeshoptCompression ? 'Flagged (Decoded)' : 'Clear (Uncompressed)',
    },
    {
      id: 'rig',
      label: 'Skeleton & Blendshapes',
      status: 'PASS',
      detail: `${uniqueBones.size} bones · ${morphTargetNames.length} morphs`,
    },
  ];

  return {
    ok: errors.length === 0,
    status,
    format: glbAudit ? glbAudit.format : 'Calibrated Reference',
    filename: glbAudit ? glbAudit.filename : (root.name || 'Reference Asset'),
    metrics: {
      triangles,
      vertices,
      meshes,
      materials: uniqueMaterials.size,
      textures: uniqueTextures.size,
      bones: uniqueBones.size,
      morphTargets: morphTargetNames.length,
      morphTargetNames,
      nonFiniteVertices,
      bounds,
    },
    extensions: glbAudit
      ? glbAudit.extensions
      : { used: [], required: [], hasMeshoptCompression: false, hasDracoCompression: false, hasVrm: false },
    warnings,
    errors,
    checks,
    morphBindings,
    boundingBox: boxInitialized ? box : null,
  };
}
