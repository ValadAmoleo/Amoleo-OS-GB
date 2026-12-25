; The menu's end of the SNES version once it is running: a part of GBCSYS/AMOLEOOS.BIN, in work RAM like menu.asm, with link.asm
; and link_both.asm behind it. part_start.asm goes on to it, and after that the browser runs it (`ours`) where the shelf would wait for
; a button: it returns the one that does what the SNES asks for. Nothing of it is kept on the card or outlasts a restart.
; The browser's variables, in part 4: bc84 which game, bc86 the depth (3 a shelf, 4 a game's versions), bc8c how many,
; bc9a 4 when it is to press A by itself, bca0 the ids of the folders down to here; c6f3 the ids of what is in this one.
    db 0,0,0,0
ours:                           ; e = the button
    ldh a,[$f3]
    ld b,a
    xor a
    ldh [$f3],a
    ld a,b
    cp $a5                      ; as the SNES starts, for the letters and consoles
    jr z,starting
    ld b,12                     ; or for About this game, from its Select menu,
    cp b
    jp z,run_part
    ld b,VIEW_SECTORS           ; or its box or manual
    cp $58
    jp z,run_part
    cp $5a                      ; or as it is to stop
    jr nz,running
    ld a,$1a
    call send_now
for_good:                       ; the SGB is about to start again
    jr for_good
starting:
    ld hl,link_now
    ld [hl+],a
    ld [hl],$5a
    call serve
    ld e,0
    ret
running:
    xor a
    ld [$d690],a
    ld c,16                     ; puts the code that calls the OS in place
    call far
    call browser
    ld a,[$bc9a]
    ld b,a
    ld a,[$bcbf]
    ld c,a
    call browser_out
    ld e,1
    ld a,b
    cp 4
    jr nz,again
    dec c
    ret z                       ; on the way to the launch menu: `snes_go` says when that starts one
    jr going
again:
    xor a
    ld [button],a
    ld a,$12                    ; the shelf
    call send_now
    ld a,[button]
    or a
    jr z,again
    ld e,a
    inc a
    ret nz
    ld b,9                      ; to a letter: letters.asm has the way
    jp run_part
going:
    ld a,$13
    call send_now
    ld e,1
    ret

browser:                        ; its part in place, and back. Both keep all but a
    ld a,[$bd08]
    ld [part_was],a
    ld a,4
    ld [$bd08],a
    ret
browser_out:
    ld a,[part_was]
    ld [$bd08],a
    ret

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

supply:
    ld a,b
    cp $70
    jr z,shelf_thing
    and $f0
    cp $60
    jr z,picked
    ld a,b
    rla
    jp nc,a_game
    call pick                   ; start it: chosen, and then A
    ld e,1
    jr set_button
picked:
    call pick
    jr empty
pick:
    call browser
    ld a,c
    ld [$bc84],a
    ld a,b
    and 1
    ld [$bc85],a
    jr browser_out
shelf_thing:
    ld a,c
    cp $20
    jr nc,to_letter
    cp $12
    jr z,the_shelf
    jr c,up_down
    ld e,2
    cp $14                      ; B
    jr z,set_button
    ld e,4
    cp $17                      ; Select
    jr z,set_button
    ld e,8
    cp $16                      ; Start
    jr z,set_button
    cp $18                      ; Select, held
    jr nz,empty
    ld a,1
    ldh [$88],a
    jr set_button
to_letter:
    sub $20
    ldh [$f3],a
    ld e,$ff
    jr set_button
up_down:
    call browser
    ld a,[$bc86]
    ld b,a
    call browser_out
    ld a,b
    cp 4                        ; among versions, up is back and down starts one
    ld a,c
    jr z,in_versions
    ld e,$40
    cp $10
    jr z,set_button
    ld e,$80
    jr set_button
in_versions:
    ld e,2
    cp $10
    jr z,set_button
    dec e
set_button:
    ld a,e
    ld [button],a
empty:
    ld hl,$8000
    ld bc,$1400
zeros:
    xor a
    ld [hl+],a
    dec bc
    ld a,b
    or c
    jr nz,zeros
    ret

the_shelf:
    call empty
    call browser
    ld a,[$bc8c]
    ld [head+2],a
    ld a,[$bc8d]
    ld [head+3],a
    ld a,[$bc84]
    ld [head+4],a
    ld a,[$bc85]
    ld [head+5],a
    ld a,[$bc86]
    ld b,a
    push bc
    ld hl,initials              ; the letters there are, a bit each
    ld de,head_words+96
    ld b,4
    call move
    ld hl,$c135                 ; the settings
    ld b,3
    call move
    pop bc
    call browser_out
    push bc
    ld a,[head+4]
    ld c,a
    ld a,[head+5]
    ld b,a
    call has_star
    ld hl,$c145+340             ; the last line of its text: the player's name and the time
    push hl
    ld b,20
    ld a,$20
