; The Start menu, laid out as the GBA one: a title, six rows with their values on the right, and
; what the chosen row does, scrolling if it is long. It is read from GBCSYS/AMOLEOOS.BIN to work RAM each time Start is
; pressed, as the OS file has no room for it. patch_screen.py puts the build's mark in the first 4
; bytes; part 6 only runs a file with the same one. The names of the settings and the EverDrive
; page are in part 6 (`everdrive`, `switch_names`), which stays in place while this runs. It returns with a = 0 closed, 1 the favourites,
; 2 the EverDrive's own menu, 3 the stock OS, 4 the help, 5 about (both in about.asm).
; d5b3 to d5b8 are its own while it runs (`title` to `now_at`, in patch_screen.py).
; d5b0 the row, d5b1 the page, d5b2 the row to go back to: they outlast this code.
;
; A row is its words, what it is, which line of help_text.START it has and 0. In front of the
; words, a number below 8 is what it is for: 1 a Game Boy, 2 an SGB, 4 a Color, or their sum. What it is: 2 the SNES version, 3-4 a page, 5-7
; leave with that less 4, and so do 8 help and 9 about, 10 theme, 11 the console, 12 line colours or Color games,
; 13 start, 14 letters, 15 SGB or SGB2, 16 on a switch of ours in c136 (1 = off), 24 on one of the OS's from c02d
; (1 = on).
    db 0,0,0,0
menu:
    ld a,[$d5b1]
    add a
    ld c,a
    ld b,0
    ld hl,pages
    add hl,bc
    ld a,[hl+]
    ld [title],a
    ld a,[hl]
    ld [title+1],a
count_row:                  ; b = how many rows it has here
    push bc
    ld a,b
    call row_at
    pop bc
    jr z,counted
    inc b
    jr count_row
counted:
    ld a,b
    ld [rows],a
again:
    call draw               ; and wait for a button
    ld a,e
    ld [key],a
    ld hl,$d5b0
    bit 1,e
    jr nz,back
    bit 6,e
    jr nz,row_up
    bit 7,e
    jr nz,row_down
    and $31                 ; A and Right go on, Left goes back
    jr z,again
    ld d,1
    bit 5,e
    jr z,go_on
    ld d,$ff
go_on:
    push de
    ld a,[hl]
    call row_at
    call to_kind
    pop de
    ld a,[hl]
    cp 10
    jr nc,change
    ld b,a
    ld a,[key]
    rra
    jr nc,again             ; only A opens things
    ld a,b
    cp 5
    jr c,open
    sub 4
    ld b,12                 ; the end of about.asm in the file
    ld [$d5b2],a            ; which page it is to show, if it is one
    ret
open:
    sub 2
    jr nz,open_page
    ld a,6                  ; snes/part_start.asm
    ld b,33
    ret
open_page:
    ld hl,$d5b1
    ld [hl-],a
    ld a,[hl]
    ld [hl],0
    inc l
    inc l
    ld [hl],a
    jp menu
back:
    inc l
    ld a,[hl]
    or a
    ret z
    xor a
    ld [hl+],a
    ld a,[hl-]
    dec l
    ld [hl],a
    jp menu
row_up:
    ld a,[hl]
    or a
    jr nz,row_before
    ld a,[rows]
row_before:
    dec a
    jr put_again
row_down:
    ld a,[rows]
    inc [hl]
    cp [hl]
    jr nz,to_again
    xor a
    jr put_again

change:                     ; a = what the row is, d = 1 or -1
    cp 24
    jr c,not_theirs
    call theirs
    ld a,[hl]
    xor 1
    and 1
    jr put_again
not_theirs:
    ld hl,$c136
    cp 16
    jr c,not_switch
    sub 15
    ld b,a
    ld a,$80
mask:
    rlca
    dec b
    jr nz,mask
    xor [hl]
put_again:
    ld [hl],a
to_again:
    jp again
not_switch:
    cp 15
    jr nz,not_model
    dec l                   ; c135
    ld a,[hl]
    xor 2
    ld [hl],a
