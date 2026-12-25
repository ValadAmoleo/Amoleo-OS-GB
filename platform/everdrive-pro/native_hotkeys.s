/* Runs through the existing native MICC allocation. Capture/resume stays
   native, with its blank selector patched at upload; cheats keep +0x600. */
.syntax unified
.arm
.section .text,"ax",%progbits
.global SlotEd_IrqTemplate
SlotEd_IrqTemplate:
    ldr r1,[r0,#0x200]
    tst r1,#0x10000
    tsteq r1,#0x10000000
    ldreq pc,[r0,#-12]
    mov r1,#0xff             @ native combo installer still patches these bytes
    add r1,r1,#0xff00
    @ Preserve the native IRQ contract: keep the caller's mode/stack and
    @ forward to the original game handler through the final tail jump.
    mov r1,#0x08000000
    mov r2,#0xae
    strh r2,[r1,#0x8e]
    @ Keep registers locked while executing from the game-ROM header.
    @ The controller opens them only after entering the MICC window.
    push {r3,r12,lr}
    mov r0,#0x04000000
    ldr r1,=0x0880049d
    adr lr,1f
    bx r1
1:
    pop {r3,r12,lr}
    cmp r0,#0
.global SlotEd_IrqNoCheatsBranch
SlotEd_IrqNoCheatsBranch:
    beq 3f
    push {lr}
    adr lr,2f
    mov r1,#0x08800000
    cmp r0,#0
    addeq r1,r1,#0x600       @ normal poll: run native cheats if enabled
    mov r0,#0x04000000
    bx r1                   @ menu/return: native capture at +0
2:  pop {lr}
3:  mov r1,#0x08000000
    mov r2,#0xaa
    strh r2,[r1,#0x8e]
    mov r0,#0x04000000
    ldr pc,[r0,#-12]
    .ltorg
    .org SlotEd_IrqTemplate+0x9c
.global SlotEd_IrqTemplateEnd
SlotEd_IrqTemplateEnd:
