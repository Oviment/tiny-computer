/* TC-8 JavaScript emulator. Semantics mirror emu/tc8.py instruction for instruction. */
(function (root) {
  "use strict";

  function fnv1a32(data) {
    let h = 0x811C9DC5;
    for (let i = 0; i < data.length; i++) {
      h ^= data[i];
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    return h >>> 0;
  }

  function createTC8(isaSpec) {
    const OPCODES = Object.create(null);
    for (const o of isaSpec.opcodes) OPCODES[o.op] = o;
    const FRAME_CYCLES = isaSpec.cycles_per_frame;
    const Z = 1, N = 2, C = 4, V = 8, B = 16, H = 32;

    class TC8 {
      constructor(image) {
        this.mem = new Uint8Array(65536);
        this.reset();
        if (image) this.load(image);
      }

      reset() {
        this.A = 0; this.X = 0; this.Y = 0;
        this.PC = 0; this.SP = 0xFFFF; this.flags = 0;
        this.cycles = 0; this.halted = false; this.fault = null;
        this.last = null;
      }

      load(data, addr) {
        const start = (addr || 0) & 0xFFFF;
        for (let i = 0; i < data.length; i++) {
          this.mem[(start + i) & 0xFFFF] = data[i] & 0xFF;
        }
      }

      read(addr) { return this.mem[addr & 0xFFFF]; }
      read16(addr) {
        const a = addr & 0xFFFF;
        return this.mem[a] | (this.mem[(a + 1) & 0xFFFF] << 8);
      }
      write(addr, val) {
        const a = addr & 0xFFFF;
        if ((a >= 0x8000 && a <= 0x8FFF) || (a >= 0xA000 && a <= 0xFFFF)) {
          this.mem[a] = val & 0xFF;
        }
      }
      fetch8() {
        const v = this.mem[this.PC];
        this.PC = (this.PC + 1) & 0xFFFF;
        return v;
      }
      fetch16() {
        const lo = this.fetch8(), hi = this.fetch8();
        return lo | (hi << 8);
      }
      push(val) {
        if (this.SP <= 0xA000) { this._fault("STACK_OVERFLOW"); return false; }
        this.SP -= 1;
        this.write(this.SP, val);
        return true;
      }
      pop() {
        if (this.SP >= 0xFFFF) { this._fault("STACK_UNDERFLOW"); return null; }
        const val = this.mem[this.SP];
        this.SP += 1;
        return val;
      }
      push16(val) {
        if (!this.push((val >> 8) & 0xFF)) return false;
        return this.push(val & 0xFF);
      }
      pop16() {
        const lo = this.pop();
        if (lo === null) return null;
        const hi = this.pop();
        if (hi === null) return null;
        return (hi << 8) | lo;
      }
      _fault(reason) { this.fault = reason; this.halted = true; }
      pressKey(code) { this.mem[0x9000] = code & 0xFF; }

      setZN(v) {
        v &= 0xFF;
        this.flags &= ~(Z | N);
        if (v === 0) this.flags |= Z;
        if (v & 0x80) this.flags |= N;
      }
      setAddFlags(a, b, cin, total) {
        const r = total & 0xFF;
        let f = 0;
        if (r === 0) f |= Z;
        if (r & 0x80) f |= N;
        if (total > 0xFF) f |= C;
        if (((~(a ^ (b & 0xFF))) & (a ^ r) & 0x80) !== 0) f |= V;
        if (((a & 0x0F) + (b & 0x0F) + cin) > 0x0F) f |= H;
        this.flags = f;
      }
      setSubFlags(a, b, bin_, total) {
        const r = total & 0xFF;
        const bEff = (b + bin_) & 0xFF;
        let f = 0;
        if (r === 0) f |= Z;
        if (r & 0x80) f |= N;
        if (total >= 0) f |= C; else f |= B;
        if (((a ^ bEff) & (a ^ r) & 0x80) !== 0) f |= V;
        if ((a & 0x0F) < ((b & 0x0F) + bin_)) f |= H;
        this.flags = f;
      }

      disasmAt(pc) {
        const op = this.mem[pc & 0xFFFF];
        const info = OPCODES[op];
        if (!info) return ".byte $" + op.toString(16).toUpperCase().padStart(2, "0");
        const pc2 = (pc + 1) & 0xFFFF;
        const mode = info.mode, m = info.mnemonic;
        const hex2 = (v) => "$" + (v & 0xFF).toString(16).toUpperCase().padStart(2, "0");
        const hex4 = (v) => "$" + (v & 0xFFFF).toString(16).toUpperCase().padStart(4, "0");
        if (mode === "IMP") return m;
        if (mode === "IMM") return m + " #" + hex2(this.mem[pc2]);
        if (mode === "REL") {
          let off = this.mem[pc2];
          if (off >= 128) off -= 256;
          return m + " " + hex4((pc + 2 + off) & 0xFFFF);
        }
        const lo = this.mem[pc2], hi = this.mem[(pc2 + 1) & 0xFFFF];
        const addr = lo | (hi << 8);
        if (mode === "IND") return m + " [" + hex4(addr) + "]";
        const suffix = mode === "ABX" ? ",X" : (mode === "ABY" ? ",Y" : "");
        return m + " " + hex4(addr) + suffix;
      }

      step() {
        if (this.halted) return null;
        const pc0 = this.PC;
        const op = this.fetch8();
        const info = OPCODES[op];
        if (!info) {
          this.PC = pc0;
          this._fault("INVALID_OPCODE:0x" + op.toString(16).toUpperCase().padStart(2, "0"));
          return { pc: pc0, op: op, disasm: ".byte $" + op.toString(16).toUpperCase().padStart(2, "0"),
                   cycles: 0, fault: this.fault };
        }
        const m = info.mnemonic, mode = info.mode, cyc = info.cycles;
        let addr = null, val = 0;

        if (mode === "IMM") {
          val = this.fetch8();
        } else if (mode === "ABS") {
          addr = this.fetch16();
        } else if (mode === "ABX") {
          addr = (this.fetch16() + this.X) & 0xFFFF;
        } else if (mode === "ABY") {
          addr = (this.fetch16() + this.Y) & 0xFFFF;
        } else if (mode === "IND") {
          const ptr = this.fetch16();
          addr = this.read16(ptr);
        } else if (mode === "REL") {
          let off = this.fetch8();
          if (off >= 128) off -= 256;
          addr = (this.PC + off) & 0xFFFF;
        }
        if (addr !== null && mode !== "REL") val = this.read(addr);
        const setMem = (v) => { if (addr !== null) this.write(addr, v); };
        const conds = {
          JZ: !!(this.flags & Z), JNZ: !(this.flags & Z),
          JC: !!(this.flags & C), JNC: !(this.flags & C),
          JB: !!(this.flags & B), JNB: !(this.flags & B),
          JN: !!(this.flags & N), JNN: !(this.flags & N),
          JV: !!(this.flags & V), JNV: !(this.flags & V),
        };

        if (m === "LDA") { this.A = val; this.setZN(this.A); }
        else if (m === "LDX") { this.X = val; this.setZN(this.X); }
        else if (m === "LDY") { this.Y = val; this.setZN(this.Y); }
        else if (m === "STA") setMem(this.A);
        else if (m === "STX") setMem(this.X);
        else if (m === "STY") setMem(this.Y);
        else if (m === "TAX") { this.X = this.A; this.setZN(this.X); }
        else if (m === "TAY") { this.Y = this.A; this.setZN(this.Y); }
        else if (m === "TXA") { this.A = this.X; this.setZN(this.A); }
        else if (m === "TYA") { this.A = this.Y; this.setZN(this.A); }
        else if (m === "ADD") {
          this.setAddFlags(this.A, val, 0, this.A + val);
          this.A = (this.A + val) & 0xFF;
        }
        else if (m === "ADC") {
          const cin = (this.flags & C) >> 2;
          this.setAddFlags(this.A, val, cin, this.A + val + cin);
          this.A = (this.A + val + cin) & 0xFF;
        }
        else if (m === "SUB") {
          this.setSubFlags(this.A, val, 0, this.A - val);
          this.A = (this.A - val) & 0xFF;
        }
        else if (m === "SBC") {
          const bin_ = 1 - ((this.flags & C) >> 2);
          this.setSubFlags(this.A, val, bin_, this.A - val - bin_);
          this.A = (this.A - val - bin_) & 0xFF;
        }
        else if (m === "INCA") {
          this.setAddFlags(this.A, 1, 0, this.A + 1);
          this.A = (this.A + 1) & 0xFF;
        }
        else if (m === "DECA") {
          this.setSubFlags(this.A, 1, 0, this.A - 1);
          this.A = (this.A - 1) & 0xFF;
        }
        else if (m === "INX") { this.X = (this.X + 1) & 0xFF; this.setZN(this.X); }
        else if (m === "DEX") { this.X = (this.X - 1) & 0xFF; this.setZN(this.X); }
        else if (m === "INY") { this.Y = (this.Y + 1) & 0xFF; this.setZN(this.Y); }
        else if (m === "DEY") { this.Y = (this.Y - 1) & 0xFF; this.setZN(this.Y); }
        else if (m === "INC") {
          this.setAddFlags(val, 1, 0, val + 1);
          setMem((val + 1) & 0xFF);
        }
        else if (m === "DEC") {
          this.setSubFlags(val, 1, 0, val - 1);
          setMem((val - 1) & 0xFF);
        }
        else if (m === "AND") { this.A = (this.A & val) & 0xFF; this.setZN(this.A); }
        else if (m === "ORA") { this.A = (this.A | val) & 0xFF; this.setZN(this.A); }
        else if (m === "EOR") { this.A = (this.A ^ val) & 0xFF; this.setZN(this.A); }
        else if (m === "SHL") {
          const newC = (this.A >> 7) & 1;
          this.A = (this.A << 1) & 0xFF;
          this.flags = (this.flags & ~(Z | N | C | B | V | H)) | (newC << 2);
          this.setZN(this.A);
        }
        else if (m === "SHR") {
          const newC = this.A & 1;
          this.A = this.A >> 1;
          this.flags = (this.flags & ~(Z | N | C | B | V | H)) | (newC << 2);
          this.setZN(this.A);
        }
        else if (m === "ROL") {
          const oldC = (this.flags & C) >> 2;
          const newC = (this.A >> 7) & 1;
          this.A = ((this.A << 1) | oldC) & 0xFF;
          this.flags = (this.flags & ~(Z | N | C | B | V | H)) | (newC << 2);
          this.setZN(this.A);
        }
        else if (m === "ROR") {
          const oldC = (this.flags & C) >> 2;
          const newC = this.A & 1;
          this.A = (this.A >> 1) | (oldC << 7);
          this.flags = (this.flags & ~(Z | N | C | B | V | H)) | (newC << 2);
          this.setZN(this.A);
        }
        else if (m === "NOT") { this.A = (~this.A) & 0xFF; this.setZN(this.A); }
        else if (m === "BIT") {
          this.flags &= ~(Z | N);
          if ((this.A & val) === 0) this.flags |= Z;
          if (val & 0x80) this.flags |= N;
        }
        else if (m === "CMP") this.setSubFlags(this.A, val, 0, this.A - val);
        else if (m === "CPX") this.setSubFlags(this.X, val, 0, this.X - val);
        else if (m === "CPY") this.setSubFlags(this.Y, val, 0, this.Y - val);
        else if (mode === "REL") { if (conds[m]) this.PC = addr; }
        else if (m === "JMP") this.PC = addr;
        else if (m === "CALL") { if (this.push16(this.PC)) this.PC = addr; }
        else if (m === "RET") { const t = this.pop16(); if (t !== null) this.PC = t; }
        else if (m === "PHA") this.push(this.A);
        else if (m === "PLA") {
          const v = this.pop();
          if (v !== null) { this.A = v; this.setZN(this.A); }
        }
        else if (m === "PHX") this.push(this.X);
        else if (m === "PLX") {
          const v = this.pop();
          if (v !== null) { this.X = v; this.setZN(this.X); }
        }
        else if (m === "PHY") this.push(this.Y);
        else if (m === "PLY") {
          const v = this.pop();
          if (v !== null) { this.Y = v; this.setZN(this.Y); }
        }
        else if (m === "PHF") this.push(this.flags & 0x3F);
        else if (m === "PLF") { const v = this.pop(); if (v !== null) this.flags = v & 0x3F; }
        else if (m === "IN") {
          this.A = this.mem[0x9000];
          this.mem[0x9000] = 0;
          this.setZN(this.A);
        }
        else if (m === "OUT") setMem(this.A);
        else if (m === "HLT") this.halted = true;
        else if (m === "NOP") { /* nothing */ }
        else {
          this.PC = pc0;
          this._fault("UNHANDLED:" + m);
          return { pc: pc0, op: op, disasm: this.disasmAt(pc0), cycles: 0, fault: this.fault };
        }

        const trace = {
          pc: pc0, op: op, disasm: this.disasmAt(pc0),
          cycles: cyc, fault: this.fault,
        };
        this.last = trace;
        if (this.fault === null) {
          const before = Math.floor(this.cycles / FRAME_CYCLES);
          this.cycles += cyc;
          const after = Math.floor(this.cycles / FRAME_CYCLES);
          if (after > before) {
            this.mem[0x9001] = (this.mem[0x9001] + (after - before)) & 0xFF;
          }
        }
        return trace;
      }

      run(maxCycles, maxSteps) {
        const start = this.cycles;
        let steps = 0;
        const limit = maxCycles === undefined ? 10000 : maxCycles;
        while (!this.halted && (this.cycles - start) < limit) {
          if (maxSteps !== undefined && maxSteps !== null && steps >= maxSteps) break;
          this.step();
          steps++;
        }
        return steps;
      }

      snapshot(watched) {
        const w = {};
        const parseAddr = (a) => {
          if (typeof a === "number") return a & 0xFFFF;
          const s = String(a);
          return parseInt(s.toLowerCase().startsWith("0x") ? s.slice(2) : s, 16) & 0xFFFF;
        };
        for (const a of (watched || [])) {
          const addr = parseAddr(a);
          w[String(a)] = this.read(addr);
        }
        return {
          A: this.A, X: this.X, Y: this.Y, PC: this.PC, SP: this.SP,
          FLAGS: this.flags, cycles: this.cycles,
          halted: this.halted, fault: this.fault,
          mem_hash: fnv1a32(this.mem), watched: w,
        };
      }
    }
    return { TC8, fnv1a32, ISA: isaSpec };
  }

  root.createTC8 = createTC8;
  if (typeof module !== "undefined" && module.exports) module.exports = createTC8;
})(typeof globalThis !== "undefined" ? globalThis : this);
