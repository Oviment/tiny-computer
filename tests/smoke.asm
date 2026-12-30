; 阶段 2 手写验证：加法、跳转、子程序调用
        LDA #$FF
        ADD #$01        ; A=$00, C=1, Z=1
        JZ  zero_ok     ; 必须跳转到 zero_ok
        LDA #$EE        ; 不该执行
        HLT
zero_ok:
        LDA #$05
        CALL triple
        STA $A100       ; 期望 15 ($0F)
        LDA #$10
        CALL triple
        STA $A101       ; 期望 48 ($30)
        HLT

triple:
        STA $A200
        ADD $A200
        ADD $A200
        RET
