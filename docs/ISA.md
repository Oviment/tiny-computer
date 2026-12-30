# TC-8 指令集手册（ISA）

TC-8 是一套为本仓库从零定义的 8 位累加器指令集，未复用任何现成 CPU 或开源 ISA。
本文由 `tools/gen_isa.py` 与 `isa.json` 共同生成，机器可读定义以 `isa.json` 为准。

## 1. 寄存器与机器模型

| 寄存器 | 位宽 | 初值 | 说明 |
|---|---|---|---|
| A | 8 | 0x00 | 累加器，算术与位运算的核心寄存器 |
| X | 8 | 0x00 | 变址寄存器 X，用于 `ABX` 与 `IND` 变址 |
| Y | 8 | 0x00 | 变址寄存器 Y，用于 `ABY` |
| PC | 16 | 0x0000 | 程序计数器，取指后自动指向下一字节 |
| SP | 16 | 0xFFFF | 栈指针，向低地址增长，栈区为 0xA000–0xFFFF |
| FLAGS | 8 | 0x00 | 标志寄存器，仅低 6 位有效 |

内存为 64KB（0x0000–0xFFFF），16 位地址总线，小端序存放 16 位立即数与指针。
CPU 时钟定义为 600000 Hz，每 10000 周期为一个帧周期（60 帧/秒）。
地址计算中 16 位加法均按 0xFFFF 回绕；8 位运算均按 0xFF 回绕。

## 2. 标志寄存器

| 位 | 助记 | 名称 | 置位规则 |
|---|---|---|---|
| 0 | Z | 零标志 | 8 位运算结果为 0 |
| 1 | N | 符号标志 | 8 位运算结果 bit7 为 1 |
| 2 | C | 进位 / 非借位 | 加法：最高位产生进位；减法：未发生借位时置 1 |
| 3 | V | 有符号溢出 | 有符号运算结果超出 −128…127 |
| 4 | B | 借位 | 减法：被减数小于减数时置 1；加法恒清 0 |
| 5 | H | 半进位 / 半借位 | 加法：低 4 位进位；减法：低 4 位借位 |
| 6–7 | — | 未使用 | 恒为 0，`PLF` 会屏蔽高 2 位 |

精确标志公式（Python 与 JavaScript 两份模拟器必须逐位一致）：

```text
加法类 ADD / ADC / INCA / INC：
  total = a + b + cin                     # cin 为 0 或 FLAGS.C
  r     = total & 0xFF
  Z = (r == 0);  N = (r & 0x80) != 0
  C = total > 0xFF;  B = 0
  H = ((a & 0x0F) + (b & 0x0F) + cin) > 0x0F
  V = ((~(a ^ b)) & (a ^ r) & 0x80) != 0

减法类 SUB / SBC / CMP / CPX / CPY / DECA / DEC：
  bin   = 1 - FLAGS.C                    # SUB/CMP/CPX/CPY/DECA/DEC 的 bin 为 0
  b_eff = (b + bin) & 0xFF
  total = a - b - bin
  r     = total & 0xFF
  Z = (r == 0);  N = (r & 0x80) != 0
  B = total < 0;  C = 1 - B
  H = (a & 0x0F) < ((b & 0x0F) + bin)
  V = ((a ^ b_eff) & (a ^ r) & 0x80) != 0
```

`LDA/LDX/LDY/TAX/TAY/TXA/TYA/PLA/PLX/PLY/IN` 仅更新 Z、N，其余标志不变。
`AND/ORA/EOR/NOT/BIT` 仅更新 Z、N，其余标志不变；`BIT` 的 N 取自立即数 bit7。
`SHL/SHR/ROL/ROR` 更新 Z、N、C，并清 0 B、V、H。
`STA/STX/STY/OUT/JMP/CALL/RET/PHA/PHX/PHY/PHF/NOP/HLT` 不改变任何标志；`PLF` 从栈恢复全部 6 个标志位。

## 3. 寻址模式

| 模式 | 语法 | 说明 |
|---|---|---|
| IMP | `（无操作数）` | 隐含操作数 |
| IMM | `#imm8` | 立即数 |
| ABS | `addr16` | 绝对寻址 |
| ABX | `addr16,X` | 绝对变址 X |
| ABY | `addr16,Y` | 绝对变址 Y |
| IND | `[addr16]` | 内存间接寻址（addr16 处存放 2 字节小端目标地址） |
| REL | `rel8（有符号，目标 = PC + 2 + rel）` | 相对寻址 |

