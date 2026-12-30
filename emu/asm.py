#!/usr/bin/env python3
"""Two-pass assembler for TC-8. Uses only the Python standard library."""
import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ISA = json.loads((ROOT / "isa.json").read_text(encoding="utf-8"))
BY_KEY = {(o["mnemonic"], o["mode"]): o for o in ISA["opcodes"]}
BY_MNEM = {}
for _o in ISA["opcodes"]:
    BY_MNEM.setdefault(_o["mnemonic"], []).append(_o)

LABEL_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*:")
ALLOWED_BINOP = (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv,
                 ast.BitAnd, ast.BitOr, ast.BitXor, ast.LShift, ast.RShift)
ALLOWED_UNARY = (ast.UAdd, ast.USub, ast.Invert)


class AsmError(Exception):
    def __init__(self, message, file=None, line=None):
        self.file = file
        self.line = line
        where = f"{file}:{line}: " if file and line else ""
        super().__init__(f"{where}{message}")


def parse_operand(text):
    """Return (syntax_kind, expr_str). syntax_kind in IMM/IND/ABX/ABY/PLAIN/IMP."""
    t = text.strip()
    if not t:
        return "IMP", ""
    if t.startswith("#"):
        return "IMM", t[1:].strip()
    if t.startswith("[") and t.endswith("]"):
        return "IND", t[1:-1].strip()
    m = re.match(r"^(.*?)\s*,\s*([xXyY])\s*$", t)
    if m:
        return ("ABX" if m.group(2).lower() == "x" else "ABY"), m.group(1).strip()
    return "PLAIN", t


def normalize_expr(expr):
    # $FF -> 0xFF, %1010 -> 0b1010, 'A' -> 65
    def repl_char(m):
        s = m.group(1)
        if len(s) != 1:
            raise ValueError("char literal must be one character")
        return str(ord(s))

    expr = re.sub(r"'([^'\\])'", repl_char, expr)
    expr = re.sub(r"(?<![\w])\$([0-9A-Fa-f]+)", r"0x\1", expr)
    expr = re.sub(r"(?<![\w])%([01_]+)", lambda m: "0b" + m.group(1).replace("_", ""), expr)
    return expr


def eval_expr(expr, symbols, file=None, line=None):
    try:
        tree = ast.parse(normalize_expr(expr), mode="eval")
    except (SyntaxError, ValueError) as exc:
        raise AsmError(f"bad expression '{expr}': {exc}", file, line)
    # Underscore separators in numeric literals are valid in Python; nothing else needed.
    def visit(node):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.Name):
            if node.id in symbols:
                return symbols[node.id]
            raise AsmError(f"undefined symbol '{node.id}' in '{expr}'", file, line)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ALLOWED_BINOP):
            lhs, rhs = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add):
                return lhs + rhs
            if isinstance(node.op, ast.Sub):
                return lhs - rhs
            if isinstance(node.op, ast.Mult):
                return lhs * rhs
            if isinstance(node.op, ast.FloorDiv):
                return lhs // rhs
            if isinstance(node.op, ast.BitAnd):
                return lhs & rhs
            if isinstance(node.op, ast.BitOr):
                return lhs | rhs
            if isinstance(node.op, ast.BitXor):
                return lhs ^ rhs
            if isinstance(node.op, ast.LShift):
                return lhs << rhs
            if isinstance(node.op, ast.RShift):
                return lhs >> rhs
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ALLOWED_UNARY):
            v = visit(node.operand)
            if isinstance(node.op, ast.UAdd):
                return +v
            if isinstance(node.op, ast.USub):
                return -v
            if isinstance(node.op, ast.Invert):
                return ~v
        raise AsmError(f"unsupported expression element in '{expr}'", file, line)
    return visit(tree)


def parse_ascii(text):
    inner = text[1:-1]
    out = bytearray()
    i = 0
    while i < len(inner):
        ch = inner[i]
        if ch == "\\" and i + 1 < len(inner):
            i += 1
            esc = inner[i]
            out.append({"n": 10, "r": 13, "t": 9, "0": 0, "\\": 92, '"': 34, "'": 39}.get(esc, ord(esc)))
        else:
            out.append(ord(ch))
        i += 1
    return bytes(out)


def split_args(text):
    parts, cur, in_str, esc = [], [], False, False
    for ch in text:
        if in_str:
            cur.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
            cur.append(ch)
        elif ch == ",":
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


def resolve_mode(mnem, kind):
    candidates = BY_MNEM.get(mnem.upper())
    if not candidates:
        raise AsmError(f"unknown mnemonic '{mnem}'")
    for c in candidates:
        if kind == "PLAIN" and c["mode"] in ("ABS", "REL"):
            return c["mode"]
        if c["mode"] == kind:
            return c["mode"]
    wanted = "ABS or REL" if kind == "PLAIN" else kind
    raise AsmError(f"no form of '{mnem}' accepts operand kind {wanted}")


