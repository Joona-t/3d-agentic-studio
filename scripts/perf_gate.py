#!/usr/bin/env python3
"""Read Lighthouse JSON reports from perf/<stamp>/ and fail under the acceptance numbers (plan 2026-10-30).

  python3 scripts/perf_gate.py perf/<stamp>         gate and print the table
  python3 scripts/perf_gate.py perf/<stamp> --md    also print a markdown table for BUGS_AND_ITERATIONS.md
"""
from pathlib import Path
import json, sys

GUIDE = {"index", "learn", "make", "projects", "resources", "faq", "prints"}
MIN_PERF = {"guide": 95, "project": 90}
MIN_A11Y = 95
MAX_LCP_MS = 2000
MAX_CLS = 0.05
MAX_TBT_MS = 200


def row(report):
    cats, audits = report["categories"], report["audits"]
    return {
        "perf": round(100 * cats["performance"]["score"]) if cats["performance"]["score"] is not None else None,
        "a11y": round(100 * cats["accessibility"]["score"]) if cats.get("accessibility") and cats["accessibility"]["score"] is not None else None,
        "lcp": round(audits["largest-contentful-paint"]["numericValue"]),
        "cls": round(audits["cumulative-layout-shift"]["numericValue"], 3),
        "tbt": round(audits["total-blocking-time"]["numericValue"]),
        "kb": round(audits["total-byte-weight"]["numericValue"] / 1024),
        "req": len(audits["network-requests"]["details"]["items"]),
    }


def main():
    folder = Path(sys.argv[1])
    md = "--md" in sys.argv
    rows, failures = [], []
    for f in sorted(folder.glob("*.json")):
        page = f.stem
        try:
            r = row(json.loads(f.read_text()))
        except (KeyError, json.JSONDecodeError) as e:
            failures.append(f"{page}: unreadable report ({e})")
            continue
        kind = "guide" if page in GUIDE else "project"
        bad = []
        if r["perf"] is None or r["perf"] < MIN_PERF[kind]:
            bad.append(f"performance {r['perf']} < {MIN_PERF[kind]}")
        if r["a11y"] is None or r["a11y"] < MIN_A11Y:
            bad.append(f"accessibility {r['a11y']} < {MIN_A11Y}")
        if r["lcp"] > MAX_LCP_MS:
            bad.append(f"LCP {r['lcp']} ms > {MAX_LCP_MS}")
        if r["cls"] > MAX_CLS:
            bad.append(f"CLS {r['cls']} > {MAX_CLS}")
        if r["tbt"] > MAX_TBT_MS:
            bad.append(f"TBT {r['tbt']} ms > {MAX_TBT_MS}")
        rows.append((page, r, not bad))
        failures += [f"{page}: {b}" for b in bad]
    if not rows:
        sys.exit(f"no reports in {folder}")
    print(f"{'page':12s} {'perf':>4s} {'a11y':>4s} {'LCP ms':>7s} {'CLS':>6s} {'TBT ms':>6s} {'KB':>6s} {'req':>4s}  ok")
    for page, r, ok in rows:
        print(f"{page:12s} {r['perf']!s:>4s} {r['a11y']!s:>4s} {r['lcp']:7d} {r['cls']:6.3f} {r['tbt']:6d} {r['kb']:6d} {r['req']:4d}  {'ok' if ok else 'FAIL'}")
    if md:
        print("\n| Page | Performance | Accessibility | LCP (ms) | CLS | TBT (ms) | KB | Requests |\n|---|---|---|---|---|---|---|---|")
        for page, r, ok in rows:
            print(f"| {page} | {r['perf']} | {r['a11y']} | {r['lcp']} | {r['cls']} | {r['tbt']} | {r['kb']} | {r['req']} |")
    for f in failures:
        print("FAIL", f)
    print("perf gate: " + ("ok" if not failures else f"{len(failures)} failure(s)"))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
