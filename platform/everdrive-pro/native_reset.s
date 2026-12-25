.syntax unified
.section .iwram,"ax",%progbits
.arm
.align 2
.global SlotEd_ResetStock
.type SlotEd_ResetStock,%function
SlotEd_ResetStock:
    mov r0,#0x04000000
    mov r1,#0
    add r2,r0,#0x200
    strh r1,[r2,#8]
    str r1,[r0,#0xb8]
    str r1,[r0,#0xc4]
    str r1,[r0,#0xd0]
    str r1,[r0,#0xdc]
    add r2,r0,#0x100
    strh r1,[r2,#2]
    strh r1,[r2,#6]
    strh r1,[r2,#10]
    strh r1,[r2,#14]
    strh r1,[r0,#0x84]
    ldr r0,=0x03007ffa
    strb r1,[r0]
    swi 0x000000
    b .
.ltorg
