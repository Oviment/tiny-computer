/* Performance check: 10000 cycles/frame at 60fps on the JS emulator. */
"use strict";
const fs = require("fs");
const path = require("path");
const ROOT = path.resolve(__dirname, "..");
const createTC8 = require(path.join(ROOT, "emu", "tc8.js"));
const isa = JSON.parse(fs.readFileSync(path.join(ROOT, "isa.json"), "utf8"));
const { TC8 } = createTC8(isa);

// A representative busy loop using TC-8 opcodes: RAM dec, branch, jump.
const prog = [
  0x01, 0xFF,       // 0000 LDA #$FF
  0x0A, 0x00, 0xA0, // 0002 STA $A000
  0x02, 0x00, 0xA0, // 0005 LDA $A000
  0x2F, 0x01, 0xA0, // 0008 DEC $A001
  0x2F, 0x00, 0xA0, // 000B DEC $A000
  0x45, 0xF5,       // 000E JNZ $0005
  0x50, 0x02, 0x00, // 0010 JMP $0002
  0x91,             // 0013 NOP
];
const cpu = new TC8(prog);
const FRAME_CYCLES = 10000;
const FRAMES = 600;
const t0 = process.hrtime.bigint();
let executed = 0;
for (let f = 0; f < FRAMES; f++) {
  const start = cpu.cycles;
  while (cpu.cycles - start < FRAME_CYCLES && !cpu.halted) {
    cpu.step();
    executed++;
  }
}
const ms = Number(process.hrtime.bigint() - t0) / 1e6;
const msPerFrame = ms / FRAMES;
console.log(`frames=${FRAMES} cycles=${cpu.cycles} instructions=${executed}`);
console.log(`avg ${msPerFrame.toFixed(3)} ms / 10000-cycle frame; theoretical max ${(1000 / msPerFrame).toFixed(0)} fps`);
if (msPerFrame >= 16.67) {
  console.error("PERFORMANCE FAIL: cannot sustain 60 fps with 10000 cycles/frame");
  process.exit(1);
}
console.log("PERFORMANCE PASS: 10000 cycles/frame fits in a 16.67 ms frame budget.");
