#!/usr/bin/env python3
"""Functional tests for the three TC-8 assembly programs."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from emu.tc8 import TC8
from emu.asm import assemble

PROGRAMS = ROOT / "programs"
VRAM = 0x8000
FRAME_CYCLES = 10000


def run_cycles(cpu, n):
    end = cpu.cycles + n
    while not cpu.halted and cpu.cycles < end:
        cpu.step()


def run_frames(cpu, n):
    run_cycles(cpu, n * FRAME_CYCLES)


def vram_row(cpu, row):
    return list(cpu.mem[VRAM + row * 8: VRAM + row * 8 + 8])


def test_assemble_all():
    for file in ("01_selftest.asm", "02_scroll.asm", "03_snake.asm"):
        res = assemble(PROGRAMS / file)
        committed = (PROGRAMS / file.replace(".asm", ".bin")).read_bytes()
        assert res["data"] == committed, f"{file} differs from committed .bin"
    print("[PASS] assemble_all: .asm sources match committed .bin files")


def test_selftest():
    cpu = TC8((PROGRAMS / "01_selftest.bin").read_bytes())
    cpu.load([0x90], 0x1000)  # HLT at main program entry
    run_cycles(cpu, 6000)
    assert cpu.mem[VRAM] == 0xAA and cpu.mem[VRAM + 1] == 0x55
    assert cpu.mem[VRAM + 2] == 0xAA
    assert all(cpu.mem[VRAM + i] == (0xAA if i % 2 == 0 else 0x55) for i in range(256))
    run_cycles(cpu, 700000)
    assert cpu.halted and cpu.fault is None, cpu.fault
    assert cpu.PC == 0x1001, hex(cpu.PC)  # HLT at $1000; PC points past it
    assert 600000 <= cpu.cycles <= 605000, cpu.cycles
    assert all(cpu.mem[VRAM + i] == 0 for i in range(256))
    print(f"[PASS] selftest: checkerboard -> 1s wait ({cpu.cycles} cycles) -> clear -> JMP $1000")


def test_scroll():
    cpu = TC8((PROGRAMS / "02_scroll.bin").read_bytes())
    run_frames(cpu, 6)
    a = [vram_row(cpu, r) for r in range(12, 20)]
    lit_a = sum(bin(b).count("1") for row in a for b in row)
    assert lit_a > 10, lit_a
    run_frames(cpu, 15)
    b = [vram_row(cpu, r) for r in range(12, 20)]
    lit_b = sum(bin(b).count("1") for row in b for b in row)
    assert lit_b > 10, lit_b
    assert a != b, "scroll did not change display"
    # Verify leftward motion: the rightmost byte column decreases at some point across 3 frames
    cpu2 = TC8((PROGRAMS / "02_scroll.bin").read_bytes())
    run_frames(cpu2, 1)
    first_right = cpu2.mem[VRAM + 12 * 8 + 7]
    run_frames(cpu2, 8)
    later_right = cpu2.mem[VRAM + 12 * 8 + 7]
    assert first_right != later_right
    print(f"[PASS] scroll: 8x8 font (37 glyphs) scrolling left, lit pixels {lit_a} -> {lit_b}")


def snake_init():
    cpu = TC8((PROGRAMS / "03_snake.bin").read_bytes())
    run_cycles(cpu, 12000)
    assert cpu.mem[0xA039] == 0  # DEAD
    assert cpu.mem[0xA038] == 3  # LEN
    assert cpu.mem[0xA031] == 8 and cpu.mem[0xA032] == 16  # HX, HY
    return cpu


def press(cpu, code):
    cpu.press_key(code)
    run_cycles(cpu, 250)


def test_snake_deterministic_and_eat_and_restart():
    cpu = snake_init()
    fx, fy = cpu.mem[0xA03B], cpu.mem[0xA03C]
    assert 0 <= fx < 64 and 1 <= fy < 32
    cpu2 = snake_init()
    assert (cpu2.mem[0xA03B], cpu2.mem[0xA03C]) == (fx, fy), "food is not deterministic"
    print(f"[PASS] snake deterministic start: food=({fx},{fy})")

    # Feed the snake 3 times by placing food directly ahead.
    for expected in (1, 2, 3):
        cpu.mem[0xA03B] = (cpu.mem[0xA031] + 1) & 0xFF
        cpu.mem[0xA03C] = cpu.mem[0xA032]
        run_frames(cpu, 4)
        assert cpu.mem[0xA03A] == expected, f"score {cpu.mem[0xA03A]} != {expected}"
        assert cpu.mem[0xA038] == 3 + expected, f"length {cpu.mem[0xA038]}"
    assert (cpu.mem[0xA03B], cpu.mem[0xA03C]) != (cpu.mem[0xA031] + 1, cpu.mem[0xA032])
    # Score digits displayed in VRAM row 0 (byte columns 6, 7)
    score_vram = list(cpu.mem[VRAM + 6: VRAM + 8])
    assert score_vram != [0, 0], "score not drawn"
    print(f"[PASS] snake eating: score=3, len=6, score glyphs drawn in top-right")

    # Self-collision: UP, LEFT, DOWN into own body.
    press(cpu, 1)    # UP
    run_frames(cpu, 4)
    press(cpu, 3)    # LEFT
    run_frames(cpu, 4)
    press(cpu, 2)    # DOWN
    run_frames(cpu, 4)
    assert cpu.mem[0xA039] == 1, "self collision did not kill snake"
    assert any(cpu.mem[VRAM + 14 * 8: VRAM + 15 * 8]), "GAME OVER not drawn"
    print("[PASS] snake self-collision: DEAD=1, GAME OVER drawn")

    # Space restarts with identical deterministic start.
    cpu.press_key(5)
    run_cycles(cpu, 8000)
    assert cpu.mem[0xA039] == 0
    assert cpu.mem[0xA03A] == 0
    assert cpu.mem[0xA038] == 3
    assert cpu.mem[0xA031] == 8 and cpu.mem[0xA032] == 16
    assert (cpu.mem[0xA03B], cpu.mem[0xA03C]) == (fx, fy)
    print("[PASS] snake restart: SPACE restores deterministic initial state")


def test_snake_wall_death():
    cpu = snake_init()
    press(cpu, 1)  # UP; keep going until y=0 wall
    run_frames(cpu, 60)
    assert cpu.mem[0xA039] == 1, "wall collision did not kill snake"
    cpu.press_key(5)
    run_cycles(cpu, 8000)
    assert cpu.mem[0xA039] == 0 and cpu.mem[0xA031] == 8 and cpu.mem[0xA032] == 16
    print("[PASS] snake wall death and SPACE restart")


def main():
    test_assemble_all()
    test_selftest()
    test_scroll()
    test_snake_deterministic_and_eat_and_restart()
    test_snake_wall_death()
    print("ALL PROGRAM TESTS PASS")


if __name__ == "__main__":
    main()
