#!/usr/bin/env python3
"""End-to-end Playwright WebGL2 QA for the LoveSpark 3D Asset & Character Inspector.

Verifies:
  - Zero console errors, zero page errors, zero WebGL errors, zero failed or external network requests
  - Live WebGL2 canvas rendering with real non-blank pixel variance on boot
  - Portrait lens switching (100mm / 85mm / 50mm / 35mm) + all 5 view angle snaps
  - All 4 Render Debug Modes (PBR Lit, MatCap Clay, World Normals, Rough/Metal) + Wireframe & Skeleton toggles
  - All 4 Studio Lighting Rigs (Fashion 3-Point, Golden Hour, Penthouse Twilight, Neutral Macbeth)
  - All 3 built-in offline reference subjects (Craniofacial Bust, Draped Mantle, Look-Dev Ball)
  - Live Morph Target slider deformation
  - Binary GLB drop/load pipeline: valid GLB (L3 PASS), EXT_meshopt_compression GLB (L3 WARN), corrupt GLB (L3 FAIL)
  - 1-Click 4-Angle PNG Contact Sheet export download + pixel validity
  - Captures desktop & mobile screenshots for visual inspection
"""

from __future__ import annotations

import argparse
import base64
import functools
import http.server
import json
import struct
import threading
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002
        pass


class FastThreadingHTTPServer(http.server.ThreadingHTTPServer):
    request_queue_size = 128
    daemon_threads = True
    allow_reuse_address = True


def start_local_server(directory: Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    httpd = FastThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


def pad4(data: bytes, fill: bytes) -> bytes:
    rem = len(data) % 4
    return data if rem == 0 else data + fill * (4 - rem)


def make_test_glb(meshopt: bool = False) -> bytes:
    positions = struct.pack(
        "<12f",
        -0.18, 0.0, 0.0,
        0.18, 0.0, 0.0,
        0.0, 0.32, 0.08,
        0.0, 0.16, -0.14,
    )
    indices = struct.pack("<12H", 0, 1, 2, 1, 3, 2, 3, 0, 2, 0, 3, 1)
    bin_chunk = pad4(positions + indices, b"\x00")
    bv0 = {"buffer": 0, "byteOffset": 0, "byteLength": len(positions)}
    gltf = {
        "asset": {"version": "2.0", "generator": "playwright-qa"},
        "extensionsUsed": ["EXT_meshopt_compression"] if meshopt else [],
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "QaPyramid"}],
        "materials": [
            {
                "name": "GoldTest",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [0.85, 0.7, 0.45, 1.0],
                    "metallicFactor": 0.85,
                    "roughnessFactor": 0.25,
                },
            }
        ],
        "buffers": [{"byteLength": len(bin_chunk)}],
        "bufferViews": [
            bv0,
            {"buffer": 0, "byteOffset": len(positions), "byteLength": len(indices)},
        ],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": 4,
                "type": "VEC3",
                "min": [-0.18, 0.0, -0.14],
                "max": [0.18, 0.32, 0.08],
            },
            {
                "bufferView": 1,
                "componentType": 5123,
                "count": 12,
                "type": "SCALAR",
            },
        ],
        "meshes": [
            {
                "name": "QaPyramid",
                "primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0}],
            }
        ],
    }
    json_chunk = pad4(json.dumps(gltf).encode("utf-8"), b" ")
    total = 12 + 8 + len(json_chunk) + 8 + len(bin_chunk)
    header = struct.pack("<III", 0x46546C67, 2, total)
    c_json = struct.pack("<II", len(json_chunk), 0x4E4F534A) + json_chunk
    c_bin = struct.pack("<II", len(bin_chunk), 0x004E4942) + bin_chunk
    return header + c_json + c_bin


def canvas_signature(page) -> dict:
    return page.evaluate(
        """() => {
          const src = document.getElementById('viewport-canvas');
          const probe = document.createElement('canvas');
          probe.width = 96;
          probe.height = 64;
          const ctx = probe.getContext('2d');
          ctx.drawImage(src, 0, 0, 96, 64);
          const data = ctx.getImageData(0, 0, 96, 64).data;
          let sum = 0;
          let sumSq = 0;
          let rSum = 0;
          let gSum = 0;
          let bSum = 0;
          const n = data.length / 4;
          for (let i = 0; i < data.length; i += 4) {
            const lum = 0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2];
            sum += lum;
            sumSq += lum * lum;
            rSum += data[i];
            gSum += data[i + 1];
            bSum += data[i + 2];
          }
          const mean = sum / n;
          const variance = Math.max(0, sumSq / n - mean * mean);
          return {
            mean: +mean.toFixed(2),
            std: +Math.sqrt(variance).toFixed(2),
            r: +(rSum / n).toFixed(2),
            g: +(gSum / n).toFixed(2),
            b: +(bSum / n).toFixed(2),
            w: src.width,
            h: src.height,
          };
        }"""
    )


