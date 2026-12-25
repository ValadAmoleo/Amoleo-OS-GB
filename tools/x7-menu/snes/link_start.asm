; Starting the SNES version (shelf.asm says how the Game Boy and the SNES talk): `link` sends its program over and waits for
; its hello. It returns nz if there is none. Goes with link_both.asm, and `from_file` as in link.asm.
link:
    ld hl,hold_packet           ; what is seen stays, or the program would be
    call link_send
    call link_off
    ld de,$8000
    ld bc,$0800                 ; the program is the file's first 8 sectors
    call from_file
    call link_map
    ld a,$91
    ldh [$40],a
    ld b,8                      ; an SGB2 misses a command sent as the screen comes on
    call link_frames
    ld hl,program_packet
    call link_send
    ld b,6
    call link_frames
    ld hl,jump_packet
    call link_send
    ld hl,480                   ; tries: some seconds
hello:
    push hl
    call pads
    pop hl
    ld a,b
    cp $5a
    jr nz,not_yet
    ld a,c
    cp $a5
    jr z,answered
not_yet:
    ld b,1
    call link_frames
    dec hl
    ld a,h
    or l
    jr nz,hello
    inc a
    ret
answered:                       ; z
    ld a,b
    ld [link_now+1],a
    ld a,c
    ld [link_now],a
    ret
link_send:                      ; the 16 bytes at hl, and four frames
    xor a
    ldh [$00],a
    ld a,$30
    ldh [$00],a
    ld b,16
link_byte:
    ld e,8
    ld a,[hl+]
    ld d,a
link_bit:
    bit 0,d
    ld a,$10
    jr nz,link_it
    ld a,$20
link_it:
    ldh [$00],a
    nop
    ld a,$30
    ldh [$00],a
    rr d
    dec e
    jr nz,link_bit
    dec b
    jr nz,link_byte
    ld a,$20
    ldh [$00],a
    nop
    ld a,$30
    ldh [$00],a
    ld b,4
    jp link_frames
hold_packet:                    ; MASK_EN
    db $b9,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0
program_packet:                 ; DATA_TRN to 7e:b000
    db $81,$00,$b0,$7e,0,0,0,0,0,0,0,0,0,0,0,0
jump_packet:                    ; JUMP there, and what is to run between frames
    db $91,$00,$b0,$7e
    dw snes_nmi
    db $7e,0,0,0,0,0,0,0,0,0
