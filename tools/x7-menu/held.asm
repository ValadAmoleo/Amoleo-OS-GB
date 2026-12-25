; Held Select's menu, as on the GBA: the game on or off the favourites, and the list of them. It is the fifth
; part of GBCSYS/AMOLEOOS.BIN, in work RAM like menu.asm. Part 6 has put the browser's variables at d5e0.
; It returns with a = 0 to go back to the shelf, 1 to go on to the favourites.
    db 0,0,0,0
    db $c3                  ; ce04, by 0, 3, 6, 9 and 12: see `in_held` in screen.asm. Always `jp`: asm.py
    dw held_menu            ; would make a near one `jr`
    db $c3
    dw favourites
    db $c3
    dw line_row
    db $c3
    dw quiet
    db $c3
    dw pick_feature
held_menu:
    ld a,[$d5e2]            ; the depth: 3 is a shelf, and past that we are in the game's folder
    cp 3
    jr c,no_game
    jr nz,has_game
    ld hl,$d5e8             ; how many the shelf has
    ld a,[hl+]
    or [hl]
    jr z,no_game
    ld hl,$ff81             ; the chosen one's id, where a game's folder has its own
    ld de,$d608
    ld b,4
    call move
has_game:
    ld c,5
    call far6               ; "Favourite" or "Unfavourite" to d668
    ld hl,add_list
    ld a,[$d668]
    cp $46
    jr z,ask
    ld hl,remove_list
ask:
    call pick_line
    or a
    jr z,change
    dec a
    jr z,to_list
    xor a                   ; B
    ret
change:
    ld c,4
    call far6
    xor a
    ret
no_game:
    ld hl,go_list
    call pick_line
    or a
    ld a,0
    ret nz
to_list:
    jp favourites
pick_line:                  ; a = the line picked of the list at hl, $ff for B
    push hl
    call $217a              ; an empty screen to draw it on
    pop hl
    xor a                   ; the line to start on
    push af
    inc sp
    push hl
    call stock_list
    add sp,3
    ld a,e
    ret
stock_list:                 ; never narrower than 18 letters, as `wide_list` in screen.asm
    add sp,$ed
    ld hl,sp+$12
    ld [hl],18
    jp $67ff
add_list:                   ; the title and the lines, then 6: one line apart, from the left
    dw title,add_words,go_words
    db 6,0
remove_list:
    dw title,remove_words,go_words
    db 6,0
go_list:
    dw title,go_words
    db 6,0
title:
    db "Favourites",0
add_words:
    db "Add to favourites",0
remove_words:
    db "Remove favourite",0
go_words:
    db "Go to Favourites",0

; ---------------------------------------------------------------- the list of favourites
favourites:                 ; a = 2 and its path at d620 when one is chosen, else 0
    xor a
    ld [$d3f1],a            ; the first one on this page
fav_page:
    ld bc,$d300
    ld de,$d200
    ld hl,fav_title
    call list_line
    xor a
    ld [$d3f2],a            ; lines so far
fav_name:
    ld a,[$d3f2]
    cp 12
    jr z,fav_more
    ld hl,$d3f1
    add [hl]
    cp 32
    jr z,fav_listed
    push bc
    push de
    call fav_entry
    ld bc,12
    add hl,bc
    ld a,[hl+]              ; a folder's id is never 0
    or [hl]
    inc hl
    or [hl]
    inc hl
    or [hl]
    jr z,fav_last
    dec hl
    dec hl
    dec hl
    ld de,$d670
    ld b,4
    call move
    ld c,12
    call far                ; its name, to d400
    ld hl,$d400
    ld a,e
    or a
    jr nz,fav_gone
    ld a,[hl]
    or a
    jr z,fav_gone
    ld c,10
    call far7               ; hl = it without its tags
    jr fav_read
fav_gone:
    ld [hl],0               ; an empty line
fav_read:
    pop de
    pop bc
    call list_line
    ld hl,$d3f2
    inc [hl]
    jr fav_name
fav_last:
    pop de
    pop bc
    jr fav_listed
fav_more:
    ld hl,more_words
    call list_line
fav_listed:
    ld a,[$d3f2]
    or a
    ld hl,none_words
    call z,list_line
    ld a,6                  ; ends the list: one line apart, from the left
    ld [bc],a
    inc bc
    xor a
    ld [bc],a
    call pick
    ld a,e
    ld hl,$d3f2
    cp $ff
    ld a,0
    ret z
    ld a,e
    cp [hl]
    jr c,fav_chosen
    ld a,[hl]
    or a
    ret z                   ; the line that says there are none
    ld a,[$d3f1]            ; the next page, or round to the first
    add 12
    cp 32
    jr c,fav_turn
    xor a
fav_turn:
    ld [$d3f1],a
    jr fav_page
fav_chosen:
    ld hl,$d3f1
    add [hl]
    call fav_entry
    ld de,$d620
    ld b,16
    call move
    ld a,2
    ret
list_line:                  ; up to 18 letters from hl to de, and its place to the list at bc
    ld a,e
    ld [bc],a
    inc bc
    ld a,d
    ld [bc],a
    inc bc
    push bc
    ld b,18
list_char:
    ld a,[hl+]
    or a
    jr z,list_end
    ld [de],a
    inc de
    dec b
    jr nz,list_char