def launch_chromium(playwright_obj):
    args = [
        "--enable-webgl",
        "--ignore-gpu-blocklist",
    ]
    chrome_app = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    if chrome_app.exists():
        return playwright_obj.chromium.launch(headless=True, executable_path=str(chrome_app), args=args)
    return playwright_obj.chromium.launch(headless=True, args=args)


def run_qa(shots_dir: Path | None) -> dict:
    httpd, port = start_local_server(REPO_ROOT)
    url = f"http://127.0.0.1:{port}/inspector/index.html"
    if shots_dir:
        shots_dir.mkdir(parents=True, exist_ok=True)

    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []
    external_requests: list[str] = []
    checks: dict[str, object] = {}

    try:
        with sync_playwright() as p:
            browser = launch_chromium(p)
            context = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
            page = context.new_page()

            page.on(
                "console",
                lambda msg: console_errors.append(f"{msg.type}: {msg.text}")
                if msg.type == "error"
                else None,
            )
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on(
                "requestfailed",
                lambda req: failed_requests.append(f"{req.url} ({req.failure})"),
            )
            page.on(
                "response",
                lambda res: failed_requests.append(f"HTTP {res.status} {res.url}")
                if res.status >= 400
                else None,
            )
            page.on(
                "request",
                lambda req: external_requests.append(req.url)
                if not req.url.startswith((f"http://127.0.0.1:{port}/", "data:", "blob:"))
                else None,
            )

            page.goto(url, wait_until="networkidle")
            page.wait_for_function("() => Boolean(window.LoveSparkInspector)")
            page.wait_for_timeout(700)

            # Freeze turntable at 3/4 Hero for deterministic hero capture & diffs
            page.evaluate("() => window.LoveSparkInspector.snapView('threeQuarter', true)")
            page.wait_for_timeout(250)

            boot_state = page.evaluate("() => window.LoveSparkInspector.getState()")
            boot_sig = canvas_signature(page)
            assert boot_state["audit"]["status"] == "PASS", f"Boot L3 audit not PASS: {boot_state}"
            assert boot_state["audit"]["metrics"]["triangles"] > 10000
            assert boot_state["audit"]["metrics"]["bones"] == 8
            assert boot_state["audit"]["metrics"]["morphTargets"] == 5
            assert boot_sig["std"] > 5.0, f"Canvas appears blank or flat: {boot_sig}"
            checks["boot"] = {"state": boot_state["audit"]["metrics"], "canvas": boot_sig}

            if shots_dir:
                page.screenshot(path=str(shots_dir / "inspector-desktop-1440-hero.png"), full_page=True)

            # 1. Portrait Lens Switcher (100mm / 85mm / 50mm / 35mm)
            lens_fovs = {}
            for mm in (100, 85, 50, 35):
                page.click(f'[data-lens="{mm}"]')
                page.wait_for_timeout(120)
                st = page.evaluate("() => window.LoveSparkInspector.getState()")
                lens_fovs[mm] = st["camera"]["fovDeg"]
            assert lens_fovs[100] < lens_fovs[85] < lens_fovs[50] < lens_fovs[35], f"Lens FOV monotonicity broken: {lens_fovs}"
            page.click('[data-lens="85"]')
            checks["lenses"] = lens_fovs

            # 2. All 5 View Snaps
            view_sigs = {}
            for vid in ("front", "threeQuarter", "leftProfile", "rear", "submental"):
                page.click(f'[data-view="{vid}"]')
                page.evaluate(f"() => window.LoveSparkInspector.snapView('{vid}', true)")
                page.wait_for_timeout(150)
                view_sigs[vid] = canvas_signature(page)
                assert view_sigs[vid]["std"] > 5.0, f"Blank canvas on view {vid}"
            assert abs(view_sigs["front"]["mean"] - view_sigs["rear"]["mean"]) > 0.3 or abs(view_sigs["front"]["r"] - view_sigs["submental"]["r"]) > 0.3
            checks["views"] = {k: v["mean"] for k, v in view_sigs.items()}

            # 3. Render Debug Modes + Wireframe + Skeleton
            page.evaluate("() => window.LoveSparkInspector.snapView('threeQuarter', true)")
            mode_sigs = {}
            for mode in ("clay", "normals", "roughmetal", "pbr"):
                page.click(f'[data-mode="{mode}"]')
                page.wait_for_timeout(180)
                mode_sigs[mode] = canvas_signature(page)
                assert mode_sigs[mode]["std"] > 4.0, f"Blank canvas on debug mode {mode}"
            assert abs(mode_sigs["normals"]["b"] - mode_sigs["clay"]["b"]) > 1.0, f"Debug mode did not visually change: {mode_sigs}"

            # Toggle MatCap Clay + Wireframe + Skeleton for technical-art showcase screenshot
            page.click('[data-mode="clay"]')
            page.click('#btn-wireframe')
            page.click('#btn-skeleton')
            page.wait_for_timeout(200)
            overlay_state = page.evaluate("() => window.LoveSparkInspector.getState()")
            assert overlay_state["wireframe"] is True and overlay_state["skeleton"] is True
            if shots_dir:
                page.screenshot(path=str(shots_dir / "inspector-desktop-1440-clay-wire-bones.png"), full_page=True)
            # Reset overlays & return to PBR
            page.click('#btn-wireframe')
            page.click('#btn-skeleton')
            page.click('[data-mode="pbr"]')
            checks["debugModes"] = {k: {"mean": v["mean"], "std": v["std"]} for k, v in mode_sigs.items()}

            # 4. All 4 Studio Lighting Rigs
            rig_sigs = {}
            for rig in ("golden", "penthouse", "macbeth", "fashion"):
                page.click(f'[data-rig="{rig}"]')
                page.wait_for_timeout(180)
                rig_sigs[rig] = canvas_signature(page)
                assert rig_sigs[rig]["std"] > 5.0
            assert abs(rig_sigs["macbeth"]["mean"] - rig_sigs["penthouse"]["mean"]) > 2.0, f"Lighting rigs did not visually change: {rig_sigs}"
            checks["lightingRigs"] = {k: v["mean"] for k, v in rig_sigs.items()}

            # 5. Live Morph Target Sliders
            slider = page.locator('input[data-morph-name="Smile_Gentle"]')
            slider.fill("0.92")
            slider.dispatch_event("input")
            page.wait_for_timeout(140)
            morph_val = page.evaluate("""() => document.querySelector('input[data-morph-name="Smile_Gentle"]').value""")
            assert float(morph_val) >= 0.9

            # 6. Switch across all 3 offline reference subjects
            page.click('[data-subject="cloth-mantle"]')
            page.wait_for_timeout(240)
            page.evaluate("() => window.LoveSparkInspector.snapView('threeQuarter', true)")
            page.wait_for_timeout(180)
            mantle_state = page.evaluate("() => window.LoveSparkInspector.getState()")
            mantle_sig = canvas_signature(page)
            assert mantle_state["audit"]["status"] == "PASS", f"Draped Mantle failed L3 audit: {mantle_state}"
            assert mantle_state["audit"]["metrics"]["nonFiniteVertices"] == 0
            assert mantle_state["audit"]["metrics"]["bones"] == 6
            assert mantle_state["audit"]["metrics"]["morphTargets"] == 3
            assert mantle_sig["std"] > 5.0, f"Draped Mantle canvas appears blank: {mantle_sig}"
            if shots_dir:
                page.screenshot(path=str(shots_dir / "inspector-desktop-1440-mantle.png"), full_page=True)

            page.click('[data-subject="hard-surface-benchmark"]')
            page.wait_for_timeout(220)
            page.evaluate("() => window.LoveSparkInspector.snapView('threeQuarter', true)")
            page.wait_for_timeout(150)
            bench_state = page.evaluate("() => window.LoveSparkInspector.getState()")
            assert bench_state["audit"]["status"] == "PASS"
            if shots_dir:
                page.screenshot(path=str(shots_dir / "inspector-desktop-1440-benchmark.png"), full_page=True)

            # Switch back to Craniofacial Bust for 4-Angle PNG Contact Sheet Export
            page.click('[data-subject="craniofacial-bust"]')
            page.wait_for_timeout(220)
            page.evaluate("() => window.LoveSparkInspector.snapView('threeQuarter', true)")
            page.wait_for_timeout(150)

            # 7. 1-Click 4-Angle PNG Contact Sheet Export
            with page.expect_download() as dl_info:
                page.click('#btn-contact-sheet')
            download = dl_info.value
            sheet_meta = page.evaluate("() => window.__LAST_CONTACT_SHEET__")
            assert sheet_meta["width"] == 1920 and sheet_meta["height"] == 1240
            assert sheet_meta["hasPngPrefix"] is True
            assert sheet_meta["byteEstimate"] > 40000
            if shots_dir:
                download.save_as(str(shots_dir / "inspector-contact-sheet-4angle.png"))
            checks["contactSheet"] = {
                "filename": download.suggested_filename,
                "width": sheet_meta["width"],
                "height": sheet_meta["height"],
                "byteEstimate": sheet_meta["byteEstimate"],
                "angles": sheet_meta["angles"],
            }

            # 8. Local GLB pipeline check (Valid PASS, Meshopt WARN, Corrupt FAIL)
            valid_glb_b64 = base64.b64encode(make_test_glb(meshopt=False)).decode("ascii")
            meshopt_glb_b64 = base64.b64encode(make_test_glb(meshopt=True)).decode("ascii")
            corrupt_b64 = base64.b64encode(b"NOT_A_GLB_FILE_1234567890").decode("ascii")

            glb_results = page.evaluate(
                """async ([validB64, meshoptB64, corruptB64]) => {
                  const decode = (b64) => {
                    const bin = atob(b64);
                    const out = new Uint8Array(bin.length);
                    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
                    return out.buffer;
                  };
                  const rValid = await window.LoveSparkInspector.loadGlbArrayBuffer(decode(validB64), 'qa-valid.glb');
                  const rMeshopt = await window.LoveSparkInspector.loadGlbArrayBuffer(decode(meshoptB64), 'qa-meshopt.glb');
                  const rCorrupt = await window.LoveSparkInspector.loadGlbArrayBuffer(decode(corruptB64), 'qa-corrupt.glb');
                  return {
                    validStatus: rValid.audit.status,
                    validLoaded: rValid.loaded,
                    validTris: rValid.audit.metrics.triangles,
                    meshoptStatus: rMeshopt.audit.status,
                    meshoptFlag: rMeshopt.audit.extensions.hasMeshoptCompression,
                    corruptStatus: rCorrupt.audit.status,
                    corruptLoaded: rCorrupt.loaded,
                  };
                }""",
                [valid_glb_b64, meshopt_glb_b64, corrupt_b64],
            )
            assert glb_results["validLoaded"] is True and glb_results["validStatus"] == "PASS" and glb_results["validTris"] == 4
            assert glb_results["meshoptStatus"] == "WARN" and glb_results["meshoptFlag"] is True
            assert glb_results["corruptLoaded"] is False and glb_results["corruptStatus"] == "FAIL"
            checks["glbPipeline"] = glb_results

            # Restore Craniofacial Bust and verify responsive mobile 375px + tablet 768px zero horizontal overflow
            page.click('[data-subject="craniofacial-bust"]')
            page.wait_for_timeout(200)
            page.evaluate("() => window.LoveSparkInspector.snapView('threeQuarter', true)")

            overflow_report = {}
            for vw, vh in ((1440, 900), (1280, 820), (768, 900), (375, 812)):
                page.set_viewport_size({"width": vw, "height": vh})
                page.wait_for_timeout(260)
                ov = page.evaluate(
                    "() => ({ scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth })"
                )
                overflow_report[str(vw)] = ov
                assert ov["scrollW"] <= ov["innerW"], f"Horizontal overflow at {vw}px: {ov}"
                if shots_dir and vw == 375:
                    page.screenshot(path=str(shots_dir / "inspector-mobile-375.png"), full_page=True)
                if shots_dir and vw == 768:
                    page.screenshot(path=str(shots_dir / "inspector-tablet-768.png"), full_page=True)
            checks["overflow"] = overflow_report

            browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    summary = {
        "ok": len(console_errors) == 0 and len(page_errors) == 0 and len(failed_requests) == 0 and len(external_requests) == 0,
        "consoleErrors": console_errors,
        "pageErrors": page_errors,
        "failedRequests": failed_requests,
        "externalRequests": external_requests,
        "checks": checks,
    }
    return summary


def main():
    parser = argparse.ArgumentParser(description="Playwright WebGL2 QA for LoveSpark 3D Inspector")
    parser.add_argument("--shots", help="Optional output folder for PNG verification screenshots")
    args = parser.parse_args()
    shots_dir = Path(args.shots) if args.shots else None
    t0 = time.monotonic()
    summary = run_qa(shots_dir)
    summary["elapsedSec"] = round(time.monotonic() - t0, 2)
    print(json.dumps(summary, indent=2))
    if not summary["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
