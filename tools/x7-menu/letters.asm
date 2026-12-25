; The letters of a shelf, sliding in from the left over it while B was held: the third part of
; GBCSYS/AMOLEOOS.BIN, in work RAM like menu.asm. A selects the first game with the chosen
; letter and B leaves the shelf as it was; either way the shelf is drawn again after this.
; A letter is a number here: 0 for what sorts before A, 1 to 26, and 27 for what sorts after Z.
; The sort leaves the ones it saw in `initials` (bit 0 of the first byte is 0). A shelf of one game is
; not sorted, so its letter is read here.
    db 0,0,0,0
    ld a,4                  ; the browser's variables, and `get`
    ld [$bd08],a
    ld a,[$bc8c]
    ld c,a
    ld a,[$bc8d]
    or c
    ret z                   ; an empty shelf
    call snes_on
    jr nz,with_list
    ldh a,[$f3]             ; the SNES version has a list of its own, and only wants the way there
    ld b,a
    xor a
    ldh [$f3],a
    ld a,b
    jr find
with_list:
    call grey_system
    jr z,no_colour
    ld a,1
    ld [colour],a
no_colour:
    ld hl,initials
    ld de,here
    ld b,4
    call move
    ld hl,here
    ld a,[hl+]
    or [hl]
    inc hl
    or [hl]
    inc hl
    or [hl]
    jr nz,known
    ld h,a                  ; none noted: one game
    ld l,a
    call letter_at
    ld hl,here
    call bit_of
    ld [hl],a
known:
    ld de,shown
    ld c,0
each:
    ld hl,here
    ld a,c
    push bc
    call bit_of
    pop bc
    and [hl]
    jr z,absent
    ld a,c
    ld [de],a
    inc de
    ld hl,many_shown
    inc [hl]
absent:
    inc c
    ld a,c
    cp 28
    jr nz,each
    ld a,[$bc84]            ; start on the letter of the game that is up
    ld l,a
    ld a,[$bc85]
    ld h,a
    call letter_at
    ld c,a
    ld a,[many_shown]
    ld b,a
    ld hl,shown
which:
    ld a,[hl+]
    cp c
    jr z,this_one
    dec b
    jr nz,which
    jr sized
this_one:
    ld a,[many_shown]
    sub b
    ld [picked],a
sized:
    ld a,[many_shown]
    ld b,3
    cp 15
    jr c,one_column
    inc a
    srl a
    ld b,5
one_column:
    ld [rows],a
    ld c,a
    ld a,b
    ld [wide],a
    ld a,18
    sub c
    srl a
    ld [top],a
    call keep_under
    call make_panel
    ld a,[$c136]
    bit 1,a
    jr nz,all_in            ; animation is switched off
    ld a,1
sliding_in:
    ld [shows],a
    call show
    call $09c1
    ld a,[wide]
    ld b,a
    ld a,[shows]
    inc a
    cp b
    jr c,sliding_in
all_in:
    ld a,[wide]
    ld [shows],a
    call show
let_go:                     ; B is still down from opening it
    call $09c1
    ld a,$10
    ldh [$00],a
    ldh a,[$00]
    ldh a,[$00]
    ldh a,[$00]
    ldh a,[$00]
    cpl
    and $0f
    ld b,a
    ld a,$30
    ldh [$00],a
    ld a,b
    or a
    jr nz,let_go
wait:
    call $1fb5
    ld a,[many_shown]
    ld b,a
    ld a,[rows]
    ld c,a
    ld hl,picked
    ld a,[hl]
    bit 1,e
    jr nz,close
    bit 0,e
    jr nz,go
    bit 6,e
    jr nz,up
    bit 7,e
    jr nz,down
    ld d,a
    ld a,e
    and $30
    jr z,wait
    ld a,b
    cp c
    jr z,wait               ; one column
    ld a,d
    cp c
    jr nc,column_back
    add c
    cp b
    jr c,moved
    ld a,b                  ; the second column can be one shorter
    dec a
    jr moved
column_back:
    sub c
    jr moved
up:
    or a
    jr nz,up_one
    ld a,b
up_one:
    dec a
    jr moved
down:
    inc a
    cp b
    jr nz,moved
    xor a
moved:
    ld [hl],a
    ld e,1                  ; a tick
    ld c,5
    call far7
    call make_panel
    call show
    jr wait

go:                         ; the first game with it
    ld c,a
    ld b,0
    ld hl,shown
    add hl,bc
    ld a,[hl]
find:
    ld [now],a
                            ; the names are in order: halve what is left until it is one
    ld hl,0
    ld a,[$bc8c]
    ld e,a
    ld a,[$bc8d]
    ld d,a
    dec de                  ; hl the first it can be, de the last
halve:
    ld a,l
    cp e
    jr nz,not_yet
    ld a,h
    cp d
    jr z,found_it
