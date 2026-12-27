/**
 * LoveSpark 3D Inspector — 4 Studio Lighting Rigs & Offline Procedural PMREM Environment.
 *
 * Generates physically-plausible studio softbox reflection cubemaps 100% offline via
 * Three.js PMREMGenerator (zero external HDRI downloads).
 */

import * as THREE from '../vendor/three.module.min.js';

export const LIGHTING_RIGS = {
  fashion: {
    id: 'fashion',
    label: 'Fashion 3-Point',
    short: 'Fashion 3-Pt',
    bgHex: 0x0b0c12,
    exposure: 1.12,
    key: { color: 0xfff4e6, intensity: 2.85, pos: [2.1, 2.5, 2.3] },
    fill: { color: 0x9cb8de, intensity: 0.95, pos: [-2.4, 1.3, 1.5] },
    rim: { color: 0xf0c67d, intensity: 2.35, pos: [-1.1, 2.1, -2.5] },
    hemi: { sky: 0xd9d2c5, ground: 0x1a1820, intensity: 0.55 },
    env: { top: 0x262934, keyBox: 0xfff2dc, fillBox: 0x8eaad4, rimBox: 0xecc478, floor: 0x0b0c12 },
  },
  golden: {
    id: 'golden',
    label: 'Golden Hour',
    short: 'Golden Hour',
    bgHex: 0x110c0b,
    exposure: 1.15,
    key: { color: 0xffb86b, intensity: 3.15, pos: [2.8, 1.15, 1.9] },
    fill: { color: 0x7d89c7, intensity: 0.85, pos: [-2.2, 1.8, 1.6] },
    rim: { color: 0xffd287, intensity: 2.65, pos: [-1.4, 1.6, -2.4] },
    hemi: { sky: 0xe6b892, ground: 0x22171a, intensity: 0.5 },
    env: { top: 0x291e28, keyBox: 0xffb35c, fillBox: 0x6f7dbd, rimBox: 0xffd388, floor: 0x140d0c },
  },
  penthouse: {
    id: 'penthouse',
    label: 'Penthouse Twilight',
    short: 'Twilight',
    bgHex: 0x080a12,
    exposure: 1.14,
    key: { color: 0xbcd3ff, intensity: 2.25, pos: [1.9, 2.6, 2.1] },
    fill: { color: 0x4b5c94, intensity: 0.9, pos: [-2.5, 1.1, 1.8] },
    rim: { color: 0xecc16e, intensity: 3.1, pos: [0.9, 1.8, -2.6] },
    hemi: { sky: 0x7c90bf, ground: 0x11121c, intensity: 0.48 },
    env: { top: 0x12192e, keyBox: 0xb7d0ff, fillBox: 0x3b4d82, rimBox: 0xf4c872, floor: 0x070910 },
  },
  macbeth: {
    id: 'macbeth',
    label: 'Neutral Macbeth',
    short: 'Macbeth D65',
    bgHex: 0x16171b,
    exposure: 1.05,
    key: { color: 0xffffff, intensity: 2.2, pos: [2.0, 2.4, 2.4] },
    fill: { color: 0xfafafa, intensity: 1.55, pos: [-2.2, 1.8, 2.0] },
    rim: { color: 0xffffff, intensity: 1.25, pos: [0.0, 2.2, -2.5] },
    hemi: { sky: 0xffffff, ground: 0x4a4c52, intensity: 0.85 },
    env: { top: 0x4a4d54, keyBox: 0xffffff, fillBox: 0xe8e8e8, rimBox: 0xf2f2f2, floor: 0x24262b },
  },
};

