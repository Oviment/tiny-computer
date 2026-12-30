#!/usr/bin/env python3
"""Run identical full-program scenarios on Python and JS emulators and compare snapshots."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from emu.tc8 import TC8

SCENARIOS = [
    {
        "name": "selftest_complete",
        "bin": "01_selftest.bin", "extra_bin": "03_snake.bin", "extra_at": 0x1000,
        "cycles": 610000, "watch": ["8000", "80FF", "9001", "A038", "A03B", "A03C"],
    },
    {
        "name": "scroll_20_frames",
        "bin": "02_scroll.bin",
        "cycles": 200000, "watch": ["8000", "8060", "8067", "80FF", "A01E", "A020", "A022"],
    },
    {
        "name": "snake_play_with_keys",
        "bin": "03_snake.bin",
        "cycles": 150000,
        "keys": [{"cycle": 15000, "code": 1}, {"cycle": 50000, "code": 3},
                 {"cycle": 90000, "code": 5}, {"cycle": 110000, "code": 4}],
        "watch": ["8000", "8067", "80FF", "A031", "A032", "A037", "A038", "A039", "A03A", "A03B", "A03C"],
    },
]


def run_python(s):
    cpu = TC8()
    cpu.load((ROOT / "programs" / s["bin"]).read_bytes(), 0)
    if s.get("extra_bin"):
        cpu.load((ROOT / "programs" / s["extra_bin"]).read_bytes(), s["extra_at"])
    keys = sorted(s.get("keys", []), key=lambda k: k["cycle"])
    ki = 0
    end = s["cycles"]
    while not cpu.halted and cpu.cycles < end:
        while ki < len(keys) and cpu.cycles >= keys[ki]["cycle"]:
            cpu.press_key(keys[ki]["code"])
            ki += 1
        cpu.step()
    return cpu.snapshot(s.get("watch", []))


def main():
    fails = 0
    for s in SCENARIOS:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(s, f)
            tmp = f.name
        js = json.loads(subprocess.check_output(
            ["node", str(ROOT / "tests" / "run_programs.js"), tmp], cwd=str(ROOT), text=True))
        py = run_python(s)
        Path(tmp).unlink()
        if py != js:
            diffs = {k: (py.get(k), js.get(k)) for k in set(py) | set(js) if py.get(k) != js.get(k)}
            print(f"FAIL {s['name']}: {diffs}")
            fails += 1
        else:
            print(f"[PASS] {s['name']}: cycles={py['cycles']} mem_hash={py['mem_hash']}")
    if fails:
        return 1
    print("FULL-PROGRAM PARITY PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