## 4. 完整指令表（共 77 条）

操作数字节按小端序编码：`ABS/ABX/ABY/IND` 先低字节后高字节；`REL` 为 1 字节有符号补码偏移。

| 操作码 | 助记符 | 操作数 | 字节长度 | 周期数 | 影响标志 | 分组 | 语义 |
|---|---|---|---|---|---|---|---|
| 0x01 | LDA | #imm8 | 2 | 2 | ZN | 数据传送 | A <- imm8 |
| 0x02 | LDA | addr16 | 3 | 3 | ZN | 数据传送 | A <- mem[addr16] |
| 0x03 | LDA | addr16,X | 3 | 4 | ZN | 数据传送 | A <- mem[(addr16 + X) & 0xFFFF] |
| 0x04 | LDA | addr16,Y | 3 | 4 | ZN | 数据传送 | A <- mem[(addr16 + Y) & 0xFFFF] |
| 0x05 | LDA | [addr16] | 3 | 5 | ZN | 数据传送 | ptr = mem16[addr16]; A <- mem[ptr] |
| 0x06 | LDX | #imm8 | 2 | 2 | ZN | 数据传送 | X <- imm8 |
| 0x07 | LDX | addr16 | 3 | 3 | ZN | 数据传送 | X <- mem[addr16] |
| 0x08 | LDY | #imm8 | 2 | 2 | ZN | 数据传送 | Y <- imm8 |
| 0x09 | LDY | addr16 | 3 | 3 | ZN | 数据传送 | Y <- mem[addr16] |
| 0x0A | STA | addr16 | 3 | 3 | 无 | 数据传送 | mem[addr16] <- A |
| 0x0B | STA | addr16,X | 3 | 4 | 无 | 数据传送 | mem[(addr16 + X) & 0xFFFF] <- A |
| 0x0C | STA | addr16,Y | 3 | 4 | 无 | 数据传送 | mem[(addr16 + Y) & 0xFFFF] <- A |
| 0x0D | STA | [addr16] | 3 | 5 | 无 | 数据传送 | ptr = mem16[addr16]; mem[ptr] <- A |
| 0x0E | STX | addr16 | 3 | 3 | 无 | 数据传送 | mem[addr16] <- X |
| 0x0F | STY | addr16 | 3 | 3 | 无 | 数据传送 | mem[addr16] <- Y |
| 0x10 | TAX | — | 1 | 2 | ZN | 数据传送 | X <- A |
| 0x11 | TAY | — | 1 | 2 | ZN | 数据传送 | Y <- A |
| 0x12 | TXA | — | 1 | 2 | ZN | 数据传送 | A <- X |
| 0x13 | TYA | — | 1 | 2 | ZN | 数据传送 | A <- Y |
| 0x20 | ADD | #imm8 | 2 | 2 | ZNCVBH | 算术运算 | A <- A + imm8 (忽略进位输入) |
| 0x21 | ADD | addr16 | 3 | 3 | ZNCVBH | 算术运算 | A <- A + mem[addr16] (忽略进位输入) |
| 0x22 | ADC | #imm8 | 2 | 2 | ZNCVBH | 算术运算 | A <- A + imm8 + C |
| 0x23 | ADC | addr16 | 3 | 3 | ZNCVBH | 算术运算 | A <- A + mem[addr16] + C |
| 0x24 | SUB | #imm8 | 2 | 2 | ZNCVBH | 算术运算 | A <- A - imm8 (忽略借位输入) |
| 0x25 | SUB | addr16 | 3 | 3 | ZNCVBH | 算术运算 | A <- A - mem[addr16] (忽略借位输入) |
| 0x26 | SBC | #imm8 | 2 | 2 | ZNCVBH | 算术运算 | A <- A - imm8 - (1 - C) |
| 0x27 | SBC | addr16 | 3 | 3 | ZNCVBH | 算术运算 | A <- A - mem[addr16] - (1 - C) |
| 0x28 | INCA | — | 1 | 2 | ZNCVBH | 算术运算 | A <- A + 1 |
| 0x29 | DECA | — | 1 | 2 | ZNCVBH | 算术运算 | A <- A - 1 |
| 0x2A | INX | — | 1 | 2 | ZN | 算术运算 | X <- (X + 1) & 0xFF |
| 0x2B | DEX | — | 1 | 2 | ZN | 算术运算 | X <- (X - 1) & 0xFF |
| 0x2C | INY | — | 1 | 2 | ZN | 算术运算 | Y <- (Y + 1) & 0xFF |
| 0x2D | DEY | — | 1 | 2 | ZN | 算术运算 | Y <- (Y - 1) & 0xFF |
| 0x2E | INC | addr16 | 3 | 4 | ZNCVBH | 算术运算 | mem[addr16] <- mem[addr16] + 1 |
| 0x2F | DEC | addr16 | 3 | 4 | ZNCVBH | 算术运算 | mem[addr16] <- mem[addr16] - 1 |
| 0x30 | AND | #imm8 | 2 | 2 | ZN | 位运算 | A <- A & imm8 |
| 0x31 | AND | addr16 | 3 | 3 | ZN | 位运算 | A <- A & mem[addr16] |
| 0x32 | ORA | #imm8 | 2 | 2 | ZN | 位运算 | A <- A \| imm8 |
| 0x33 | ORA | addr16 | 3 | 3 | ZN | 位运算 | A <- A \| mem[addr16] |
| 0x34 | EOR | #imm8 | 2 | 2 | ZN | 位运算 | A <- A ^ imm8 |
| 0x35 | EOR | addr16 | 3 | 3 | ZN | 位运算 | A <- A ^ mem[addr16] |
| 0x36 | SHL | — | 1 | 2 | ZNC | 位运算 | C <- bit7(A); A <- (A << 1) & 0xFF |
| 0x37 | SHR | — | 1 | 2 | ZNC | 位运算 | C <- bit0(A); A <- A >> 1 |
| 0x38 | ROL | — | 1 | 2 | ZNC | 位运算 | 新 C <- bit7(A); A <- ((A << 1) \| 旧 C) & 0xFF |
| 0x39 | ROR | — | 1 | 2 | ZNC | 位运算 | 新 C <- bit0(A); A <- (A >> 1) \| (旧 C << 7) |
| 0x3A | NOT | — | 1 | 2 | ZN | 位运算 | A <- ~A & 0xFF |
| 0x3B | BIT | #imm8 | 2 | 2 | ZN | 位运算 | Z <- ((A & imm8) == 0); N <- bit7(imm8) |
| 0x40 | CMP | #imm8 | 2 | 2 | ZNCVBH | 比较与跳转 | 按 A - imm8 设标志，不改 A |
| 0x41 | CMP | addr16 | 3 | 3 | ZNCVBH | 比较与跳转 | 按 A - mem[addr16] 设标志，不改 A |
| 0x42 | CPX | #imm8 | 2 | 2 | ZNCVBH | 比较与跳转 | 按 X - imm8 设标志，不改 X |
| 0x43 | CPY | #imm8 | 2 | 2 | ZNCVBH | 比较与跳转 | 按 Y - imm8 设标志，不改 Y |
| 0x44 | JZ | rel8（有符号，目标 = PC + 2 + rel） | 2 | 2 | 无 | 比较与跳转 | Z=1 时 PC <- PC + rel |
| 0x45 | JNZ | rel8（有符号，目标 = PC + 2 + rel） | 2 | 2 | 无 | 比较与跳转 | Z=0 时 PC <- PC + rel |
| 0x46 | JC | rel8（有符号，目标 = PC + 2 + rel） | 2 | 2 | 无 | 比较与跳转 | C=1 时 PC <- PC + rel |
| 0x47 | JNC | rel8（有符号，目标 = PC + 2 + rel） | 2 | 2 | 无 | 比较与跳转 | C=0 时 PC <- PC + rel |
| 0x48 | JB | rel8（有符号，目标 = PC + 2 + rel） | 2 | 2 | 无 | 比较与跳转 | B=1 时 PC <- PC + rel |
| 0x49 | JNB | rel8（有符号，目标 = PC + 2 + rel） | 2 | 2 | 无 | 比较与跳转 | B=0 时 PC <- PC + rel |
| 0x4A | JN | rel8（有符号，目标 = PC + 2 + rel） | 2 | 2 | 无 | 比较与跳转 | N=1 时 PC <- PC + rel |
| 0x4B | JNN | rel8（有符号，目标 = PC + 2 + rel） | 2 | 2 | 无 | 比较与跳转 | N=0 时 PC <- PC + rel |
| 0x4C | JV | rel8（有符号，目标 = PC + 2 + rel） | 2 | 2 | 无 | 比较与跳转 | V=1 时 PC <- PC + rel |
| 0x4D | JNV | rel8（有符号，目标 = PC + 2 + rel） | 2 | 2 | 无 | 比较与跳转 | V=0 时 PC <- PC + rel |
| 0x50 | JMP | addr16 | 3 | 3 | 无 | 跳转与子程序 | PC <- addr16 |
| 0x51 | JMP | [addr16] | 3 | 5 | 无 | 跳转与子程序 | PC <- mem16[addr16] |
| 0x60 | CALL | addr16 | 3 | 5 | 无 | 跳转与子程序 | push16(PC + 3); PC <- addr16 |
| 0x61 | RET | — | 1 | 5 | 无 | 跳转与子程序 | PC <- pop16() |
| 0x70 | PHA | — | 1 | 3 | 无 | 栈操作 | push(A) |
| 0x71 | PLA | — | 1 | 4 | ZN | 栈操作 | A <- pop() |
| 0x72 | PHX | — | 1 | 3 | 无 | 栈操作 | push(X) |
| 0x73 | PLX | — | 1 | 4 | ZN | 栈操作 | X <- pop() |
| 0x74 | PHY | — | 1 | 3 | 无 | 栈操作 | push(Y) |
| 0x75 | PLY | — | 1 | 4 | ZN | 栈操作 | Y <- pop() |
| 0x76 | PHF | — | 1 | 3 | 无 | 栈操作 | push(FLAGS & 0x3F) |
| 0x77 | PLF | — | 1 | 4 | ZNCVBH | 栈操作 | FLAGS <- pop() & 0x3F |
| 0x80 | IN | — | 1 | 3 | ZN | 输入输出与停机 | A <- mem[0x9000]；读后清零 |
| 0x81 | OUT | addr16 | 3 | 3 | 无 | 输入输出与停机 | mem[addr16] <- A（内存映射输出端口，含显存） |
| 0x90 | HLT | — | 1 | 1 | 无 | 输入输出与停机 | 停机 |
| 0x91 | NOP | — | 1 | 1 | 无 | 输入输出与停机 | 空操作 |

