; An SGB's shelf: the part of GBCSYS/AMOLEOOS.BIN after the consoles' tiles, which sgb.asm runs at power on.
; It changes the menu that is running, as sgb_screen.py has it: the list of changes follows this code.
    db 0,0,0,0
rearrange:                  ; the shelf's code, as an SGB has it: see sgb_screen.py
    ld hl,$060d             ; as in leave.asm, a blank byte says if this memory can be written
    inc [hl]
    ld a,[hl]
    dec [hl]
    or a
    ret nz
    ld a,[$bd08]
    push af
    ld hl,changes
change:                     ; the part for a000, where, how many and the bytes
    ld a,[hl+]
    or a                    ; 0 after the last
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
    ld a,1
    ldh [$fe],a             ; the text's rows in the shelf's order: `sgb_flush`
    ret
