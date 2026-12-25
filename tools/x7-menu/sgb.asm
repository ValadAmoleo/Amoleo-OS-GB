; A Super Game Boy, with the console in the border below the screen: the last part of GBCSYS/AMOLEOOS.BIN,
; in work RAM like menu.asm. Part 6 runs it at power on (`start`) and the Start menu when SGB is changed to SGB2
; or back (`swap`). The OS has found out what it runs on: c2b3 is 1 for a Game Boy, 2 an SGB, 3 a Color.
; An SGB takes commands of 16 bytes by the port of the buttons, and larger things from the picture itself:
; for those the whole screen is 256 tiles in order, which it reads for a few frames after the command. It is
; asked to hold the old picture meanwhile. sgb_art.py makes the consoles; their tiles are the 4 sectors
; of the file after this part, read straight into video memory.
; Both consoles have the same tiles and map, and colours of their own.
    db 0,0,0,0
    jr start
swap:                       ; the menu draws itself again afterwards
    ld a,[store_first]
    cp $d5
    ret z                   ; the SNES version is on, which has no border: snes_part.py
    call border
    call $217a
    call $09cc
    jr show
start:
    ld a,[$c137]
    and $0f
    ld a,$23                ; Standard is light on dark, as on a Color
    ldh [$47],a
    ld c,2
    call nz,far7            ; or as the theme has it
    call border
    ld hl,greys
    call send
    ld hl,all_one
    call send
    call start_screen       ; the name again
    call $09cc
    call show
    ld b,27                 ; and then the shelf's code: sgb_shelf.asm
    jp run_part
show:                       ; the picture is live again
    ld hl,unmask
    jp send

border:
    xor a
    ld [$d690],a            ; the ring would draw in video memory
    ld b,4                  ; a change of theme has just sent its colours
    call frames
    ld hl,freeze
    call send
    ldh a,[$40]
    ld b,a
    ldh a,[$47]
    ld c,a
    push bc
    call screen_off
    ld de,$8000
tiles:
    push de
    ld c,10
    call far
    ld a,e
    pop de
    or a
    jr nz,restored          ; the card failed: the old border stays
    inc d
    inc d
    ld a,d
    cp $88
    jr nz,tiles
    ld hl,tiles_packet
    call transfer
    call screen_off
    ld hl,$8000             ; the map: paper all round
paper:
    ld a,1
    ld [hl+],a
    ld a,$10
    ld [hl+],a
    ld a,h
    cp $88
    jr nz,paper
    ld hl,$8000+332         ; and clear over the screen, from column 6 of row 5
    ld b,18
clear_row:
    ld c,40
    xor a
clear_cell:
    ld [hl+],a
    dec c
    jr nz,clear_cell
    ld de,24
    add hl,de
    dec b
    jr nz,clear_row
    ld de,console_map
    ld hl,CONSOLE_AT
    ld b,5
console_row:
    ld c,CONSOLE_BYTES
console_cell:
    ld a,[de]
    inc de
    ld [hl+],a
    dec c
    jr nz,console_cell
    ld a,l
    add 64-CONSOLE_BYTES
    ld l,a
    jr nc,same_page
    inc h
same_page:
    dec b
    jr nz,console_row
    ld de,console_colours
    ld a,[$c135]            ; bit 1 is 0 for an SGB2
    bit 1,a
    jr nz,which
    ld de,console_colours+32
which:
    ld hl,$8800             ; border palette 4
    ld b,32
colour:
    ld a,[de]
    inc de
    ld [hl+],a
    dec b
    jr nz,colour
    pop bc
    push bc
    ld a,c                  ; BGP
    cp $23
    jr z,dark_paper         ; the last of them is 0, black
    ld a,$ff
    ld [$881e],a
    ld a,$7f
    ld [$881f],a
dark_paper:
    ld hl,map_packet
    call transfer
restored:
    call screen_off
    ld hl,$8000
clear:
    xor a
    ld [hl+],a
    ld a,h
    cp $90
    jr nz,clear
    ld c,0
    call far7               ; the letters
    pop bc
    ld a,c
    ldh [$47],a
    ld a,b
    ldh [$40],a
    ret

transfer:                   ; what is at 8000 to 8fff, by the command at hl
    push hl
    ld hl,$9800             ; tiles 0 to 255, twenty a row
    xor a
    ld d,13
map_row:
    ld b,20
map_cell:
    ld [hl+],a
    inc a
    dec b
    jr nz,map_cell
    ld bc,12
    add hl,bc
    dec d
    jr nz,map_row
    xor a
    ldh [$42],a
    ldh [$43],a
    ld a,$e4
    ldh [$47],a
    ld a,$91
    ldh [$40],a
    ld b,2
    call frames
    pop hl
    call send
    ld b,3
    jr frames

screen_off:                 ; at the end of a frame, if it is on
    ldh a,[$40]
    rla
    ret nc
    call $09c1
    xor a
    ldh [$40],a
    ret

send:                       ; the 16 bytes at hl, then the four frames an SGB needs
    xor a
    ldh [$00],a
    ld a,$30
    ldh [$00],a
    ld b,16
send_byte:
    ld e,8
    ld a,[hl+]
    ld d,a
send_bit:
    bit 0,d
    ld a,$10
    jr nz,send_it
    ld a,$20
send_it:
    ldh [$00],a
    nop
    ld a,$30
    ldh [$00],a
    rr d
    dec e
    jr nz,send_bit
    dec b
    jr nz,send_byte
    ld a,$20
    ldh [$00],a
    nop
    ld a,$30
    ldh [$00],a
    ld b,4
frames:                     ; b of them
    call $09c1
    dec b
    jr nz,frames
    ret

freeze:
    db $b9,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0
unmask:
    db $b9,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
tiles_packet:
    db $99,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
map_packet:
    db $a1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
greys:                      ; palettes 0 and 1: the four greys
    db $01,$ff,$7f,$4a,$29,$a5,$14,0,0,$4a,$29,$a5,$14,0,0,0
all_one:                    ; and the whole screen in palette 0
    db $21,1,3,0,0,0,19,17,0,0,0,0,0,0,0,0
