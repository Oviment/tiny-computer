/* Run every vector on the JavaScript emulator; print per-step snapshots as JSON. */
"use strict";
const fs = require("fs");
const path = require("path");
const ROOT = path.resolve(__dirname, "..");
const createTC8 = require(path.join(ROOT, "emu", "tc8.js"));
const isa = JSON.parse(fs.readFileSync(path.join(ROOT, "isa.json"), "utf8"));
const { TC8 } = createTC8(isa);

function runAll(vectors) {
  const out = [];
  for (const v of vectors) {
    const cpu = new TC8();
    const init = v.init || {};
    cpu.load(v.program, v.load_at || 0);
    for (const [k, val] of Object.entries(init.mem || {})) {
      const addr = k.toLowerCase().startsWith("0x") ? parseInt(k.slice(2), 16) : parseInt(k, 16);
      cpu.mem[addr & 0xFFFF] = val & 0xFF;
    }
    for (const reg of ["A", "X", "Y", "PC", "SP", "FLAGS", "cycles"]) {
      if (Object.prototype.hasOwnProperty.call(init, reg)) {
        cpu[reg === "FLAGS" ? "flags" : reg] = init[reg];
      }
    }
    if (Object.prototype.hasOwnProperty.call(init, "frame")) cpu.mem[0x9001] = init.frame & 0xFF;
    if (Object.prototype.hasOwnProperty.call(init, "key")) cpu.mem[0x9000] = init.key & 0xFF;
    cpu.fault = null;
    cpu.halted = Boolean(init.halted);
    const steps = [];
    for (let i = 0; i < v.steps; i++) {
      cpu.step();
      steps.push(cpu.snapshot(v.watch || []));
    }
    out.push({ name: v.name, steps: steps, disasm: cpu.disasmAt(cpu.PC) });
  }
  return out;
}

const file = process.argv[2] || path.join(__dirname, "vectors.json");
const data = JSON.parse(fs.readFileSync(file, "utf8"));
process.stdout.write(JSON.stringify(runAll(data.vectors)));
