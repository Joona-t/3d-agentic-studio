/**
 * LoveSpark 3D Asset & FF7R Character Inspector Workbench — Main Controller.
 *
 * 100% offline WebGL2 studio workbench:
 *   - 3 calibrated built-in reference subjects + drag-and-drop GLB / glTF / VRM loader
 *   - Portrait prime lens switcher (100mm / 85mm / 50mm / 35mm) + 5 inspection view snaps
 *   - Real-time L3 binary GLB & GPU scene mesh audit (tris, verts, bounds, meshopt, NaN, bones, morphs)
 *   - 4 Render Debug modes + Wireframe & Skeleton X-ray overlays
 *   - 4 Studio Lighting Rigs with procedural offline PMREM softbox reflections
 *   - 1-Click 4-Angle PNG Contact Sheet client-side exporter
 */

import * as THREE from '../vendor/three.module.min.js';
import { GLTFLoader } from '../vendor/GLTFLoader.js';
import { MeshoptDecoder } from '../vendor/meshopt_decoder.module.js';
import { auditGlbBuffer, auditGltfJson, auditThreeScene } from './glb-auditor.js';
import { LENS_PRESETS, StudioCameraRig, VIEW_PRESETS } from './camera-rig.js';
import { LIGHTING_RIGS, StudioLightingController } from './lighting-rigs.js';
import { buildReferenceSubject, REFERENCE_SUBJECTS } from './reference-meshes.js';
import { DebugModeController, RENDER_MODES } from './debug-modes.js';
import { exportFourAngleContactSheet } from './contact-sheet.js';

function $(id) {
  return document.getElementById(id);
}

function disposeObjectTree(root) {
  if (!root) return;
  const geometries = new Set();
  const materials = new Set();
  const textures = new Set();
  const texSlots = [
    'map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap',
    'emissiveMap', 'bumpMap', 'clearcoatMap', 'sheenColorMap',
  ];

  root.traverse((obj) => {
    if (obj.geometry) geometries.add(obj.geometry);
    if (obj.material) {
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      for (const m of mats) {
        materials.add(m);
        for (const slot of texSlots) {
          if (m[slot]) textures.add(m[slot]);
        }
      }
    }
  });

  for (const g of geometries) g.dispose();
  for (const t of textures) t.dispose();
  for (const m of materials) m.dispose();
}

function formatNumber(n) {
  return Number(n || 0).toLocaleString('en-US');
}

function formatBounds(b) {
  if (!b || !b.valid) return '0.00×0.00×0.00';
  return `${b.w.toFixed(2)}×${b.h.toFixed(2)}×${b.d.toFixed(2)}`;
}

class LoveSparkInspectorApp {
  constructor() {
    this.canvas = $('viewport-canvas');
    this.viewportCard = $('viewport-card');
    this.dropOverlay = $('drop-overlay');
    this.toastEl = $('studio-toast');
    this.fileInput = $('glb-file-input');

    this.activeSubjectId = 'craniofacial-bust';
    this.activeSubjectLabel = REFERENCE_SUBJECTS[0].label;
    this.activeSubjectRoot = null;
    this.activeAudit = null;
    this.toastTimer = null;

    this.fpsFrames = 0;
    this.fpsLastTime = performance.now();
    this.currentFps = 60;
    this.lastFrameTime = performance.now();

    this._initRenderer();
    this._initLoader();
    this._bindControls();
    this._bindDragAndDrop();
    this._bindKeyboard();

    // Boot directly into the calibrated Craniofacial Bust showcase at 85mm portrait lens
    this.loadReferenceSubject('craniofacial-bust');
    this._startLoop();
  }

