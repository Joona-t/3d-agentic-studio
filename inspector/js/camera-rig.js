/**
 * LoveSpark 3D Inspector — Studio Portrait Lens & Multi-Angle Turntable Camera Rig.
 *
 * Implements optically accurate 35mm full-frame focal lengths (100mm, 85mm, 50mm, 35mm)
 * with automatic dolly compensation so subject framing remains locked while perspective
 * compression shifts like real studio prime glass.
 */

import * as THREE from '../vendor/three.module.min.js';

const SENSOR_HEIGHT_MM = 24.0; // 35mm full-frame vertical gate height

export function focalLengthToVerticalFovDeg(mm) {
  return (2 * Math.atan(SENSOR_HEIGHT_MM / (2 * mm)) * 180) / Math.PI;
}

export const LENS_PRESETS = {
  100: { mm: 100, label: '100mm', note: 'Telephoto Flat', fov: focalLengthToVerticalFovDeg(100) },
  85: { mm: 85, label: '85mm', note: 'Portrait Prime', fov: focalLengthToVerticalFovDeg(85) },
  50: { mm: 50, label: '50mm', note: 'Standard Eye', fov: focalLengthToVerticalFovDeg(50) },
  35: { mm: 35, label: '35mm', note: 'Studio Wide', fov: focalLengthToVerticalFovDeg(35) },
};

export const VIEW_PRESETS = {
  front: {
    id: 'front',
    label: 'Front 0°',
    sheetLabel: '01 · FRONT 0°',
    azimuth: 0,
    elevation: 0.03,
    targetBiasY: 0,
  },
  threeQuarter: {
    id: 'threeQuarter',
    label: '3/4 Hero',
    sheetLabel: '02 · 3/4 HERO',
    azimuth: 0.64,
    elevation: 0.14,
    targetBiasY: 0.02,
  },
  leftProfile: {
    id: 'leftProfile',
    label: '90° Left Profile',
    sheetLabel: '03 · 90° LEFT PROFILE',
    azimuth: -Math.PI / 2,
    elevation: 0.01,
    targetBiasY: 0,
  },
  rear: {
    id: 'rear',
    label: 'Rear 180°',
    sheetLabel: '04 · REAR 180°',
    azimuth: Math.PI,
    elevation: 0.05,
    targetBiasY: 0,
  },
  submental: {
    id: 'submental',
    label: 'Submental Inferior',
    sheetLabel: '04 · SUBMENTAL INFERIOR',
    azimuth: 0,
    elevation: -0.72,
    targetBiasY: 0.06,
  },
};

function clamp(v, lo, hi) {
  return Math.max(lo, Math.min(hi, v));
}

function shortestAngleDelta(from, to) {
  let d = (to - from) % (Math.PI * 2);
  if (d > Math.PI) d -= Math.PI * 2;
  if (d < -Math.PI) d += Math.PI * 2;
  return d;
}

export class StudioCameraRig {
  constructor(camera, domElement, onStateChange = () => {}) {
    this.camera = camera;
    this.domElement = domElement;
    this.onStateChange = onStateChange;

    this.lensMm = 85;
    this.activeView = 'threeQuarter';
    this.turntableEnabled = true;
    this.turntableSpeed = 0.28; // rad/s

    this.subjectCenter = new THREE.Vector3(0, 0.2, 0);
    this.subjectRadius = 0.26;

    // Live spherical orbit state
    this.azimuth = VIEW_PRESETS.threeQuarter.azimuth;
    this.elevation = VIEW_PRESETS.threeQuarter.elevation;
    this.distance = 2.0;
    this.target = this.subjectCenter.clone();

    // Smooth damped targets
    this.goalAzimuth = this.azimuth;
    this.goalElevation = this.elevation;
    this.goalDistance = this.distance;
    this.goalTarget = this.target.clone();
    this.goalFov = LENS_PRESETS[85].fov;
    this.camera.fov = this.goalFov;
    this.camera.updateProjectionMatrix();

    // Pointer state
    this.dragging = false;
    this.dragMode = 'orbit';
    this.lastX = 0;
    this.lastY = 0;
    this.pinchDist = 0;

    this._bindEvents();
  }