list_end:
    xor a
    ld [de],a
    inc de
    pop bc
    ret
pick:                       ; a = the line to start on, the list at d300 -> e
    push af
    inc sp
    call $217a              ; an empty screen to draw it on
    ld hl,$d300
    push hl
    call stock_list
    add sp,3
    ret
fav_title:
    db "Favourites",0
more_words:
    db "More...",0
none_words:
    db "None yet",0

; ---------------------------------------------------------------- "In-game features", a game's own
; GBCSYS/INGAME.BIN, a sector of 64 entries of 8 bytes: the game folder's id, then 1 for yes or 2 for no.
; A game that follows the main setting has none.
line_row:                   ; the launch menu's line for it, after the four the OS has and any of ours
    call choice
    call effective
    ld a,[choice_now]
    add a
    ld e,a
    ld d,0
    ld hl,row_words
    add hl,de
    ld a,[hl+]
    ld h,[hl]
    ld l,a
    ld de,$d640             ; kept while the menu is up, as this code is not
    ld b,17
    call move
    ld bc,$d640
    ld a,4                  ; what it does
    jp row_add
quiet:                      ; A on a game: nothing is shown, its choice is only read
    ld a,8
    call bank
    call mirror_in          ; the browser's variables, to d5e0
    ld a,6
    call bank
    ld a,[$d5e2]            ; depth 4 is the game's folder, 5 a version's
    sub 4
    cp 2
    ret nc
    call choice
    jp effective
pick_feature:               ; its line was picked: hash_game has just been
    call choice
    ld hl,feature_list
    ld a,[choice_now]
    call pick_from
    cp $ff
    ret z
    ld [choice_now],a
    call effective
    jp keep_choice
choice:                     ; [choice_now] = this game's: 0 the main setting, 1 yes, 2 no
    xor a
    ld [choice_now],a
    call read_store
    ret nz
    call find
    ret nz
    ld a,[hl]
    ld [choice_now],a
    ret
effective:                  ; ffec = what the launch is to read
    ld a,[choice_now]
    or a
    jr z,main_setting
    and 1                   ; 1 yes, 2 no
    jr chosen
main_setting:
    ld a,[$c030]
chosen:
    ldh [$ec],a
    ret
read_store:                 ; to d200; z when read
    ld hl,store_name
    ld de,$d400
    ld b,19
    call move
    ld c,9
    call far
    ld a,e
    or a
    ret nz
    ld de,$d200
    ld c,10
    call far
    ld a,e
    or a
    ret
find:                       ; z, and hl at the choice, when d608 has one
    ld hl,$d200
    ld b,64
find_one:
    push hl
    ld de,$d608
    ld c,4
find_byte:
    ld a,[de]
    inc de
    cp [hl]
    jr nz,find_next
    inc hl
    dec c
    jr nz,find_byte
    ld a,[hl]
    or a
    jr z,find_next_here
    pop de
    xor a
    ret
find_next:
find_next_here:
    pop hl
    ld de,8
    add hl,de
    dec b
    jr nz,find_one
    or 1
    ret
keep_choice:
    call read_store
    jr z,have_store
    ld hl,$d200             ; no file yet, or it can't be read
    ld b,0
    xor a
wipe:
    ld [hl+],a
    ld [hl+],a
    dec b
    jr nz,wipe
have_store:
    call find
    jr z,entry_found
    ld a,[choice_now]
    or a
    ret z                   ; it had none and wants none
    ld hl,$d204             ; the first free one
    ld de,8
    ld b,64
free_one:
    ld a,[hl]
    or a
    jr z,entry_found
    add hl,de
    dec b
    jr nz,free_one
    ret                     ; all 64 are taken
entry_found:                ; hl at its choice
    ld a,[choice_now]
    ld [hl-],a
    ld de,$d608+3
    ld b,4
copy_id:
    ld a,[de]
    dec de
    ld [hl-],a
    dec b
    jr nz,copy_id
    ld a,8                  ; written as the favourites are: see `save_list`
    call bank
    call mirror_in
    ld hl,store_name
    ld de,$d400
    ld b,19
    call move
    call put_away
    ld a,1
    call raw_open
    jr z,store_open
    ld a,8
    call raw_open
    jr nz,store_shut
store_open:
    ld a,1
    push af
    inc sp
    ld hl,1
    push hl
    ld hl,$d200
    push hl
    ld hl,$024c
    call os4
    add sp,5
store_shut:
    call bring_back
    ld a,6
bank:                       ; the part of the menu file at a000
    ld [$bd08],a
    ret
pick_from:                  ; as pick_line, starting on line a
    push af
    push hl
    call $217a
    pop hl
    pop af
    push af
    inc sp
    push hl
    call stock_list
    add sp,3
    ld a,e
    ret
store_name:
    db "/GBCSYS/INGAMEBIN",0,0
choice_now:
    db 0
row_words:
    dw row_default,row_yes,row_no
row_default:
    db "In-game: Default",0
row_yes:
    db "In-game: Yes",0,0,0,0,0
row_no:
    db "In-game: No",0,0,0,0,0,0
feature_list:
    dw feature_title,default_words,yes_words,no_words
    db 6,0
feature_title:
    db "In-game features",0
default_words:
    db "Default",0
yes_words:
    db "Yes",0
no_words:
    db "No",0
