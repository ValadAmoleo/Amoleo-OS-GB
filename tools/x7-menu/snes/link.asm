; The Game Boy's side of the SNES version (shelf.asm says how the two talk). Used by the menu (part.asm) and by the
; test cartridge; whichever it is has these:
;   from_file   b sectors of the SNES's file, from sector c, to de. They are asked for in order. The screen is off.
;   supply      bc = what is wanted, but for the file's own things: with the screen off, the picture's 10 sectors at 8000, or
;               5120 zeros; at `head`, 8 bytes: 0, 0, how many games, which is picked, `flags`; and at `head_words` the words: 64 bytes, and
;               64 more.
; Both `serve`, after `link`, and `send_now` go on with what they are asked for until the SNES says it is the Game Boy's turn (all of the
; two pads let go), and return z.
send_now:                       ; $7000 and a, without being asked
    ld [link_now],a
    ld a,$70
    ld [link_now+1],a
    call link_off
    jr make
serve:                          ; one frame
    ldh a,[$44]
    cp 96
    jr nz,serve
    ld a,$81                    ; the tiles after the first 256 are at 9000
    ldh [$40],a
serve_foot:
    ldh a,[$44]
    cp 144
    jr nz,serve_foot
    ld a,$91
    ldh [$40],a
    call pads
    jr nz,serve                 ; it was changing
    ld hl,link_now
    ld a,[hl+]
    cp c
    jr nz,wanted
    ld a,[hl]
    cp b
    jr z,serve
wanted:
    ld a,b
    inc a
    jr nz,wants_what
    ld hl,link_now+1            ; our turn, unless the SNES has yet to see what was sent without being asked
    ld a,[hl-]
    cp $70
    jr nz,our_turn
    ld a,[hl]
    cp $1b
    jr z,serve
    and $fe
    cp $12
    jr z,serve
our_turn:
    xor a
    ret
wants_what:
    ld a,b                      ; the same on both pads: the buttons themselves, held on from a screen of text. But 0 and 0101 are
    cp c                        ; games, and 8080 starts one
    jr nz,wants_more
    cp 2
    jr c,wants_more
    cp $80
    jr nz,serve
wants_more:
    ld a,b
    ld [link_now+1],a
    ld a,c
    ld [link_now],a
    ld a,b
    cp $7f                      ; nothing
    jr z,serve
    xor a                       ; as we are at the foot of the picture
    ldh [$40],a
make:
    xor a
    ld hl,head
    ld c,136
no_head:
    ld [hl+],a
    dec c
    jr nz,no_head
    ld a,[link_now]
    ld c,a
    ld a,[link_now+1]
    ld b,a
    cp $70
    jr nz,not_file
    ld a,c
    cp 6
    jr nc,not_file
    ld de,$8000                 ; the letters, the two consoles, the last of the program, box.asm and box_zoom.asm: 10 sectors each from 8
    ld b,a
    add a
    add a
    add b
    add a
    add 8
    ld c,a
    ld b,10
    call from_file
    jr supplied
not_file:
    call supply
supplied:
    ld hl,$8000
    ld a,[hl]
    push af
    ld a,$41
    ld [hl+],a
    ld a,$4f
    ld [hl+],a
    ld a,[link_now]
    ld [hl+],a
    ld c,a
    ld a,[link_now+1]
    ld [hl+],a
    ld b,a                      ; bc = what is to be taken from the sum
    ld de,head+2
    ld hl,$8006
    ld a,3
    call add_words
    ld hl,$9400                 ; the words are the last row
    ld a,64
    call add_words
    xor a
no_more_words:
    ld [hl+],a
    ld [hl+],a
    ld [hl+],a
    ld [hl+],a
    bit 6,l
    jr z,no_more_words
    ld a,h
    cp $95
    ld a,0
    jr nz,no_more_words
    ld hl,$8004
    ld a,[hl]
    sub c
    ld [hl+],a
    ld a,[hl]
    sbc b
    ld [hl],a
    pop af                      ; zeros have no "AO" in their sum
    or a
    jr nz,has_sum
    ld hl,$8004
    ld a,[hl]
    sub $41
    ld [hl+],a
    ld a,[hl]
    sbc $4f
    ld [hl],a
has_sum:
    call link_map
    ld a,$91
    ldh [$40],a
    jp serve

add_words:                      ; a words from de to hl, and to bc
    push af
    ld a,[de]
    inc de
    ld [hl+],a
    add c
    ld c,a
    ld a,[de]
    ld [hl+],a
    adc b
    ld b,a
    inc de
    pop af
    dec a
    jr nz,add_words
    ret

