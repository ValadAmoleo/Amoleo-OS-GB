; Back to the stock OS until the power goes off: the second part of GBCSYS/AMOLEOOS.BIN, in work
; RAM. The OS runs from cartridge memory, where it keeps flags of its own at 01f0. This writes the
; stock bytes back over what our patch changed (`records`, made by patch_screen.py from the
; user's own file) and starts it again; it sets up the screen itself. If that memory turns out to
; be locked nothing is changed, and it returns with e = 1.
    db 0,0,0,0
    di
    ld hl,$060d             ; a blank byte, ff: one more is 0, unless it cannot be written
    inc [hl]
    ld a,[hl]
    dec [hl]
    ld e,1
    or a
    ret nz
    ldh a,[$40]
    rla
    jr nc,screen_off
line_144:                   ; an original Game Boy's screen may only go off in the vertical blank
    ldh a,[$44]
    cp 144
    jr nz,line_144
screen_off:
    xor a
    ldh [$40],a
    ld hl,records
record:                     ; the part for a000, where, how many and the bytes
    ld a,[hl+]
    or a                    ; 0 after the last
    jr z,restored
    ld [$bd08],a
    ld a,[hl+]
    ld e,a
    ld a,[hl+]
    ld d,a
    ld a,[hl+]
    ld c,a
restore:
    ld a,[hl+]
    ld [de],a
    inc de
    dec c
    jr nz,restore
    jr record
restored:                   ; the last record is in part 4 (`companion`), which the OS starts from
    jp $0280                ; where the OS starts
records:
