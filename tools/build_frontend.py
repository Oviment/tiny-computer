#!/usr/bin/env python3
"""Build the single-file index.html from template, JS emulator, ISA spec and .bin images."""
import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    tpl = (ROOT / "assets" / "template.html").read_text(encoding="utf-8")
    emu_js = (ROOT / "emu" / "tc8.js").read_text(encoding="utf-8")
    isa = json.loads((ROOT / "isa.json").read_text(encoding="utf-8"))
    bins = {}
    for key in ("selftest", "scroll", "snake"):
        num = {"selftest": "01", "scroll": "02", "snake": "03"}[key]
        data = (ROOT / "programs" / f"{num}_{key}.bin").read_bytes()
        bins[key] = base64.b64encode(data).decode("ascii")
    html = (tpl.replace("/*__EMU_JS__*/", emu_js)
               .replace("__ISA_JSON__", json.dumps(isa, ensure_ascii=False, separators=(",", ":")))
               .replace("__BINS_JSON__", json.dumps(bins, separators=(",", ":"))))
    assert "__EMU_JS__" not in html and "__ISA_JSON__" not in html and "__BINS_JSON__" not in html
    out = ROOT / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"Built {out.name}: {out.stat().st_size} bytes (single file, no external resources)")


if __name__ == "__main__":
    main()