  _bindEvents() {
    const el = this.domElement;

    el.addEventListener('contextmenu', (e) => e.preventDefault());

    el.addEventListener('pointerdown', (e) => {
      if (e.button !== 0 && e.button !== 2 && e.button !== 1) return;
      el.setPointerCapture(e.pointerId);
      this.dragging = true;
      this.dragMode = e.button === 2 || e.button === 1 || e.shiftKey ? 'pan' : 'orbit';
      this.lastX = e.clientX;
      this.lastY = e.clientY;
      // Pause turntable once user manually inspects
      if (this.turntableEnabled) {
        this.turntableEnabled = false;
        this.onStateChange(this.getState());
      }
      this.activeView = 'custom';
    });

    el.addEventListener('pointermove', (e) => {
      if (!this.dragging) return;
      const dx = e.clientX - this.lastX;
      const dy = e.clientY - this.lastY;
      this.lastX = e.clientX;
      this.lastY = e.clientY;

      if (this.dragMode === 'orbit') {
        this.goalAzimuth -= dx * 0.0085;
        this.goalElevation = clamp(this.goalElevation + dy * 0.007, -1.32, 1.38);
      } else {
        // Screen-space pan scaled by visible height at target distance
        const vFovRad = THREE.MathUtils.degToRad(this.camera.fov);
        const visibleHeight = 2 * Math.tan(vFovRad / 2) * this.distance;
        const pxScale = visibleHeight / Math.max(1, el.clientHeight);
        const right = new THREE.Vector3().setFromMatrixColumn(this.camera.matrixWorld, 0);
        const up = new THREE.Vector3().setFromMatrixColumn(this.camera.matrixWorld, 1);
        this.goalTarget.addScaledVector(right, -dx * pxScale);
        this.goalTarget.addScaledVector(up, dy * pxScale);
      }
    });

    const endDrag = () => {
      this.dragging = false;
    };
    el.addEventListener('pointerup', endDrag);
    el.addEventListener('pointercancel', endDrag);

    el.addEventListener(
      'wheel',
      (e) => {
        e.preventDefault();
        const factor = Math.exp(e.deltaY * 0.0012);
        const minDist = Math.max(0.18, this.subjectRadius * 1.15);
        const maxDist = Math.max(8.0, this.subjectRadius * 28.0);
        this.goalDistance = clamp(this.goalDistance * factor, minDist, maxDist);
      },
      { passive: false }
    );

    el.addEventListener('dblclick', () => {
      this.snapToView('threeQuarter');
    });
  }

  computeFramingDistance(fovDeg) {
    const vFov = THREE.MathUtils.degToRad(fovDeg);
    const aspect = Math.max(0.45, this.camera.aspect || 1.4);
    const hFov = 2 * Math.atan(Math.tan(vFov / 2) * aspect);
    const limitingFov = Math.min(vFov, hFov);
    // Keep subject filling ~70% of the limiting viewport axis
    return (this.subjectRadius / Math.sin(limitingFov / 2)) * 1.16;
  }

  frameSubject(boundingBox, instant = true) {
    const center = new THREE.Vector3();
    const size = new THREE.Vector3();
    boundingBox.getCenter(center);
    boundingBox.getSize(size);
    const sphere = new THREE.Sphere();
    boundingBox.getBoundingSphere(sphere);

    this.subjectCenter.copy(center);
    this.subjectRadius = Math.max(0.08, sphere.radius || Math.max(size.x, size.y, size.z) * 0.55);

    const view = VIEW_PRESETS.threeQuarter;
    this.activeView = view.id;
    this.goalAzimuth = view.azimuth;
    this.goalElevation = view.elevation;
    this.goalTarget.copy(this.subjectCenter);
    this.goalTarget.y += this.subjectRadius * view.targetBiasY;
    this.goalFov = LENS_PRESETS[this.lensMm].fov;
    this.goalDistance = this.computeFramingDistance(this.goalFov);

    if (instant) {
      this.azimuth = this.goalAzimuth;
      this.elevation = this.goalElevation;
      this.distance = this.goalDistance;
      this.target.copy(this.goalTarget);
      this.camera.fov = this.goalFov;
      this.camera.near = Math.max(0.005, this.subjectRadius * 0.02);
      this.camera.far = Math.max(80, this.subjectRadius * 220);
      this.camera.updateProjectionMatrix();
      this._applyPose();
    }
    this.onStateChange(this.getState());
  }

