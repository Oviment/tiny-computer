#!/usr/bin/env python3
"""Verify committed generated artifacts match their sources."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from emu.asm import assemble
from emu.tc8 import TC8

errors = []

# 1. ISA spec and docs
import json
isa_now = json.loads((ROOT / "isa.json").read_text(encoding="utf-8"))
expected = {
    "name": "TC-8", "word_bits": 8, "address_bits": 16, "memory_bytes": 65536,
    "clock_hz": 600000, "cycles_per_frame": 10000, "frame_hz": 60,
}
for k, v in expected.items():
    if isa_now.get(k) != v:
        errors.append(f"isa.json {k} mismatch")
if len(isa_now["opcodes"]) < 35:
    errors.append("fewer than 35 opcodes")

# 2. .asm -> .bin reproducibility
for num, key in (("01", "selftest"), ("02", "scroll"), ("03", "snake")):
    asm = ROOT / "programs" / f"{num}_{key}.asm"
    committed = (ROOT / "programs" / f"{num}_{key}.bin").read_bytes()
    if assemble(asm)["data"] != committed:
        errors.append(f"{asm.name} does not match {num}_{key}.bin")

# 3. Smoke test
cpu = TC8((ROOT / "tests" / "smoke.bin").read_bytes())
cpu.run(200)
if cpu.mem[0xA100] != 15 or cpu.mem[0xA101] != 48:
    errors.append("smoke.bin failed")

# 4. index.html is single-file with no external references
html = (ROOT / "index.html").read_text(encoding="utf-8")
for forbidden in ("http://", "https://", "<link ", "src="):
    if forbidden in html:
        errors.append(f"index.html contains external reference: {forbidden}")

if errors:
    for e in errors:
        print("FAIL:", e)
    sys.exit(1)
print(f"GENERATED ARTIFACT CHECK PASS ({len(isa_now['opcodes'])} opcodes, 3 programs, index.html)")
