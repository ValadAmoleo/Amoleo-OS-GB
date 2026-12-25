@ Runs in the stock menu: keep a copy of its memory in cartridge RAM, then
@ start the front end. return.s undoes this and returns from x5_handover.
#include "handover.h"
    .section .text.handover,"ax",%progbits
    .arm
    .align 2
    .global x5_handover
    .type x5_handover,%function
x5_handover:
    stmfd sp!,{r4-r11,lr}
    ldr r0,=X5_SNAP_STATE
    mov r3,#0x04000000
    add r2,r3,#0x200
    ldrh r1,[r2,#0x08]
    str r1,[r0,#4]              @ ime
    mov r1,#0
    strh r1,[r2,#0x08]
    str sp,[r0,#0]
    ldrh r1,[r2,#0x00]
    str r1,[r0,#8]              @ ie
    ldrh r1,[r3,#0x04]
    str r1,[r0,#12]             @ dispstat
    ldrh r1,[r2,#0x04]
    str r1,[r0,#16]             @ waitcnt
    ldrh r1,[r3]
    str r1,[r0,#20]             @ dispcnt
    ldr r1,[r3,#0x08]
    str r1,[r0,#24]
    ldr r1,[r3,#0x0C]
    str r1,[r0,#28]
    add r3,r3,#0xD4             @ DMA3
    mov r0,#0x02000000
    ldr r1,=X5_SNAP_EWRAM
    ldr r2,=0x84000000
    bl copy
    mov r0,#0x03000000
    ldr r1,=X5_SNAP_IWRAM
    ldr r2,=0x84002000
    bl copy
    mov r0,#0x06000000
    ldr r1,=X5_SNAP_VRAM
    ldr r2,=0x84006000
    bl copy
    mov r0,#0x05000000
    ldr r1,=X5_SNAP_PAL
    ldr r2,=0x84000100
    bl copy
    ldr r0,=X5_FRONTEND_ADDRESS
    bx r0
copy:
    str r0,[r3]
    str r1,[r3,#4]
    str r2,[r3,#8]
    nop
    nop
    bx lr
    .ltorg
