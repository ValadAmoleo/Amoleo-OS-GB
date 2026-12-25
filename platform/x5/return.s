@ Put the stock menu's memory back and return into its stub with r0 = action.
@ Runs from cartridge memory and uses no RAM until the copies are done.
#include "hook/hook.h"
#define OLD (X5_STOCK_LAUNCH-(X5_STOCK_LAUNCH_AT+4))
#define NEW (X5_HOOK_ADDRESS-(X5_STOCK_LAUNCH_AT+4))
#define BL1(off) (0xF000|(((off)>>12)&0x7FF))
#define BL2(off) (0xF800|(((off)>>1)&0x7FF))
    .section .text.x5_return,"ax",%progbits
    .arm
    .align 2
    .global SlotX5_Return
    .type SlotX5_Return,%function
SlotX5_Return:
    mov r12,r0
    mov r3,#0x04000000
    mov r2,#0
    str r2,[r3,#0x208]          @ IME off
    strh r2,[r3,#0xBA]          @ DMA 0-3 off
    strh r2,[r3,#0xC6]
    strh r2,[r3,#0xD2]
    strh r2,[r3,#0xDE]
    add r1,r3,#0x100
    strh r2,[r1,#0x02]          @ timers off
    strh r2,[r1,#0x06]
    strh r2,[r1,#0x0A]
    strh r2,[r1,#0x0E]
    strh r2,[r3,#0x84]          @ sound off
    add r3,r3,#0xD4             @ DMA3
    ldr r0,=X5_SNAP_EWRAM
    mov r1,#0x02000000
    ldr r2,=0x84000000          @ 32-bit, 0x10000 words
    bl copy
    ldr r0,=X5_SNAP_IWRAM
    mov r1,#0x03000000
    ldr r2,=0x84002000
    bl copy
    ldr r0,=X5_SNAP_VRAM
    mov r1,#0x06000000
    ldr r2,=0x84006000
    bl copy
    ldr r0,=X5_SNAP_PAL
    mov r1,#0x05000000
    ldr r2,=0x84000100
    bl copy
    cmp r12,#X5_LAUNCH          @ a game: put the patcher in the stock menu's way
    bne 1f
    ldr r0,=X5_STOCK_LAUNCH_AT
    ldrh r1,[r0]
    ldr r2,=BL1(OLD)
    cmp r1,r2
    ldreqh r1,[r0,#2]
    ldreq r2,=BL2(OLD)
    cmpeq r1,r2
    bne 1f                      @ not the call we know
    ldr r1,=BL1(NEW)
    strh r1,[r0]
    ldr r1,=BL2(NEW)
    strh r1,[r0,#2]
    ldr r0,=x5_hook_blob
    ldr r1,=X5_HOOK_ADDRESS
    ldr r2,=x5_hook_words
    ldr r2,[r2]
    orr r2,r2,#0x84000000
    bl copy
    ldr r0,=X5_NOTE
    ldr r1,=X5_HOOK_NOTE
    ldr r2,=(0x84000000+X5_NOTE_SIZE/4)
    bl copy
1:
    ldr r0,=X5_SNAP_STATE
    mov r3,#0x04000000
    ldr r1,[r0,#16]             @ waitcnt
    add r2,r3,#0x200
    strh r1,[r2,#0x04]
    ldr r1,[r0,#20]             @ dispcnt
    strh r1,[r3]
    ldr r1,[r0,#24]             @ bg0cnt, bg1cnt
    str r1,[r3,#0x08]
    ldr r1,[r0,#28]             @ bg2cnt, bg3cnt
    str r1,[r3,#0x0C]
    mov r1,#0
    add r2,r3,#0x10
    str r1,[r2],#4              @ scroll
    str r1,[r2],#4
    str r1,[r2],#4
    str r1,[r2],#4
    str r1,[r3,#0x50]           @ blending
    strh r1,[r3,#0x54]
    ldr r1,[r0,#12]             @ dispstat
    strh r1,[r3,#0x04]
    add r2,r3,#0x200
    mvn r1,#0
    strh r1,[r2,#0x02]          @ acknowledge pending interrupts
    ldr r1,[r0,#8]              @ ie
    strh r1,[r2,#0x00]
    ldr sp,[r0,#0]
    ldr r1,[r0,#4]              @ ime
    strh r1,[r2,#0x08]
    mov r0,r12
    ldmfd sp!,{r4-r11,lr}
    bx lr
copy:
    str r0,[r3]
    str r1,[r3,#4]
    str r2,[r3,#8]
    nop
    nop
    bx lr
    .ltorg
