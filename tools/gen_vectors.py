#!/usr/bin/env python3
"""Generate tests/vectors.json: one or more cases for every TC-8 opcode plus edge cases."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from emu.asm import BY_KEY, ISA
VECTORS = []


def enc(mnem, mode="IMP", arg=None):
    info = BY_KEY[(mnem, mode)]
    out = [info["op"]]
    if mode == "IMM":
        out.append(arg & 0xFF)
    elif mode == "REL":
        out.append(arg & 0xFF)
    elif mode == "IMP":
        pass
    else:
        out += [arg & 0xFF, (arg >> 8) & 0xFF]
    return out


def vec(name, program, steps=1, init=None, watch=(), expect_final=None, load_at=0):
    v = {
        "name": name,
        "load_at": load_at,
        "program": program,
        "steps": steps,
        "watch": list(watch),
        "init": init or {},
    }
    if expect_final is not None:
        v["expect_final"] = expect_final
    VECTORS.append(v)


# ---------------------------------------------------------------------------
# 1. Every opcode: one canonical execution case
# ---------------------------------------------------------------------------
SIMPLE = [
    ("LDA_IMM", "LDA", "IMM", 0x42, {"A": 0}),
    ("LDA_ABS", "LDA", "ABS", 0xA100, {"A": 0}, {0xA100: 0x77}),
    ("LDA_ABX", "LDA", "ABX", 0xA100, {"A": 0, "X": 3}, {0xA103: 0x88}),
    ("LDA_ABY", "LDA", "ABY", 0xA100, {"A": 0, "Y": 2}, {0xA102: 0x99}),
    ("LDA_IND", "LDA", "IND", 0xA000, {"A": 0}, {0xA000: 0x10, 0xA001: 0xA2, 0xA210: 0x5C}),
    ("LDX_IMM", "LDX", "IMM", 0x13, {"X": 0}),
    ("LDX_ABS", "LDX", "ABS", 0xA101, {"X": 0}, {0xA101: 0x21}),
    ("LDY_IMM", "LDY", "IMM", 0x09, {"Y": 0}),
    ("LDY_ABS", "LDY", "ABS", 0xA102, {"Y": 0}, {0xA102: 0x34}),
    ("STA_ABS", "STA", "ABS", 0x8000, {"A": 0xAB}, {}, {"8000": 0xAB}),
    ("STA_ABX", "STA", "ABX", 0x8000, {"A": 0xCD, "X": 5}, {}, {"8005": 0xCD}),
    ("STA_ABY", "STA", "ABY", 0x8000, {"A": 0xEF, "Y": 7}, {}, {"8007": 0xEF}),
    ("STA_IND", "STA", "IND", 0xA010, {"A": 0x3A}, {0xA010: 0x00, 0xA011: 0x80}, {"8000": 0x3A}),
    ("STX_ABS", "STX", "ABS", 0xA200, {"X": 0x56}, {}, {"A200": 0x56}),
    ("STY_ABS", "STY", "ABS", 0xA201, {"Y": 0x78}, {}, {"A201": 0x78}),
    ("TAX", "TAX", "IMP", None, {"A": 0x91}),
    ("TAY", "TAY", "IMP", None, {"A": 0x82}),
    ("TXA", "TXA", "IMP", None, {"X": 0x63}),
    ("TYA", "TYA", "IMP", None, {"Y": 0x54}),
    ("ADD_IMM", "ADD", "IMM", 0x10, {"A": 0x20}),
    ("ADD_ABS", "ADD", "ABS", 0xA110, {"A": 0x30}, {0xA110: 0x12}),
    ("ADC_IMM", "ADC", "IMM", 0x10, {"A": 0x20, "FLAGS": 4}),
    ("ADC_ABS", "ADC", "ABS", 0xA110, {"A": 0x30, "FLAGS": 4}, {0xA110: 0x12}),
    ("SUB_IMM", "SUB", "IMM", 0x10, {"A": 0x20}),
    ("SUB_ABS", "SUB", "ABS", 0xA110, {"A": 0x30}, {0xA110: 0x12}),
    ("SBC_IMM", "SBC", "IMM", 0x10, {"A": 0x20, "FLAGS": 0}),
    ("SBC_ABS", "SBC", "ABS", 0xA110, {"A": 0x30, "FLAGS": 0}, {0xA110: 0x12}),
    ("INCA", "INCA", "IMP", None, {"A": 0x41}),
    ("DECA", "DECA", "IMP", None, {"A": 0x41}),
    ("INX", "INX", "IMP", None, {"X": 0xFE}),
    ("DEX", "DEX", "IMP", None, {"X": 0x01}),
    ("INY", "INY", "IMP", None, {"Y": 0xFE}),
    ("DEY", "DEY", "IMP", None, {"Y": 0x01}),
    ("INC_ABS", "INC", "ABS", 0xA210, {"A": 0}, {0xA210: 0x0F}),
    ("DEC_ABS", "DEC", "ABS", 0xA210, {"A": 0}, {0xA210: 0x10}),
    ("AND_IMM", "AND", "IMM", 0x0F, {"A": 0xF0}),
    ("AND_ABS", "AND", "ABS", 0xA110, {"A": 0xF0}, {0xA110: 0x3C}),
    ("ORA_IMM", "ORA", "IMM", 0x0F, {"A": 0xF0}),
    ("ORA_ABS", "ORA", "ABS", 0xA110, {"A": 0xF0}, {0xA110: 0x3C}),
    ("EOR_IMM", "EOR", "IMM", 0x0F, {"A": 0xF0}),
    ("EOR_ABS", "EOR", "ABS", 0xA110, {"A": 0xF0}, {0xA110: 0x3C}),
    ("SHL", "SHL", "IMP", None, {"A": 0x81}),
    ("SHR", "SHR", "IMP", None, {"A": 0x81}),
    ("ROL", "ROL", "IMP", None, {"A": 0x81, "FLAGS": 4}),
    ("ROR", "ROR", "IMP", None, {"A": 0x81, "FLAGS": 4}),
    ("NOT", "NOT", "IMP", None, {"A": 0x0F}),
    ("BIT_IMM", "BIT", "IMM", 0x80, {"A": 0x80}),
    ("CMP_IMM", "CMP", "IMM", 0x20, {"A": 0x20}),
    ("CMP_ABS", "CMP", "ABS", 0xA110, {"A": 0x20}, {0xA110: 0x10}),
    ("CPX_IMM", "CPX", "IMM", 0x20, {"X": 0x20}),
    ("CPY_IMM", "CPY", "IMM", 0x20, {"Y": 0x20}),
    ("JMP_ABS", "JMP", "ABS", 0x00A0, {}),
    ("JMP_IND", "JMP", "IND", 0xA000, {}, {0xA000: 0x30, 0xA001: 0x00}),
    ("CALL_ABS", "CALL", "ABS", 0x00A0, {}),
    ("RET", "RET", "IMP", None, {}, {0xFFFF: 0x20, 0xFFFE: 0x00}),
    ("PHA", "PHA", "IMP", None, {"A": 0x5A}),
    ("PLA", "PLA", "IMP", None, {}, {0xFFFF: 0x5A}),
    ("PHX", "PHX", "IMP", None, {"X": 0x6B}),
    ("PLX", "PLX", "IMP", None, {}, {0xFFFF: 0x6B}),
    ("PHY", "PHY", "IMP", None, {"Y": 0x7C}),
    ("PLY", "PLY", "IMP", None, {}, {0xFFFF: 0x7C}),
    ("PHF", "PHF", "IMP", None, {"FLAGS": 0x3F}),
    ("PLF", "PLF", "IMP", None, {}, {0xFFFF: 0x25}),
    ("IN", "IN", "IMP", None, {"key": 0x03}),
    ("OUT", "OUT", "ABS", 0x8001, {"A": 0x5D}),
    ("HLT", "HLT", "IMP", None, {}),
    ("NOP", "NOP", "IMP", None, {"A": 0x11}),
]

for name, mnem, mode, arg, init, *rest in SIMPLE:
    mem = rest[0] if rest else {}
    watch = list(mem.keys()) + ["8000", "8001", "A200", "A201", "A210", "FFFF"]
    vinit = dict(init)
    vinit["mem"] = {str(k): v for k, v in mem.items()}
    vec(name, enc(mnem, mode, arg), steps=1, init=vinit, watch=watch)

# Sanity expectations for a handful of canonical cases
by_name = {v["name"]: v for v in VECTORS}
by_name["ADD_IMM"]["expect_final"] = {"A": 0x30, "FLAGS": 0x00}
by_name["SUB_IMM"]["expect_final"] = {"A": 0x10, "FLAGS": 0x04}  # C=1 (no borrow)
by_name["AND_IMM"]["expect_final"] = {"A": 0x00, "FLAGS": 0x01}
by_name["ORA_IMM"]["expect_final"] = {"A": 0xFF, "FLAGS": 0x02}
by_name["EOR_IMM"]["expect_final"] = {"A": 0xFF, "FLAGS": 0x02}
by_name["NOT"]["expect_final"] = {"A": 0xF0, "FLAGS": 0x02}
by_name["TAX"]["expect_final"] = {"A": 0x91, "X": 0x91, "FLAGS": 0x02}
by_name["IN"]["expect_final"] = {"A": 0x03, "FLAGS": 0x00}
by_name["HLT"]["expect_final"] = {"halted": True, "fault": None}

# ---------------------------------------------------------------------------
# 2. Arithmetic / flag boundary cases
# ---------------------------------------------------------------------------
vec("ADD_FF_plus_1_carry_zero_half", enc("ADD", "IMM", 0x01),
    init={"A": 0xFF, "FLAGS": 0}, expect_final={"A": 0x00, "FLAGS": 0x25})  # Z|C|H
vec("ADD_7F_plus_1_overflow", enc("ADD", "IMM", 0x01),
    init={"A": 0x7F, "FLAGS": 0}, expect_final={"A": 0x80, "FLAGS": 0x2A})  # N|V|H
vec("ADD_80_plus_80_carry_overflow", enc("ADD", "IMM", 0x80),
    init={"A": 0x80, "FLAGS": 0}, expect_final={"A": 0x00, "FLAGS": 0x0D})  # Z|C|V
vec("ADD_preserves_B_and_H", enc("ADD", "IMM", 0x00),
    init={"A": 0x01, "FLAGS": 0x3F}, expect_final={"A": 0x01, "FLAGS": 0x00})
vec("ADC_carry_in_1", enc("ADC", "IMM", 0x01),
    init={"A": 0xFE, "FLAGS": 0x04}, expect_final={"A": 0x00, "FLAGS": 0x25})
vec("ADC_carry_in_0", enc("ADC", "IMM", 0x01),
    init={"A": 0xFE, "FLAGS": 0x00}, expect_final={"A": 0xFF, "FLAGS": 0x02})
vec("SUB_0_minus_1_borrow", enc("SUB", "IMM", 0x01),
    init={"A": 0x00, "FLAGS": 0}, expect_final={"A": 0xFF, "FLAGS": 0x32})  # N|B|H
vec("SUB_80_minus_1_overflow", enc("SUB", "IMM", 0x01),
    init={"A": 0x80, "FLAGS": 0}, expect_final={"A": 0x7F, "FLAGS": 0x2C})  # N=0,C|V|B|H
vec("SUB_equal_zero_no_borrow", enc("SUB", "IMM", 0x42),
    init={"A": 0x42, "FLAGS": 0}, expect_final={"A": 0x00, "FLAGS": 0x05})  # Z|C
vec("SBC_borrow_in_1", enc("SBC", "IMM", 0x00),
    init={"A": 0x00, "FLAGS": 0x00}, expect_final={"A": 0xFF, "FLAGS": 0x32})
vec("SBC_no_borrow_in", enc("SBC", "IMM", 0x00),
    init={"A": 0x00, "FLAGS": 0x04}, expect_final={"A": 0x00, "FLAGS": 0x05})
vec("INCA_FF_overflow", enc("INCA"),
    init={"A": 0xFF, "FLAGS": 0}, expect_final={"A": 0x00, "FLAGS": 0x25})
vec("DECA_00_borrow", enc("DECA"),
    init={"A": 0x00, "FLAGS": 0}, expect_final={"A": 0xFF, "FLAGS": 0x32})
vec("INC_mem_FF", enc("INC", "ABS", 0xA100),
    init={"mem": {"A100": 0xFF}}, watch=["A100"],
    expect_final={"A": 0, "FLAGS": 0x25})
vec("DEC_mem_00", enc("DEC", "ABS", 0xA100),
    init={"mem": {"A100": 0x00}}, watch=["A100"],
    expect_final={"A": 0, "FLAGS": 0x32})
vec("INX_wrap", enc("INX"), init={"X": 0xFF}, expect_final={"X": 0x00, "FLAGS": 0x01})
vec("DEX_wrap", enc("DEX"), init={"X": 0x00}, expect_final={"X": 0xFF, "FLAGS": 0x02})
vec("INY_wrap", enc("INY"), init={"Y": 0xFF}, expect_final={"Y": 0x00, "FLAGS": 0x01})
vec("DEY_wrap", enc("DEY"), init={"Y": 0x00}, expect_final={"Y": 0xFF, "FLAGS": 0x02})
vec("CMP_less_sets_borrow_N", enc("CMP", "IMM", 0x80),
    init={"A": 0x7F, "FLAGS": 0}, expect_final={"A": 0x7F, "FLAGS": 0x1A})
vec("CPX_equal", enc("CPX", "IMM", 0x22),
    init={"X": 0x22, "FLAGS": 0}, expect_final={"X": 0x22, "FLAGS": 0x05})
vec("CPY_greater", enc("CPY", "IMM", 0x10),
    init={"Y": 0x20, "FLAGS": 0}, expect_final={"Y": 0x20, "FLAGS": 0x04})
vec("BIT_Z_clear_N_from_operand", enc("BIT", "IMM", 0x80),
    init={"A": 0x01, "FLAGS": 0x1D}, expect_final={"A": 0x01, "FLAGS": 0x1F})

# ---------------------------------------------------------------------------
# 3. Bitwise / shift / rotate boundaries
# ---------------------------------------------------------------------------
vec("SHL_bit7_to_C", enc("SHL"), init={"A": 0x80, "FLAGS": 0x3F},
    expect_final={"A": 0x00, "FLAGS": 0x05})
vec("SHR_bit0_to_C", enc("SHR"), init={"A": 0x01, "FLAGS": 0x3F},
    expect_final={"A": 0x00, "FLAGS": 0x05})
vec("ROL_with_C_in", enc("ROL"), init={"A": 0x80, "FLAGS": 0x04},
    expect_final={"A": 0x01, "FLAGS": 0x04})
vec("ROR_with_C_in", enc("ROR"), init={"A": 0x01, "FLAGS": 0x04},
    expect_final={"A": 0x80, "FLAGS": 0x06})

# ---------------------------------------------------------------------------
# 4. Branches: taken, not taken, positive and negative offsets
# ---------------------------------------------------------------------------
BRANCH_FLAGS = {
    "JZ": 0x01, "JNZ": 0x00, "JC": 0x04, "JNC": 0x00,
    "JB": 0x10, "JNB": 0x00, "JN": 0x02, "JNN": 0x00,
    "JV": 0x08, "JNV": 0x00,
}
for mnem, taken_flags in BRANCH_FLAGS.items():
    # Taken forward: PC after instruction = 2, offset +3 -> PC = 5
    vec(f"{mnem}_taken_forward", enc(mnem, "REL", 3) + [0x91, 0x91, 0x91],
        steps=1, init={"FLAGS": taken_flags}, expect_final={"PC": 0x0005})
    # Taken backward: at PC=0x0008, offset -6 -> PC = 0x0004
    vec(f"{mnem}_taken_backward", [0x91] * 8 + enc(mnem, "REL", -6),
        steps=1, init={"PC": 0x0008, "FLAGS": taken_flags},
        expect_final={"PC": 0x0004})
    # Not taken: flags inverted
    vec(f"{mnem}_not_taken", enc(mnem, "REL", 5),
        steps=1, init={"FLAGS": taken_flags ^ 0x3F}, expect_final={"PC": 0x0002})

vec("branch_negative_offset_backward_loop",
    [0x91, 0x91] + enc("JNZ", "REL", -3) + [0x90],
    steps=2, init={"PC": 0x0002, "FLAGS": 0x02}, expect_final={"PC": 0x0002})

# ---------------------------------------------------------------------------
# 5. Jumps, subroutines, stack and faults
# ---------------------------------------------------------------------------
vec("JMP_indirect_pointer", enc("JMP", "IND", 0xA000),
    init={"mem": {"A000": 0x20, "A001": 0x00}}, expect_final={"PC": 0x0020})
vec("CALL_then_RET", enc("CALL", "ABS", 0x0010) + [0x90] + [0x91] * 12 + enc("LDA", "IMM", 0x77) + enc("RET"),
    steps=3, init={}, expect_final={"PC": 0x0003, "A": 0x77, "SP": 0xFFFF})
vec("nested_CALL_RET",
    enc("CALL", "ABS", 0x0010) + [0x90] + [0x91] * 12 +
    enc("CALL", "ABS", 0x0020) + enc("RET") + [0x91] * 12 +
    enc("LDA", "IMM", 0x33) + enc("RET"),
    steps=5, init={}, expect_final={"PC": 0x0003, "A": 0x33, "SP": 0xFFFF})
vec("PHA_PLA_roundtrip", enc("PHA") + enc("PLA") + enc("HLT"),
    steps=2, init={"A": 0xA5, "FLAGS": 0}, expect_final={"A": 0xA5, "SP": 0xFFFF, "FLAGS": 0x02})
vec("PHF_PLF_mask_upper_bits", enc("PHF") + enc("LDA", "IMM", 0x00) + enc("PLF"),
    steps=3, init={"FLAGS": 0xFF}, expect_final={"FLAGS": 0x3F, "SP": 0xFFFF})
vec("stack_overflow_PHA", enc("PHA"),
    init={"SP": 0xA000, "A": 0x11}, expect_final={"fault": "STACK_OVERFLOW", "halted": True, "SP": 0xA000})
vec("stack_overflow_PHA_last_valid", enc("PHA"),
    init={"SP": 0xA001, "A": 0x11}, watch=["A000"],
    expect_final={"fault": None, "halted": False, "SP": 0xA000})
vec("stack_overflow_CALL", enc("CALL", "ABS", 0x0100),
    init={"SP": 0xA001}, expect_final={"fault": "STACK_OVERFLOW", "halted": True, "SP": 0xA000})
vec("stack_underflow_PLA", enc("PLA"),
    init={"SP": 0xFFFF}, expect_final={"fault": "STACK_UNDERFLOW", "halted": True, "SP": 0xFFFF})
vec("stack_underflow_RET", enc("RET"),
    init={"SP": 0xFFFF}, expect_final={"fault": "STACK_UNDERFLOW", "halted": True, "SP": 0xFFFF})
vec("invalid_opcode", [0xFF], expect_final={"fault": "INVALID_OPCODE:0xFF", "halted": True, "PC": 0})

# ---------------------------------------------------------------------------
# 6. Addressing, memory protection, I/O, frame counter, wrap-around
# ---------------------------------------------------------------------------
vec("ABX_address_wrap_FFFF", enc("LDA", "ABX", 0xFFFF),
    init={"PC": 0x0100, "X": 1, "mem": {"0": 0x5A}}, expect_final={"A": 0x5A}, load_at=0x0100)
vec("ABY_address_wrap_FFFF", enc("LDA", "ABY", 0xFFFF),
    init={"PC": 0x0100, "Y": 2, "mem": {"1": 0x6B}}, expect_final={"A": 0x6B}, load_at=0x0100)
vec("IND_pointer_wrap_FFFF", enc("LDA", "IND", 0xFFFF),
    init={"PC": 0x0100, "mem": {"FFFF": 0x00, "0": 0xA2, "A200": 0x7C}},
    expect_final={"A": 0x7C}, load_at=0x0100)
vec("ROM_write_ignored", enc("LDA", "IMM", 0x55) + enc("STA", "ABS", 0x0000),
    steps=2, watch=["0"], expect_final={"watched": {"0": 0x01}})
vec("VRAM_write_ok", enc("LDA", "IMM", 0x55) + enc("STA", "ABS", 0x8020),
    steps=2, watch=["8020"], expect_final={"watched": {"8020": 0x55}})
vec("unmapped_write_ignored", enc("LDA", "IMM", 0x55) + enc("STA", "ABS", 0x9500),
    steps=2, watch=["9500"], expect_final={"watched": {"9500": 0x00}})
vec("IN_read_once_clears", enc("IN") + enc("IN"),
    steps=2, init={"key": 0x04}, expect_final={"A": 0x00, "FLAGS": 0x01})
vec("OUT_to_VRAM", enc("LDA", "IMM", 0x81) + enc("OUT", "ABS", 0x801F),
    steps=2, watch=["801F"], expect_final={"watched": {"801F": 0x81}})
vec("frame_counter_ticks_at_10000", enc("NOP"), watch=["9001"],
    init={"cycles": 9999, "frame": 0x10}, expect_final={"cycles": 10000, "watched": {"9001": 0x11}})
vec("frame_counter_wraps_FF", enc("NOP"), watch=["9001"],
    init={"cycles": 9999, "frame": 0xFF}, expect_final={"cycles": 10000, "watched": {"9001": 0x00}})
vec("PC_wrap_at_FFFF", enc("NOP"),
    init={"PC": 0xFFFF, "mem": {"FFFF": 0x91}}, expect_final={"PC": 0x0000})
vec("HLT_stays_halted", enc("LDA", "IMM", 0x09) + enc("HLT") + enc("INCA"),
    steps=4, expect_final={"A": 0x09, "halted": True, "PC": 0x0003, "cycles": 3})


def main():
    # Check that every opcode in isa.json is covered by at least one vector.
    covered = set()
    for v in VECTORS:
        prog = v["program"]
        pc = v.get("init", {}).get("PC", 0)
        i = 0
        while i < len(prog):
            op = prog[i]
            info = next((o for o in ISA["opcodes"] if o["op"] == op), None)
            if info is None:
                break
            covered.add(op)
            i += info["len"]
            _ = pc
    missing = [f"0x{o['op']:02X} {o['mnemonic']} {o['mode']}"
               for o in ISA["opcodes"] if o["op"] not in covered]
    if missing:
        raise SystemExit("Uncovered opcodes: " + ", ".join(missing))
    path = ROOT / "tests" / "vectors.json"
    path.write_text(json.dumps({"version": 1, "vectors": VECTORS}, ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8")
    print(f"Generated {path.name}: {len(VECTORS)} vectors covering {len(covered)}/{len(ISA['opcodes'])} opcodes")


if __name__ == "__main__":
    main()
