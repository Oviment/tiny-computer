#!/usr/bin/env python3
"""Run every vector on the Python emulator; print per-step snapshots as JSON."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from emu.tc8 import TC8


def run_all(vectors):
    out = []
    for v in vectors:
        cpu = TC8()
        init = v.get("init", {})
        load_at = v.get("load_at", 0)
        cpu.load(v["program"], load_at)
        for k, val in init.get("mem", {}).items():
            addr = int(str(k), 16) if isinstance(k, str) else int(k)
            cpu.mem[addr & 0xFFFF] = val & 0xFF
        for reg in ("A", "X", "Y", "PC", "SP", "FLAGS", "cycles"):
            if reg in init:
                setattr(cpu, "flags" if reg == "FLAGS" else reg, init[reg])
        if "frame" in init:
            cpu.mem[0x9001] = init["frame"] & 0xFF
        if "key" in init:
            cpu.mem[0x9000] = init["key"] & 0xFF
        cpu.fault = None
        cpu.halted = bool(init.get("halted", False))
        steps = []
        for _ in range(v["steps"]):
            cpu.step()
            steps.append(cpu.snapshot(v.get("watch", ())))
        out.append({"name": v["name"], "steps": steps,
                    "disasm": cpu.disasm_at(cpu.PC)})
    return out


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests" / "vectors.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    json.dump(run_all(data["vectors"]), sys.stdout, separators=(",", ":"))


if __name__ == "__main__":
    main()
