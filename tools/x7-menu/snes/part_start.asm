; "SNES mode" in the Start menu: a part of GBCSYS/AMOLEOOS.BIN, in work RAM like menu.asm, with link_start.asm and link_both.asm behind
; it. The SNES's program follows it on the card, then part.asm, which this goes on to, and then the rest (snes_file.py).
; From then until the SGB starts again the browser is as ever but for what snes_part.py changes in cartridge memory: it draws
; nothing, its text screens go to the SNES, and where the shelf would wait for a button it runs part.asm.
    db 0,0,0,0
    jr begin                    ; the menu's parts are come to 2 bytes on
begin:
    xor a
    ld [$d690],a                ; the ring would draw in video memory
    ld hl,store_first           ; what snes_part.py puts there
    ld a,[hl]
    cp $d5
    jr z,leave
    call link
    jr nz,no_snes
    ld a,[$bd08]
    push af
    ld hl,changes
change:                         ; as in sgb_shelf.asm
    ld a,[hl+]
    or a
    jr z,changed
    ld [$bd08],a
    ld a,[hl+]
    ld e,a
    ld a,[hl+]
    ld d,a
    ld a,[hl+]
    ld c,a
change_byte:
    ld a,[hl+]
    ld [de],a
    inc de
    dec c
    jr nz,change_byte
    jr change
changed:
    pop af
    ld [$bd08],a
    xor a
    ldh [$c1],a                 ; no help line yet
    ld a,$a5
    jr on
leave:                          ; it is on already: off again
    ld a,$5a
on:
    ldh [$f3],a                 ; for part.asm, which comes where this is
    pop hl                      ; not back to the Start menu, but out of it
    ld b,PART_SECTORS
    jp run_part
no_snes:                        ; as it was
    call link_off
    ld c,0
    call far7                   ; the letters
    ld a,$91
    ldh [$40],a
    ld b,8                      ; an SGB2 misses a command sent as the screen comes on
    call link_frames
    ld hl,show_packet
    jp link_send
show_packet:
    db $b9,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0

from_file:
    push bc
    push de
    ld c,10
    call far
    pop de
    pop bc
    inc d
    inc d
    dec b
    jr nz,from_file
    ret
