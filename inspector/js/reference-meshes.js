/**
 * LoveSpark 3D Inspector — 3 Built-In Offline Calibrated Studio Reference Meshes.
 *
 * 1. FF7R Craniofacial Bust (Sculpted supermodel head + recessed clearcoat eyes +
 *    stylized swept hair + 5 live morph targets + 8-bone diagnostic rig + obsidian plinth)
 * 2. Draped Silk & Velvet Mantle (High-res catenary cloth drapery + brushed gold clasp +
 *    3 live cloth morph targets + 6-bone drape rig)
 * 3. Geometric Hard-Surface Studio Benchmark (Look-dev shaderball + chrome/matte spheres +
 *    6-patch Macbeth calibration strip)
 *
 * 100% procedural & client-side canvas textured — zero network downloads.
 */

import * as THREE from '../vendor/three.module.min.js';

export const REFERENCE_SUBJECTS = [
  {
    id: 'craniofacial-bust',
    label: 'Craniofacial Bust',
    subtitle: 'Sculpted LS-Cranium/1 Head · 5 Blendshapes · 8 Bones',
    badge: 'Character Portrait',
  },
  {
    id: 'cloth-mantle',
    label: 'Draped Mantle',
    subtitle: 'Catenary Silk-Velvet Drapery · 3 Cloth Morphs · 6 Bones',
    badge: 'Cloth & Sheen',
  },
  {
    id: 'hard-surface-benchmark',
    label: 'Look-Dev Benchmark',
    subtitle: 'Chamfered Shaderball · Chrome/Matte · Macbeth Strip',
    badge: 'PBR Calibration',
  },
];

function gaussian(dx, dy, sx, sy) {
  return Math.exp(-0.5 * ((dx * dx) / (sx * sx) + (dy * dy) / (sy * sy)));
}

function smoothstep(edge0, edge1, x) {
  const t = Math.max(0, Math.min(1, (x - edge0) / (edge1 - edge0)));
  return t * t * (3 - 2 * t);
}

// ---------------------------------------------------------------------------
// Offline Procedural Canvas PBR Textures
// ---------------------------------------------------------------------------

function createSkinTextures() {
  const size = 512;
  const albedoCanvas = document.createElement('canvas');
  albedoCanvas.width = size;
  albedoCanvas.height = size;
  const ctx = albedoCanvas.getContext('2d');

  // Warm satin atelier porcelain-skin base (refined classical sculpture tone)
  const grad = ctx.createLinearGradient(0, 0, 0, size);
  grad.addColorStop(0.0, '#ebd3c1');
  grad.addColorStop(0.45, '#efd7c5');
  grad.addColorStop(0.76, '#e6c8b3');
  grad.addColorStop(1.0, '#dec0aa');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);

  const addSoftTint = (cx, cy, rx, ry, rgba) => {
    ctx.save();
    ctx.translate(cx, cy);
    ctx.scale(1, ry / rx);
    const rg = ctx.createRadialGradient(0, 0, 0, 0, 0, rx);
    rg.addColorStop(0, rgba);
    rg.addColorStop(1, 'rgba(220,140,120,0)');
    ctx.fillStyle = rg;
    ctx.beginPath();
    ctx.arc(0, 0, rx, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  };

  // Subtle anatomical subsurface warmth & refined eyelid/brow/lip shading
  // Note: SphereGeometry rotated Y by -PI/2 puts +Z center at u = 0.50;
  // v = 0 (top) -> y = +1, v = 0.5 -> y = 0, v = 1 -> y = -1.
  // Subtle orbital crease depth around recessed sockets (y ≈ +0.06 -> v ≈ 0.48)
  addSoftTint(size * 0.445, size * 0.475, 22, 13, 'rgba(128, 92, 82, 0.22)');
  addSoftTint(size * 0.555, size * 0.475, 22, 13, 'rgba(128, 92, 82, 0.22)');
  // Soft refined brows (y ≈ +0.20 -> v ≈ 0.435)
  addSoftTint(size * 0.44, size * 0.432, 26, 4.5, 'rgba(58, 44, 38, 0.52)');
  addSoftTint(size * 0.56, size * 0.432, 26, 4.5, 'rgba(58, 44, 38, 0.52)');
  // Warm zygomatic blush
  addSoftTint(size * 0.42, size * 0.54, 42, 28, 'rgba(218, 128, 114, 0.22)');
  addSoftTint(size * 0.58, size * 0.54, 42, 28, 'rgba(218, 128, 114, 0.22)');
  // Subtle nasal tip warmth
  addSoftTint(size * 0.50, size * 0.555, 18, 14, 'rgba(215, 130, 116, 0.14)');
  // Sculpted muted rose-terracotta lips (y ≈ -0.34 -> v ≈ 0.61)
  addSoftTint(size * 0.50, size * 0.612, 27, 9.5, 'rgba(176, 92, 88, 0.48)');

  // Micro-pore roughness & bump texture
  const roughCanvas = document.createElement('canvas');
  roughCanvas.width = 256;
  roughCanvas.height = 256;
  const rctx = roughCanvas.getContext('2d');
  const img = rctx.createImageData(256, 256);
  let seed = 1337;
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  for (let i = 0; i < img.data.length; i += 4) {
    const v = 122 + Math.floor((rand() - 0.5) * 20);
    img.data[i] = v;
    img.data[i + 1] = v;
    img.data[i + 2] = v;
    img.data[i + 3] = 255;
  }
  rctx.putImageData(img, 0, 0);

  const map = new THREE.CanvasTexture(albedoCanvas);
  map.colorSpace = THREE.SRGBColorSpace;
  map.needsUpdate = true;

  const bumpMap = new THREE.CanvasTexture(roughCanvas);
  bumpMap.wrapS = THREE.RepeatWrapping;
  bumpMap.wrapT = THREE.RepeatWrapping;
  bumpMap.repeat.set(6, 6);
  bumpMap.needsUpdate = true;

  return { map, bumpMap };
}