new_border:
    ld a,6
    ld b,18                 ; and of sgb.asm: it changes the border, and the menu comes back
    ret
not_model:
    cp 14
    jr nz,not_letters
    ld a,[hl]
    xor $20
    ld [hl],a
    ld c,0
    jr look_again
not_letters:
    cp 13
    jr nz,not_start
    ld a,[hl]
    rlca
    rlca
    and 3
    ld c,3
    call turn
    rrca
    rrca
    xor [hl]                ; only the top two bits
    and $c0
    xor [hl]
    ld [hl],a
    ld hl,$d5fc             ; the shelf we are on: Games, system, shelf
    ld de,$c139
    ld b,12
    call move
    jr to_again
not_start:
    cp 12
    jr nz,not_lines
    call console_switch
    ld a,[hl]
    xor 1
    jr put_again
not_lines:
    inc l                   ; c137: the theme, and the console in the high half
    cp 11
    jr z,next_console
    call theme_count
    ld a,[hl]
    and $0f
    call turn
    xor [hl]
    and $0f
    xor [hl]
    ld [hl],a
    ld c,2
look_again:
    call far7
    ld a,[$c2b3]
    cp 2                    ; an SGB's border has the theme's paper
    jr z,new_border
    jr to_again
next_console:
    call grey_system
    jr nz,next_case
    ld a,[hl]               ; an original Game Boy only has the one with the Pocket, 5, or without
    cp $50
    sbc a
    and $50
    jr case_set
next_case:
    ld c,7                  ; 5 and 6 are the Pocket
    ld a,[hl]
    swap a
    and $0f
    call turn
    swap a
case_set:
    xor [hl]
    and $f0
    xor [hl]
    jr put_again
turn:                       ; a one on or back (d) of c, round the ends
    add d
    cp c
    ret c
    bit 7,d
    ld a,0
    ret z
    ld a,c
    dec a
    ret
theirs:                     ; hl = the OS's switch
    add $15                 ; 24 is c02d
    ld l,a
    ld h,$c0
    ret

row_at:                     ; hl = row a of the page; z when it has no such row
    ld b,a
    ld hl,title
    ld a,[hl+]
    ld h,[hl]
    ld l,a
    call past
next_row:
    ld a,[hl]
    or a
    ret z
    cp 8
    jr nc,row_here
    inc hl
    ld c,a
    ld a,[$c2b3]            ; 1 a Game Boy, 2 an SGB, 3 a Color
    cp 3
    jr nz,which
    inc a
which:
    and c
    jr z,row_past
row_here:
    ld a,b
    or a
    jr z,row_found
    dec b
row_past:
    call past
    jr next_row
row_found:
    inc a                   ; nz
    ret
past:                       ; hl past the next 0
    ld a,[hl+]
    or a
    jr nz,past
    ret

theme_count:
    ld c,7
    call grey_system
    ret nz
    ld c,4
    ret

draw:
    call $217a              ; an empty screen
    ld hl,title
    ld a,[hl+]
    ld h,[hl]
    ld l,a
    call length
    ld a,20
    sub b
    srl a
    add $59                 ; row 1
    ld e,a
    ld d,$c1
    call put
    ld a,[$d5b0]            ; the row that is on top
    sub 4
    jr nc,top_row
    xor a
top_row:
    ld [now_at],a
    ld de,$c182             ; row 3, and every other one
    ld b,6
draw_row:
    push bc
    push de
    ld a,[now_at]
    call row_at
    pop de
    jr z,drawn
    push de
    call put
    ld a,[hl+]
    ld c,a
    call chosen
    jr nz,not_help
    ld a,[hl]
    ld [help],a
not_help:
    ld a,c
    call value
    call length
    pop de
    push de
    ld a,18
    sub b
    add e
    ld e,a
    jr nc,value_at
    inc d
value_at:
    call put
    pop de
    call chosen
    jr nz,row_drawn
    ld h,d
    ld l,e
    dec hl
    ld b,20