no_foot:
    ld [hl+],a
    dec b
    jr nz,no_foot
    ld a,3
    ldh [$85],a
    ld c,6
    call far7
    pop hl
    ld de,head_words+64
    ld b,15
    call foot_part
    inc de
    ld b,5
    call foot_part
    pop bc
    ld de,head_words
    ld a,b
    cp 4
    jr nz,two_names
    ld a,1
    ld [head+6],a
    ld hl,$bcac                 ; the game's
    jr level_name
foot_part:                      ; b letters from hl to de, and a 0 after the last that is not a space
    push de
    ld c,b
foot_letter:
    ld a,[hl+]
    ld [de],a
    inc de
    dec c
    jr nz,foot_letter
    pop de
    push hl
    ld h,d
    ld l,e
    ld c,b
foot_end:                       ; de = after the last
    ld a,[hl+]
    cp $20
    jr z,foot_space
    ld d,h
    ld e,l
foot_space:
    dec c
    jr nz,foot_end
    xor a
    ld [de],a
    pop hl
    ret
two_names:
    ld hl,$bca4                 ; "<system> - <shelf>"
    call level_name
    ld hl,dash
    call add_words_on
    ld hl,$bca8
level_name:                     ; the name of the folder whose id is at hl in the browser, on to the words at de
    push de
    call level_get
    ld de,$d400
    ld c,12
    call far7                   ; without its tags
    pop de
    ld hl,$d400
add_words_on:                   ; what is at hl, on to de. No more than there is room for
    ld a,e
    cp words_end
    jr z,words_full
    ld a,[hl+]
    or a
    jr z,words_full
    cp $20
    jr c,odd_letter
    cp $7f
    jr c,has_letter
odd_letter:
    ld a,$3f
has_letter:
    ld [de],a
    inc de
    jr add_words_on
words_full:
    xor a
    ld [de],a
    ret
dash:
    db " - ",0
level_get:                      ; the entry whose id is at hl in the browser, to d400
    call browser
    call id_in
    call browser_out
entry_get:                      ; whose id is at d670
    ld c,12
    jp far
id_in:
    ld de,$d670
    ld b,4
    jp move

has_star:                       ; the bc'th game: whether it is a favourite, for the SNES. Among versions, whether their game is
    call browser
    ld a,[$bc86]
    ldh [$a4],a
    ld hl,$bcac
    cp 4
    jr z,star_for
    call id_at
star_for:
    call id_in
    ld a,6                      ; where the favourites are
    ld [$bd08],a
    ld de,$d670
    call fav_find
    ld a,0
    jr nz,no_star
    inc a
no_star:
    ld [head+7],a
    jr browser_out
id_at:                          ; hl = where the bc'th id of this folder is
    ld h,b
    ld l,c
    add hl,hl
    add hl,hl
    ld de,$c6f3
    add hl,de
    ret

a_game:                         ; bc = which, and 4000 for its big picture among versions, which else have the file's second
    push bc
    ld a,b
    and 1
    ld b,a
    call has_star
    pop bc
    ldh a,[$a4]
    cp 4
    ld a,10
    jr nz,which_picture
    bit 6,b
    jr nz,which_picture
    add a
which_picture:
    ld [sectors_on],a
    ld a,b
    and 1
    ld b,a
    call id_at
    call id_in
    call entry_get
    ldh a,[$a4]
    cp 4
    jr nz,by_name
    ld a,[$d400+228]            ; the game itself, among its versions: a file, not a folder
    or a
    jr nz,by_name
    ld hl,$bcac
    call level_get
    xor a
    ldh [$a4],a
    ld hl,original
    jr named
by_name:
    ld a,[$c136]
    bit 3,a
    ld hl,no_words
    jr z,has_name
    ldh a,[$a4]
    cp 3
    jr z,named                  ; titles are switched off
has_name:
    ld de,$d400
    ld c,9
    call far7                   ; hl = the name, without the tags its icons stand for
named:
    ld de,head_words
    call add_words_on
    ld de,$d400
    ld c,6
    call far6                   ; its hash
    call picture
    ret z
    ld hl,$ffbc                 ; none: 00000000 is a plain cartridge
    xor a
    ld b,4
no_hash:
    ld [hl+],a
    dec b
    jr nz,no_hash
    call picture
    jp nz,empty
    ret
no_words:
    db 0
original:
    db "Original",0

picture:                        ; the file with the hash at ffbc, to 8000; z when it is there
    ld hl,0-260
    add hl,sp
    ld sp,hl
    xor a
    ldh [$ab],a                 ; not to be kept
    ld c,17
    call far7
    ld a,e
    or a
    jr nz,picture_out
    ld hl,$8000
    ld a,[sectors_on]
    ld b,a
picture_sector:
    ld a,b                      ; the last 10 are the ones that stay
    cp 10
    jr nz,not_the_first
    ld h,$80
not_the_first:
    push bc
    call sector_in
    pop bc
    ld a,1
    jr nz,picture_out
    inc h
    inc h
    dec b
    jr nz,picture_sector
    xor a
picture_out:
    ld hl,sp+0
    ld bc,260
    add hl,bc
    ld sp,hl
    or a
    ret