function createIrisTexture() {
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');

  // Clean sclera background
  ctx.fillStyle = '#f2ede6';
  ctx.fillRect(0, 0, size, size);

  // Limbal ring & detailed steel-sapphire iris (proportioned cleanly for visible gaze + catchlight)
  const cx = size * 0.5;
  const cy = size * 0.5;
  const irisR = size * 0.29;

  // Limbal ring (deep indigo-obsidian)
  const limbal = ctx.createRadialGradient(cx, cy, irisR * 0.3, cx, cy, irisR);
  limbal.addColorStop(0.0, '#141926');
  limbal.addColorStop(0.32, '#4c7fb8'); // Ren steel-sapphire mid stroma
  limbal.addColorStop(0.72, '#2d5385');
  limbal.addColorStop(0.92, '#131d33');
  limbal.addColorStop(1.0, '#d9d0c7');
  ctx.fillStyle = limbal;
  ctx.beginPath();
  ctx.arc(cx, cy, irisR, 0, Math.PI * 2);
  ctx.fill();

  // Radial iris stroma fibers + subtle champagne collarette ring
  ctx.save();
  ctx.translate(cx, cy);
  for (let i = 0; i < 72; i++) {
    const a = (i / 72) * Math.PI * 2;
    ctx.strokeStyle = i % 3 === 0 ? 'rgba(182, 214, 248, 0.34)' : 'rgba(216, 180, 114, 0.22)';
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(Math.cos(a) * irisR * 0.34, Math.sin(a) * irisR * 0.34);
    ctx.lineTo(Math.cos(a) * irisR * 0.88, Math.sin(a) * irisR * 0.88);
    ctx.stroke();
  }
  // Crisp pupil
  ctx.fillStyle = '#07080d';
  ctx.beginPath();
  ctx.arc(0, 0, irisR * 0.34, 0, Math.PI * 2);
  ctx.fill();
  // Studio specular catchlight hint
  ctx.fillStyle = 'rgba(255, 250, 240, 0.85)';
  ctx.beginPath();
  ctx.arc(-irisR * 0.22, -irisR * 0.22, irisR * 0.11, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

function createFabricWeaveTexture() {
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#7e7e7e';
  ctx.fillRect(0, 0, size, size);

  // Subtle twill silk-velvet micro-weave
  for (let y = 0; y < size; y += 4) {
    for (let x = 0; x < size; x += 4) {
      const diag = ((x + y) % 8 === 0) ? 148 : 112;
      ctx.fillStyle = `rgb(${diag},${diag},${diag})`;
      ctx.fillRect(x, y, 2, 2);
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(10, 10);
  tex.needsUpdate = true;
  return tex;
}

function createBrushedMetalTexture() {
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#707070';
  ctx.fillRect(0, 0, size, size);
  let seed = 4242;
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  for (let y = 0; y < size; y++) {
    const shade = 96 + Math.floor(rand() * 44);
    ctx.fillStyle = `rgb(${shade},${shade},${shade})`;
    ctx.fillRect(0, y, size, 1);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(3, 3);
  tex.needsUpdate = true;
  return tex;
}

// ---------------------------------------------------------------------------
// Reference 1: Sculpted FF7R Craniofacial Head Bust (5 Morphs + 8 Bones)
// ---------------------------------------------------------------------------

function buildSculptedHeadGeometry() {
  const geo = new THREE.SphereGeometry(1, 96, 72);
  // Rotate so u = 0.5 sits directly at front +Z
  geo.rotateY(-Math.PI / 2);

  const pos = geo.attributes.position;
  const count = pos.count;

  const basePositions = new Float32Array(count * 3);
  const smileDelta = new Float32Array(count * 3);
  const browDelta = new Float32Array(count * 3);
  const jawDelta = new Float32Array(count * 3);
  const cheekDelta = new Float32Array(count * 3);
  const lipDelta = new Float32Array(count * 3);

  const skinIndices = new Uint16Array(count * 4);
  const skinWeights = new Float32Array(count * 4);

  for (let i = 0; i < count; i++) {
    const ux = pos.getX(i);
    const uy = pos.getY(i);
    const uz = pos.getZ(i);

    // Classical Loomis craniofacial proportions (meters: ~0.15m W x 0.228m H x 0.196m D)
    let x = ux * 0.074;
    let y = uy * 0.114;
    let z = uz * 0.094;

    // Full anatomical cranial vault & forehead verticality (eliminates receding brow in profile)
    const upperFront = smoothstep(0.12, 0.72, uy) * smoothstep(0.05, 0.85, uz);
    z += upperFront * 0.011;
    const upperBack = smoothstep(-0.08, 0.68, uy) * smoothstep(0.05, -0.78, uz);
    z -= upperBack * 0.017;
    x *= 1 + upperBack * 0.055;

    // Gentle cranial side-plane flattening at temples
    const templeFlat = gaussian(Math.abs(ux) - 0.86, uy - 0.18, 0.22, 0.34);
    x -= Math.sign(ux) * templeFlat * 0.0042;

    // Refined taper of lower face toward angular jawline & chin
    const lowerTaper = smoothstep(0.04, -0.94, uy);
    const frontFactor = smoothstep(-0.18, 0.65, uz);
    x *= 1 - lowerTaper * (0.24 + frontFactor * 0.17);

    // Clean sculpted submental underside for crisp Submental Inferior silhouette
    if (uy < -0.54) {
      const sub = smoothstep(-0.54, -0.96, uy);
      z -= sub * (1 - frontFactor * 0.42) * 0.011;
      y += sub * 0.007;
    }

    // Front facial anatomy (classical facial thirds: brow +0.20, eyes +0.06, nose base -0.15, lips -0.34, chin -0.66)
    const faceMask = smoothstep(0.14, 0.56, uz);
    if (faceMask > 0.001) {
      const ax = Math.abs(ux);

      // Gentle vertical facial plane fullness across midface
      const midPlane = gaussian(ux, uy + 0.08, 0.56, 0.55);
      z += midPlane * 0.0055 * faceMask;

      // Sculpted zygomatic cheekbones
      const cheek = gaussian(ax - 0.46, uy + 0.04, 0.21, 0.16);
      x += Math.sign(ux) * cheek * 0.0072 * faceMask;
      z += cheek * 0.0078 * faceMask;

      // Subtle sub-malar hollow beneath cheekbones
      const hollow = gaussian(ax - 0.45, uy + 0.28, 0.17, 0.16);
      x -= Math.sign(ux) * hollow * 0.0038 * faceMask;
      z -= hollow * 0.0048 * faceMask;

      // Clean supraorbital brow arch
      const brow = gaussian(ax - 0.28, uy - 0.20, 0.24, 0.065) + 0.55 * gaussian(ux, uy - 0.19, 0.18, 0.055);
      z += brow * 0.0072 * faceMask;

      // Properly recessed orbital eye sockets centered at eye line (uy ≈ +0.065)
      const orbit = gaussian(ax - 0.285, uy - 0.065, 0.145, 0.078);
      z -= orbit * 0.0205 * faceMask;

      // Crisp upper & lower eyelid folds hugging the recessed eye globe
      const upperLid = gaussian(ax - 0.285, uy - 0.112, 0.125, 0.024);
      const lowerLid = gaussian(ax - 0.285, uy - 0.015, 0.112, 0.022);
      z += (upperLid * 0.0068 + lowerLid * 0.0042) * faceMask;

      // Refined straight classical nasal bridge, soft tip & sculpted alar wings
      const noseBridge = gaussian(ux, uy + 0.01, 0.056, 0.145) * smoothstep(-0.20, 0.18, uy);
      const noseTip = gaussian(ux, uy + 0.145, 0.064, 0.064);
      const nostrils = gaussian(ax - 0.088, uy + 0.168, 0.044, 0.032);
      z += (noseBridge * 0.0135 + noseTip * 0.0175 + nostrils * 0.0068) * faceMask;
      y -= noseTip * 0.0022 * faceMask;

      // Subtle philtrum dimple
      const philtrum = gaussian(ux, uy + 0.255, 0.028, 0.048);
      z -= philtrum * 0.0026 * faceMask;

      // Classical Cupid's bow upper lip + full lower lip + clean vermilion seam
      const cupid = 1 + 0.30 * gaussian(ax - 0.068, uy + 0.315, 0.046, 0.020);
      const upperLip = gaussian(ux, uy + 0.32, 0.165, 0.030) * cupid;
      const lipSeam = gaussian(ux, uy + 0.355, 0.165, 0.012);
      const lowerLip = gaussian(ux, uy + 0.392, 0.145, 0.034);
      const mentoSulcus = gaussian(ux, uy + 0.47, 0.14, 0.038);
      z += (upperLip * 0.0098 + lowerLip * 0.0094 - lipSeam * 0.0056 - mentoSulcus * 0.0052) * faceMask;

      // Sculpted chin (mental protuberance) aligned cleanly beneath lips in profile
      const chin = gaussian(ux, uy + 0.62, 0.17, 0.115);
      z += chin * 0.0112 * faceMask;
      y -= chin * 0.0062 * faceMask;

      // Defined angular gonial jawline corners
      const jawCorner = gaussian(ax - 0.54, uy + 0.44, 0.15, 0.13);
      x += Math.sign(ux) * jawCorner * 0.0068;
      z += jawCorner * 0.0038;
    }

    const worldY = y + 0.265;
    basePositions[i * 3] = x;
    basePositions[i * 3 + 1] = worldY;
    basePositions[i * 3 + 2] = z;

    // --- Live Morph Target Deltas (morphTargetsRelative = true) ---
    const ax = Math.abs(ux);
    // 1. Smile_Gentle
    const mouthCorner = gaussian(ax - 0.17, uy + 0.355, 0.105, 0.075) * faceMask;
    const cheekLift = gaussian(ax - 0.40, uy + 0.05, 0.19, 0.15) * faceMask;
    smileDelta[i * 3] = Math.sign(ux) * mouthCorner * 0.006;
    smileDelta[i * 3 + 1] = mouthCorner * 0.007 + cheekLift * 0.004;
    smileDelta[i * 3 + 2] = -mouthCorner * 0.003 + cheekLift * 0.0042;

    // 2. Brow_Focus
    const innerBrow = gaussian(ax - 0.15, uy - 0.19, 0.17, 0.07) * faceMask;
    browDelta[i * 3] = -Math.sign(ux) * innerBrow * 0.0032;
    browDelta[i * 3 + 1] = -innerBrow * 0.006;
    browDelta[i * 3 + 2] = innerBrow * 0.0034;

    // 3. Jaw_Open
    const jawMask = smoothstep(-0.32, -0.52, uy) * smoothstep(-0.2, 0.45, uz);
    const lowerLipOpen = gaussian(ux, uy + 0.395, 0.19, 0.052) * faceMask;
    jawDelta[i * 3] = 0;
    jawDelta[i * 3 + 1] = -(jawMask * 0.018 + lowerLipOpen * 0.0085);
    jawDelta[i * 3 + 2] = -jawMask * 0.007;

    // 4. Cheek_Sculpt
    const highZygoma = gaussian(ax - 0.46, uy + 0.03, 0.18, 0.14) * faceMask;
    const deepHollow = gaussian(ax - 0.44, uy + 0.28, 0.16, 0.16) * faceMask;
    cheekDelta[i * 3] = Math.sign(ux) * (highZygoma * 0.0065 - deepHollow * 0.006);
    cheekDelta[i * 3 + 1] = highZygoma * 0.0028;
    cheekDelta[i * 3 + 2] = highZygoma * 0.005 - deepHollow * 0.0065;

    // 5. Lip_Fullness
    const fullLips = (gaussian(ux, uy + 0.32, 0.155, 0.038) + gaussian(ux, uy + 0.392, 0.145, 0.04)) * faceMask;
    lipDelta[i * 3] = 0;
    lipDelta[i * 3 + 1] = (uy > -0.355 ? 1 : -1) * fullLips * 0.002;
    lipDelta[i * 3 + 2] = fullLips * 0.006;

    // Skinning weights: Head bone (index 4) + Jaw bone (index 5)
    const jw = clamp01(jawMask * 0.85);
    skinIndices[i * 4] = 4; // Head
    skinIndices[i * 4 + 1] = 5; // Jaw
    skinIndices[i * 4 + 2] = 0;
    skinIndices[i * 4 + 3] = 0;
    skinWeights[i * 4] = 1 - jw;
    skinWeights[i * 4 + 1] = jw;
    skinWeights[i * 4 + 2] = 0;
    skinWeights[i * 4 + 3] = 0;
  }

  geo.setAttribute('position', new THREE.BufferAttribute(basePositions, 3));
  geo.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(skinIndices, 4));
  geo.setAttribute('skinWeight', new THREE.Float32BufferAttribute(skinWeights, 4));
  geo.morphTargetsRelative = true;
  geo.morphAttributes.position = [
    new THREE.Float32BufferAttribute(smileDelta, 3),
    new THREE.Float32BufferAttribute(browDelta, 3),
    new THREE.Float32BufferAttribute(jawDelta, 3),
    new THREE.Float32BufferAttribute(cheekDelta, 3),
    new THREE.Float32BufferAttribute(lipDelta, 3),
  ];
  geo.computeVertexNormals();
  return geo;
}

function clamp01(v) {
  return Math.max(0, Math.min(1, v));
}

function buildNeckAndShouldersGeometry() {
  // Parametric sculpted neck + sternocleidomastoid + clavicle studio bust base
  const radialSegs = 64;
  const heightSegs = 36;
  const geo = new THREE.CylinderGeometry(0.046, 0.125, 0.155, radialSegs, heightSegs, false);
  const pos = geo.attributes.position;

  for (let i = 0; i < pos.count; i++) {
    let x = pos.getX(i);
    let y = pos.getY(i); // -0.0775 to +0.0775
    let z = pos.getZ(i);
    const t = (y + 0.0775) / 0.155; // 0 = base chest, 1 = upper neck
    const angle = Math.atan2(x, z);

    // Elliptical shoulder flare at lower third, slender cylindrical neck above
    const shoulderBlend = 1 - smoothstep(0.05, 0.56, t);
    const rx = 0.044 + shoulderBlend * 0.088;
    const rz = 0.046 + shoulderBlend * 0.032;

    const dirX = Math.sin(angle);
    const dirZ = Math.cos(angle);
    const rFactor = Math.min(1, Math.hypot(x, z) / Math.max(0.0001, (1 - t) * 0.125 + t * 0.046));

    x = dirX * rx * rFactor;
    z = dirZ * rz * rFactor;

    // Gentle forward tilt of cervical spine
    z -= (1 - t) * 0.014;

    // Clavicle collarbones across front upper chest
    const clav = gaussian(Math.abs(dirX) - 0.52, t - 0.36, 0.34, 0.085) * smoothstep(0.1, 0.8, dirZ);
    z += clav * 0.0085 * rFactor;
    y += clav * 0.004 * rFactor;

    // Sternocleidomastoid subtle neck tendons
    const scm = gaussian(Math.abs(dirX) - 0.38, t - 0.68, 0.18, 0.24) * smoothstep(0.0, 0.7, dirZ);
    z += scm * 0.0038 * rFactor;

    // Clean gallery bust scoop on lower front & sides
    const worldY = y + 0.118;
    pos.setXYZ(i, x, worldY, z);
  }
  geo.computeVertexNormals();
  return geo;
}

function buildStylizedHairCrown() {
  const hairGroup = new THREE.Group();
  hairGroup.name = 'SculptedHairCoiffure';

  const hairMat = new THREE.MeshPhysicalMaterial({
    color: 0x211e27,
    roughness: 0.54,
    metalness: 0.06,
    clearcoat: 0.16,
    clearcoatRoughness: 0.48,
    sheen: 0.85,
    sheenColor: new THREE.Color(0xcfa86e),
    sheenRoughness: 0.42,
  });

  // Cohesive swept-back classical studio coiffure hugging the cranium cleanly (zero detached tubes)
  const capGeo = new THREE.SphereGeometry(1, 72, 56);
  capGeo.rotateY(-Math.PI / 2);
  const pos = capGeo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const ux = pos.getX(i);
    const uy = pos.getY(i);
    const uz = pos.getZ(i);

    let x = ux * 0.081;
    let y = uy * 0.118;
    let z = uz * 0.104;

    // Soft arched widow's-peak classical hairline sweeping smoothly back behind the temples & ears
    const hairlineY = 0.56 - 0.14 * Math.pow(Math.abs(ux), 1.4);
    const faceReveal = smoothstep(-0.08, 0.38, uz) * smoothstep(hairlineY + 0.14, hairlineY - 0.18, uy);
    if (faceReveal > 0.001) {
      // Tuck smoothly inside cranium so the full forehead, temples, brows, and jaw stay crystal clear
      z -= faceReveal * 0.068;
      x *= 1 - faceReveal * 0.22;
    }

    // Swept occipital volume & sculpted hair wave fluting
    const backSweep = smoothstep(0.15, -0.65, uz);
    z -= backSweep * 0.022;
    y += backSweep * smoothstep(0.1, 0.85, uy) * 0.009;
    y -= backSweep * smoothstep(-0.15, -0.85, uy) * 0.012;

    const az = Math.atan2(ux, uz);
    const waveFlute = Math.sin(az * 24 + uy * 5.0) * 0.0012 + Math.cos(az * 12 - uy * 3.5) * 0.0014;
    const fluteMask = (1 - faceReveal) * smoothstep(-0.55, 0.35, uy);
    x *= 1 + waveFlute * 11 * fluteMask;
    z *= 1 + waveFlute * 11 * fluteMask;

    pos.setXYZ(i, x, y + 0.273, z - 0.008);
  }
  capGeo.computeVertexNormals();
  const capMesh = new THREE.Mesh(capGeo, hairMat);
  capMesh.name = 'Hair_Sculpted_Coiffure';
  capMesh.castShadow = true;
  capMesh.receiveShadow = true;
  hairGroup.add(capMesh);

  // Classical occipital sculpted chignon bun + champagne-gold hair pin accent
  const chignonGeo = new THREE.SphereGeometry(0.042, 36, 28);
  const chPos = chignonGeo.attributes.position;
  for (let i = 0; i < chPos.count; i++) {
    const cx = chPos.getX(i);
    const cy = chPos.getY(i);
    const cz = chPos.getZ(i);
    const twist = Math.sin(Math.atan2(cy, cx) * 10 + cz * 40) * 0.0018;
    chPos.setXYZ(i, cx * 1.08 + twist, cy * 0.92, cz * 0.82);
  }
  chignonGeo.computeVertexNormals();
  const chignon = new THREE.Mesh(chignonGeo, hairMat);
  chignon.name = 'Hair_Occipital_Chignon';
  chignon.position.set(0, 0.245, -0.118);
  chignon.castShadow = true;
  hairGroup.add(chignon);

  const goldPinMat = new THREE.MeshStandardMaterial({ color: 0xdfb973, roughness: 0.2, metalness: 0.94 });
  const crownBand = new THREE.Mesh(new THREE.TorusGeometry(0.044, 0.0028, 12, 48), goldPinMat);
  crownBand.name = 'Hair_Gold_Filigree_Band';
  crownBand.position.set(0, 0.245, -0.106);
  hairGroup.add(crownBand);

  return hairGroup;
}

export function createCraniofacialBustSubject() {
  const root = new THREE.Group();
  root.name = 'FF7R_Craniofacial_Bust';

  // Diagnostic 8-bone facial/bust skeleton hierarchy
  const rootBone = new THREE.Bone();
  rootBone.name = 'Root';
  rootBone.position.set(0, 0.04, 0);

  const clavL = new THREE.Bone();
  clavL.name = 'Clavicle_L';
  clavL.position.set(0.06, 0.095, 0.01);
  rootBone.add(clavL);

  const clavR = new THREE.Bone();
  clavR.name = 'Clavicle_R';
  clavR.position.set(-0.06, 0.095, 0.01);
  rootBone.add(clavR);

  const neckBone = new THREE.Bone();
  neckBone.name = 'Neck';
  neckBone.position.set(0, 0.125, -0.008);
  rootBone.add(neckBone);

  const headBone = new THREE.Bone();
  headBone.name = 'Head';
  headBone.position.set(0, 0.095, 0.008);
  neckBone.add(headBone);

  const jawBone = new THREE.Bone();
  jawBone.name = 'Jaw';
  jawBone.position.set(0, -0.055, 0.048);
  headBone.add(jawBone);

  const eyeLBone = new THREE.Bone();
  eyeLBone.name = 'Eye_L';
  eyeLBone.position.set(0.029, 0.016, 0.074);
  headBone.add(eyeLBone);

  const eyeRBone = new THREE.Bone();
  eyeRBone.name = 'Eye_R';
  eyeRBone.position.set(-0.029, 0.016, 0.074);
  headBone.add(eyeRBone);

  const bones = [rootBone, clavL, clavR, neckBone, headBone, jawBone, eyeLBone, eyeRBone];
  root.add(rootBone);
  root.updateMatrixWorld(true);
  const skeleton = new THREE.Skeleton(bones);

  const { map: skinMap, bumpMap: skinBump } = createSkinTextures();
  const skinMat = new THREE.MeshPhysicalMaterial({
    color: 0xffffff,
    map: skinMap,
    bumpMap: skinBump,
    bumpScale: 0.0005,
    roughness: 0.44,
    metalness: 0.0,
    sheen: 0.25,
    sheenColor: new THREE.Color(0xf2a58c),
    sheenRoughness: 0.72,
    clearcoat: 0.08,
    clearcoatRoughness: 0.45,
  });

  // Skinned head mesh with 5 live morph targets
  const headGeo = buildSculptedHeadGeometry();
  const headMesh = new THREE.SkinnedMesh(headGeo, skinMat);
  headMesh.name = 'Craniofacial_Head';
  headMesh.castShadow = true;
  headMesh.receiveShadow = true;
  headMesh.bind(skeleton);
  headMesh.morphTargetDictionary = {
    Smile_Gentle: 0,
    Brow_Focus: 1,
    Jaw_Open: 2,
    Cheek_Sculpt: 3,
    Lip_Fullness: 4,
  };
  headMesh.morphTargetInfluences = [0, 0, 0, 0.15, 0];
  root.add(headMesh);

  // Sculpted neck & shoulders
  const neckMat = new THREE.MeshPhysicalMaterial({
    color: 0xebd0bb,
    bumpMap: skinBump,
    bumpScale: 0.0004,
    roughness: 0.46,
    metalness: 0.0,
    sheen: 0.2,
    sheenColor: new THREE.Color(0xeaa08a),
  });
  const neckMesh = new THREE.Mesh(buildNeckAndShouldersGeometry(), neckMat);
  neckMesh.name = 'Neck_Clavicle_Bust';
  neckMesh.castShadow = true;
  neckMesh.receiveShadow = true;
  root.add(neckMesh);

  // Recessed photorealistic multi-layer eyes
  const irisTex = createIrisTexture();
  const eyeMat = new THREE.MeshPhysicalMaterial({
    map: irisTex,
    roughness: 0.06,
    metalness: 0.0,
    clearcoat: 1.0,
    clearcoatRoughness: 0.03,
  });
  const eyeGeo = new THREE.SphereGeometry(0.0116, 28, 20);
  eyeGeo.rotateY(-Math.PI / 2);

  for (const [side, xSign] of [['L', 1], ['R', -1]]) {
    const eye = new THREE.Mesh(eyeGeo, eyeMat);
    eye.name = `Eye_${side}_Globe`;
    eye.position.set(xSign * 0.022, 0.2725, 0.0785);
    root.add(eye);
  }

  // Sculpted bilateral ears
  const earGeo = new THREE.TorusGeometry(0.016, 0.0055, 12, 24, Math.PI * 1.45);
  for (const [side, xSign] of [['L', 1], ['R', -1]]) {
    const ear = new THREE.Mesh(earGeo, neckMat);
    ear.name = `Ear_${side}`;
    ear.position.set(xSign * 0.073, 0.264, -0.005);
    ear.rotation.set(0.18, xSign * 1.32, xSign * -0.15);
    ear.scale.set(0.85, 1.32, 0.65);
    ear.castShadow = true;
    root.add(ear);
  }

  // Stylized swept hair crown & locks
  root.add(buildStylizedHairCrown());

  // Architectural Obsidian & Champagne-Gold Studio Plinth
  const obsidianMat = new THREE.MeshPhysicalMaterial({
    color: 0x121319,
    roughness: 0.24,
    metalness: 0.45,
    clearcoat: 0.6,
    clearcoatRoughness: 0.18,
  });
  const brassMat = new THREE.MeshStandardMaterial({
    color: 0xd8b472,
    roughness: 0.22,
    metalness: 0.92,
  });

  const plinthBase = new THREE.Mesh(new THREE.CylinderGeometry(0.118, 0.132, 0.034, 64), obsidianMat);
  plinthBase.name = 'Plinth_Obsidian_Base';
  plinthBase.position.y = 0.017;
  plinthBase.castShadow = true;
  plinthBase.receiveShadow = true;
  root.add(plinthBase);

  const plinthCollar = new THREE.Mesh(new THREE.CylinderGeometry(0.119, 0.121, 0.006, 64), brassMat);
  plinthCollar.name = 'Plinth_Gold_Bezel';
  plinthCollar.position.y = 0.036;
  root.add(plinthCollar);

  const plinthPedestal = new THREE.Mesh(new THREE.CylinderGeometry(0.056, 0.076, 0.018, 48), obsidianMat);
  plinthPedestal.name = 'Plinth_Stem';
  plinthPedestal.position.y = 0.046;
  plinthPedestal.castShadow = true;
  root.add(plinthPedestal);

  return root;
}

// ---------------------------------------------------------------------------
// Reference 2: Draped Silk & Velvet Mantle (3 Cloth Morphs + 6 Bones)
// ---------------------------------------------------------------------------

export function createDrapedClothMantleSubject() {
  const root = new THREE.Group();
  root.name = 'Couture_Draped_Mantle';

  // 6-bone drape hierarchy
  const rootBone = new THREE.Bone();
  rootBone.name = 'Root';
  rootBone.position.set(0, 0.04, 0);
  const spineBone = new THREE.Bone();
  spineBone.name = 'Spine_Upper';
  spineBone.position.set(0, 0.18, 0);
  rootBone.add(spineBone);
  const shL = new THREE.Bone();
  shL.name = 'Shoulder_L';
  shL.position.set(0.12, 0.14, 0);
  spineBone.add(shL);
  const shR = new THREE.Bone();
  shR.name = 'Shoulder_R';
  shR.position.set(-0.12, 0.14, 0);
  spineBone.add(shR);
  const mFront = new THREE.Bone();
  mFront.name = 'Mantle_Front';
  mFront.position.set(0, -0.06, 0.11);
  spineBone.add(mFront);
  const mBack = new THREE.Bone();
  mBack.name = 'Mantle_Back';
  mBack.position.set(0, -0.08, -0.11);
  spineBone.add(mBack);

  const bones = [rootBone, spineBone, shL, shR, mFront, mBack];
  root.add(rootBone);
  root.updateMatrixWorld(true);
  const skeleton = new THREE.Skeleton(bones);

  // High-resolution draped catenary cloth surface
  const uSegs = 112;
  const vSegs = 68;
  const clothGeo = new THREE.CylinderGeometry(0.085, 0.21, 0.36, uSegs, vSegs, true);
  const pos = clothGeo.attributes.position;
  const count = pos.count;

  const basePos = new Float32Array(count * 3);
  const windDelta = new Float32Array(count * 3);
  const collarDelta = new Float32Array(count * 3);
  const flareDelta = new Float32Array(count * 3);
  const skinIndices = new Uint16Array(count * 4);
  const skinWeights = new Float32Array(count * 4);

  for (let i = 0; i < count; i++) {
    const ox = pos.getX(i);
    const oy = pos.getY(i); // -0.18 to +0.18
    const oz = pos.getZ(i);
    // Clamp strictly into [0, 1] so float32 rounding on cylinder caps never feeds negative base into Math.pow
    const t = clamp01((0.18 - oy) / 0.36); // 0 = collar top, 1 = hem bottom
    const theta = Math.atan2(ox, oz);

    // Sculpted shoulder breadth (wider on X, streamlined on Z)
    const shoulderArch = Math.pow(t, 0.62);
    const baseRx = 0.064 + shoulderArch * 0.135;
    const baseRz = 0.058 + shoulderArch * 0.098;

    // Multi-harmonic natural gravity pleats deepening gracefully from collar to hem
    const pleatEnv = smoothstep(0.06, 0.88, t);
    const primaryPleats = Math.sin(theta * 9 + 0.4 * Math.sin(t * 4.2)) * 0.019 * pleatEnv;
    const secondaryFolds = Math.cos(theta * 15 - t * 2.1) * 0.0085 * pleatEnv;
    const shoulderCatenary = -Math.pow(Math.cos(theta), 2) * 0.012 * (1 - t);

    const rx = baseRx + primaryPleats + secondaryFolds;
    const rz = baseRz + primaryPleats * 0.85 + secondaryFolds * 0.85;

    const x = Math.sin(theta) * rx;
    const z = Math.cos(theta) * rz;
    // Asymmetric haute-couture front/back cascade hem
    const hemCascade = Math.cos(theta - 0.35) * 0.028 * Math.pow(t, 1.5);
    const y = oy + 0.235 + shoulderCatenary - hemCascade;

    basePos[i * 3] = x;
    basePos[i * 3 + 1] = y;
    basePos[i * 3 + 2] = z;

    // Morph 1: Wind_Sweep
    const windWeight = Math.pow(t, 1.45);
    windDelta[i * 3] = windWeight * (0.048 + 0.015 * Math.sin(theta * 5));
    windDelta[i * 3 + 1] = windWeight * 0.016;
    windDelta[i * 3 + 2] = -windWeight * 0.032;

    // Morph 2: Collar_Lift
    const collarWeight = Math.pow(1 - t, 2.2);
    collarDelta[i * 3] = Math.sin(theta) * collarWeight * 0.014;
    collarDelta[i * 3 + 1] = collarWeight * 0.036;
    collarDelta[i * 3 + 2] = Math.cos(theta) * collarWeight * 0.014;

    // Morph 3: Hem_Flare
    const flareWeight = Math.pow(t, 1.8);
    flareDelta[i * 3] = Math.sin(theta) * flareWeight * 0.055;
    flareDelta[i * 3 + 1] = flareWeight * 0.012;
    flareDelta[i * 3 + 2] = Math.cos(theta) * flareWeight * 0.055;

    // Bind to spine + mantle front/back bones
    const frontW = clamp01(0.5 + 0.5 * Math.cos(theta));
    skinIndices[i * 4] = 1; // Spine_Upper
    skinIndices[i * 4 + 1] = 4; // Mantle_Front
    skinIndices[i * 4 + 2] = 5; // Mantle_Back
    skinIndices[i * 4 + 3] = 0;
    skinWeights[i * 4] = 1 - t * 0.65;
    skinWeights[i * 4 + 1] = t * 0.65 * frontW;
    skinWeights[i * 4 + 2] = t * 0.65 * (1 - frontW);
    skinWeights[i * 4 + 3] = 0;
  }

  clothGeo.setAttribute('position', new THREE.BufferAttribute(basePos, 3));
  clothGeo.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(skinIndices, 4));
  clothGeo.setAttribute('skinWeight', new THREE.Float32BufferAttribute(skinWeights, 4));
  clothGeo.morphTargetsRelative = true;
  clothGeo.morphAttributes.position = [
    new THREE.Float32BufferAttribute(windDelta, 3),
    new THREE.Float32BufferAttribute(collarDelta, 3),
    new THREE.Float32BufferAttribute(flareDelta, 3),
  ];
  clothGeo.computeVertexNormals();

  const weaveTex = createFabricWeaveTexture();
  const clothMat = new THREE.MeshPhysicalMaterial({
    color: 0x201829, // deep obsidian-plum velvet
    bumpMap: weaveTex,
    bumpScale: 0.0014,
    roughness: 0.68,
    metalness: 0.04,
    sheen: 1.0,
    sheenColor: new THREE.Color(0xe5c381), // champagne-gold silk sheen grazing highlight
    sheenRoughness: 0.36,
    side: THREE.DoubleSide,
  });

  const clothMesh = new THREE.SkinnedMesh(clothGeo, clothMat);
  clothMesh.name = 'Silk_Velvet_Mantle';
  clothMesh.castShadow = true;
  clothMesh.receiveShadow = true;
  clothMesh.bind(skeleton);
  clothMesh.morphTargetDictionary = {
    Wind_Sweep: 0,
    Collar_Lift: 1,
    Hem_Flare: 2,
  };
  clothMesh.morphTargetInfluences = [0.12, 0, 0];
  root.add(clothMesh);

  // Inner dark studio mannequin form & brushed champagne-gold collar clasp
  const formMat = new THREE.MeshStandardMaterial({ color: 0x16171e, roughness: 0.42, metalness: 0.25 });
  const formCore = new THREE.Mesh(new THREE.CylinderGeometry(0.052, 0.088, 0.32, 40), formMat);
  formCore.name = 'Mannequin_Core';
  formCore.position.y = 0.24;
  root.add(formCore);

  const goldMat = new THREE.MeshStandardMaterial({ color: 0xdcb874, roughness: 0.2, metalness: 0.94 });
  const collarRing = new THREE.Mesh(new THREE.TorusGeometry(0.068, 0.0065, 16, 48), goldMat);
  collarRing.name = 'Collar_Gold_Torc';
  collarRing.rotation.x = Math.PI / 2;
  collarRing.position.y = 0.415;
  collarRing.castShadow = true;
  root.add(collarRing);

  const clasp = new THREE.Mesh(new THREE.OctahedronGeometry(0.017, 1), goldMat);
  clasp.name = 'Collar_Brooch_Clasp';
  clasp.position.set(0, 0.405, 0.072);
  clasp.scale.set(1.2, 1.35, 0.45);
  root.add(clasp);

  const stand = new THREE.Mesh(
    new THREE.CylinderGeometry(0.13, 0.145, 0.032, 64),
    new THREE.MeshPhysicalMaterial({ color: 0x111218, roughness: 0.22, metalness: 0.5, clearcoat: 0.5 })
  );
  stand.name = 'Mantle_Plinth';
  stand.position.y = 0.016;
  stand.receiveShadow = true;
  root.add(stand);

  return root;
}

// ---------------------------------------------------------------------------
// Reference 3: Geometric Hard-Surface Studio Benchmark (Look-Dev Shaderball)
// ---------------------------------------------------------------------------

export function createHardSurfaceBenchmarkSubject() {
  const root = new THREE.Group();
  root.name = 'LookDev_HardSurface_Benchmark';

  const brushedTex = createBrushedMetalTexture();

  const obsidianMetal = new THREE.MeshPhysicalMaterial({
    color: 0x1b1e28,
    roughness: 0.28,
    metalness: 0.86,
    bumpMap: brushedTex,
    bumpScale: 0.0008,
    clearcoat: 0.4,
    clearcoatRoughness: 0.15,
  });

  const champagneBrass = new THREE.MeshStandardMaterial({
    color: 0xdfb973,
    roughness: 0.19,
    metalness: 0.95,
    bumpMap: brushedTex,
    bumpScale: 0.0004,
  });

  const porcelainCore = new THREE.MeshPhysicalMaterial({
    color: 0xf1ebe0,
    roughness: 0.18,
    metalness: 0.0,
    clearcoat: 0.92,
    clearcoatRoughness: 0.08,
  });

  const chromeMat = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    roughness: 0.03,
    metalness: 1.0,
  });

  const neutralMatte = new THREE.MeshStandardMaterial({
    color: 0x808080, // 18% studio neutral grey
    roughness: 0.92,
    metalness: 0.0,
  });

  // Machined octagonal obsidian pedestal base
  const basePedestal = new THREE.Mesh(new THREE.CylinderGeometry(0.165, 0.182, 0.036, 8), obsidianMetal);
  basePedestal.name = 'Benchmark_Pedestal';
  basePedestal.position.y = 0.018;
  basePedestal.castShadow = true;
  basePedestal.receiveShadow = true;
  root.add(basePedestal);

  const trimRing = new THREE.Mesh(new THREE.CylinderGeometry(0.166, 0.168, 0.005, 8), champagneBrass);
  trimRing.name = 'Benchmark_Base_Trim';
  trimRing.position.y = 0.038;
  root.add(trimRing);

  // Outer sculpted shaderball shell (two hemispherical bevelled cowls revealing inner core)
  const upperShell = new THREE.Mesh(
    new THREE.SphereGeometry(0.118, 64, 32, 0, Math.PI * 2, 0.16, Math.PI * 0.42),
    obsidianMetal
  );
  upperShell.name = 'Shaderball_Upper_Cowl';
  upperShell.position.y = 0.185;
  upperShell.castShadow = true;
  upperShell.receiveShadow = true;
  root.add(upperShell);

  const lowerShell = new THREE.Mesh(
    new THREE.SphereGeometry(0.118, 64, 32, 0, Math.PI * 2, Math.PI * 0.56, Math.PI * 0.36),
    obsidianMetal
  );
  lowerShell.name = 'Shaderball_Lower_Cowl';
  lowerShell.position.y = 0.185;
  lowerShell.castShadow = true;
  lowerShell.receiveShadow = true;
  root.add(lowerShell);

  // Dual machined champagne-gold equatorial & polar precision bezel rings
  const eqRing = new THREE.Mesh(new THREE.TorusGeometry(0.121, 0.0075, 20, 72), champagneBrass);
  eqRing.name = 'Shaderball_Equatorial_Bezel';
  eqRing.rotation.x = Math.PI / 2;
  eqRing.position.y = 0.185;
  eqRing.castShadow = true;
  root.add(eqRing);

  const tiltRing = new THREE.Mesh(new THREE.TorusGeometry(0.132, 0.0045, 16, 72), champagneBrass);
  tiltRing.name = 'Shaderball_Gyro_Ring';
  tiltRing.rotation.set(0.62, 0.4, 0.25);
  tiltRing.position.y = 0.185;
  root.add(tiltRing);

  // Glossy porcelain inner sphere
  const innerCore = new THREE.Mesh(new THREE.SphereGeometry(0.088, 48, 36), porcelainCore);
  innerCore.name = 'Shaderball_Porcelain_Core';
  innerCore.position.y = 0.185;
  innerCore.castShadow = true;
  innerCore.receiveShadow = true;
  root.add(innerCore);

  // Left & Right Look-Dev Calibration Spheres (100% Chrome + 18% Matte Neutral Grey)
  const chromeBall = new THREE.Mesh(new THREE.SphereGeometry(0.034, 36, 28), chromeMat);
  chromeBall.name = 'Calib_Chrome_Sphere';
  chromeBall.position.set(-0.115, 0.072, 0.055);
  chromeBall.castShadow = true;
  root.add(chromeBall);

  const matteBall = new THREE.Mesh(new THREE.SphereGeometry(0.034, 36, 28), neutralMatte);
  matteBall.name = 'Calib_Neutral18_Sphere';
  matteBall.position.set(0.115, 0.072, 0.055);
  matteBall.castShadow = true;
  matteBall.receiveShadow = true;
  root.add(matteBall);

  // Front 6-Patch Macbeth ColorChecker Calibration Strip
  const macbethColors = [
    ['Dark_Skin', 0x735244],
    ['Light_Skin', 0xc29682],
    ['Blue_Sky', 0x627a9d],
    ['Foliage', 0x576c43],
    ['Champagne_Ref', 0xd8b472],
    ['Neutral_18', 0x7a7a7a],
  ];
  const chartBacking = new THREE.Mesh(new THREE.BoxGeometry(0.146, 0.028, 0.008), obsidianMetal);
  chartBacking.name = 'Macbeth_Chart_Frame';
  chartBacking.position.set(0, 0.054, 0.132);
  chartBacking.rotation.x = -0.35;
  root.add(chartBacking);

  macbethColors.forEach(([label, hex], idx) => {
    const patch = new THREE.Mesh(
      new THREE.BoxGeometry(0.02, 0.02, 0.004),
      new THREE.MeshStandardMaterial({ color: hex, roughness: 0.85, metalness: 0.0 })
    );
    patch.name = `Macbeth_${label}`;
    patch.position.set(-0.055 + idx * 0.022, 0.055, 0.135);
    patch.rotation.x = -0.35;
    root.add(patch);
  });

  return root;
}

export function buildReferenceSubject(subjectId) {
  switch (subjectId) {
    case 'cloth-mantle':
      return createDrapedClothMantleSubject();
    case 'hard-surface-benchmark':
      return createHardSurfaceBenchmarkSubject();
    case 'craniofacial-bust':
    default:
      return createCraniofacialBustSubject();
  }
}