bar:
    set 7,[hl]
    inc hl
    dec b
    jr nz,bar
row_drawn:
    ld hl,40
    add hl,de
    ld d,h
    ld e,l
    ld hl,now_at
    inc [hl]
    pop bc
    dec b
    jr nz,draw_row
    push bc
drawn:
    pop bc
    ld a,[help]
    dec a
    ld b,a
    ld hl,start_help
    ld de,$d460             ; no longer in use once this is loaded
    push de
    call unpack_from
    pop hl
    ld a,[$bd08]
    push af
    ld a,5                  ; the help line's code is there
    ld [$bd08],a
    call help_placed        ; row 17, scrolling when it is too long
    call $1fb5
    call help_off
    pop af
    ld [$bd08],a
    ret
chosen:                     ; z when the row being drawn is the one chosen
    ld a,[now_at]
    push hl
    ld hl,$d5b0
    cp [hl]
    pop hl
    ret
put:                        ; words from hl to de
    ld a,[hl]
    cp $20
    ret c
    ld [de],a
    inc de
    inc hl
    jr put
length:                     ; b = letters at hl
    push hl
    ld b,0
length_on:
    ld a,[hl+]
    cp $20
    jr c,length_is
    inc b
    jr length_on
length_is:
    pop hl
    ret

value:                      ; hl = the words for what row kind a is set to
    ld hl,none
    cp 10
    ret c
    cp 24
    jr c,ours
    call theirs
    ld a,[hl]
    cpl
    jr on_off
ours:
    ld hl,$c136
    cp 16
    jr c,named
    sub 15
    ld b,a
    ld a,[hl]
shift:
    rrca
    dec b
    jr nz,shift
    rlca
on_off:
    and 1
    ld hl,switch_names
word:                       ; the a'th words at hl
    or a
    ret z
    ld b,a
word_on:
    call past
    dec b
    jr nz,word_on
    ret
named:
    cp 15
    jr nz,no_model
    dec l
    ld a,[hl]               ; bit 1 is 0 for an SGB2
    rrca
    and 1
    ld hl,model_names
    jr word
no_model:
    cp 14
    jr nz,no_letters
    ld a,[hl]
    swap a
    rrca
    and 1
    ld hl,letter_names
    jr word
no_letters:
    cp 13
    jr nz,no_start
    ld a,[hl]
    rlca
    rlca
    and 3
    ld hl,start_names
    jr word
no_start:
    cp 12
    jr nz,no_switch
    call console_switch
    ld a,[hl]
    jr on_off
no_switch:
    inc l
    cp 11
    ld a,[hl]
    jr z,console_named
    and $0f
    ld c,a
    call grey_system
    ld a,c
    ld hl,theme_names
    jr nz,word
    push hl
    ld b,0
    ld hl,grey_themes
    add hl,bc
    ld a,[hl]
    pop hl
    jr word
console_named:
    ld c,a
    call grey_system
    ld a,c
    jr nz,case_named
    cp $50
    sbc a
    jr on_off
case_named:
    swap a
    and $0f
    ld hl,console_names
    jr word

pages:
    dw settings,looks,everdrive
settings:
    db "Settings",0
    db "Appearance",3,1,0
    db "Animation",17,2,0
    db "Wrap carousel",16,3,0
    db "UI sounds",18,4,0
    db "Start shelf",13,5,0
    db "Show footer",20,6,0
    db "Font",14,7,0
    db "Show titles",19,8,0
    db 3,"Color games",12,9,0
    db "Favourites",5,10,0
    db "EverDrive settings",4,11,0
    db 2,"SNES mode",2,25,0
    db "Help",8,12,0
    db "About",9,13,0,0
looks:
    db "Appearance",0
    db "Theme",10,14,0
    db 4,"Case",11,15,0
    db 1,"Pocket",11,24,0
    db 2,"Console",15,15,0
    db 4,"Line colours",12,16,0,0
model_names:
    db "SGB2",0,"SGB",0
start_help:                 ; patch_screen.py puts the words here, packed
