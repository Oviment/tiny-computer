; 03_snake.asm - 真实可玩的贪吃蛇 (64x32, 第 0 行显示分数, 游玩区 y=1..31)
; 方向: 0=上, 1=右, 2=下, 3=左; 键盘 1..4 转向, 5=空格重开。
; 固定种子 SEED=$5A (8 位 LFSR)，开局蛇身与食物坐标完全确定。
; 每 3 帧前进一步 (20 格/秒 @ 60fps)；撞墙或撞自己判负，空格重开。

        JMP start       ; 复位向量 $0000
        .org $0200

.include "font8x8.inc"
.include "common.inc"

start:
        CALL reset_game
        JMP main_loop

; ---------------------------------------------------------------------------
; 主循环：随时读键盘；死亡后等待空格
; ---------------------------------------------------------------------------
main_loop:
        CALL read_keys
        LDA DEAD
        JNZ dead_loop
        LDA $9001
        STA LAST_FRAME
tick_wait:
        CALL read_keys
        LDA DEAD
        JNZ main_loop
        LDA $9001
        CMP LAST_FRAME
        JZ tick_wait
        INC TICKCTR
        LDA TICKCTR
        CMP #$03
        JNZ main_loop
        LDA #$00
        STA TICKCTR
        CALL step_game
        JMP main_loop

dead_loop:
        CALL read_keys
        LDA DEAD
        JNZ dead_loop
        JMP main_loop

; ---------------------------------------------------------------------------
; 键盘：1=上 2=下 3=左 4=右 5=空格；禁止 180 度掉头，每步最多转向一次
; ---------------------------------------------------------------------------
read_keys:
        IN
        JZ rk_done
        CMP #$05
        JZ rk_space
        CMP #$01
        JZ rk_up
        CMP #$02
        JZ rk_down
        CMP #$03
        JZ rk_left
        CMP #$04
        JZ rk_right
        RET
rk_space:
        LDA DEAD
        JZ rk_done
        CALL reset_game
        RET
rk_up:
        LDA #$00
        JMP rk_try_dir
rk_right:
        LDA #$01
        JMP rk_try_dir
rk_down:
        LDA #$02
        JMP rk_try_dir
rk_left:
        LDA #$03
rk_try_dir:
        LDX TURNED
        JNZ rk_done
        STA TEMP
        LDA DIR
        EOR TEMP
        CMP #$02        ; 相反方向的两值异或必为 2
        JZ rk_done
        LDA TEMP
        STA NDIR
        LDA #$01
        STA TURNED
rk_done:
        RET

; ---------------------------------------------------------------------------
; 推进一步：算新头 -> 撞墙 -> 撞自己 -> 吃食物/移动 -> 绘制
; ---------------------------------------------------------------------------
step_game:
        LDA #$00
        STA TURNED
        LDA NDIR
        STA DIR
        LDX DIR
        CPX #$00
        JZ sg_up
        CPX #$01
        JZ sg_right
        CPX #$02
        JZ sg_down
        LDA HX
        DECA
        STA NX
        LDA HY
        STA NY
        JMP sg_wall
sg_up:
        LDA HX
        STA NX
        LDA HY
        DECA
        STA NY
        JMP sg_wall
sg_right:
        LDA HX
        INCA
        STA NX
        LDA HY
        STA NY
        JMP sg_wall
sg_down:
        LDA HX
        STA NX
        LDA HY
        INCA
        STA NY
sg_wall:
        LDA NX
        CMP #$40
        JB sg_wall_x_ok ; x < 64 合法
        JMP sg_die
sg_wall_x_ok:
        LDA NY
        CMP #$01
        JNB sg_wall_y_ok ; y >= 1 合法
        JMP sg_die
sg_wall_y_ok:
        LDA NY
        CMP #$20
        JB sg_wall_y2_ok ; y < 32 合法
        JMP sg_die
sg_wall_y2_ok:

        LDA NX
        CMP FX
        JNZ sg_not_eat
        LDA NY
        CMP FY
        JNZ sg_not_eat
        LDA #$01
        STA EATING
        JMP sg_collide
sg_not_eat:
        LDA #$00
        STA EATING

sg_collide:
        LDA LEN
        LDX EATING
        JNZ cl_len_ok
        DECA            ; 未吃食物时尾巴会移走，排除最后一节
cl_len_ok:
        STA CNT
        LDA TAIL
        STA IDX
cl_loop:
        LDA CNT
        JZ sg_advance
        LDX IDX
        LDA BX_BASE,X
        CMP NX
        JNZ cl_next
        LDA BY_BASE,X
        CMP NY
        JNZ cl_next
        JMP sg_die
cl_next:
        INC IDX
        DEC CNT
        JMP cl_loop

sg_advance:
        LDA EATING
        JNZ sg_grow
        LDX TAIL
        LDA BX_BASE,X
        STA PX
        LDX TAIL
        LDA BY_BASE,X
        STA PY
        LDA #$00
        STA PVAL
        CALL set_pixel
        INC TAIL