  _initRenderer() {
    this.renderer = new THREE.WebGLRenderer({
      canvas: this.canvas,
      antialias: true,
      alpha: false,
      preserveDrawingBuffer: true,
      powerPreference: 'high-performance',
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.12;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;

    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(16.07, 1.45, 0.01, 100);

    this.cameraRig = new StudioCameraRig(this.camera, this.canvas, () => {
      this._syncCameraUI();
    });
    this.lighting = new StudioLightingController(this.scene, this.renderer);
    this.debugModes = new DebugModeController(this.scene);

    this._handleResize();
    if (typeof ResizeObserver !== 'undefined') {
      this.resizeObserver = new ResizeObserver(() => this._handleResize());
      this.resizeObserver.observe(this.viewportCard);
    }
    window.addEventListener('resize', () => this._handleResize());
  }

  _initLoader() {
    this.gltfLoader = new GLTFLoader();
    if (MeshoptDecoder) {
      this.gltfLoader.setMeshoptDecoder(MeshoptDecoder);
    }
  }

  _handleResize() {
    const rect = this.viewportCard.getBoundingClientRect();
    const w = Math.max(240, Math.round(rect.width));
    const h = Math.max(220, Math.round(rect.height));
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  _bindControls() {
    // Subject reference buttons
    document.querySelectorAll('[data-subject]').forEach((btn) => {
      btn.addEventListener('click', () => {
        this.loadReferenceSubject(btn.dataset.subject);
      });
    });

    // Camera view snap buttons
    document.querySelectorAll('[data-view]').forEach((btn) => {
      btn.addEventListener('click', () => {
        this.cameraRig.snapToView(btn.dataset.view, false);
      });
    });

    // Portrait lens switcher (100mm / 85mm / 50mm / 35mm)
    document.querySelectorAll('[data-lens]').forEach((btn) => {
      btn.addEventListener('click', () => {
        this.cameraRig.setLens(Number(btn.dataset.lens));
      });
    });

    // Turntable & Reset
    $('btn-turntable').addEventListener('click', () => {
      this.cameraRig.setTurntable(!this.cameraRig.turntableEnabled);
    });
    $('btn-reset-view').addEventListener('click', () => {
      if (this.activeAudit && this.activeAudit.boundingBox) {
        this.cameraRig.frameSubject(this.activeAudit.boundingBox, false);
      } else {
        this.cameraRig.snapToView('threeQuarter', false);
      }
    });

    // Render Debug Modes
    document.querySelectorAll('[data-mode]').forEach((btn) => {
      btn.addEventListener('click', () => {
        this.setRenderMode(btn.dataset.mode);
      });
    });

    // Wireframe & Skeleton toggles
    $('btn-wireframe').addEventListener('click', () => {
      this.setWireframe(!this.debugModes.wireframeEnabled);
    });
    $('btn-skeleton').addEventListener('click', () => {
      this.setSkeleton(!this.debugModes.skeletonEnabled);
    });

    // Studio Lighting Rigs
    document.querySelectorAll('[data-rig]').forEach((btn) => {
      btn.addEventListener('click', () => {
        this.setLightingRig(btn.dataset.rig);
      });
    });

    // Live ACES Filmic Exposure slider
    const expSlider = $('exposure-slider');
    const expVal = $('exposure-val');
    if (expSlider && expVal) {
      expSlider.addEventListener('input', () => {
        const ev = parseFloat(expSlider.value);
        this.renderer.toneMappingExposure = ev;
        expVal.textContent = `${ev.toFixed(2)} EV`;
      });
    }

    // Morph reset
    $('btn-reset-morphs').addEventListener('click', () => {
      this.resetAllMorphs();
    });

    // Load GLB/VRM button + hidden file input
    $('btn-load-glb').addEventListener('click', () => {
      this.fileInput.value = '';
      this.fileInput.click();
    });
    this.fileInput.addEventListener('change', (e) => {
      const file = e.target.files && e.target.files[0];
      if (file) this.loadUserFile(file);
    });

    // 1-Click 4-Angle PNG Contact Sheet Export
    $('btn-contact-sheet').addEventListener('click', () => {
      this.exportContactSheet({ triggerDownload: true });
    });
  }

  _bindDragAndDrop() {
    let dragDepth = 0;
    const isFileDrag = (e) => e.dataTransfer && Array.from(e.dataTransfer.types || []).includes('Files');

    window.addEventListener('dragenter', (e) => {
      if (!isFileDrag(e)) return;
      e.preventDefault();
      dragDepth += 1;
      this.dropOverlay.hidden = false;
    });

    window.addEventListener('dragover', (e) => {
      if (!isFileDrag(e)) return;
      e.preventDefault();
      e.dataTransfer.dropEffect = 'copy';
    });

    window.addEventListener('dragleave', (e) => {
      if (!isFileDrag(e)) return;
      dragDepth = Math.max(0, dragDepth - 1);
      if (dragDepth === 0) this.dropOverlay.hidden = true;
    });

    window.addEventListener('drop', (e) => {
      if (!isFileDrag(e)) return;
      e.preventDefault();
      dragDepth = 0;
      this.dropOverlay.hidden = true;
      const file = e.dataTransfer.files && e.dataTransfer.files[0];
      if (file) this.loadUserFile(file);
    });
  }

  _bindKeyboard() {
    window.addEventListener('keydown', (e) => {
      if (e.target && (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA')) return;
      if (e.metaKey || e.ctrlKey || e.altKey) return;

      const key = e.key.toLowerCase();
      if (key === '1') this.cameraRig.snapToView('front');
      else if (key === '2') this.cameraRig.snapToView('threeQuarter');
      else if (key === '3') this.cameraRig.snapToView('leftProfile');
      else if (key === '4') this.cameraRig.snapToView('rear');
      else if (key === '5') this.cameraRig.snapToView('submental');
      else if (key === 'w') this.setWireframe(!this.debugModes.wireframeEnabled);
      else if (key === 'b') this.setSkeleton(!this.debugModes.skeletonEnabled);
      else if (key === 't' || key === ' ') {
        if (key === ' ') e.preventDefault();
        this.cameraRig.setTurntable(!this.cameraRig.turntableEnabled);
      } else if (key === 'r' && this.activeAudit && this.activeAudit.boundingBox) {
        this.cameraRig.frameSubject(this.activeAudit.boundingBox, false);
      }
    });
  }

  showToast(message, tone = 'gold') {
    if (!this.toastEl) return;
    this.toastEl.textContent = message;
    this.toastEl.dataset.tone = tone;
    this.toastEl.hidden = false;
    clearTimeout(this.toastTimer);
    this.toastTimer = setTimeout(() => {
      this.toastEl.hidden = true;
    }, 4200);
  }

  _mountSubject(root, label, glbAudit = null) {
    this.debugModes.clearOverlays();
    if (this.activeSubjectRoot) {
      this.scene.remove(this.activeSubjectRoot);
      disposeObjectTree(this.activeSubjectRoot);
    }

    this.activeSubjectRoot = root;
    this.activeSubjectLabel = label;
    this.scene.add(root);

    // Run live L3 scene mesh audit (merging binary GLB flags when present)
    this.activeAudit = auditThreeScene(root, THREE, glbAudit);
    this.debugModes.attachSubject(root);

    if (this.activeAudit.boundingBox) {
      this.lighting.fitStageToBox(this.activeAudit.boundingBox);
      this.cameraRig.frameSubject(this.activeAudit.boundingBox, true);
    }

    this._renderAuditPanel();
    this._renderMorphPanel();
    this._syncAllUI();
  }

  hideToast() {
    clearTimeout(this.toastTimer);
    if (this.toastEl) this.toastEl.hidden = true;
  }

  loadReferenceSubject(subjectId) {
    this.hideToast();
    const meta = REFERENCE_SUBJECTS.find((s) => s.id === subjectId) || REFERENCE_SUBJECTS[0];
    this.activeSubjectId = meta.id;
    const meshRoot = buildReferenceSubject(meta.id);
    this._mountSubject(meshRoot, meta.label, null);
    this.cameraRig.setTurntable(true);
    this._syncSubjectButtons();
  }

  async loadUserFile(file) {
    const lower = file.name.toLowerCase();
    if (!lower.endsWith('.glb') && !lower.endsWith('.gltf') && !lower.endsWith('.vrm')) {
      this.showToast(`Unsupported file "${file.name}". Drop a .glb, .gltf, or .vrm asset.`, 'error');
      return;
    }
    const buffer = await file.arrayBuffer();
    return this.loadGlbArrayBuffer(buffer, file.name);
  }

  async loadGlbArrayBuffer(buffer, filename = 'dropped.glb') {
    const lower = filename.toLowerCase();
    let binaryAudit;

    if (lower.endsWith('.gltf')) {
      try {
        const text = new TextDecoder('utf-8').decode(buffer);
        const parsed = JSON.parse(text);
        binaryAudit = auditGltfJson(parsed, filename, buffer.byteLength);
      } catch (err) {
        binaryAudit = {
          ok: false,
          status: 'FAIL',
          filename,
          byteLength: buffer.byteLength,
          format: 'glTF (Invalid)',
          metrics: {
            triangles: 0, vertices: 0, meshes: 0, materials: 0, textures: 0,
            bones: 0, morphTargets: 0, morphTargetNames: [], nonFiniteVertices: 0,
            bounds: { w: 0, h: 0, d: 0, valid: false },
          },
          extensions: { used: [], required: [], hasMeshoptCompression: false, hasDracoCompression: false, hasVrm: false },
          warnings: [],
          errors: [{ code: 'INVALID_JSON', message: err.message }],
          checks: [{ id: 'container', label: 'glTF JSON', status: 'FAIL', detail: err.message }],
        };
      }
    } else {
      binaryAudit = auditGlbBuffer(buffer, filename);
    }

    // If binary container itself is broken, show L3 FAIL immediately without crashing WebGL
    if (!binaryAudit.ok && binaryAudit.errors.some((e) => !['NON_FINITE_VERTICES', 'DEGENERATE_BOUNDS'].includes(e.code))) {
      this.activeAudit = {
        ...binaryAudit,
        morphBindings: new Map(),
        boundingBox: this.activeAudit ? this.activeAudit.boundingBox : null,
      };
      this._renderAuditPanel();
      this.showToast(`L3 FAIL: ${binaryAudit.errors[0].message}`, 'error');
      return { loaded: false, audit: binaryAudit };
    }

    try {
      if (MeshoptDecoder && MeshoptDecoder.ready) {
        await MeshoptDecoder.ready;
      }

      const gltf = await new Promise((resolve, reject) => {
        const input = lower.endsWith('.gltf') ? new TextDecoder('utf-8').decode(buffer) : buffer;
        this.gltfLoader.parse(input, '', resolve, reject);
      });

      const root = gltf.scene || (gltf.scenes && gltf.scenes[0]) || new THREE.Group();
      root.name = filename;
      root.traverse((obj) => {
        if (obj.isMesh) {
          obj.castShadow = true;
          obj.receiveShadow = true;
        }
      });

      // Seat asset gracefully on studio floor plane (y = 0) while keeping exact real-world scale
      root.updateMatrixWorld(true);
      const box = new THREE.Box3().setFromObject(root);
      if (!box.isEmpty()) {
        const center = new THREE.Vector3();
        box.getCenter(center);
        root.position.x -= center.x;
        root.position.z -= center.z;
        root.position.y -= box.min.y;
      }

      this.activeSubjectId = 'custom-glb';
      this._mountSubject(root, filename, binaryAudit);
      this._syncSubjectButtons();

      const tone = this.activeAudit.status === 'FAIL'
        ? 'error'
        : this.activeAudit.status === 'WARN'
          ? 'warn'
          : 'gold';
      this.showToast(
        `Loaded ${filename} · ${formatNumber(this.activeAudit.metrics.triangles)} tris · L3 ${this.activeAudit.status}`,
        tone
      );
      return { loaded: true, audit: this.activeAudit };
    } catch (err) {
      this.activeAudit = {
        ...binaryAudit,
        ok: false,
        status: 'FAIL',
        errors: [...binaryAudit.errors, { code: 'GLTF_PARSE_ERROR', message: err.message || String(err) }],
        morphBindings: new Map(),
      };
      this._renderAuditPanel();
      this.showToast(`Parse failed for ${filename}: ${err.message || err}`, 'error');
      return { loaded: false, audit: this.activeAudit };
    }
  }

  setRenderMode(modeId) {
    this.debugModes.setMode(modeId);
    document.querySelectorAll('[data-mode]').forEach((btn) => {
      const active = btn.dataset.mode === modeId;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-pressed', String(active));
    });
    this._syncHudOverlay();
  }

  setWireframe(enabled) {
    this.debugModes.setWireframe(enabled);
    const btn = $('btn-wireframe');
    btn.classList.toggle('is-active', this.debugModes.wireframeEnabled);
    btn.setAttribute('aria-pressed', String(this.debugModes.wireframeEnabled));
  }

  setSkeleton(enabled) {
    this.debugModes.setSkeleton(enabled);
    const btn = $('btn-skeleton');
    btn.classList.toggle('is-active', this.debugModes.skeletonEnabled);
    btn.setAttribute('aria-pressed', String(this.debugModes.skeletonEnabled));
  }

  setLightingRig(rigId) {
    this.lighting.setRig(rigId);
    if (this.activeAudit && this.activeAudit.boundingBox) {
      this.lighting.fitStageToBox(this.activeAudit.boundingBox);
    }
    document.querySelectorAll('[data-rig]').forEach((btn) => {
      const active = btn.dataset.rig === rigId;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-pressed', String(active));
    });
    const expSlider = $('exposure-slider');
    const expVal = $('exposure-val');
    if (expSlider && expVal) {
      const ev = this.renderer.toneMappingExposure;
      expSlider.value = ev.toFixed(2);
      expVal.textContent = `${ev.toFixed(2)} EV`;
    }
    this._syncHudOverlay();
  }

  setMorphWeight(name, value) {
    if (!this.activeAudit || !this.activeAudit.morphBindings) return;
    const bindings = this.activeAudit.morphBindings.get(name);
    if (!bindings) return;
    const clamped = Math.max(0, Math.min(1, Number(value) || 0));
    for (const { mesh, index } of bindings) {
      if (mesh.morphTargetInfluences) {
        mesh.morphTargetInfluences[index] = clamped;
      }
    }
  }

  resetAllMorphs() {
    if (!this.activeAudit || !this.activeAudit.morphBindings) return;
    for (const [name] of this.activeAudit.morphBindings.entries()) {
      this.setMorphWeight(name, 0);
    }
    this._renderMorphPanel();
    this.showToast('All morph target blendshapes reset to 0.00', 'gold');
  }

  exportContactSheet({ triggerDownload = true } = {}) {
    const modeObj = RENDER_MODES.find((m) => m.id === this.debugModes.activeMode) || RENDER_MODES[0];
    const rigObj = LIGHTING_RIGS[this.lighting.activeRig] || LIGHTING_RIGS.fashion;

    const result = exportFourAngleContactSheet({
      renderer: this.renderer,
      scene: this.scene,
      camera: this.camera,
      cameraRig: this.cameraRig,
      auditReport: this.activeAudit,
      lightingLabel: rigObj.label,
      renderModeLabel: modeObj.label,
      subjectLabel: this.activeSubjectLabel,
      triggerDownload,
    });

    window.__LAST_CONTACT_SHEET__ = {
      filename: result.filename,
      width: result.width,
      height: result.height,
      byteEstimate: result.byteEstimate,
      angles: result.angles,
      hasPngPrefix: result.dataUrl.startsWith('data:image/png;base64,'),
      dataUrlLength: result.dataUrl.length,
    };

    this.showToast(
      `Exported 4-Angle PNG (${result.width}×${result.height}) — ${result.filename}`,
      'gold'
    );
    return result;
  }

  _renderAuditPanel() {
    const audit = this.activeAudit;
    if (!audit) return;
    const m = audit.metrics;

    const badge = $('audit-status-badge');
    badge.textContent = `L3 ${audit.status}`;
    badge.dataset.status = audit.status.toLowerCase();

    const hudBadge = $('hud-status-badge');
    hudBadge.textContent = `L3 ${audit.status}`;
    hudBadge.dataset.status = audit.status.toLowerCase();

    $('metric-tris').textContent = formatNumber(m.triangles);
    $('metric-verts').textContent = formatNumber(m.vertices);
    $('metric-meshes').textContent = `${m.meshes} / ${m.materials}`;
    $('metric-textures').textContent = formatNumber(m.textures);
    $('metric-bones').textContent = formatNumber(m.bones);
    $('metric-bounds').textContent = `${formatBounds(m.bounds)}m`;

    const checksEl = $('audit-checks-grid');
    checksEl.innerHTML = '';
    for (const check of audit.checks || []) {
      const pill = document.createElement('div');
      pill.className = 'check-pill';
      pill.dataset.status = check.status.toLowerCase();

      const head = document.createElement('div');
      head.className = 'check-pill-head';
      const dot = document.createElement('span');
      dot.className = 'status-dot';
      dot.setAttribute('aria-hidden', 'true');
      const label = document.createElement('span');
      label.className = 'check-pill-label';
      label.textContent = check.label;
      head.append(dot, label);

      const detail = document.createElement('div');
      detail.className = 'check-pill-detail';
      detail.textContent = check.detail;

      pill.append(head, detail);
      checksEl.appendChild(pill);
    }

    const alertBox = $('audit-alert-box');
    const issues = [
      ...(audit.errors || []).map((e) => ({ tone: 'fail', text: `${e.code}: ${e.message}` })),
      ...(audit.warnings || []).map((w) => ({ tone: 'warn', text: `${w.code}: ${w.message}` })),
    ];
    if (issues.length > 0) {
      alertBox.hidden = false;
      alertBox.dataset.tone = issues[0].tone;
      alertBox.textContent = issues.map((i) => i.text).join(' · ');
    } else {
      alertBox.hidden = true;
      alertBox.textContent = '';
    }
  }

  _renderMorphPanel() {
    const listEl = $('morph-sliders-list');
    const countEl = $('morph-count-tag');
    const resetBtn = $('btn-reset-morphs');
    const bindings = this.activeAudit && this.activeAudit.morphBindings;
    listEl.innerHTML = '';

    if (!bindings || bindings.size === 0) {
      countEl.textContent = '0 ACTIVE';
      resetBtn.disabled = true;

      const emptyNote = document.createElement('div');
      emptyNote.className = 'morph-empty-state';
      emptyNote.innerHTML =
        '<p class="morph-empty-title">Rigid Calibration Surface (0 Morph Targets)</p>' +
        '<p class="morph-empty-copy">Switch to Craniofacial Bust / Draped Mantle or drop a morphed GLB/VRM to unlock live blendshape sliders.</p>';
      listEl.appendChild(emptyNote);
      return;
    }

    countEl.textContent = `${bindings.size} LIVE`;
    resetBtn.disabled = false;

    for (const [name, targets] of bindings.entries()) {
      const initialVal = targets[0] && targets[0].mesh.morphTargetInfluences
        ? targets[0].mesh.morphTargetInfluences[targets[0].index] || 0
        : 0;

      const row = document.createElement('div');
      row.className = 'morph-row';

      const labelWrap = document.createElement('div');
      labelWrap.className = 'morph-row-head';

      const lbl = document.createElement('label');
      const inputId = `morph-${name.replace(/[^a-zA-Z0-9_-]/g, '_')}`;
      lbl.setAttribute('for', inputId);
      lbl.className = 'morph-name';
      lbl.textContent = name.replace(/_/g, ' ');

      const valEl = document.createElement('span');
      valEl.className = 'morph-val';
      valEl.textContent = initialVal.toFixed(2);

      labelWrap.append(lbl, valEl);

      const range = document.createElement('input');
      range.type = 'range';
      range.id = inputId;
      range.className = 'morph-range';
      range.min = '0';
      range.max = '1';
      range.step = '0.01';
      range.value = String(initialVal);
      range.dataset.morphName = name;
      range.addEventListener('input', () => {
        const v = parseFloat(range.value);
        valEl.textContent = v.toFixed(2);
        this.setMorphWeight(name, v);
      });

      row.append(labelWrap, range);
      listEl.appendChild(row);
    }
  }

  _syncSubjectButtons() {
    document.querySelectorAll('[data-subject]').forEach((btn) => {
      const active = btn.dataset.subject === this.activeSubjectId;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-pressed', String(active));
    });
  }

  _syncCameraUI() {
    const st = this.cameraRig.getState();
    document.querySelectorAll('[data-lens]').forEach((btn) => {
      const active = Number(btn.dataset.lens) === st.lensMm;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-pressed', String(active));
    });
    document.querySelectorAll('[data-view]').forEach((btn) => {
      const active = btn.dataset.view === st.activeView;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-pressed', String(active));
    });
    const ttBtn = $('btn-turntable');
    ttBtn.classList.toggle('is-active', st.turntableEnabled);
    ttBtn.setAttribute('aria-pressed', String(st.turntableEnabled));
    ttBtn.textContent = st.turntableEnabled ? 'Spin: On' : 'Spin: Off';
    this._syncHudOverlay();
  }

  _syncHudOverlay() {
    const st = this.cameraRig.getState();
    const viewLabel = (VIEW_PRESETS[st.activeView] && VIEW_PRESETS[st.activeView].label) || 'Free Orbit';
    const modeObj = RENDER_MODES.find((m) => m.id === this.debugModes.activeMode) || RENDER_MODES[0];
    const rigObj = LIGHTING_RIGS[this.lighting.activeRig] || LIGHTING_RIGS.fashion;

    $('hud-subject-name').textContent = this.activeSubjectLabel;
    $('hud-camera-meta').textContent =
      `${st.lensMm}mm (${st.fovDeg}°) · ${viewLabel} · ${modeObj.label} · ${rigObj.short}`;
  }

  _syncAllUI() {
    this._syncSubjectButtons();
    this._syncCameraUI();
    this.setRenderMode(this.debugModes.activeMode);
    this.setLightingRig(this.lighting.activeRig);
    this.setWireframe(this.debugModes.wireframeEnabled);
    this.setSkeleton(this.debugModes.skeletonEnabled);
  }

  _startLoop() {
    const tick = (now) => {
      requestAnimationFrame(tick);
      const dt = (now - this.lastFrameTime) / 1000;
      this.lastFrameTime = now;

      this.cameraRig.update(dt);
      this.renderer.render(this.scene, this.camera);

      this.fpsFrames += 1;
      const elapsed = now - this.fpsLastTime;
      if (elapsed >= 500) {
        this.currentFps = Math.round((this.fpsFrames * 1000) / elapsed);
        this.fpsFrames = 0;
        this.fpsLastTime = now;
        const fpsEl = $('hud-fps');
        if (fpsEl) fpsEl.textContent = `${this.currentFps} FPS`;
      }
    };
    requestAnimationFrame(tick);
  }

  getState() {
    return {
      subjectId: this.activeSubjectId,
      subjectLabel: this.activeSubjectLabel,
      camera: this.cameraRig.getState(),
      renderMode: this.debugModes.activeMode,
      wireframe: this.debugModes.wireframeEnabled,
      skeleton: this.debugModes.skeletonEnabled,
      lightingRig: this.lighting.activeRig,
      fps: this.currentFps,
      audit: this.activeAudit
        ? {
            ok: this.activeAudit.ok,
            status: this.activeAudit.status,
            metrics: this.activeAudit.metrics,
            extensions: this.activeAudit.extensions,
            warnings: this.activeAudit.warnings,
            errors: this.activeAudit.errors,
          }
        : null,
    };
  }
}

const inspector = new LoveSparkInspectorApp();

// Deterministic public API for studio automation & Playwright WebGL2 QA
window.LoveSparkInspector = {
  getState: () => inspector.getState(),
  loadSubject: (id) => inspector.loadReferenceSubject(id),
  setLens: (mm) => inspector.cameraRig.setLens(mm),
  snapView: (id, instant = true) => inspector.cameraRig.snapToView(id, instant),
  setTurntable: (on) => inspector.cameraRig.setTurntable(on),
  setRenderMode: (id) => inspector.setRenderMode(id),
  setWireframe: (on) => inspector.setWireframe(on),
  setSkeleton: (on) => inspector.setSkeleton(on),
  setLighting: (id) => inspector.setLightingRig(id),
  setMorph: (name, val) => inspector.setMorphWeight(name, val),
  exportContactSheet: (opts) => inspector.exportContactSheet(opts),
  loadGlbArrayBuffer: (buf, name) => inspector.loadGlbArrayBuffer(buf, name),
  LENS_PRESETS,
  VIEW_PRESETS,
  LIGHTING_RIGS,
};
