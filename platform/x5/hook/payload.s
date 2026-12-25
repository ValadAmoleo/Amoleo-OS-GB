@ What goes into the game. Position independent: the patcher copies it into
@ spare cartridge memory, points the game's entry at it and moves the game's own
@ interrupt handler from 0x03007FFC to 0x03007FF4. Holding the return button for
@ three seconds then reboots the cartridge into the menu. The menu buttons open
@ a menu over the game: Resume, or Return to shelf.
#include "hook.h"
#define COUNTER 0x03007FE8      @ above the BIOS's stacks: tag<<16 | frames
#define TAG     0x534C
#define FRAMES  180

    .section .rodata.x5_payload,"a",%progbits
    .arm
    .align 2
    .global x5_payload,x5_payload_back,x5_payload_note,x5_payload_end
    .global x5_payload_cfg,x5_payload_backup
x5_payload:
    mov r0,#0x04000000
    adr r1,irq
    str r1,[r0,#-4]
    ldr r1,=COUNTER
    mov r2,#0
    str r2,[r1]
    ldr pc,x5_payload_back
x5_payload_back:
    .word 0                     @ the game's own entry point

@ Every interrupt; r0 = 0x04000000. Only r0-r3 and r12 are ours to use.
irq:
    ldr r1,[r0,#0x200]          @ IE, IF
    tst r1,#1
    tstne r1,#0x10000
    beq chain                   @ count VBlanks only
    add r2,r0,#0x100
    ldrh r2,[r2,#0x30]          @ keys, 0 when held
    ldr r3,x5_payload_note+16   @ the menu buttons chosen in Settings
    cmp r3,#0
    beq hold
    tst r2,r3
    bne hold
    ldr r3,x5_payload_backup
    cmp r3,#0
    bne menu
hold:
    ldr r3,x5_payload_note+12   @ the return button
    tst r2,r3
    ldr r3,=COUNTER
    bne clear                   @ (the flags are still the test's)
    ldr r1,[r3]
    ldr r12,=TAG
    mov r2,r1,lsr #16
    cmp r2,r12
    andeq r1,r1,#255
    movne r1,#0
    add r1,r1,#1
    cmp r1,#FRAMES
    bhs leave
    orr r1,r1,r12,lsl #16
    str r1,[r3]
    b chain
clear:
    mov r1,#0
    str r1,[r3]
chain:
    ldr pc,[r0,#-12]            @ 0x03FFFFF4, the game's handler

leave:
    mov r1,#0
    add r2,r0,#0x200
    strh r1,[r2,#8]             @ IME off
    strh r1,[r0,#0xBA]          @ DMA off
    strh r1,[r0,#0xC6]
    strh r1,[r0,#0xD2]
    strh r1,[r0,#0xDE]
    strh r1,[r0,#0x84]          @ sound off
    ldr r2,=0x3F3F              @ fade to black, through any window
    strh r2,[r0,#0x48]
    strh r2,[r0,#0x4A]
    mov r2,#0xFF
    strh r2,[r0,#0x50]
fade:
    ldrh r2,[r0,#6]
    cmp r2,#160
    beq fade
fade_wait:
    ldrh r2,[r0,#6]
    cmp r2,#160
    bne fade_wait
    strh r1,[r0,#0x54]
    add r1,r1,#1
    cmp r1,#16
    bls fade
    @ The rest switches the cartridge's memory away, so it runs from the console's.
    adr r4,x5_payload_note
    adr r1,finish
    adr r3,finish_end
    mov r2,#0x02000000
copy:
    ldr r12,[r1],#4
    str r12,[r2],#4
    cmp r1,r3
    blo copy
    mov r2,#0x02000000
    bx r2

finish:
    ldr r2,=0x09FC00B4          @ unlock the EverDrive's registers
    mov r1,#0xA5
    strh r1,[r2]
    ldr r2,=0x09FC0000
    mov r1,#7                   @ registers on, game memory writable
    strh r1,[r2]
    ldr r3,=X5_NOTE_RETURN
    mov r5,#(X5_NOTE_SIZE/4)
note:
    ldr r1,[r4],#4
    str r1,[r3],#4
    subs r5,r5,#1
    bne note
    mov r1,#0
    strh r1,[r2]                @ back to the boot loader
    ldr r2,=0x03007FFA
    strb r1,[r2]                @ SoftReset goes to the cartridge
    mov r0,#0xFC                @ all but the two work RAMs
    swi 0x010000
    swi 0x000000
    .ltorg
finish_end:
x5_payload_cfg:
    .word 0                     @ the cartridge's configuration in this game
x5_payload_backup:
    .word 0                     @ where the screen goes; 0: no room, no menu
x5_payload_note:
    .space X5_NOTE_SIZE

@ The menu. r0 = 0x04000000, r3 = the backup, in interrupt mode. Nothing of the
@ game's is touched until what is being set aside reads back as written.
@ r11 = backup, r8 = the row chosen.
menu:
    stmfd sp!,{r4-r11,lr}
    mov r11,r3
    ldr r2,=0x09FC00B4
    mov r1,#0xA5
    strh r1,[r2]                @ unlock the EverDrive's registers
    ldr r10,=0x09FC0000
    ldr r9,x5_payload_cfg
    orr r1,r9,#X5_CFG_OPEN
    strh r1,[r10]
    mov r1,#0x06000000
    mov r2,r11
    add r12,r1,#X5_SCREEN
keep:
    ldmia r1!,{r3-r8}
    stmia r2!,{r3-r8}
    cmp r1,r12
    blo keep
    ldrh r3,[r0]                @ 0: DISPCNT
    strh r3,[r2],#2
    ldrh r3,[r0,#0x0C]          @ 2: BG2CNT
    strh r3,[r2],#2
    ldrh r3,[r0,#0x50]          @ 4: BLDCNT
    strh r3,[r2],#2
    ldrh r3,[r0,#0x80]          @ 6: SOUNDCNT_L
    strh r3,[r2],#2
    ldrh r3,[r0,#0xBA]          @ 8: DMA 0-3
    strh r3,[r2],#2
    ldrh r3,[r0,#0xC6]
    strh r3,[r2],#2
    ldrh r3,[r0,#0xD2]
    strh r3,[r2],#2
    ldrh r3,[r0,#0xDE]
    strh r3,[r2],#2
    add r1,r0,#0x100
    ldrh r3,[r1,#0x02]          @ 16: timers 0-3
    strh r3,[r2],#2
    ldrh r3,[r1,#0x06]
    strh r3,[r2],#2
    ldrh r3,[r1,#0x0A]
    strh r3,[r2],#2
    ldrh r3,[r1,#0x0E]
    strh r3,[r2],#2
    strh r9,[r10]               @ as the game had it
    mov r1,#0x06000000
    mov r2,r11
check:
    ldr r3,[r1],#4
    ldr r4,[r2],#4
    cmp r3,r4
    bne refuse
    cmp r1,r12
    blo check
    ldrh r3,[r0]
    ldrh r4,[r2]
    cmp r3,r4
    bne refuse

    mov r2,#0                   @ pause: timers, and with them direct sound
    add r1,r0,#0x100
    strh r2,[r1,#0x02]
    strh r2,[r1,#0x06]
    strh r2,[r1,#0x0A]
    strh r2,[r1,#0x0E]
    strh r2,[r0,#0x80]
    strh r2,[r0,#0xBA]
    strh r2,[r0,#0xDE]
    ldrh r3,[r0,#0xC6]          @ DMA 1 and 2 stay if they feed the sound
    and r3,r3,#0x3000
    cmp r3,#0x3000
    strneh r2,[r0,#0xC6]
    ldrh r3,[r0,#0xD2]
    and r3,r3,#0x3000
    cmp r3,#0x3000
    strneh r2,[r0,#0xD2]
    strh r2,[r0,#0x0C]
    strh r2,[r0,#0x22]
    strh r2,[r0,#0x24]
    str r2,[r0,#0x28]
    str r2,[r0,#0x2C]
    strh r2,[r0,#0x50]
    mov r2,#0x100
    strh r2,[r0,#0x20]
    strh r2,[r0,#0x26]
    ldr r2,=0x0403              @ mode 3, BG2
    strh r2,[r0]

    mov r1,#0                   @ the whole screen, then the panel
    mov r2,#0
    mov r3,#240
    mov r4,#160
    ldr r5,x5_payload_note+20
    bl rect
    mov r1,#18
    mov r2,#38
    mov r3,#204
    mov r4,#84
    ldr r5,x5_payload_note+24
    bl rect
    mov r1,#30
    mov r2,#47
    ldr r3,x5_payload_note+28
    adrl r4,title
    bl text
    mov r8,#0
draw:
    mov r2,#70                  @ Resume
    mov r6,#0
    adrl r4,resume_text
    bl row
    mov r2,#90
    mov r6,#1
    adrl r4,return_text
    bl row
    bl released
wait_key:
    bl frame
    add r1,r0,#0x100
    ldrh r2,[r1,#0x30]
    tst r2,#1                   @ A
    beq chosen
    tst r2,#2                   @ B
    beq resume
    tst r2,#0x40                @ Up, Down
    tstne r2,#0x80
    bne wait_key
    eor r8,r8,#1
    b draw
chosen:
    cmp r8,#0
    bne leave
resume:
    bl released                 @ the game mustn't see the press
    mov r1,r11
    mov r2,#0x06000000
    add r12,r2,#X5_SCREEN
put:
    ldmia r1!,{r3-r7,r9}
    stmia r2!,{r3-r7,r9}
    cmp r2,r12
    blo put
    ldrh r3,[r1],#2
    strh r3,[r0]
    ldrh r3,[r1],#2
    strh r3,[r0,#0x0C]
    ldrh r3,[r1],#2
    strh r3,[r0,#0x50]
    ldrh r3,[r1],#2
    strh r3,[r0,#0x80]
    ldrh r3,[r1],#2
    strh r3,[r0,#0xBA]
    ldrh r3,[r1],#2
    strh r3,[r0,#0xC6]
    ldrh r3,[r1],#2
    strh r3,[r0,#0xD2]
    ldrh r3,[r1],#2
    strh r3,[r0,#0xDE]
    add r2,r0,#0x100
    ldrh r3,[r1],#2
    strh r3,[r2,#0x02]
    ldrh r3,[r1],#2
    strh r3,[r2,#0x06]
    ldrh r3,[r1],#2
    strh r3,[r2,#0x0A]
    ldrh r3,[r1],#2
    strh r3,[r2,#0x0E]
    bl frame
refuse:
    ldr r3,=COUNTER
    mov r2,#0
    str r2,[r3]
    ldmfd sp!,{r4-r11,lr}
    b chain

@ Until the next VBlank starts.
frame:
    ldrh r1,[r0,#6]
    cmp r1,#160
    bhs frame
1:  ldrh r1,[r0,#6]
    cmp r1,#160
    blo 1b
    bx lr
@ Until every button is up.
released:
    mov r12,lr
1:  bl frame
    add r1,r0,#0x100
    ldrh r2,[r1,#0x30]
    ldr r3,=0x3FF
    and r2,r2,r3
    cmp r2,r3
    bne 1b
    bx r12
@ One row: r2 = y, r4 = its words, r6 = its number.
row:
    stmfd sp!,{r4,lr}
    cmp r6,r8
    ldreq r5,=0x1D09
    ldrne r5,x5_payload_note+24
    mov r1,#25
    sub r2,r2,#1
    mov r3,#190
    mov r4,#14
    bl rect
    cmp r6,r8
    ldreq r3,=0x7FFF
    ldrne r3,x5_payload_note+28
    sub r2,r2,#13               @ rect leaves r2 below itself
    mov r1,#31
    ldmfd sp!,{r4}
    bl text
    ldmfd sp!,{pc}
@ r1,r2 = corner, r3 = width, r4 = height, r5 = colour. Uses r7, r12.
rect:
    mov r12,#240
    mla r7,r2,r12,r1
    add r7,r7,#0x03000000       @ 0x06000000 once doubled
    mov r7,r7,lsl #1
1:  mov r12,r3
2:  strh r5,[r7],#2
    subs r12,r12,#1
    bne 2b
    add r7,r7,#480
    sub r7,r7,r3,lsl #1
    add r2,r2,#1
    subs r4,r4,#1
    bne 1b
    bx lr
@ r1,r2 = corner, r3 = colour, r4 = words. Uses r5-r7, r9, r10, r12.
text:
    ldrb r5,[r4],#1
    cmp r5,#0
    bxeq lr
    sub r5,r5,#32
    add r5,r5,r5,lsl #1
    adrl r6,font
    add r6,r6,r5,lsl #2         @ 12 bytes a character
    mov r12,#240
    mla r7,r2,r12,r1
    add r7,r7,#0x03000000
    mov r7,r7,lsl #1
    mov r9,#12
1:  ldrb r10,[r6],#1
    mov r12,#0
2:  mov r5,#0x80
    tst r10,r5,lsr r12
    addne r5,r7,r12,lsl #1
    strneh r3,[r5]
    add r12,r12,#1
    cmp r12,#6
    blo 2b
    add r7,r7,#480
    subs r9,r9,#1
    bne 1b
    add r1,r1,#6
    b text
    .ltorg
title:       .asciz "Amoleo OS"
resume_text: .asciz "Resume"
return_text: .asciz "Return to shelf"
    .align 2
font:
    .include "slot_menu_font.inc"
    .align 2
x5_payload_end:

@ unsigned x5_scan(unsigned *word,unsigned *end): point every use of the
@ interrupt vector at 0x03007FF4 and say how many there were. Position
@ independent: it runs from internal RAM, as a game can be 32 MB.
    .section .rodata.x5_scan,"a",%progbits
    .arm
    .align 2
    .global x5_scan,x5_scan_end
x5_scan:
    stmfd sp!,{r4-r11,lr}
    mov r2,#0
    mov r12,#0x00FF0000
    orr r12,r12,#0x00008000     @ the bits where the two addresses differ
    ldr r11,=0x03FFFFFC
    ldr r10,=0x03007FFC
    ldr r9,=0x03007FF4
next:
    cmp r0,r1
    bhs done
    ldmia r0!,{r3-r6}
    .set at,-16
    .irp reg,r3,r4,r5,r6
    orr r7,\reg,r12            @ one test for both addresses
    cmp r7,r11
    bne 1f
    cmp \reg,r10
    cmpne \reg,r11
    streq r9,[r0,#at]
    addeq r2,r2,#1
1:
    .set at,at+4
    .endr
    b next
done:
    mov r0,r2
    ldmfd sp!,{r4-r11,lr}
    bx lr
    .ltorg
x5_scan_end:
