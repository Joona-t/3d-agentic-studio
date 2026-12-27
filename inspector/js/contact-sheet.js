/**
 * LoveSpark 3D Inspector — 1-Click 4-Angle PNG Contact Sheet Exporter.
 *
 * Renders the active subject cleanly across 4 canonical studio inspection views
 * (Front 0°, 3/4 Hero, 90° Left Profile, Submental Inferior) at the active focal length,
 * lighting rig, debug mode, and morph weights, compositing them into a high-resolution
 * obsidian & champagne-gold PNG download.
 */

import { VIEW_PRESETS } from './camera-rig.js';

const SHEET_ANGLES = [
  { id: 'front', title: '01 · FRONT 0°' },
  { id: 'threeQuarter', title: '02 · 3/4 HERO' },
  { id: 'leftProfile', title: '03 · 90° LEFT PROFILE' },
  { id: 'submental', title: '04 · SUBMENTAL INFERIOR' },
];

function slugify(name) {
  return String(name || 'asset')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 48) || 'asset';
}

export function exportFourAngleContactSheet({
  renderer,
  scene,
  camera,
  cameraRig,
  auditReport,
  lightingLabel,
  renderModeLabel,
  subjectLabel,
  triggerDownload = true,
}) {
  const sheetW = 1920;
  const sheetH = 1240;
  const headerH = 88;
  const footerH = 68;
  const pad = 28;
  const gap = 20;
  const tileW = Math.floor((sheetW - pad * 2 - gap) / 2);
  const tileH = Math.floor((sheetH - headerH - footerH - pad * 2 - gap) / 2);

  const outCanvas = document.createElement('canvas');
  outCanvas.width = sheetW;
  outCanvas.height = sheetH;
  const ctx = outCanvas.getContext('2d');

  // Luxury obsidian backdrop
  ctx.fillStyle = '#09090d';
  ctx.fillRect(0, 0, sheetW, sheetH);

  // Subtle top & bottom champagne accent hairlines
  ctx.strokeStyle = 'rgba(216, 180, 114, 0.32)';
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(pad, headerH);
  ctx.lineTo(sheetW - pad, headerH);
  ctx.moveTo(pad, sheetH - footerH);
  ctx.lineTo(sheetW - pad, sheetH - footerH);
  ctx.stroke();

  // Header typography
  ctx.fillStyle = '#d8b472';
  ctx.font = '600 13px "Lexend", system-ui, sans-serif';
  ctx.fillText('LOVESPARK 3D STUDIO  ·  MULTI-VIEW TECHNICAL INSPECTION SHEET', pad, 34);

  ctx.fillStyle = '#f4efe6';
  ctx.font = '600 24px "Cinzel", Georgia, serif';
  ctx.fillText(subjectLabel || auditReport?.filename || 'Studio Subject', pad, 66);

  // Header right pills (Lens · Lighting · Render Mode · L3 Status)
  const rigState = cameraRig.getState();
  const statusText = `L3 ${auditReport?.status || 'PASS'}`;
  const metaRight = `${rigState.lensMm}mm (${rigState.fovDeg}°)  ·  ${lightingLabel}  ·  ${renderModeLabel}  ·  ${statusText}`;
  ctx.fillStyle = '#c8c0b4';
  ctx.font = '500 14px ui-monospace, Menlo, monospace';
  const metaW = ctx.measureText(metaRight).width;
  ctx.fillText(metaRight, sheetW - pad - metaW, 60);

  // Preserve current WebGL renderer size & camera pose
  const prevSnap = cameraRig.saveSnapshot();
  const prevWidth = renderer.domElement.width;
  const prevHeight = renderer.domElement.height;
  const prevPixelRatio = renderer.getPixelRatio();
  const prevAspect = camera.aspect;

  try {
    renderer.setPixelRatio(1);
    renderer.setSize(tileW, tileH, false);
    camera.aspect = tileW / tileH;
    camera.updateProjectionMatrix();

    SHEET_ANGLES.forEach((angle, idx) => {
      const col = idx % 2;
      const row = Math.floor(idx / 2);
      const x = pad + col * (tileW + gap);
      const y = headerH + pad + row * (tileH + gap);

      cameraRig.snapToView(angle.id, true);
      renderer.render(scene, camera);

      // Draw rendered WebGL canvas into tile
      ctx.drawImage(renderer.domElement, x, y, tileW, tileH);

      // Champagne hairline border around each tile
      ctx.strokeStyle = 'rgba(216, 180, 114, 0.35)';
      ctx.lineWidth = 1.5;
      ctx.strokeRect(x + 0.5, y + 0.5, tileW - 1, tileH - 1);

      // Top-left angle badge
      const badgeW = 248;
      const badgeH = 30;
      ctx.fillStyle = 'rgba(9, 9, 13, 0.82)';
      ctx.fillRect(x + 12, y + 12, badgeW, badgeH);
      ctx.strokeStyle = 'rgba(216, 180, 114, 0.45)';
      ctx.lineWidth = 1;
      ctx.strokeRect(x + 12.5, y + 12.5, badgeW - 1, badgeH - 1);
      ctx.fillStyle = '#f0d399';
      ctx.font = '600 13px ui-monospace, Menlo, monospace';
      ctx.fillText(angle.title, x + 22, y + 32);

      // Angle telemetry corner tag
      const preset = VIEW_PRESETS[angle.id];
      const degTag = `AZ ${Math.round((preset.azimuth * 180) / Math.PI)}° · EL ${Math.round((preset.elevation * 180) / Math.PI)}°`;
      ctx.fillStyle = 'rgba(244, 239, 230, 0.72)';
      ctx.font = '500 12px ui-monospace, Menlo, monospace';
      const dw = ctx.measureText(degTag).width;
      ctx.fillText(degTag, x + tileW - dw - 14, y + tileH - 14);
    });
  } finally {
    // Restore exact interactive viewport dimensions & pose
    renderer.setPixelRatio(prevPixelRatio);
    renderer.setSize(
      Math.max(1, Math.round(prevWidth / prevPixelRatio)),
      Math.max(1, Math.round(prevHeight / prevPixelRatio)),
      false
    );
    camera.aspect = prevAspect;
    cameraRig.restoreSnapshot(prevSnap);
    renderer.render(scene, camera);
  }

  // Footer telemetry readout
  const m = auditReport?.metrics || {};
  const b = m.bounds || { w: 0, h: 0, d: 0 };
  const footerLeft = [
    `TRIS ${(m.triangles || 0).toLocaleString()}`,
    `VERTS ${(m.vertices || 0).toLocaleString()}`,
    `MESHES ${m.meshes || 0}`,
    `MATS ${m.materials || 0}`,
    `TEX ${m.textures || 0}`,
    `BONES ${m.bones || 0}`,
    `BOUNDS ${b.w.toFixed(2)}×${b.h.toFixed(2)}×${b.d.toFixed(2)} m`,
  ].join('   |   ');
  ctx.fillStyle = '#a7a299';
  ctx.font = '500 13px ui-monospace, Menlo, monospace';
  ctx.fillText(footerLeft, pad, sheetH - 26);

  const stamp = `OFFLINE WEBGL2 · ${new Date().toISOString().slice(0, 19).replace('T', ' ')} UTC`;
  const sw = ctx.measureText(stamp).width;
  ctx.fillStyle = '#8b857b';
  ctx.fillText(stamp, sheetW - pad - sw, sheetH - 26);

  const dataUrl = outCanvas.toDataURL('image/png');
  const filename = `lovespark-contact-sheet-${slugify(subjectLabel)}.png`;

  if (triggerDownload) {
    const a = document.createElement('a');
    a.href = dataUrl;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  return {
    filename,
    width: sheetW,
    height: sheetH,
    byteEstimate: Math.round((dataUrl.length * 3) / 4),
    dataUrl,
    angles: SHEET_ANGLES.map((item) => item.id),
  };
}
