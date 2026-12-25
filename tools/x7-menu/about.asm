; "About this game" in a game's Select menu: the fourth part of GBCSYS/AMOLEOOS.BIN, in work RAM like
; menu.asm. It shows the text file that tools/make_about.py made,
; /SYSTEM/SLOT/MANUALS/X7/<hash>/GAMEINFO.TXT, from the card: 512 bytes for each page, which are how many
; pages there are (one digit) and a new line, then its lines, the title first, and a 0. The OS can't skip through a
; file, so it is read from the start for every page. Left and Right turn the pages, A or B closes.
; A second digit is how many screenshots follow the text: pages 201 on in the same folder, one screen
; each as the manual's are, which the manual's viewer in part 8 shows. d439 is 3 here, so that is
; what it takes them for.
    db 0,0,0,0
    jr game
    jr page
game:
    ld hl,$d60f             ; the game's hash, last byte first, into the name
    ld de,folder
    ld b,4
hash_byte:
    ld a,[hl]
    swap a
    call hex_digit
    ld a,[hl-]
    call hex_digit
    dec b
    jr nz,hash_byte
    ld a,[store_first]          ; in SNES mode the text is pictures too, if the card has them
    cp $d5
    jr nz,show_page
    ld hl,folder
    ld de,snes_folder
    ld b,8
    call move
    ld hl,snes_path
    ld de,$d400
    ld b,snes_path_end-snes_path
    call move
    ld c,9
    call far
    ld a,e
    or a
    jr z,snes_picture           ; from the first
show_page:
    ld a,[texts]
    ld b,a
    ld a,[at]
    sub b
    jr nc,picture
    call put_back
    ld hl,path
    ld de,$d400
    ld b,path_end-path
    call move
    ld c,9
    call far
    ld a,e
    or a
    jp nz,over
    ld a,[at]
    inc a
    ld b,a
read_page:
    push bc
    ld de,$d200
    ld c,10
    call far
    pop bc
    ld a,e
    or a
    jr nz,over
    dec b
    jr nz,read_page
    call $217a              ; an empty screen
    ld hl,$d200
    ld a,[hl+]
    sub $30
    ld [texts],a
    ld [pages],a
    ld a,[hl+]
    ld b,a
    sub $31
    cp 9
    jr nc,no_pictures
    inc a
    ld c,a
    ld a,[pages]
    add c
    ld [pages],a
    ld a,[hl+]
    ld b,a
no_pictures:
    ld a,b
    cp 13
    jr nz,first_line
    inc hl                  ; written on Windows
first_line:
    ld de,$c145
    ld c,17                 ; lines there is room for
next_line:
    ld b,20
next_char:
    ld a,h
    cp $d4
    jr z,all_text           ; a page someone wrote with no 0
    ld a,[hl+]
    or a
    jr z,all_text
    cp 10
    jr z,line_end
    cp 32
    jr c,next_char
    bit 7,a
    jr nz,next_char         ; a letter that is not in the font
    inc b
    dec b
    jr nz,has_room
    dec c                   ; a line longer than the screen goes on in the next
    jr z,all_text
    ld b,20
has_room:
    ld [de],a
    inc de
    dec b
    jr next_char
line_end:
    ld a,b
    add e
    ld e,a
    jr nc,line_done
    inc d
line_done:
    dec c
    jr nz,next_line
all_text:
    ld hl,$c145             ; the title in the highlight's colours
    ld b,20
title_cell:
    set 7,[hl]
    inc hl
    dec b
    jr nz,title_cell
    ld hl,foot
    ld de,$c299             ; the bottom line
    ld b,foot_end-foot
    call move
    ld a,[at]
    add $b1                 ; from 1, the other way out
    ld [$c29a],a
    ld a,[pages]
    add $b0
    ld [$c29c],a
    call $09cc
wait:
    ld a,[viewing]
    or a
    jr nz,picture_wait
    call $1fb5
pressed_one:
    ld a,e
    and 3
    jr nz,over
    ld a,[pages]
    ld b,a
    ld hl,at
    ld a,[hl]
    bit 4,e
    jr z,not_on
    inc a
    cp b
    jr c,turned
    xor a
    jr turned
