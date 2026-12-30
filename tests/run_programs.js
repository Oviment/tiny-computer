/* Run a deterministic program scenario on the JS emulator for cross-language parity. */
"use strict";
const fs = require("fs");
const path = require("path");
const ROOT = path.resolve(__dirname, "..");
const createTC8 = require(path.join(ROOT, "emu", "tc8.js"));
const isa = JSON.parse(fs.readFileSync(path.join(ROOT, "isa.json"), "utf8"));
const { TC8 } = createTC8(isa);

const scenario = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const cpu = new TC8();
cpu.load(fs.readFileSync(path.join(ROOT, "programs", scenario.bin)), 0);
if (scenario.extra_bin) cpu.load(fs.readFileSync(path.join(ROOT, "programs", scenario.extra_bin)), scenario.extra_at);
const keys = (scenario.keys || []).slice().sort((a, b) => a.cycle - b.cycle);
let ki = 0;
const end = scenario.cycles;
while (!cpu.halted && cpu.cycles < end) {
  while (ki < keys.length && cpu.cycles >= keys[ki].cycle) {
    cpu.pressKey(keys[ki++].code);
  }
  cpu.step();
}
process.stdout.write(JSON.stringify(cpu.snapshot(scenario.watch || [])));