## 5. 栈、内存保护与异常

- `PUSH(v)`：若 `SP <= 0xA000` 则触发 `STACK_OVERFLOW` 停机故障；否则 `SP -= 1; mem[SP] = v`。
- `POP()`：若 `SP >= 0xFFFF` 则触发 `STACK_UNDERFLOW` 停机故障；否则 `v = mem[SP]; SP += 1`。
- `push16(addr)` 先压高字节再压低字节；`pop16()` 先弹低字节再弹高字节，因此 `CALL`/`RET` 成对还原 PC。
- `CALL` 压入的是取指完成后的 PC（即下一条指令地址）。
- CPU 写入 0x0000–0x7FFF（ROM）、0x9000–0x9001（只读寄存器）与 0x9002–0x9FFF（未映射）时被忽略；
  仅 0x8000–0x8FFF 与 0xA000–0xFFFF 可写。加载程序镜像或测试初始内存时不受此限制。
- 遇到未知操作码触发 `INVALID_OPCODE:0xXX` 停机故障。
- 故障发生时 PC 保持指向故障指令首字节，周期数不增加，CPU 置为停机状态。
- 0x9001 帧计数器在 CPU 累计周期跨越每个 10000 周期边界时自增 1（8 位回绕）。
  该设计把“帧周期”明确定义为 10000 CPU 周期，使 60fps 下恰好每帧自增一次。

## 6. 指令编码与汇编语法

```asm
  LDA #$0A        ; 立即数 10 -> A
  STA $A100       ; A -> RAM
  LDX #$07
  STA $8000,X     ; A -> 显存第 0 行第 X 字节
  LDA [$A000]     ; $A000 处存放的 16 位地址所指字节 -> A
  CMP #$05
  JZ  done        ; 相对跳转到标号
  CALL delay      ; 调用子程序
done:
  HLT
```

