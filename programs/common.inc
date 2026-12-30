; Shared TC-8 RAM map and helper routines (included by scroll and snake).
; All addresses lie in general-purpose RAM 0xA000-0xFFFF.
; Stack occupies 0xFFFF downward; body arrays end at 0xA2FF, so >22KB stack headroom.

.equ PTR0,      $A000     ; 16-bit pointer (lo, hi)
.equ PTR1,      $A002     ; 16-bit pointer (lo, hi)
.equ TEMP16,    $A004     ; 16-bit scratch
.equ PX,        $A010     ; pixel x (0..63) or byte column (0..7) for draw_glyph
.equ PY,        $A011     ; pixel row (0..31)
.equ PVAL,      $A012     ; 1 = set pixel, 0 = clear pixel
.equ PMASK,     $A013
.equ TMP_B,     $A014
.equ CARRY,     $A015
.equ NEW_C,     $A016
.equ IDX,       $A017
.equ CNT,       $A018
.equ TEMP,      $A019
.equ TEMP0,     $A01A
.equ TEMP_BIT,  $A01B
.equ ROW,       $A01C
.equ COLIDX,    $A01D
.equ COL,       $A01E
.equ LAST_FRAME,$A01F
.equ TEXT_PTR,  $A020     ; 16-bit text pointer (scroll)
.equ TEMP_COL,  $A022
.equ SEED,      $A030     ; 8-bit LFSR state (snake)
.equ HX,        $A031
.equ HY,        $A032
.equ DIR,       $A033
.equ NDIR,      $A034
.equ TURNED,    $A035
.equ HEAD,      $A036
.equ TAIL,      $A037
.equ LEN,       $A038
.equ DEAD,      $A039
.equ SCORE,     $A03A
.equ FX,        $A03B
.equ FY,        $A03C
.equ TICKCTR,   $A03D
.equ EATING,    $A03E
.equ NX,        $A03F
.equ NY,        $A040
.equ TENS,      $A041
.equ TRIES,     $A042
.equ BX_BASE,   $A100     ; 256-byte snake X ring buffer
.equ BY_BASE,   $A200     ; 256-byte snake Y ring buffer

inc16_ptr0:
  INC PTR0
  JNZ i16p0_done
  INC PTR0+1
i16p0_done:
  RET

inc16_ptr1:
  INC PTR1
  JNZ i16p1_done
  INC PTR1+1
i16p1_done:
  RET

shift3_ptr0:
  LDX #$03
s3p0_loop:
  LDA PTR0
  SHL
  STA PTR0
  LDA PTR0+1
  ROL
  STA PTR0+1
  DEX
  JNZ s3p0_loop
  RET

; set_pixel: inputs PX (0..63), PY (0..31), PVAL (0=clear, 1=set).
; addr = 0x8000 + PY*8 + (PX>>3); mask = 0x80 >> (PX&7).
set_pixel:
  LDA #$00
  STA PTR0
  LDA #$80
  STA PTR0+1
  LDA PY
  SHL
  SHL
  SHL
  ADD PTR0
  STA PTR0
  JNC sp_base_ok
  INC PTR0+1
sp_base_ok:
  LDA PX
  SHR
  SHR
  SHR
  ADD PTR0
  STA PTR0
  JNC sp_mask_init
  INC PTR0+1
sp_mask_init:
  LDA #$80
  LDX PX
  AND #$07
sp_mask_loop:
  CPX #$00
  JZ sp_mask_done
  SHR
  DEX
  JMP sp_mask_loop
sp_mask_done:
  STA PMASK
  LDA PVAL
  JNZ sp_set
  LDA [PTR0]
  NOT
  ORA PMASK
  NOT
  JMP sp_write
sp_set:
  LDA [PTR0]
  ORA PMASK
sp_write:
  STA [PTR0]
  RET

; draw_glyph: A = font index (0..36), PX = byte column (0..7), PY = top row (0..24).
; Copies 8 scanline bytes from FONT[index*8] to VRAM[PY*8 + PX .. +7 rows].
draw_glyph:
  STA TEMP0
  LDA TEMP0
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
  STA PTR1
  LDA #$80
  STA PTR1+1
  LDA PY
  SHL
  SHL
  SHL
  ADD PTR1
  STA PTR1
  JNC dg_vram_ok
  INC PTR1+1
dg_vram_ok:
  LDA PX
  ADD PTR1
  STA PTR1
  LDX #$08
dg_loop:
  LDA [PTR0]
  STA [PTR1]
  CALL inc16_ptr0
  CALL inc16_ptr1
  DEX
  JNZ dg_loop
  RET
