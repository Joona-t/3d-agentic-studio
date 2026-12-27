/**
 * LoveSpark 3D Inspector — Render Debug Mode & Overlay Controller.
 *
 * Supports:
 *   - PBR Lit (original materials + studio PMREM)
 *   - MatCap Clay (offline procedural studio sculptural clay MatCap)
 *   - World Normals (smooth/flat face normal inspection)
 *   - Roughness / Metalness (per-pixel channel visualizer: R=Metalness, G=Roughness)
 *   - Wireframe Overlay toggle (synced to live morph targets & skeleton)
 *   - Skeleton Bones toggle (champagne-gold X-ray SkeletonHelper)
 */

import * as THREE from '../vendor/three.module.min.js';

export const RENDER_MODES = [
  { id: 'pbr', label: 'PBR Lit' },
  { id: 'clay', label: 'MatCap Clay' },
  { id: 'normals', label: 'World Normals' },
  { id: 'roughmetal', label: 'Rough / Metal' },
];

function createStudioClayMatcapTexture() {
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  const cx = size / 2;
  const cy = size / 2;

  ctx.fillStyle = '#141214';
  ctx.fillRect(0, 0, size, size);

  // Warm sculptural terracotta-champagne studio clay sphere shading
  const baseGrad = ctx.createRadialGradient(cx * 0.72, cy * 0.66, size * 0.04, cx, cy, size * 0.5);
  baseGrad.addColorStop(0.0, '#f3dfc9');
  baseGrad.addColorStop(0.28, '#c8a68a');
  baseGrad.addColorStop(0.62, '#7d5f4c');
  baseGrad.addColorStop(0.88, '#382a24');
  baseGrad.addColorStop(1.0, '#5a4a3f'); // subtle Fresnel rim bounce
  ctx.fillStyle = baseGrad;
  ctx.beginPath();
  ctx.arc(cx, cy, size * 0.495, 0, Math.PI * 2);
  ctx.fill();

  // Soft studio key sheen specular
  const specGrad = ctx.createRadialGradient(cx * 0.68, cy * 0.6, 0, cx * 0.68, cy * 0.6, size * 0.24);
  specGrad.addColorStop(0.0, 'rgba(255, 248, 236, 0.42)');
  specGrad.addColorStop(1.0, 'rgba(255, 248, 236, 0.0)');
  ctx.fillStyle = specGrad;
  ctx.beginPath();
  ctx.arc(cx, cy, size * 0.495, 0, Math.PI * 2);
  ctx.fill();

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

function createRoughMetalDiagnosticMaterial(origMat) {
  const metalness = typeof origMat?.metalness === 'number' ? origMat.metalness : 0.0;
  const roughness = typeof origMat?.roughness === 'number' ? origMat.roughness : 0.65;
  const mat = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    metalness,
    roughness,
    roughnessMap: origMat?.roughnessMap || null,
    metalnessMap: origMat?.metalnessMap || null,
    side: origMat?.side ?? THREE.FrontSide,
  });
  mat.customProgramCacheKey = () => 'lovespark_rough_metal_v1';
  mat.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <dithering_fragment>',
      `
      // Diagnostic False-Color: R = Metalness, G = Roughness, B = 0.16 reference floor
      gl_FragColor = vec4(metalnessFactor, roughnessFactor, 0.16, 1.0);
      #include <dithering_fragment>
      `
    );
  };
  return mat;
}

export class DebugModeController {
  constructor(scene) {
    this.scene = scene;
    this.activeMode = 'pbr';
    this.wireframeEnabled = false;
    this.skeletonEnabled = false;

    this.originalMaterials = new WeakMap();
    this.roughMetalCache = new WeakMap();
    this.wireframeClones = [];
    this.skeletonHelpers = [];
    this.subjectRoot = null;

    this.clayMatcapTex = createStudioClayMatcapTexture();
    this.clayMaterial = new THREE.MeshMatcapMaterial({
      matcap: this.clayMatcapTex,
      side: THREE.DoubleSide,
    });
    this.normalsMaterial = new THREE.MeshNormalMaterial({
      side: THREE.DoubleSide,
    });
    this.wireframeMaterial = new THREE.MeshBasicMaterial({
      color: 0xe6c37a,
      wireframe: true,
      transparent: true,
      opacity: 0.36,
      depthTest: true,
      polygonOffset: true,
      polygonOffsetFactor: -1,
      polygonOffsetUnits: -1,
    });
  }