function createStudioEnvTexture(pmrem, envPalette) {
  const envScene = new THREE.Scene();
  envScene.background = new THREE.Color(envPalette.floor);

  // Overhead studio silk diffuser strip
  const topPanel = new THREE.Mesh(
    new THREE.PlaneGeometry(8, 3.2),
    new THREE.MeshBasicMaterial({ color: envPalette.top, side: THREE.DoubleSide })
  );
  topPanel.position.set(0, 4.2, 0);
  topPanel.rotation.x = Math.PI / 2;
  envScene.add(topPanel);

  // Key octabox
  const keyPanel = new THREE.Mesh(
    new THREE.PlaneGeometry(3.6, 3.6),
    new THREE.MeshBasicMaterial({ color: envPalette.keyBox, side: THREE.DoubleSide })
  );
  keyPanel.position.set(4.2, 2.4, 3.4);
  keyPanel.lookAt(0, 0.5, 0);
  envScene.add(keyPanel);

  // Fill bounce reflector
  const fillPanel = new THREE.Mesh(
    new THREE.PlaneGeometry(4.2, 3.0),
    new THREE.MeshBasicMaterial({ color: envPalette.fillBox, side: THREE.DoubleSide })
  );
  fillPanel.position.set(-4.5, 1.5, 2.2);
  fillPanel.lookAt(0, 0.4, 0);
  envScene.add(fillPanel);

  // Rim strip accent
  const rimPanel = new THREE.Mesh(
    new THREE.PlaneGeometry(2.2, 4.4),
    new THREE.MeshBasicMaterial({ color: envPalette.rimBox, side: THREE.DoubleSide })
  );
  rimPanel.position.set(-1.6, 2.0, -4.4);
  rimPanel.lookAt(0, 0.6, 0);
  envScene.add(rimPanel);

  // Small crisp catchlight accent for eye speculars
  const catchDot = new THREE.Mesh(
    new THREE.CircleGeometry(0.55, 24),
    new THREE.MeshBasicMaterial({ color: 0xffffff, side: THREE.DoubleSide })
  );
  catchDot.position.set(1.8, 1.7, 3.8);
  catchDot.lookAt(0, 0.3, 0);
  envScene.add(catchDot);

  const renderTarget = pmrem.fromScene(envScene, 0.04);
  // Dispose temporary env scene geometries & materials
  envScene.traverse((obj) => {
    if (obj.isMesh) {
      obj.geometry.dispose();
      obj.material.dispose();
    }
  });
  return renderTarget;
}

export class StudioLightingController {
  constructor(scene, renderer) {
    this.scene = scene;
    this.renderer = renderer;
    this.pmrem = new THREE.PMREMGenerator(renderer);
    this.pmrem.compileEquirectangularShader();
    this.envCache = new Map();
    this.activeRig = 'fashion';

    this.rigGroup = new THREE.Group();
    this.rigGroup.name = 'StudioLightingRig';
    this.rigGroup.userData.isInspectorOverlay = true;

    this.keyLight = new THREE.DirectionalLight(0xfff4e6, 2.85);
    this.keyLight.castShadow = true;
    this.keyLight.shadow.mapSize.set(1024, 1024);
    this.keyLight.shadow.bias = -0.0004;
    this.keyLight.shadow.normalBias = 0.015;
    this.keyLight.shadow.camera.near = 0.2;
    this.keyLight.shadow.camera.far = 14;
    this.rigGroup.add(this.keyLight);
    this.rigGroup.add(this.keyLight.target);

    this.fillLight = new THREE.DirectionalLight(0x9cb8de, 0.95);
    this.rigGroup.add(this.fillLight);

    this.rimLight = new THREE.DirectionalLight(0xf0c67d, 2.35);
    this.rigGroup.add(this.rimLight);

    this.hemiLight = new THREE.HemisphereLight(0xd9d2c5, 0x1a1820, 0.55);
    this.rigGroup.add(this.hemiLight);

    // Subtle studio floor shadow catcher + champagne calibration ring
    this.stageGroup = new THREE.Group();
    this.stageGroup.userData.isInspectorOverlay = true;
    const floorMat = new THREE.ShadowMaterial({ opacity: 0.36 });
    this.floorMesh = new THREE.Mesh(new THREE.CircleGeometry(1.6, 64), floorMat);
    this.floorMesh.rotation.x = -Math.PI / 2;
    this.floorMesh.receiveShadow = true;
    this.floorMesh.userData.isInspectorOverlay = true;
    this.stageGroup.add(this.floorMesh);

    // Architectural concentric calibration rings on studio plinth plane
    this.rings = [];
    for (const [radius, opacity] of [[0.24, 0.38], [0.42, 0.16], [0.64, 0.08]]) {
      const ringGeo = new THREE.RingGeometry(radius - 0.0022, radius, 96);
      const ringMat = new THREE.MeshBasicMaterial({
        color: 0xd8b472,
        transparent: true,
        opacity,
        side: THREE.DoubleSide,
        depthWrite: false,
      });
      const ring = new THREE.Mesh(ringGeo, ringMat);
      ring.rotation.x = -Math.PI / 2;
      ring.position.y = 0.0008;
      ring.userData.isInspectorOverlay = true;
      this.rings.push(ring);
      this.stageGroup.add(ring);
    }

    this.scene.add(this.rigGroup);
    this.scene.add(this.stageGroup);
    this.setRig('fashion');
  }

