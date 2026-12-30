#!/usr/bin/env python3
"""Differential test: Python vs JavaScript TC-8 emulator, step by step."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from run_vectors import run_all as run_py

VECTORS = json.loads((ROOT / "tests" / "vectors.json").read_text(encoding="utf-8"))["vectors"]
ISA = json.loads((ROOT / "isa.json").read_text(encoding="utf-8"))


def check_expect(name, snap, expect):
    for key, want in expect.items():
        got = snap.get(key)
        if got != want:
            return f"expectation {key}: got {got!r}, want {want!r}"
    return None


def main():
    py_res = run_py(VECTORS)
    node_out = subprocess.check_output(
        ["node", str(ROOT / "tests" / "run_vectors.js"),
         str(ROOT / "tests" / "vectors.json")],
        cwd=str(ROOT), text=True,
    )
    js_res = json.loads(node_out)
    assert len(py_res) == len(js_res) == len(VECTORS)

    failures = []
    for v, p, j in zip(VECTORS, py_res, js_res):
        if p["name"] != j["name"] != v["name"]:
            failures.append(f"{v['name']}: name mismatch")
            continue
        if len(p["steps"]) != len(j["steps"]):
            failures.append(f"{v['name']}: step count mismatch")
            continue
        for idx, (ps, js) in enumerate(zip(p["steps"], j["steps"])):
            if ps != js:
                diffs = {k: (ps.get(k), js.get(k)) for k in set(ps) | set(js) if ps.get(k) != js.get(k)}
                failures.append(f"{v['name']} step {idx + 1}: {diffs}")
        if "expect_final" in v:
            err = check_expect(v["name"], p["steps"][-1], v["expect_final"])
            if err:
                failures.append(f"{v['name']} Python failed: {err}")
            err = check_expect(v["name"], j["steps"][-1], v["expect_final"])
            if err:
                failures.append(f"{v['name']} JS failed: {err}")

    # Verify opcodes covered by vectors
    covered = set()
    for v in VECTORS:
        prog = v["program"]
        i = 0
        while i < len(prog):
            op = prog[i]
            covered.add(op)
            info = next((o["len"] for o in ISA["opcodes"] if o["op"] == op), None)
            if info is None:
                break
            i += info
    missing = [f"0x{o['op']:02X} {o['mnemonic']} {o['mode']}"
               for o in ISA["opcodes"] if o["op"] not in covered]
    if missing:
        failures.append("uncovered opcodes: " + ", ".join(missing))

    total = len(VECTORS)
    print(f"ISA opcodes: {len(ISA['opcodes'])} | vectors: {total} | "
          f"step comparisons: {sum(v['steps'] for v in VECTORS)} | "
          f"failures: {len(failures)}", flush=True)
    for f in failures[:40]:
        print("  FAIL:", f)
    if failures:
        return 1
    print("CONSISTENCY PASS: Python and JavaScript emulators identical on every vector.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