sg_grow:
        INC HEAD
        LDX HEAD
        LDA NX
        STA BX_BASE,X
        LDA NY
        STA BY_BASE,X
        LDA NX
        STA HX
        LDA NY
        STA HY
        LDA HX
        STA PX
        LDA HY
        STA PY
        LDA #$01
        STA PVAL
        CALL set_pixel
        LDA EATING
        JZ sg_done
        INC LEN
        JNZ sg_score
        LDA #$FF
        STA LEN
sg_score:
        INC SCORE
        LDA SCORE
        CMP #$64
        JB sg_score_ok
        LDA #$63
        STA SCORE
sg_score_ok:
        CALL draw_score
        CALL spawn_food
sg_done:
        RET

sg_die:
        LDA #$01
        STA DEAD
        CALL draw_dead
        RET

; ---------------------------------------------------------------------------
; 分数显示：第 0 行右上角两个十进制数字 (字节列 6, 7)
; ---------------------------------------------------------------------------
draw_score:
        LDA SCORE
        STA TEMP
        LDA #$00
        STA TENS
ds_tens_loop:
        LDA TEMP
        CMP #$0A
        JB ds_tens_done
        SUB #$0A
        STA TEMP
        INC TENS
        JMP ds_tens_loop
ds_tens_done:
        LDA TENS
        STA TEMP0
        LDA #$06
        STA PX
        LDA #$00
        STA PY
        CALL draw_glyph
        LDA TEMP
        STA TEMP0
        LDA #$07
        STA PX
        LDA #$00
        STA PY
        CALL draw_glyph
        RET

draw_dead:
        LDA #$02
        STA PX
        LDA #$0E
        STA PY
        LDA #$10          ; G
        CALL draw_glyph
        INC PX
        LDA #$0A          ; A
        CALL draw_glyph
        INC PX
        LDA #$16          ; M
        CALL draw_glyph
        INC PX
        LDA #$0E          ; E
        CALL draw_glyph
        LDA #$02
        STA PX
        LDA #$10
        STA PY
        LDA #$18          ; O
        CALL draw_glyph
        INC PX
        LDA #$1F          ; V
        CALL draw_glyph
        INC PX
        LDA #$0E          ; E
        CALL draw_glyph
        INC PX
        LDA #$1B          ; R
        CALL draw_glyph
        RET

; ---------------------------------------------------------------------------
; 确定性食物生成：固定种子 LFSR + 占用检测 +  exhaustion 线性扫描兜底
; ---------------------------------------------------------------------------
prng:
        LDA SEED
        SHL
        JNC prng_no_xor
        EOR #$1D
prng_no_xor:
        STA SEED
        RET

cell_occupied:
        LDA LEN
        STA CNT
        LDA TAIL
        STA IDX
co_loop:
        LDA CNT
        JZ co_no
        LDX IDX
        LDA BX_BASE,X
        CMP FX
        JNZ co_next
        LDA BY_BASE,X
        CMP FY
        JZ co_yes
co_next:
        INC IDX
        DEC CNT
        JMP co_loop
co_yes:
        LDA #$01
        RET
co_no:
        LDA #$00
        RET

spawn_food:
        LDA #$00
        STA TRIES
sf_try_loop:
        CALL prng
        LDA SEED
        AND #$3F
        STA FX
        CALL prng
        LDA SEED
        AND #$1F
        ADD #$01
        STA FY
        CALL cell_occupied
        JZ sf_found
        INC TRIES
        JNZ sf_try_loop
        LDA #$00
        STA FX
        LDA #$01
        STA FY
sf_scan:
        CALL cell_occupied
        JZ sf_found
        INC FX
        LDA FX
        CMP #$40
        JNZ sf_scan
        LDA #$00
        STA FX
        INC FY
        LDA FY
        CMP #$20
        JNZ sf_scan
sf_found:
        LDA FX
        STA PX
        LDA FY
        STA PY
        LDA #$01
        STA PVAL
        CALL set_pixel
        RET

; ---------------------------------------------------------------------------
; 复位：清屏、初始化蛇身 (8,16)(7,16)(6,16)、种子、食物与分数
; ---------------------------------------------------------------------------
reset_game:
        LDX #$00
        LDA #$00
rg_clear:
        STA $8000,X
        INX
        JNZ rg_clear
        LDA #$5A
        STA SEED
        LDA #$01
        STA DIR
        STA NDIR
        LDA #$00
        STA TURNED
        STA DEAD
        STA SCORE
        STA TICKCTR
        STA HEAD
        LDA #$FD
        STA TAIL
        LDA #$03
        STA LEN
        LDA #$08
        STA HX
        LDA #$10
        STA HY
        LDX #$00
        LDA HX
        STA BX_BASE,X
        LDA HY
        STA BY_BASE,X
        LDX #$FF
        LDA HX
        DECA
        STA BX_BASE,X
        LDA HY
        STA BY_BASE,X
        LDX #$FE
        LDA HX
        SUB #$02
        STA BX_BASE,X
        LDA HY
        STA BY_BASE,X
        LDA #$08
        STA PX
        LDA #$10
        STA PY
        LDA #$01
        STA PVAL
        CALL set_pixel
        LDA #$07
        STA PX
        CALL set_pixel
        LDA #$06
        STA PX
        CALL set_pixel
        CALL draw_score
        CALL spawn_food
        RET