  fitStageToBox(boundingBox) {
    const center = new THREE.Vector3();
    const size = new THREE.Vector3();
    boundingBox.getCenter(center);
    boundingBox.getSize(size);
    const maxDim = Math.max(0.25, size.x, size.y, size.z);

    this.stageGroup.position.set(center.x, boundingBox.min.y - 0.001, center.z);
    const scale = maxDim / 0.42;
    this.stageGroup.scale.setScalar(scale);

    // Fit directional shadow frustum cleanly around subject
    const d = maxDim * 1.4;
    this.keyLight.shadow.camera.left = -d;
    this.keyLight.shadow.camera.right = d;
    this.keyLight.shadow.camera.top = d;
    this.keyLight.shadow.camera.bottom = -d;
    this.keyLight.shadow.camera.near = 0.05;
    this.keyLight.shadow.camera.far = Math.max(12, maxDim * 18);
    this.keyLight.shadow.camera.updateProjectionMatrix();

    const preset = LIGHTING_RIGS[this.activeRig];
    const lightScale = Math.max(1, maxDim * 2.4);
    this.keyLight.position.set(
      center.x + preset.key.pos[0] * lightScale,
      center.y + preset.key.pos[1] * lightScale,
      center.z + preset.key.pos[2] * lightScale
    );
    this.keyLight.target.position.copy(center);
    this.keyLight.target.updateMatrixWorld();

    this.fillLight.position.set(
      center.x + preset.fill.pos[0] * lightScale,
      center.y + preset.fill.pos[1] * lightScale,
      center.z + preset.fill.pos[2] * lightScale
    );
    this.rimLight.position.set(
      center.x + preset.rim.pos[0] * lightScale,
      center.y + preset.rim.pos[1] * lightScale,
      center.z + preset.rim.pos[2] * lightScale
    );
  }

  setRig(rigId) {
    const preset = LIGHTING_RIGS[rigId];
    if (!preset) return;
    this.activeRig = preset.id;

    this.scene.background = new THREE.Color(preset.bgHex);
    this.renderer.toneMappingExposure = preset.exposure;

    this.keyLight.color.setHex(preset.key.color);
    this.keyLight.intensity = preset.key.intensity;
    this.fillLight.color.setHex(preset.fill.color);
    this.fillLight.intensity = preset.fill.intensity;
    this.rimLight.color.setHex(preset.rim.color);
    this.rimLight.intensity = preset.rim.intensity;
    this.hemiLight.color.setHex(preset.hemi.sky);
    this.hemiLight.groundColor.setHex(preset.hemi.ground);
    this.hemiLight.intensity = preset.hemi.intensity;

    if (!this.envCache.has(preset.id)) {
      this.envCache.set(preset.id, createStudioEnvTexture(this.pmrem, preset.env));
    }
    this.scene.environment = this.envCache.get(preset.id).texture;
  }

  dispose() {
    for (const rt of this.envCache.values()) rt.dispose();
    this.envCache.clear();
    this.pmrem.dispose();
  }
}
