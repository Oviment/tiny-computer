; 02_scroll.asm - 滚动文字
; 内置 8x8 点阵字库 (26 大写字母 + 10 数字 + 空格 = 37 字形)
; 从右往左滚动一行文字，显示区为第 12-19 行 (8 像素高)。
; 每个帧周期 (10000 周期 = 1/60 秒) 左移 1 像素。

        JMP start       ; 复位向量 $0000
        .org $0200

.include "font8x8.inc"
.include "common.inc"

MESSAGE:
  .byte 29,12,8,36,8,11,18,29,36,12,24,22,25,30,29,14,27
  .byte 36,2,0,2,6,36,36,36
  .byte 17,14,21,21,24,36,15,27,24,22,36,29,12,8,36,36,36
  .byte $FF

start:
  LDA #$00
  STA COL
  LDA #(MESSAGE & $FF)
  STA TEXT_PTR
  LDA #(MESSAGE >> 8)
  STA TEXT_PTR+1
  LDA #$00
  STA LAST_FRAME

main:
  LDA $9001
  STA LAST_FRAME
frame_wait:
  LDA $9001
  CMP LAST_FRAME
  JZ frame_wait
  CALL build_column
  CALL shift_screen
  CALL advance_column
  JMP main

; --- 计算下一个要推入右侧的新列：TEMP_COL bit(7-row) = 屏幕第 12+row 行像素 ---
build_column:
  LDA [TEXT_PTR]
  CMP #$FF
  JNZ bc_have_char
  LDA #(MESSAGE & $FF)
  STA TEXT_PTR
  LDA #(MESSAGE >> 8)
  STA TEXT_PTR+1
  LDA [TEXT_PTR]
bc_have_char:
  STA TEMP
  LDA TEMP
  STA PTR0
  LDA #$00
  STA PTR0+1
  CALL shift3_ptr0
  LDA PTR0
  ADD #(FONT & $FF)
  STA PTR0
  LDA PTR0+1
  ADC #(FONT >> 8)
  STA PTR0+1

  LDA #$00
  STA TEMP_COL
  LDY #$07
bc_row_loop:
  LDA PTR0
  STA PTR1
  LDA PTR0+1
  STA PTR1+1
  TYA
  ADD PTR1
  STA PTR1
  JNC bc_row_ok
  INC PTR1+1
bc_row_ok:
  LDA [PTR1]
  LDX COL
bc_shift_loop:
  CPX #$00
  JZ bc_shift_done
  SHL
  DEX
  JMP bc_shift_loop
bc_shift_done:
  AND #$80
  JZ bc_pixel_zero
  LDA #$01
  JMP bc_pixel_join
bc_pixel_zero:
  LDA #$00
bc_pixel_join:
  STA TEMP_BIT
  LDA TEMP_COL
  SHL
  ORA TEMP_BIT
  STA TEMP_COL
  DEY
  JNN bc_row_loop
  RET

; --- 8 行显存整体左移 1 像素，右侧补 TEMP_COL ---
shift_screen:
  LDA #$00
  STA ROW
ss_row_loop:
  LDA TEMP_COL
  LDX ROW
ss_bit_shift:
  CPX #$00
  JZ ss_bit_done
  SHR
  DEX
  JMP ss_bit_shift
ss_bit_done:
  AND #$01        ; TEMP_COL bit ROW 对应字形第 ROW 行
  JZ ss_newbit_zero
  LDA #$01
  JMP ss_newbit_set
ss_newbit_zero:
  LDA #$00
ss_newbit_set:
  STA CARRY

  LDA #$07
  STA COLIDX
ss_col_loop:
  LDA ROW
  SHL
  SHL
  SHL
  ADD #$60        ; 屏幕第 12 行起始偏移 = 12*8 = 96
  ADD COLIDX
  TAX
  LDA $8000,X
  STA TMP_B
  SHL
  JNC ss_c_zero
  LDA #$01
  JMP ss_c_got
ss_c_zero:
  LDA #$00
ss_c_got:
  STA NEW_C
  LDA TMP_B
  SHL             ; 左移 1 位，bit0 空出给进位
  ORA CARRY
  STA $8000,X
  LDA NEW_C
  STA CARRY
  DEC COLIDX
  JNN ss_col_loop

  INC ROW
  LDA ROW
  CMP #$08
  JNZ ss_row_loop
  RET

advance_column:
  INC COL
  LDA COL
  CMP #$08
  JNZ ac_done
  LDA #$00
  STA COL
  INC TEXT_PTR
  JNZ ac_done
  INC TEXT_PTR+1
ac_done:
  RET
