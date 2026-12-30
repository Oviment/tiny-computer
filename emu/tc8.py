#!/usr/bin/env python3
"""TC-8 Python reference emulator. Semantics are defined by isa.json and docs/ISA.md."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ISA = json.loads((ROOT / "isa.json").read_text(encoding="utf-8"))
OPCODES = {o["op"]: o for o in ISA["opcodes"]}
BY_MNEM = {}
for _o in ISA["opcodes"]:
    BY_MNEM.setdefault(_o["mnemonic"], []).append(_o)
FLAG_BITS = ISA["flags"]  # {'Z':1,'N':2,'C':4,'V':8,'B':16,'H':32}
FRAME_CYCLES = ISA["cycles_per_frame"]  # 10000

Z, N, C, V, B, H = 1, 2, 4, 8, 16, 32


def fnv1a_32(data):
    h = 0x811C9DC5
    for byte in data:
        h ^= byte
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


class TC8:
    def __init__(self, image=None):
        self.mem = bytearray(65536)
        self.reset()
        if image is not None:
            self.load(image)

    def reset(self):
        self.A = 0
        self.X = 0
        self.Y = 0
        self.PC = 0
        self.SP = 0xFFFF
        self.flags = 0
        self.cycles = 0
        self.halted = False
        self.fault = None
        self.last = None

    def load(self, data, addr=0):
        """Load a byte image into memory, bypassing CPU write protection."""
        start = addr & 0xFFFF
        for i, b in enumerate(data):
            self.mem[(start + i) & 0xFFFF] = b & 0xFF

    def read(self, addr):
        return self.mem[addr & 0xFFFF]

    def read16(self, addr):
        a = addr & 0xFFFF
        return self.mem[a] | (self.mem[(a + 1) & 0xFFFF] << 8)

    def write(self, addr, val):
        a = addr & 0xFFFF
        if 0x8000 <= a <= 0x8FFF or 0xA000 <= a <= 0xFFFF:
            self.mem[a] = val & 0xFF

    def fetch8(self):
        v = self.mem[self.PC]
        self.PC = (self.PC + 1) & 0xFFFF
        return v

    def fetch16(self):
        lo = self.fetch8()
        hi = self.fetch8()
        return lo | (hi << 8)

    def push(self, val):
        if self.SP <= 0xA000:
            self._fault("STACK_OVERFLOW")
            return False
        self.SP -= 1
        self.write(self.SP, val)
        return True

    def pop(self):
        if self.SP >= 0xFFFF:
            self._fault("STACK_UNDERFLOW")
            return None
        val = self.mem[self.SP]
        self.SP += 1
        return val

    def push16(self, val):
        if not self.push((val >> 8) & 0xFF):
            return False
        return self.push(val & 0xFF)

    def pop16(self):
        lo = self.pop()
        if lo is None:
            return None
        hi = self.pop()
        if hi is None:
            return None
        return (hi << 8) | lo

    def _fault(self, reason):
        self.fault = reason
        self.halted = True

    def press_key(self, code):
        self.mem[0x9000] = code & 0xFF

    def set_zn(self, v):
        v &= 0xFF
        self.flags &= ~(Z | N)
        if v == 0:
            self.flags |= Z
        if v & 0x80:
            self.flags |= N

    def set_add_flags(self, a, b, cin, total):
        r = total & 0xFF
        f = 0
        if r == 0:
            f |= Z
        if r & 0x80:
            f |= N
        if total > 0xFF:
            f |= C
        if ((~(a ^ (b & 0xFF))) & (a ^ r) & 0x80) != 0:
            f |= V
        if ((a & 0x0F) + (b & 0x0F) + cin) > 0x0F:
            f |= H
        self.flags = f

    def set_sub_flags(self, a, b, bin_, total):
        r = total & 0xFF
        b_eff = (b + bin_) & 0xFF
        f = 0
        if r == 0:
            f |= Z
        if r & 0x80:
            f |= N
        if total >= 0:
            f |= C
        else:
            f |= B
        if ((a ^ b_eff) & (a ^ r) & 0x80) != 0:
            f |= V
        if (a & 0x0F) < ((b & 0x0F) + bin_):
            f |= H
        self.flags = f

    def disasm_at(self, pc):
        op = self.mem[pc & 0xFFFF]
        info = OPCODES.get(op)
        if info is None:
            return f".byte ${op:02X}"
        pc2 = (pc + 1) & 0xFFFF
        mode = info["mode"]
        m = info["mnemonic"]
        if mode == "IMP":
            return m
        if mode == "IMM":
            return f"{m} #${self.mem[pc2]:02X}"
        if mode == "REL":
            off = self.mem[pc2]
            if off >= 128:
                off -= 256
            tgt = (pc + 2 + off) & 0xFFFF
            return f"{m} ${tgt:04X}"
        if mode == "IND":
            lo = self.mem[pc2]
            hi = self.mem[(pc2 + 1) & 0xFFFF]
            return f"{m} [${lo | (hi << 8):04X}]"
        lo = self.mem[pc2]
        hi = self.mem[(pc2 + 1) & 0xFFFF]
        suffix = ",X" if mode == "ABX" else (",Y" if mode == "ABY" else "")
        return f"{m} ${lo | (hi << 8):04X}{suffix}"

    def step(self):
        """Execute one instruction. Returns a trace dict, or None if halted."""
        if self.halted:
            return None
        pc0 = self.PC
        op = self.fetch8()
        info = OPCODES.get(op)
        if info is None:
            self.PC = pc0
            self._fault(f"INVALID_OPCODE:0x{op:02X}")
            return {"pc": pc0, "op": op, "disasm": f".byte ${op:02X}",
                    "cycles": 0, "fault": self.fault}
        m = info["mnemonic"]
        mode = info["mode"]
        cyc = info["cycles"]
        addr = None
        val = 0

        if mode == "IMM":
            val = self.fetch8()
        elif mode == "ABS":
            addr = self.fetch16()
        elif mode == "ABX":
            addr = (self.fetch16() + self.X) & 0xFFFF
        elif mode == "ABY":
            addr = (self.fetch16() + self.Y) & 0xFFFF
        elif mode == "IND":
            ptr = self.fetch16()
            addr = self.read16(ptr)
        elif mode == "REL":
            off = self.fetch8()
            if off >= 128:
                off -= 256
            addr = (self.PC + off) & 0xFFFF
        if addr is not None and mode != "REL":
            val = self.read(addr)

        def set_mem(v):
            if addr is not None:
                self.write(addr, v)

        if m == "LDA":
            self.A = val
            self.set_zn(self.A)
        elif m == "LDX":
            self.X = val
            self.set_zn(self.X)
        elif m == "LDY":
            self.Y = val
            self.set_zn(self.Y)
        elif m == "STA":
            set_mem(self.A)
        elif m == "STX":
            set_mem(self.X)
        elif m == "STY":
            set_mem(self.Y)
        elif m == "TAX":
            self.X = self.A
            self.set_zn(self.X)
        elif m == "TAY":
            self.Y = self.A
            self.set_zn(self.Y)
        elif m == "TXA":
            self.A = self.X
            self.set_zn(self.A)
        elif m == "TYA":
            self.A = self.Y
            self.set_zn(self.A)
        elif m == "ADD":
            self.set_add_flags(self.A, val, 0, self.A + val)
            self.A = (self.A + val) & 0xFF
        elif m == "ADC":
            cin = (self.flags & C) >> 2
            self.set_add_flags(self.A, val, cin, self.A + val + cin)
            self.A = (self.A + val + cin) & 0xFF
        elif m == "SUB":
            self.set_sub_flags(self.A, val, 0, self.A - val)
            self.A = (self.A - val) & 0xFF
        elif m == "SBC":
            bin_ = 1 - ((self.flags & C) >> 2)
            self.set_sub_flags(self.A, val, bin_, self.A - val - bin_)
            self.A = (self.A - val - bin_) & 0xFF
        elif m == "INCA":
            self.set_add_flags(self.A, 1, 0, self.A + 1)
            self.A = (self.A + 1) & 0xFF
        elif m == "DECA":
            self.set_sub_flags(self.A, 1, 0, self.A - 1)
            self.A = (self.A - 1) & 0xFF
        elif m == "INX":
            self.X = (self.X + 1) & 0xFF
            self.set_zn(self.X)
        elif m == "DEX":
            self.X = (self.X - 1) & 0xFF
            self.set_zn(self.X)
        elif m == "INY":
            self.Y = (self.Y + 1) & 0xFF
            self.set_zn(self.Y)
        elif m == "DEY":
            self.Y = (self.Y - 1) & 0xFF
            self.set_zn(self.Y)
        elif m == "INC":
            v = (val + 1) & 0xFF
            self.set_add_flags(val, 1, 0, val + 1)
            set_mem(v)
        elif m == "DEC":
            v = (val - 1) & 0xFF
            self.set_sub_flags(val, 1, 0, val - 1)
            set_mem(v)
        elif m == "AND":
            self.A = (self.A & val) & 0xFF
            self.set_zn(self.A)
        elif m == "ORA":
            self.A = (self.A | val) & 0xFF
            self.set_zn(self.A)
        elif m == "EOR":
            self.A = (self.A ^ val) & 0xFF
            self.set_zn(self.A)
        elif m == "SHL":
            old_c = (self.flags & C) >> 2
            new_c = (self.A >> 7) & 1
            self.A = (self.A << 1) & 0xFF
            self.flags = (self.flags & ~(Z | N | C | B | V | H)) | (new_c << 2)
            self.set_zn(self.A)
            _ = old_c
        elif m == "SHR":
            new_c = self.A & 1
            self.A = self.A >> 1
            self.flags = (self.flags & ~(Z | N | C | B | V | H)) | (new_c << 2)
            self.set_zn(self.A)
        elif m == "ROL":
            old_c = (self.flags & C) >> 2
            new_c = (self.A >> 7) & 1
            self.A = ((self.A << 1) | old_c) & 0xFF
            self.flags = (self.flags & ~(Z | N | C | B | V | H)) | (new_c << 2)
            self.set_zn(self.A)
        elif m == "ROR":
            old_c = (self.flags & C) >> 2
            new_c = self.A & 1
            self.A = (self.A >> 1) | (old_c << 7)
            self.flags = (self.flags & ~(Z | N | C | B | V | H)) | (new_c << 2)
            self.set_zn(self.A)
        elif m == "NOT":
            self.A = (~self.A) & 0xFF
            self.set_zn(self.A)
        elif m == "BIT":
            self.flags &= ~(Z | N)
            if (self.A & val) == 0:
                self.flags |= Z
            if val & 0x80:
                self.flags |= N
        elif m == "CMP":
            self.set_sub_flags(self.A, val, 0, self.A - val)
        elif m == "CPX":
            self.set_sub_flags(self.X, val, 0, self.X - val)
        elif m == "CPY":
            self.set_sub_flags(self.Y, val, 0, self.Y - val)
        elif mode == "REL":
            cond = {
                "JZ": bool(self.flags & Z), "JNZ": not bool(self.flags & Z),
                "JC": bool(self.flags & C), "JNC": not bool(self.flags & C),
                "JB": bool(self.flags & B), "JNB": not bool(self.flags & B),
                "JN": bool(self.flags & N), "JNN": not bool(self.flags & N),
                "JV": bool(self.flags & V), "JNV": not bool(self.flags & V),
            }[m]
            if cond:
                self.PC = addr
        elif m == "JMP":
            self.PC = addr
        elif m == "CALL":
            if self.push16(self.PC):
                self.PC = addr
        elif m == "RET":
            target = self.pop16()
            if target is not None:
                self.PC = target
        elif m == "PHA":
            self.push(self.A)
        elif m == "PLA":
            v = self.pop()
            if v is not None:
                self.A = v
                self.set_zn(self.A)
        elif m == "PHX":
            self.push(self.X)
        elif m == "PLX":
            v = self.pop()
            if v is not None:
                self.X = v
                self.set_zn(self.X)
        elif m == "PHY":
            self.push(self.Y)
        elif m == "PLY":
            v = self.pop()
            if v is not None:
                self.Y = v
                self.set_zn(self.Y)
        elif m == "PHF":
            self.push(self.flags & 0x3F)
        elif m == "PLF":
            v = self.pop()
            if v is not None:
                self.flags = v & 0x3F
        elif m == "IN":
            self.A = self.mem[0x9000]
            self.mem[0x9000] = 0
            self.set_zn(self.A)
        elif m == "OUT":
            set_mem(self.A)
        elif m == "HLT":
            self.halted = True
        elif m == "NOP":
            pass
        else:
            self.PC = pc0
            self._fault(f"UNHANDLED:{m}")
            return {"pc": pc0, "op": op, "disasm": self.disasm_at(pc0),
                    "cycles": 0, "fault": self.fault}

        trace = {
            "pc": pc0, "op": op, "disasm": self.disasm_at(pc0),
            "cycles": cyc, "fault": self.fault,
        }
        self.last = trace
        if self.fault is None:
            before = self.cycles // FRAME_CYCLES
            self.cycles += cyc
            after = self.cycles // FRAME_CYCLES
            if after > before:
                self.mem[0x9001] = (self.mem[0x9001] + (after - before)) & 0xFF
        return trace

    def run(self, max_cycles=10000, max_steps=None):
        start = self.cycles
        steps = 0
        while not self.halted and (self.cycles - start) < max_cycles:
            if max_steps is not None and steps >= max_steps:
                break
            self.step()
            steps += 1
        return steps

    def snapshot(self, watched=()):
        def parse_addr(a):
            if isinstance(a, int):
                return a & 0xFFFF
            s = str(a)
            if s.lower().startswith("0x"):
                return int(s, 16) & 0xFFFF
            return int(s, 16) & 0xFFFF
        return {
            "A": self.A, "X": self.X, "Y": self.Y,
            "PC": self.PC, "SP": self.SP, "FLAGS": self.flags,
            "cycles": self.cycles,
            "halted": self.halted, "fault": self.fault,
            "mem_hash": fnv1a_32(self.mem),
            "watched": {str(a): self.read(parse_addr(a)) for a in watched},
        }