class Assembler:
    def __init__(self):
        self.symbols = {}
        self.items = []  # (file, line_no, addr, kind, payload)
        self.origin = 0

    def _read_with_includes(self, path, stack=()):
        path = Path(path).resolve()
        if path in stack:
            raise AsmError(f"recursive .include of {path.name}", str(path))
        lines = []
        for no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            code = raw.split(";", 1)[0].strip()
            if not code:
                continue
            m = re.match(r'^\.include\s+"([^"]+)"\s*$', code, re.I)
            if m:
                inc = (path.parent / m.group(1)).resolve()
                if not inc.exists():
                    raise AsmError(f"include file not found: {m.group(1)}", str(path), no)
                lines.extend(self._read_with_includes(inc, stack + (path,)))
            else:
                lines.append((str(path.name), no, code))
        return lines

    def _parse(self, entry_path):
        lines = self._read_with_includes(entry_path)
        addr = 0x0000
        for file, line_no, code in lines:
            while True:
                m = LABEL_RE.match(code)
                if not m:
                    break
                name = m.group(1)
                if name in self.symbols:
                    raise AsmError(f"duplicate label '{name}'", file, line_no)
                self.symbols[name] = addr
                code = code[m.end():].strip()
                if not code:
                    break
            if not code:
                continue
            parts = code.split(None, 1)
            head = parts[0].lower()
            rest = parts[1].strip() if len(parts) > 1 else ""
            if head == ".org":
                addr = eval_expr(rest, self.symbols, file, line_no) & 0xFFFF
                self.origin = min(self.origin, addr) if self.items else addr
            elif head == ".equ":
                args = split_args(rest)
                if len(args) != 2:
                    raise AsmError(".equ requires NAME, value", file, line_no)
                name = args[0]
                if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", name):
                    raise AsmError(f"invalid symbol '{name}'", file, line_no)
                if name in self.symbols:
                    raise AsmError(f"duplicate symbol '{name}'", file, line_no)
                self.symbols[name] = eval_expr(args[1], self.symbols, file, line_no)
            elif head == ".byte":
                vals = split_args(rest)
                data = bytes(eval_expr(v, self.symbols, file, line_no) & 0xFF for v in vals)
                self.items.append((file, line_no, addr, "data", data))
                addr = (addr + len(data)) & 0xFFFF
            elif head == ".word":
                vals = split_args(rest)
                data = bytearray()
                for v in vals:
                    n = eval_expr(v, self.symbols, file, line_no) & 0xFFFF
                    data += bytes((n & 0xFF, n >> 8))
                self.items.append((file, line_no, addr, "data", bytes(data)))
                addr = (addr + len(data)) & 0xFFFF
            elif head in (".ascii", ".asciiz"):
                if not (rest.startswith('"') and rest.endswith('"')):
                    raise AsmError(f"{head} requires a quoted string", file, line_no)
                data = parse_ascii(rest)
                if head == ".asciiz":
                    data += b"\x00"
                self.items.append((file, line_no, addr, "data", data))
                addr = (addr + len(data)) & 0xFFFF
            elif head in (".fill", ".res"):
                args = split_args(rest)
                if not (1 <= len(args) <= 2):
                    raise AsmError(f"{head} requires count[, value]", file, line_no)
                count = eval_expr(args[0], self.symbols, file, line_no)
                fill = eval_expr(args[1], self.symbols, file, line_no) & 0xFF if len(args) == 2 else 0
                if count < 0:
                    raise AsmError("negative count", file, line_no)
                self.items.append((file, line_no, addr, "data", bytes([fill]) * count))
                addr = (addr + count) & 0xFFFF
            else:
                mnem = head.upper()
                kind, expr = parse_operand(rest)
                mode = resolve_mode(mnem, kind)
                info = BY_KEY[(mnem, mode)]
                self.items.append((file, line_no, addr, "insn", (mnem, mode, expr, info)))
                addr = (addr + info["len"]) & 0xFFFF

    def _emit(self):
        sparse = {}
        for file, line_no, addr, kind, payload in self.items:
            if kind == "data":
                data = payload
            else:
                mnem, mode, expr, info = payload
                data = bytearray([info["op"]])
                if mode == "IMP":
                    pass
                elif mode == "IMM":
                    v = eval_expr(expr, self.symbols, file, line_no)
                    if not (-128 <= v <= 255):
                        raise AsmError(f"immediate out of 8-bit range: {v}", file, line_no)
                    data.append(v & 0xFF)
                elif mode == "REL":
                    target = eval_expr(expr, self.symbols, file, line_no)
                    off = target - (addr + 2)
                    if not (-128 <= off <= 127):
                        raise AsmError(f"branch target out of range: offset {off}", file, line_no)
                    data.append(off & 0xFF)
                else:
                    v = eval_expr(expr, self.symbols, file, line_no)
                    if not (0 <= v <= 0xFFFF):
                        raise AsmError(f"address out of 16-bit range: {v}", file, line_no)
                    data += bytes((v & 0xFF, v >> 8))
            for i, b in enumerate(data):
                sparse[(addr + i) & 0xFFFF] = b
        if not sparse:
            self.origin = 0
            return b"", -1
        lo, hi = min(sparse), max(sparse)
        if hi - lo >= 65536:
            raise AsmError("image exceeds 64KB address space")
        self.origin = lo
        out = bytes(sparse.get(a, 0) for a in range(lo, hi + 1))
        return out, hi


def assemble(entry_path):
    a = Assembler()
    a._parse(entry_path)
    data, hi = a._emit()
    return {
        "origin": a.origin,
        "end": hi,
        "data": data,
        "symbols": a.symbols,
        "size": len(data),
    }


def main():
    import argparse
    p = argparse.ArgumentParser(description="Assemble a TC-8 .asm file to raw .bin")
    p.add_argument("source")
    p.add_argument("-o", "--output")
    p.add_argument("--symbols", action="store_true")
    args = p.parse_args()
    res = assemble(args.source)
    out = Path(args.output) if args.output else Path(args.source).with_suffix(".bin")
    out.write_bytes(res["data"])
    print(f"{out.name}: origin=0x{res['origin']:04X} size={res['size']} bytes")
    if args.symbols:
        for name, val in sorted(res["symbols"].items(), key=lambda kv: kv[1]):
            print(f"  {name:24s} = 0x{val:04X}")


if __name__ == "__main__":
    main()
