; 01_selftest.asm - 开机自检
; 1) 显存 0x8000-0x80FF 填棋盘格 (0xAA / 0x55)
; 2) 等待 1 秒 (60 帧 * 10000 周期 = 600000 周期 = 1.000 s @ 600 kHz)
; 3) 清屏
; 4) 跳转到主程序入口 0x1000 (网页与测试工具会将贪吃蛇镜像加载在 0x1000)

.equ FRAME_START, $A050
.equ MAIN_ENTRY,  $1000

start:
        LDX #$00
fill_loop:
        TXA
        AND #$01
        JZ  fill_even
        LDA #$55
        JMP fill_store
fill_even:
        LDA #$AA
fill_store:
        STA $8000,X
        INX
        JNZ fill_loop

        ; 等待 60 帧
        LDA $9001
        STA FRAME_START
wait_frame:
        LDA $9001
        SUB FRAME_START
        CMP #$3C
        JNZ wait_frame

        ; 清屏 (256 字节显存)
        LDX #$00
        LDA #$00
clear_loop:
        STA $8000,X
        INX
        JNZ clear_loop

        JMP MAIN_ENTRY
