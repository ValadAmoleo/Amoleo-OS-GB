.syntax unified
.arm
.section .text,"ax",%progbits
.global Slot_SatoruDispatch
Slot_SatoruDispatch:
    push {r0-r2,lr}
    ldr r3,=Slot_SatoruInput
    mov lr,pc
    bx r3
    cmp r0,#0
    pop {r0-r2,lr}
    bxeq lr
    mov lr,r2
    ldr r3,=ui
    bx r3
.ltorg