  setLens(mm) {
    const preset = LENS_PRESETS[mm];
    if (!preset) return;
    const oldFovRad = THREE.MathUtils.degToRad(this.goalFov);
    const newFovRad = THREE.MathUtils.degToRad(preset.fov);
    // Optical dolly compensation preserves subject scale on screen!
    const ratio = Math.tan(oldFovRad / 2) / Math.tan(newFovRad / 2);
    this.lensMm = preset.mm;
    this.goalFov = preset.fov;
    this.goalDistance = clamp(
      this.goalDistance * ratio,
      Math.max(0.18, this.subjectRadius * 1.15),
      Math.max(10.0, this.subjectRadius * 36.0)
    );
    this.onStateChange(this.getState());
  }

  snapToView(viewId, instant = false) {
    const view = VIEW_PRESETS[viewId];
    if (!view) return;
    this.activeView = view.id;
    this.turntableEnabled = false;
    this.goalAzimuth = this.azimuth + shortestAngleDelta(this.azimuth, view.azimuth);
    this.goalElevation = view.elevation;
    this.goalTarget.copy(this.subjectCenter);
    this.goalTarget.y += this.subjectRadius * view.targetBiasY;
    this.goalDistance = this.computeFramingDistance(this.goalFov);

    if (instant) {
      this.azimuth = view.azimuth;
      this.goalAzimuth = view.azimuth;
      this.elevation = view.elevation;
      this.distance = this.goalDistance;
      this.target.copy(this.goalTarget);
      this.camera.fov = this.goalFov;
      this.camera.updateProjectionMatrix();
      this._applyPose();
    }
    this.onStateChange(this.getState());
  }

  setTurntable(enabled) {
    this.turntableEnabled = Boolean(enabled);
    this.onStateChange(this.getState());
  }

  saveSnapshot() {
    return {
      azimuth: this.azimuth,
      elevation: this.elevation,
      distance: this.distance,
      target: this.target.clone(),
      goalAzimuth: this.goalAzimuth,
      goalElevation: this.goalElevation,
      goalDistance: this.goalDistance,
      goalTarget: this.goalTarget.clone(),
      fov: this.camera.fov,
      goalFov: this.goalFov,
      activeView: this.activeView,
      turntableEnabled: this.turntableEnabled,
    };
  }

  restoreSnapshot(snap) {
    this.azimuth = snap.azimuth;
    this.elevation = snap.elevation;
    this.distance = snap.distance;
    this.target.copy(snap.target);
    this.goalAzimuth = snap.goalAzimuth;
    this.goalElevation = snap.goalElevation;
    this.goalDistance = snap.goalDistance;
    this.goalTarget.copy(snap.goalTarget);
    this.camera.fov = snap.fov;
    this.goalFov = snap.goalFov;
    this.activeView = snap.activeView;
    this.turntableEnabled = snap.turntableEnabled;
    this.camera.updateProjectionMatrix();
    this._applyPose();
  }

  update(dt) {
    const safeDt = Math.min(0.05, Math.max(0.001, dt));
    if (this.turntableEnabled && !this.dragging) {
      this.goalAzimuth += this.turntableSpeed * safeDt;
    }

    const alpha = 1 - Math.exp(-10.5 * safeDt);
    this.azimuth += (this.goalAzimuth - this.azimuth) * alpha;
    this.elevation += (this.goalElevation - this.elevation) * alpha;
    this.distance += (this.goalDistance - this.distance) * alpha;
    this.target.lerp(this.goalTarget, alpha);

    if (Math.abs(this.camera.fov - this.goalFov) > 0.01) {
      this.camera.fov += (this.goalFov - this.camera.fov) * alpha;
      this.camera.updateProjectionMatrix();
    }

    this._applyPose();
  }

  _applyPose() {
    const cosEl = Math.cos(this.elevation);
    const x = this.target.x + this.distance * cosEl * Math.sin(this.azimuth);
    const y = this.target.y + this.distance * Math.sin(this.elevation);
    const z = this.target.z + this.distance * cosEl * Math.cos(this.azimuth);
    this.camera.position.set(x, y, z);
    this.camera.lookAt(this.target);
  }

  getState() {
    return {
      lensMm: this.lensMm,
      fovDeg: +this.goalFov.toFixed(1),
      activeView: this.activeView,
      turntableEnabled: this.turntableEnabled,
    };
  }
}