not_yet:
    push de
    push hl
    add hl,de
    srl h
    rr l
    push hl
    call letter_at
    ld b,a
    ld a,[now]
    ld c,a
    ld a,b
    cp c
    pop bc                  ; the middle
    pop hl
    pop de
    jr c,after_it
    ld d,b
    ld e,c
    jr halve
after_it:
    ld h,b
    ld l,c
    inc hl
    jr halve
found_it:
    ld a,l
    ld [$bc84],a
    ld a,h
    ld [$bc85],a
    call snes_on
    ld e,2                  ; as `held_b`
    ret z
close:
    ld a,[$c136]
    bit 1,a
    jr nz,all_out
    ld a,[wide]
sliding_out:
    dec a
    jr z,all_out
    ld [shows],a
    call show
    call $09c1
    ld a,[shows]
    jr sliding_out
all_out:
    xor a
    ld [shows],a
    jp show

snes_on:                    ; z in the SNES version: snes_part.py
    ld a,[store_first]
    cp $d5
    ret
letter_at:                  ; a = the letter of game hl
    call at_index
    ld de,$d200             ; no longer in use once this is loaded
    call get
    ld a,[$d200]
    cp $61
    jr c,big
    cp $7b
    jr nc,big
    sub 32
big:
    jp letter_of
row_of:                     ; hl + 5 * a
    ld c,a
    add a
    add a
    add c
    ld c,a
    ld b,0
    add hl,bc
    ret

make_panel:                 ; light with dark letters, and the chosen one the other way round
    ld hl,panel
    ld b,90
    ld a,$a0
blank_cell:
    ld [hl+],a
    dec b
    jr nz,blank_cell
    ld de,shown
    ld b,0
each_letter:
    push bc
    ld a,[rows]
    ld c,a
    ld hl,panel+1
    ld a,b
    cp c
    jr c,first_column
    sub c
    inc hl
    inc hl
first_column:
    ld c,a
    ld a,[top]
    add c
    call row_of
    ld a,[de]
    inc de
    or a
    jr z,other
    cp 27
    jr z,other
    add $40
    jr named
other:
    ld a,$23                ; #
named:
    pop bc
    ld c,a
    ld a,[picked]
    cp b
    ld a,c
    jr z,chosen_one
    or $80
chosen_one:
    ld [hl],a
    inc b
    ld a,[many_shown]
    cp b
    jr nz,each_letter
    ret

keep_under:                 ; what the screen has there
    ld de,under
    xor a
    call keep_bank
    ld a,[colour]
    or a
    ret z
    ld de,under_attrs
    ld a,1
keep_bank:
    ldh [$4f],a
    ld hl,$9800
    ld c,18
keep_row:
    ld b,5
keep_cell:
    call vwait
    ld a,[hl+]
    ld [de],a
    inc de
    dec b
    jr nz,keep_cell
    ld a,l
    add 27
    ld l,a
    jr nc,keep_next
    inc h
keep_next:
    dec c
    jr nz,keep_row
    xor a
    ldh [$4f],a
    ret

show:                       ; the last `shows` columns of it, and the screen's own beside them
    call $09c1
    xor a
show_row:
    ld [now],a
    ld hl,panel
    call row_of
    ld a,[shows]
    ld b,a
    ld a,[wide]
    sub b
    add l
    ld e,a
    ld a,h
    adc 0
    ld d,a
    ld a,[now]
    ld l,a                  ; the map's row
    ld h,0
    add hl,hl
    add hl,hl
    add hl,hl
    add hl,hl
    add hl,hl
    ld a,h
    add $98
    ld h,a
    ld a,[shows]
    or a
    jr z,none_of_it
    ld b,a
panel_cell:
    push bc
    ld a,[de]
    inc de
    ld c,a
    ld b,0
    call put_cell
    pop bc
    dec b
    jr nz,panel_cell
none_of_it:
    push hl
    ld hl,under
    ld a,[now]
    call row_of
    ld a,[shows]
    ld c,a
    ld b,0
    add hl,bc
    ld d,h
    ld e,l
    pop hl
    ld a,[wide]
    sub c
    jr z,row_shown
    ld b,a
under_cell:
    push bc
    push hl
    ld hl,90                ; its attribute
    add hl,de
    ld b,[hl]
    pop hl
    ld a,[de]
    inc de
    ld c,a
    call put_cell
    pop bc
    dec b
    jr nz,under_cell
row_shown:
    ld a,[now]
    inc a
    cp 18
    jr nz,show_row
    ret
put_cell:                   ; c and its attribute b at hl
    call vwait
    ld [hl],c
    ld a,[colour]
    or a
    jr z,put_next
    ldh [$4f],a
    ld [hl],b
    xor a
    ldh [$4f],a
put_next:
    inc hl
    ret

colour:
    db 0
now:
    db 0
many_shown:
    db 0
picked:
    db 0
rows:
    db 0
wide:
    db 0
top:
    db 0
shows:
    db 0
here:
    db 0,0,0,0