  attachSubject(root) {
    this.clearOverlays();
    this.subjectRoot = root;
    if (!root) return;

    root.traverse((obj) => {
      if (obj.userData && obj.userData.isInspectorOverlay) return;
      if (obj.isMesh) {
        this.originalMaterials.set(obj, obj.material);
      }
    });

    this.setMode(this.activeMode);
    this.setWireframe(this.wireframeEnabled);
    this.setSkeleton(this.skeletonEnabled);
  }

  setMode(modeId) {
    this.activeMode = modeId;
    if (!this.subjectRoot) return;

    this.subjectRoot.traverse((obj) => {
      if (obj.userData && obj.userData.isInspectorOverlay) return;
      if (!obj.isMesh) return;
      const orig = this.originalMaterials.get(obj);
      if (!orig) return;

      if (modeId === 'pbr') {
        obj.material = orig;
      } else if (modeId === 'clay') {
        obj.material = this.clayMaterial;
      } else if (modeId === 'normals') {
        obj.material = this.normalsMaterial;
      } else if (modeId === 'roughmetal') {
        const mapOne = (m) => {
          if (!this.roughMetalCache.has(m)) {
            this.roughMetalCache.set(m, createRoughMetalDiagnosticMaterial(m));
          }
          return this.roughMetalCache.get(m);
        };
        obj.material = Array.isArray(orig) ? orig.map(mapOne) : mapOne(orig);
      }
    });
  }

  setWireframe(enabled) {
    this.wireframeEnabled = Boolean(enabled);
    this._clearWireframes();
    if (!this.wireframeEnabled || !this.subjectRoot) return;

    const meshes = [];
    this.subjectRoot.traverse((obj) => {
      if (obj.userData && obj.userData.isInspectorOverlay) return;
      if (obj.isMesh && obj.geometry) meshes.push(obj);
    });

    for (const src of meshes) {
      let overlay;
      if (src.isSkinnedMesh && src.skeleton && src.parent) {
        overlay = new THREE.SkinnedMesh(src.geometry, this.wireframeMaterial);
        overlay.position.copy(src.position);
        overlay.quaternion.copy(src.quaternion);
        overlay.scale.copy(src.scale);
        overlay.bind(src.skeleton, src.bindMatrix);
        overlay.name = `${src.name}_WireOverlay`;
        overlay.userData.isInspectorOverlay = true;
        overlay.userData.sourceMesh = src;
        overlay.renderOrder = 10;
        if (src.morphTargetInfluences) {
          overlay.morphTargetInfluences = src.morphTargetInfluences;
        }
        src.parent.add(overlay);
      } else {
        overlay = new THREE.Mesh(src.geometry, this.wireframeMaterial);
        overlay.name = `${src.name}_WireOverlay`;
        overlay.userData.isInspectorOverlay = true;
        overlay.userData.sourceMesh = src;
        overlay.renderOrder = 10;
        if (src.morphTargetInfluences) {
          overlay.morphTargetInfluences = src.morphTargetInfluences;
        }
        src.add(overlay);
      }
      this.wireframeClones.push(overlay);
    }
  }

  setSkeleton(enabled) {
    this.skeletonEnabled = Boolean(enabled);
    this._clearSkeletons();
    if (!this.skeletonEnabled || !this.subjectRoot) return;

    const rootsWithBones = new Set();
    this.subjectRoot.traverse((obj) => {
      if (obj.userData && obj.userData.isInspectorOverlay) return;
      if (obj.isBone && (!obj.parent || !obj.parent.isBone)) {
        rootsWithBones.add(obj);
      }
    });

    for (const rootBone of rootsWithBones) {
      const helper = new THREE.SkeletonHelper(rootBone);
      helper.userData.isInspectorOverlay = true;
      helper.renderOrder = 999;
      const mat = helper.material;
      if (mat) {
        mat.depthTest = false;
        mat.depthWrite = false;
        mat.transparent = true;
        mat.opacity = 0.92;
        mat.vertexColors = false;
        mat.color = new THREE.Color(0xf2cf7e);
      }
      this.scene.add(helper);
      this.skeletonHelpers.push(helper);
    }
  }

  _clearWireframes() {
    for (const overlay of this.wireframeClones) {
      if (overlay.parent) overlay.parent.remove(overlay);
    }
    this.wireframeClones = [];
  }

  _clearSkeletons() {
    for (const helper of this.skeletonHelpers) {
      if (helper.parent) helper.parent.remove(helper);
      helper.dispose();
    }
    this.skeletonHelpers = [];
  }

  clearOverlays() {
    this._clearWireframes();
    this._clearSkeletons();
  }

  dispose() {
    this.clearOverlays();
    this.clayMatcapTex.dispose();
    this.clayMaterial.dispose();
    this.normalsMaterial.dispose();
    this.wireframeMaterial.dispose();
  }
}
