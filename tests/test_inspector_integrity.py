"""Poteto L3 integrity tests for the offline LoveSpark 3D Inspector workbench."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSPECTOR = ROOT / "inspector"


def test_inspector_node_auditor_suite_passes():
    res = subprocess.run(
        ["node", "--test", str(INSPECTOR / "tests" / "glb-auditor.test.mjs")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"Node GLB auditor tests failed:\n{res.stdout}\n{res.stderr}"


def test_inspector_has_zero_external_cdn_references():
    for rel in ("index.html", "css/inspector.css"):
        text = (INSPECTOR / rel).read_text(encoding="utf-8")
        assert not re.search(r"https?://", text, re.I), f"External URL found in inspector/{rel}"
    for js_file in (INSPECTOR / "js").glob("*.js"):
        text = js_file.read_text(encoding="utf-8")
        assert not re.search(r"https?://", text, re.I), f"External URL found in inspector/js/{js_file.name}"
