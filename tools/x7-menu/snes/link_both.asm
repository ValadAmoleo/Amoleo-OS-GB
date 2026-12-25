; What both link_start.asm and link.asm use.
pads:                           ; bc = the two pads; z when they are the same twice over
    call pads_once
    push de
    call pads_once
    pop bc
    ld a,b
    cp d
    ret nz
    ld a,c
    cp e
    ret
pads_once:                      ; de
    call pad_one
    jr nz,pad_two
    ld e,a
    call pad_one
    ld d,a
    ret
pad_two:
    ld d,a
    call pad_one
    ld e,a
    ret
pad_one:                        ; a = its byte, z if it is pad 1
    ld a,$30
    ldh [$00],a
    ldh a,[$00]
    ldh a,[$00]
    and 1                       ; f, then e
    xor 1
    ld h,a
    ld a,$20
    ldh [$00],a
    ldh a,[$00]
    ldh a,[$00]
    and $0f
    ld l,a
    ld a,$10
    ldh [$00],a
    ldh a,[$00]
    ldh a,[$00]
    swap a
    and $f0
    or l
    ld l,a
    ld a,$30                    ; the next pad's turn
    ldh [$00],a
    ld a,h
    or a
    ld a,l
    ret

link_off:
    ldh a,[$40]
    rla
    ret nc
link_foot:
    ldh a,[$44]
    cp 144
    jr nz,link_foot
    xor a
    ldh [$40],a
    ret

link_map:                       ; tiles in order, 20 a row
    ld hl,$9800
    xor a
    ld d,18
link_row:
    ld b,20
link_cell:
    ld [hl+],a
    inc a
    dec b
    jr nz,link_cell
    ld bc,12
    add hl,bc
    dec d
    jr nz,link_row
    xor a
    ldh [$42],a
    ldh [$43],a
    ld a,$e4
    ldh [$47],a
    ret

link_frames:                    ; b of them, the screen on
    ldh a,[$44]
    cp 144
    jr nz,link_frames
link_past:
    ldh a,[$44]
    cp 144
    jr z,link_past
    dec b
    jr nz,link_frames
    ret