not_on:
    bit 5,e
    jr z,wait
    or a
    jr nz,one_back
    ld a,b
one_back:
    dec a
turned:
    cp [hl]
    jr z,wait               ; there is only this one
    ld [hl],a
    ld e,1                  ; a tick
    ld c,5
    call far7
    jp show_page
over:
    call put_back
    ld a,[viewed]
    or a
    jr z,left
    ld [$d690],a            ; the shelf is read again: the ring turns until it is up
left:
    jp $217a

picture:                    ; a = which, from 0
    ld b,a
    ld a,[store_first]
    cp $d5
    ld a,b
    jr z,snes_picture
    add 200
    ld [$d5bc],a
    ld a,[viewing]
    or a
    jr nz,viewer_on
    ld c,23
    call far
    ld a,1
    ld [viewing],a
    ld [viewed],a
viewer_on:
    ld c,24
    call far
    ld a,[$d437]            ; set once a picture is up
    or a
    jr nz,picture_wait
    ld [at],a               ; no such file: back to the start
    jp show_page
picture_wait:
    ld c,25
    call far
    ld e,c
    jr pressed_one
snes_picture:               ; snes/view_part.asm has them, and goes back to the shelf
    ld [$d5bc],a
    ld b,VIEW_SECTORS
    jp run_part
put_back:                   ; the screen as the menus have it, after a picture
    ld a,[viewing]
    or a
    ret z
    ld c,26
    call far
    xor a
    ld [viewing],a
    ld [$d690],a            ; no ring over the text
    ret

hex_digit:
    and $0f
    add $30
    cp $3a
    jr c,digit
    add 7
digit:
    ld [de],a
    inc de
    ret
at:
    db 0
texts:
    db 1
pages:
    db 0
viewing:
    db 0
viewed:
    db 0
foot:                       ; " 1/1 < > page B back", in the highlight's colours
    db $a0,$b1,$af,$b1,$a0,$bc,$a0,$be,$a0,$f0,$e1,$e7,$e5,$a0,$c2,$a0,$e2,$e1,$e3,$eb
foot_end:
path:
    db "/SYSTEM/SLOT/MANUALS/X7/"
folder:
    db "00000000/GAMEINFOTXT",0
path_end:
snes_path:
    db "/SYSTEM/SLOT/MANUALS/SNES/"
snes_folder:
    db "00000000/PAGE201/SCREEN00BIN",0
snes_path_end:
; The Start menu's Help and About, until a button. d5b2 = 4 the help, 5 about.
page:
    ld hl,help_words
    ld a,[$d5b2]
    rra
    jr nc,page_from
    ld hl,about_words
page_from:
    push hl
    call $217a              ; an empty screen
    pop hl
    ld de,$c145
page_line:
    ld b,20
page_char:
    ld a,[hl+]
    cp 2
    jr c,page_end
    ld [de],a
    inc de
    dec b
    jr page_char
page_end:                   ; 1 a new line, 0 the end of a page
    or a
    jr z,page_show
    ld a,b
    add e
    ld e,a
    jr nc,page_line
    inc d
    jr page_line
page_show:
    push hl
    call $09cc
    call $1fb5
    pop hl
    ld a,[hl]
    or a
    jr z,page_over
    bit 1,e
    jr z,page_from
page_over:
    jp $217a
help_words:
    db "On the shelf",1,1
    db "Left/Right  game",1
    db "Up/Down     shelf",1
    db "A  play, or versions",1
    db "Hold B  letters",1
    db "Select  launch menu,",1
    db " box and manual",1
    db "Hold Select",1
    db " favourites",1
    db "Start  settings",1,1
    db "In a game: turn on",1
    db "Sys Button (Options)",1
    db "for save states",0
    db 0
about_words:
    db 1,1,"     Amoleo OS",1,1
    db "for EverDrive GB X7",1,1
    db "Inspired by",1
    db " slot. advance",1
    db "by frankiet19, and",1
    db " slot.",1,1
    db "Runs on EverDrive OS",1
    db "by Krikzz",1,1
    db "GPL-3.0-or-later",0,0
