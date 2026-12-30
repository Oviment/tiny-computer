# tiny-computer（TC-8 自造 8 位计算机）

一台从零定义的 8 位累加器计算机：自定指令集、自写汇编器、两份行为一致的模拟器、三个汇编程序，以及可直接上手操作的 GitHub Pages 网页。

**在线试玩：** https://oviment.github.io/tiny-computer/

打开网页默认加载贪吃蛇：`↑↓←→` 转向，撞墙或撞自己判负，`空格` 重开。页面还提供「开机自检」「滚动文字」切换与完整调试面板。

## 架构示意图

```mermaid
flowchart LR
  subgraph Web["单文件网页 index.html（原生 Canvas + 内联 JS）"]
    KB["键盘事件<br/>方向键/空格 -> 0x01..0x05"] --> KEY["0x9000 键盘寄存器"]
    JS["JavaScript 模拟器<br/>emu/tc8.js"] --> VRAM["0x8000-0x8FFF 显存<br/>64x32 单色"]
    VRAM --> CANVAS["Canvas 像素化渲染<br/>整数倍放大"]
    JS --> DBG["调试面板<br/>PC/A/X/Y/SP/FLAGS/轨迹"]
  end
  subgraph Core["共享硬件规格 isa.json / docs/ISA.md"]
    CPU["TC-8 CPU<br/>A/X/Y/PC/SP/FLAGS<br/>77 条指令 · 600 kHz"]
    MEM["64KB 地址空间<br/>ROM 32KB · 显存 4KB<br/>IO 2B · RAM 24KB"]
    CPU <--> MEM
  end
  ASM["汇编器 emu/asm.py<br/>两遍扫描"] --> BIN["programs/*.bin"]
  BIN --> PY["Python 模拟器<br/>emu/tc8.py"]
  BIN --> JS
  PY <--> VEC["tests/vectors.json<br/>148 向量逐周期比对"]
  JS <--> VEC
```

## 核心参数

| 项目 | 规格 |
|---|---|
| 架构 | 8 位累加器（A），辅助变址寄存器 X/Y；16 位地址总线，64KB 内存 |
| 指令集 | 自定 TC-8，**77 条**指令，7 种寻址模式 |
| 时钟 | 600000 Hz；每 10000 周期为 1 帧（60 fps） |
| 显存 | `0x8000–0x8FFF`，64×32 单色，每字节 8 个横向像素 |
| 键盘 | `0x9000` 读一次清一次；`0x01–0x04` 方向，`0x05` 空格 |
| 帧计数器 | `0x9001` 每帧周期自增 1，8 位回绕 |
| RAM 与栈 | `0xA000–0xFFFF`，SP 从 `0xFFFF` 向下增长 |

详细定义见 [docs/ISA.md](docs/ISA.md) 与 [docs/内存映射.md](docs/内存映射.md)。

## 目录结构

```text
index.html                  单文件网页（内联 CSS/JS/ISA/程序镜像，无外链）
isa.json                    机器可读指令表（唯一事实来源）
docs/ISA.md                 完整指令集手册
docs/内存映射.md            固定内存映射
docs/如何写新程序.md        从零写 hello world 的完整步骤
docs/问题记录.md            跳过、降级与设计取舍记录
09_完成汇报.md              验收数据与未完成项
emu/tc8.py                  Python 参考模拟器
emu/tc8.js                  JavaScript 网页模拟器
emu/asm.py                  两遍汇编器
programs/01_selftest.*      开机自检（棋盘格 -> 1 秒 -> 清屏 -> 跳主程序）
programs/02_scroll.*        滚动文字（37 字形 8×8 点阵字库）
programs/03_snake.*         贪吃蛇（方向键、吃食物、撞死、分数、空格重开）
programs/common.inc         共享 RAM 变量与像素/字形子程序
programs/font8x8.inc        8×8 点阵字库
tests/vectors.json          148 个共享测试向量，覆盖 77/77 指令
tests/test_consistency.py   Python/JS 逐周期寄存器与内存快照比对
tests/test_programs.py      三个汇编程序功能测试
tests/test_program_parity.py 完整程序级双模拟器一致性测试
tests/bench_js.js           JS 每帧 10000 周期性能测试
tools/                      生成器与前端构建脚本
.github/workflows/ci.yml    CI 测试与 Pages 自动部署
```

## 本地运行

```bash
python tools/gen_isa.py
python tools/gen_font.py
python tools/gen_vectors.py
python tools/build_frontend.py
python tests/test_consistency.py
python tests/test_programs.py
python tests/test_program_parity.py
node tests/bench_js.js
python tools/check_generated.py
```

打开 `index.html` 即可离线运行，无需服务器或任何第三方库。

## 在线地址与 CI

- 线上页面：https://oviment.github.io/tiny-computer/
- 推送到 `main` 后，`.github/workflows/ci.yml` 自动运行全部测试并部署 Pages。
