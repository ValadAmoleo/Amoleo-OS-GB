.syntax unified
.thumb
.section .text,"ax",%progbits
.global SlotEd_HookLoader
.type SlotEd_HookLoader,%function
.thumb_func
SlotEd_HookLoader:
    @ No MCU accesses until the entire hook and its driver are in IWRAM.
    @ Preserve r0 (boot mode), r4 (callee-saved) and the native return LR.
    push {r4}
    ldr r1,=SLOT_ED_HOOK_IMAGE_ROM
    ldr r2,=SLOT_ED_HOOK_IMAGE_RAM
    ldr r3,=SLOT_ED_HOOK_IMAGE_END
1:
    cmp r2,r3
    bhs 2f
    ldmia r1!,{r4}
    stmia r2!,{r4}
    b 1b
2:
    pop {r4}
    ldr r3,=SLOT_ED_HOOK_ENTRY
    bx r3
.ltorg

@ Native CRT entry: black before native initialisation can draw its theme.
@ Only a reserved flag word is touched; SST enters with its GPU state intact.
.arm
.align 2
.global SlotEd_BlackEntry
.type SlotEd_BlackEntry,%function
SlotEd_BlackEntry:
    @ Capture the requested UI before native initialisation consumes REBOOT.
    @ This word is beyond native statics and survives its CRT's small clears.
    ldr r3,=SlotEd_ShowNative
    adr lr,6f
    bx r3
6:  ldr r1,=0x03003ff0
    str r0,[r1]
    cmp r0,#0
    bne 7f
    mov r0,#0x04000000
    mov r1,#0xff
    strh r1,[r0,#0x50]
    mov r1,#16
    strh r1,[r0,#0x54]
    mov r1,#0
    strh r1,[r0]
7:  mov r0,#0x04000000
    @ Native CRT executes once from ROM, then again from its EWRAM copy.
    @ Resume in the same address space or the relocation restarts forever.
    mov r3,pc
    and r3,r3,#0xff000000
    orr r3,r3,#0xe4
    bx r3
.ltorg

.thumb
.thumb_func
SlotEd_ShowNative:
    ldr r1,=0x080000be
    ldrh r1,[r1]
    ldr r2,=0x5453
    cmp r1,r2
    bne 8f
    @ Hold-return has already faded the captured frame. Do not briefly
    @ reveal the native theme while dispatching straight to Exit Game.
    ldr r1,=SLOT_ED_IRQ_STATE_ADDRESS
    ldr r1,[r1]
    cmp r1,#2
    beq 4f
    b 3f
8:
    ldr r2,=0x4252
    cmp r1,r2
    bne 4f
    ldr r1,=0x08060000
    ldr r2,[r1]
    ldr r3,=0x50544c53
    cmp r2,r3
    bne 4f
    ldr r1,[r1,#4]
    cmp r1,#2
    bne 4f
3:  movs r0,#1
    bx lr
4:  movs r0,#0
    bx lr
.ltorg

@ Gate the native background/blending setter, not its filesystem/save work.
@ Native browser and native in-game menu replay its displaced instructions.
.global SlotEd_DisplayGate
.type SlotEd_DisplayGate,%function
.thumb_func
SlotEd_DisplayGate:
    ldr r3,=0x03003ff0
    ldr r3,[r3]
    cmp r3,#0
    beq 5f
    ldr r3,=0x03000a44
    ldrh r1,[r3,#18]
    movs r3,#128
    lsls r3,r3,#19
    ldr r2,=0x0200be6d
    bx r2
5:  movs r3,#128
    lsls r3,r3,#19
    movs r1,#255
    movs r2,#80
    strh r1,[r3,r2]
    movs r1,#16
    movs r2,#84
    strh r1,[r3,r2]
    bx lr
.ltorg
