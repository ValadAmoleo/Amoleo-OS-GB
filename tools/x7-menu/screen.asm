; EverDrive GB X7 menu patch: one game at a time, with its cartridge art.
; Assembled in pieces into the file browser overlay (see patch_screen.py).
;
; OS jump table words: os_* are the addresses of the table slots at 0200.

; ---------------------------------------------------------------- piece 1: A6F8
screen:
    jp pre                  ; anything waiting, or a game folder's versions
normal:
    ld a,[$bc86]            ; depth: below Games/<system>, name the shelf on top
    cp 2
    call nc,header
    call read_name          ; into the stock routine's frame
    ld a,e
    or a
    jp nz,$a88f             ; stock error exit

    xor a
    call attr
    ld hl,$1114             ; clear rows 1-17: height 17, width 20
    push hl
    ld hl,$0100             ; x 0, y 1
    push hl
    ld hl,$0020
    push hl
    call os_fill
    add sp,6

    call long_name          ; under the cartridge

    ld hl,sp+4
    ld d,h
    ld e,l
    call draw_art           ; a = 0 when the picture is up
    or a
    jr z,done
    call short_name         ; no picture
    ld hl,$0703             ; x 3, y 7
    push hl
    call os_cursor
    add sp,2
    ld hl,sp+4
    push hl
    call os_print
    add sp,2
done:
    ld bc,$0200             ; the stock exit expects the table in bc
    jp $a871

; Finding a file by name makes the OS load each folder on the path into the same
; entry list (c6f3) and folder state (c2df-c2f2) the browser is using. Park them:
; the list in VRAM bank 1 (8800-97FF, free until the tiles are loaded), the state
; in the attribute scratch.
guard:
    ld hl,$c2df
    ld de,attrs
    ld b,20
    call move
    ld hl,$c6f3
    ld de,$9000
    call grey_system
    jr nz,list
    ld d,$cf                ; an original Game Boy: work RAM, room for 256
    jr list
unguard:                    ; keeps e, the result of open
    push de
    ld hl,attrs
    ld de,$c2df
    ld b,20
    call move
    ld hl,$9000
    call grey_system
    jr nz,list_from
    ld h,$cf
list_from:
    ld de,$c6f3
    call list
    pop de
    ret
list:                       ; 4 bytes for each of the folder's entries, hl to de
    ld a,1
    ldh [$4f],a
    ld a,[$bc8c]
    ld c,a
    ld a,[$bc8d]
    ld b,a
    call grey_system
    jr nz,list_all
    ld a,b
    or a
    jr z,list_all
    ld bc,$0100
list_all:
copylist:                   ; bc entries
    ld a,b
    or c
    jr z,listed
wait_list:
    ldh a,[$41]
    and 2
    jr nz,wait_list
    ld a,[hl+]
    ld [de],a
    inc de
    ld a,[hl+]
    ld [de],a
    inc de
    ld a,[hl+]
    ld [de],a
    inc de
    ld a,[hl+]
    ld [de],a
    inc de
    dec bc
    jr copylist
listed:
    xor a
    ldh [$4f],a
    ret
leave:                      ; ends a routine that began with open_frame; a = c
    ldh a,[$a8]
    ld l,a
    ldh a,[$a9]
    ld h,a
    ld sp,hl
    ld a,c
    ret
os_entry:
    ld hl,$024e
    jr os_go
os_fill:
    ld hl,$0200
    jr os_go
os_print:
    ld hl,$0222
    jr os_go
os_put:
    ld hl,$022a
    jr os_go
os_cursor:
    ld hl,$0238
    jr os_go
os_attr:
    ld hl,$023c
os_go:
    ld a,[hl+]
    ld h,[hl]
    ld l,a
    jp hl

; ---------------------------------------------------------------- A plays the game
; bc9a: 0 nothing, 1/$ff shelf change, 2 find the ROM in this game folder,
; 3 ROM found, press A for the player, 4 back from the launch menu,
; 5 just switched on, 6 walking back to the last game, 7 walking to the first shelf.
waiting:
    cp 2
    jp z,find
    cp 3
    jp z,quiet              ; the button hook presses A
    cp 4
    jp nz,starting
    xor a                   ; launch menu closed: back to the shelf
    ld [$bc9a],a
    call $b7ae
    jp $a30d

enter_a:                    ; A on a folder; on a shelf that is a game folder
    ld a,[$bc86]
    sub 3                   ; on a shelf, or a version in a game folder
    cp 2
    jp nc,enter
    ld a,2
    ld [$bc9a],a
    jp enter

; ---------------------------------------------------------------- shared helpers (in piece 1)
selected:                   ; de = buffer: read the selected entry into it
    call selected_ptr
get:                        ; hl -> entry id, de = buffer; e = 0 when read
    push de
    ld e,[hl]
    inc hl
    ld d,[hl]
    inc hl
    ld c,[hl]
    inc hl
    ld b,[hl]
    push bc
    push de
    call os_entry
    add sp,6
    ret

enter:                      ; stock enter-folder, remembering which entry it was
    ld a,[$bc86]
    cp 8
    jr nc,go
    ld hl,$bca0
    call at_level
    ld d,h
    ld e,l
    call selected_ptr
    ld b,4
    call move
go:
    jp $b75a

part:                       ; a = level, b = most characters: another name for the top line
    push bc
    ld hl,sp+10             ; the name buffer
    ld d,h
    ld e,l
    push de
    ld hl,$bca0
    call at_level
    call get
    pop de
    push de
    ld c,12
    call far7               ; without its tags
    pop de
    pop bc
    ld l,b
    ld h,0
    add hl,de
    ld [hl],0
    ld h,d
    ld l,e
    jp top_add

; ---------------------------------------------------------------- piece 2: B95D
; stack frame: sector buffer 0-511, FIL 512-740, path 741-771
draw_art:
    ld a,[$bc9a]
    sub 6
    cp 2
    jr c,walking            ; still walking to the first shelf: keep the start screen
    call shelf_art
    ldh [$df],a
    call end_spin
    ldh a,[$df]
    ret
walking:
    jp start_screen         ; returns 0: nothing more to draw
piece2:
art:                        ; de = the game's file name
    call open_frame

    call hash_name          ; SYSTEM/SLOT/CARTS/X7/<digit>/<djb2 of the name>.ART
    ld hl,512
    add hl,sp
    call open_art
    jp nz,fail

    call sector             ; sector 0: palettes and attributes
    jp nz,fail
    ld a,$a0                ; palettes 4-7, auto-increment
    ldh [$68],a
    ld hl,$ce00
    ld b,32
palette:
    call grey_system        ; an original Game Boy has none to wait for
    call nz,vwait
    ld a,[hl+]
    ldh [$69],a
    dec b
    jr nz,palette
    ; keep the 110 attributes: move them to the end of the FIL-free path area
    ld de,attrs
    ld b,110
keep:
    ld a,[hl+]
    ld [de],a
    inc de
    dec b
    jr nz,keep
    ld de,$ff89             ; the icons' palette and how many tiles they take
    ld b,10
    call move
    call grey_system
    jr nz,icons_known
    ldh a,[$92]             ; one more than an original Game Boy shows, or 0 in older art
    dec a
    cp $ff
    jr z,icons_known
    ldh [$91],a
icons_known:

    ld de,$9000             ; the cartridge in greys, kept out of sight in bank 0
    ld c,4
greys_in:
    push de
    push bc
    call sector
    pop bc
    pop de
    jp nz,fail
    push bc
    call grey_system
    jr nz,greys_colour
    ld c,4                  ; an original Game Boy sorts them into columns
    push de
    call far9
    pop de
    inc d
    inc d
    jr greys_next
greys_colour:
    ld bc,512
    call to_vram0
greys_next:
    pop bc
    dec c
    jr nz,greys_in
    call grey_system
    jr z,no_tiles
    ld de,$8800             ; four sectors of tiles into VRAM bank 1
    ld c,4
tiles:
    push de
    push bc
    call sector
    pop bc
    pop de
    jp nz,fail
    push bc
    ld bc,512
    call to_vram
    pop bc
    dec c
    jr nz,tiles

no_tiles:
    ld c,1
    call far                ; the colours line by line, before anything else touches the file
    ld a,[$d692]
    or a
    call z,art_show         ; a slide places the picture itself
    ld c,0
    jp leave
fail:
    call unmark
    ld c,1
    jp leave

art_show:                   ; the loaded picture onto the screen
    call numbers
    ld de,$9820             ; straight to the screen, each cell's two halves together
    ld b,5
    call place
    ld c,12
    jp far9                 ; and the icons under it
numbers:
    ; tile numbers into the menu's text buffer, then let it draw them
    ld hl,$c145+25          ; row 1, column 5
    ld de,10
    ld a,$80
    ld b,11
number_row:
    ld c,10
number:
    ld [hl+],a
    inc a
    dec c
    jr nz,number
    add hl,de
    dec b
    jr nz,number_row
    ret

may_keep:                   ; z on a shelf, on Color; keeps de
    ld a,[$bc86]
    cp 3
    ret nz
    ldh a,[$4f]
    and 1
    ret

sector:                     ; read the next sector into the buffer
    ld hl,$ce00             ; not in d000-dfff, which cache_sector switches
sector_at:                  ; hl = buffer, which it keeps; z when read, from the card or the cache
    push hl
    ldh a,[$ab]
    rla
    jr c,sector_kept
    ld d,h
    ld e,l
    ld a,1
    push af
    inc sp
    ld hl,1
    push hl
    push de
    ld hl,$024a
    call os_go
    add sp,5
    pop hl
    ld a,e
    or a
    jp nz,art_bad
    push hl
sector_kept:
    ldh a,[$ab]
    or a
    ld c,3
    ld a,5
    call nz,far_to
    xor a
    pop hl
    ret

flush:
    ld hl,$0236
    jp os_go

; wraps the button wait: take the picture down before anything else is drawn
keyhook:
    ld a,[$bc9a]
    cp 3
    jr z,press_a
    push hl
    ld c,15                 ; after switching on, the last game's cartridge comes up
    call far
    pop hl
again:
    push hl
    call $b81d              ; hl = the stock wait routine
    ld c,4
    call far                ; Select held with Start switches the line colours
    ld a,e
    cp 2
    call z,held_b
    pop hl
    ld a,e
    or a
    jr z,again              ; that was the switch, or a tap of B: wait for another button
    call choose             ; A: the cartridge goes in, or stays for its versions
    ld a,[$d692]
    cp 3
    ret nc
    jr waited
press_a:
    ld a,4
    ld [$bc9a],a
    ld e,1                  ; A
waited:
    push de
    ld c,6                  ; a tick, and the icons under the cartridge go
    call far9
    pop de
    push de
    call sliding            ; the old picture stays for a slide
    call z,take_down
    pop de
    ret
take_down:
    ld c,20                 ; the title goes, and the screen interrupts with it
    call far
    call clear_sides
    call unmark             ; no more line colours
    ld a,[$bcbf]            ; not for the A the menu presses after Select: its launch
    dec a                   ; menu would be written round the ring (1 = that A)
    jr z,no_ring
    ld a,1
no_ring:
    ld [$d690],a            ; spinner: on until the next list is drawn
    jp plain_centre

selected_ptr:               ; hl = &ids[selected]; keeps de
    call chosen
at_index:                   ; hl = &ids[hl]
    add hl,hl
    add hl,hl
    call list_base
    add hl,bc
    ret

; Color only: its block copy, 16 bytes as each line ends. hl and de must be on 16, bc a
; multiple of it, and hl not video memory. The copy goes to the bank that is in place.
to_vram:                    ; bc bytes from hl to de in bank 1; de moves on
    ld a,1
    jr to_bank
to_vram0:
    xor a
to_bank:
    ldh [$4f],a
    ld a,h
    ldh [$51],a
    ld a,l
    ldh [$52],a
    ld a,d
    ldh [$53],a
    ld a,e
    ldh [$54],a
    ld h,b
    ld l,c
    add hl,de
    ld d,h
    ld e,l
    ld a,c
    or b                    ; up to 2048 bytes: sixteenths, less one
    swap a
    dec a
    or $80
    ldh [$55],a
to_bank_wait:
    ldh a,[$55]
    rla
    jr nc,to_bank_wait
    xor a
    ldh [$4f],a
    ret

slide:                      ; de = the new game's name; returns a = 0 when done
    push de
    call old_grey
    pop de
    call art                ; loads the new picture without placing it
    or a
    jr nz,slide_failed
    call other_map
    ld a,[$d692]
    ld b,16
    cp 1
    jr z,incoming_at
    ld b,26                 ; 11 columns to the left of 5, round the map
incoming_at:
    call incoming
    ldh a,[$40]
    or $08                  ; show the copy while the real screen is rebuilt
    ldh [$40],a
    call art_show
    ld a,[$d692]
    ldh [$e1],a
    call show_sides
    ld c,2
    call far
    ld hl,$d692
    ld a,2
    sub [hl]                ; the old picture is one neighbour already: load the other
    ld [hl],0
    call one_only
    jp show_sides           ; which leaves a = 0
slide_failed:
    ld c,a
    xor a
    ld [$d692],a
    ldh [$e1],a
    push bc
    call plain_centre
    pop bc
    ld a,c
    ret
plain_centre:               ; spaces, and the menu's own attributes
    ld hl,$c145+25
    ld d,10
    ld a,$20
    call box
    ld hl,$9825             ; each cell's two halves together, so nothing flashes
    call grey_system
    ld a,$20
    ld d,22
    jr z,box
    ld b,11
plain_row:
    ld c,10
plain_cell:
    call vwait
    ld [hl],$20             ; the tile first: never its number as text
    ld a,1
    ldh [$4f],a
    ld [hl],0
    xor a
    ldh [$4f],a
    inc hl
    dec c
    jr nz,plain_cell
    ld a,l
    add 22
    ld l,a
    ld a,h
    adc 0
    ld h,a
    dec b
    jr nz,plain_row
    ret
attrs:                      ; 110 bytes of scratch, in the overlay itself

; ---------------------------------------------------------------- shelves
; Up/Down leave the folder, move to the one before or after it and go in. The
; parent's list is only loaded by the next draw, so the move finishes there.
; Variables: bc9a = waiting move (1 or $ff), bca0 = entry id entered at each of 8 levels.
; piece3: the old page-down body at A1A6
piece3:
next_shelf:
    ld a,1
shelf_key:
    ld c,a
    ld a,[$bc86]
    or a
    jp z,$a079              ; no shelves at the top of the card
    ld a,c
    ld [$bc9a],a
    call $b7ae              ; stock: up one folder
    jp $a079

select:                     ; Select on a shelf: the game's options, versions or not
    ld a,[$bc86]
    sub 3
    cp 2
    jp nc,$a079             ; nothing elsewhere
    ld a,1
    ld [$bcbf],a            ; until the next button (bcbf is otherwise only used at power on)
    jp $a29d                ; then as A
; piece4: the old page-up body at A212
greys:                      ; levels 0, 5, 10, 15
    db 0,0,$a5,$14,$4a,$29,$ef,$3d
same_name:                  ; hl = a name, de = a word in small letters; z when equal
    ld a,[de]
    or a
    jr z,word_done
    ld c,a
    ld a,[hl+]
    or $20
    cp c
    ret nz
    inc de
    jr same_name
word_done:
    ld a,[hl]               ; the end, or the padding of a name in capitals
    and $df
    ret
gbcsys:
    db "gbcsys",0
system:
    db "system",0

picked:                     ; where the launch menu's picker returns when it has our line
    ld a,e
    cp 4
    jp c,$aed8
    ld c,6
    call far
    ld e,$ff                ; then as B: back to the shelf
    jp $aed8
settle:                     ; before entering: finished, unless a shelf is still to be chosen
    ld a,[$bc9b]
    ld [$bc9a],a
    ret

piece4:
previous_shelf:
    ld a,$ff
    jp shelf_key

sibling:                    ; runs in the drawing routine's frame (name buffer at 4)
    call step_index
    jp z,cross              ; past the end of this system's shelves
    call read_name
    ld hl,232               ; the entry's "is a folder" byte, at 4 + 228
    add hl,sp
    ld a,[hl]
    or a
    jr z,sibling            ; a file: keep going (the folder we left is in this list)
    call settle
    jp go_in                ; which starts the drawing routine again, to load the new list

is_rom:                     ; hl = a name; z if it ends .gb or .gbc
    ld de,0
dots:
    ld a,[hl+]
    or a
    jr z,ended
    cp $2e
    jr nz,dots
    ld d,h
    ld e,l
    jr dots
ended:
    ld a,d
    or e
    jr z,not_rom
    ld a,[de]
    or $20
    cp $67
    ret nz
    inc de
    ld a,[de]
    or $20
    cp $62
    ret nz
    inc de
    ld a,[de]
    or a
    ret z
    or $20
    cp $63
    ret
not_rom:
    or 1
    ret

; piece5: the blank space after the variables, at BCC0
list_base:                  ; bc = the list
    ld a,[$bc94]
    ld c,a
    ld a,[$bc95]
    ld b,a
    ret
set_index:
    ld a,e
    ld [$bc9e],a
    ld a,d
    ld [$bc9f],a
    ret

record:                     ; hl = list + de * R (de = index)
    ld a,[$bcbd]
    ld b,8
    ld hl,0
times:
    add hl,hl
    add a
    jr nc,no_add
    add hl,de
no_add:
    dec b
    jr nz,times
    call list_base
    add hl,bc
    ret
short_name:                 ; the name under the return address: no tags, 14 characters
    ld hl,sp+6
    ld d,h
    ld e,l
    ld c,11
    jp far7
art_bad:                    ; the file is missing or can't be read: what the cache has of it doesn't count
    ldh a,[$fc]
    add $af                 ; the last byte of its hash: names one letter apart differ by one in the first
    ld l,a
    ld h,$ff
    inc [hl]
    or 1
    ret

piece5:
find:                       ; select the folder's ROM (runs in the drawing frame)
    xor a
    ld [$bc84],a
    ld [$bc85],a
look:
    call read_name
    ld hl,232
    add hl,sp
    ld a,[hl]
    or a
    jr nz,look_on
    ld hl,sp+4
    call is_rom
    jr nz,look_on
    jp rom_found
look_on:
    ld hl,$bc84
    inc [hl]
    ld a,[$bc8c]
    cp [hl]
    jr nz,look
    ld a,[$d692]
    cp 3
    call nc,no_drop
    xor a                   ; no ROM here: stay in the folder
    ld [$bc84],a
found:
    ld [$bc9a],a
    jp $a30d
initials:                   ; the letters this folder's names start with, a bit each: see `letter_of`
    db 0,0,0,0

; ---------------------------------------------------------------- start on the last shelf
; piece6: blank space in the OS's own ROM, at 73E1.
; The recent list holds the launched game's directory entry, 229 bytes, newest first.
; Behind its name, from byte $c8, go a mark and the ids of the four entries that led
; to it (Games, system, tier, game). Switching on reads them back and walks there.
piece6:
starting:                   ; a = bc9a, not one of piece 1's states
    cp 5
    jr z,boot
    cp 6
    jp z,walk
    cp 7
    jp z,first
    cp 8
    jp z,climb
    jp sibling

stash:                      ; just before the launch menu for a file
    ld hl,$0114             ; the stock frame's pointer to the entry
    add hl,sp
    ld a,[hl+]
    ld h,[hl]
    ld l,a
    ld d,h
    ld e,l
    ld b,$c8                ; only if the name ends before the mark
name_end:
    ld a,[de]
    or a
    jr z,fits
    inc de
    dec b
    jr nz,name_end
    jr stashed
fits:
    ld de,$00c8
    add hl,de
    ld a,[$bc86]
    cp 4                    ; only from a game folder
    jr c,no_mark
    ld a,$5a
    ld [hl+],a
    ld a,$a5
    ld [hl+],a
    ld d,h
    ld e,l
    ld hl,$bca0
    ld b,16
    call move
    jr stashed
no_mark:
    ld [hl],0
stashed:
    ld hl,$bc03             ; what this call replaced
    ret

boot:                       ; in the drawing frame, at the top of the card
    xor a
    ld [$bc9a],a
    ld a,[$bc86]
    or a
    jp nz,normal
    ld a,7                  ; unless a last game is found below
    ld [$bc9a],a
    ld c,2                  ; settings and favourites off the card
    call far6               ; e: 0 the last game, 1 the first shelf, 2 the one at d620
    ld a,e
    or a
    jr z,last_game
    dec a
    call nz,path_in
    jp $a30d
last_game:
    ld hl,$fcfc             ; 772 bytes: a sector and a FIL
    add hl,sp
    ld sp,hl
    call guard
    ld hl,0
    push hl
    ld hl,514
    add hl,sp
    push hl
    ld hl,recent
    push hl
    ld hl,$0248
    call os_go
    add sp,6
    call unguard
    ld a,e
    or a
    jr nz,no_list
    call sector
    jr nz,no_list
    ld hl,$cec8
    ld a,[hl+]
    cp $5a
    jr nz,no_list
    ld a,[hl+]
    cp $a5
    jr nz,no_list
    ld de,$ff94             ; high memory, which nothing else uses
    ld b,16
    call move
    ld a,6
    ld [$bc9a],a
    ldh [$86],a             ; and its cartridge comes up
no_list:
    ld hl,772
    add hl,sp
    ld sp,hl
    jp $a30d

walk:                       ; one level for each draw, which loads that folder's list
    ld a,[$bc86]
    ld hl,$ff94
    call at_level
    ld d,h
    ld e,l                  ; de = the id wanted here
    call list_base
    ld h,b
    ld l,c
    ld bc,0
seek:
    ld a,[$bc8c]
    cp c
    jr nz,compare
    ld a,[$bc8d]
    cp b
    jr z,astray
compare:
    push hl
    push de
    call same_id
    pop de
    pop hl
    jr z,match
    inc hl
    inc hl
    inc hl
    inc hl
    inc bc
    jr seek
match:
    ld a,c
    ld [$bc84],a
    ld a,b
    ld [$bc85],a
    ld a,[$bc86]
    cp 3                    ; on the shelf, with the game selected
    jr nc,arrived
    call read_name
    jp go_in
arrived:
    xor a
    ldh [$e1],a            ; the walk used the side pictures' flags
    ld [$bc9a],a
    jp $a470                ; on with this draw: the list is loaded and in order

; Nothing recorded, or a folder of the path is gone or hidden: Games, then the first system,
; then its first shelf. A game that is gone leaves us on its shelf.
astray:
    ld a,7
    ld [$bc9a],a
first:                      ; one level for each draw
    ld a,[$bc86]
    cp 3
    jp nc,arrived
    call choose_first
try:
    call at_end
    jr z,no_shelf
    call read_name
    ld hl,232
    add hl,sp
    ld a,[hl]
    or a
    jr z,try_next           ; a file
    ld a,[$bc86]
    or a
    jr nz,go_in
    ld hl,sp+4              ; at the top only the games folder counts
    ld de,games
    call same_name
    jr nz,try_next
go_in:
    ld hl,sp+4
    push hl
    call enter
    add sp,2
    jp $a30d
try_next:
    ld hl,$bc84
    inc [hl]
    jr nz,try
    inc hl
    inc [hl]
    jr try
no_shelf:
    call choose_first
    jp arrived

back_out:                   ; B: a shelf is as far back as you can go
    ld a,[$bc86]
    cp 3
    jp nz,$b7ae

    ret                     ; held, it lists the letters: see `held_b`

games:
    db "games",0
recent:
    db "/GBCSYS/recentlist.bin",0
box_words:                  ; our lines of the launch menu, here as every part can see it
    db "View box art",0
manual_words:
    db "Read manual",0
info_words:
    db "About this game",0

; ---------------------------------------------------------------- across systems
; Up/Down past the last or first shelf of a system go on into the next system.
; bc9b holds the direction (1 or $ff) until a shelf in that system is entered:
; up to Games, move to the next system there, then take its first or last shelf.
step_index:                 ; move bc84 one folder entry on; z when a system is used up
    ld a,[$bc9b]
    or a
    jr z,from_here
    ld a,[$bc86]
    cp 2
    jr nz,from_here
    ld a,[$bc9b]            ; just arrived: start before the first, or after the last
    ld [$bc9a],a
    ld hl,$ffff
    dec a
    ld a,0
    ld [$bc9b],a
    jr z,have_index
    call count
    jr have_index
from_here:
    call chosen
have_index:
    ld a,[$bc9a]
    inc a
    jr z,back
    inc hl
    ld a,[$bc8c]
    cp l
    jr nz,stepped
    ld a,[$bc8d]
    cp h
    jr nz,stepped
    ld hl,0
    jr wrapped
back:
    ld a,h
    or l
    jr z,round
    dec hl
    jr stepped
round:
    call count
    dec hl
wrapped:
    ld a,[$bc86]
    cp 2                    ; among a system's shelves
    ret z
stepped:
    ld a,l
    ld [$bc84],a
    ld a,h
    ld [$bc85],a
    or 1
    ret

; ---------------------------------------------------------------- the versions shelf
; A game folder is a shelf of its versions: versions_only trims its list to them, the
; plain ROM first as "Original", and the ordinary cartridge shelf draws it.
pre:
    ld a,[$bc9a]            ; something is waiting for this folder's list
    or a
    jp nz,waiting
    jp normal

choose:                     ; e = the button; d692 = 3 or 4 when the cartridge stays up
    ldh a,[$df]
    ld b,a                  ; 0 when there is one
    ld a,[$bc86]
    cp 4
    jr z,among_versions
    cp 3
    jr nz,goes_in
    ld a,e
    dec a
    or b
    jr nz,goes_in
    ld a,3                  ; its folder will say whether it has versions
    jr stays_up
among_versions:             ; Up is B and Down is A
    bit 6,e
    jr z,not_up
    ld e,2
not_up:
    bit 7,e
    jr z,not_down
    ld e,1
not_down:
    ld a,e
    sub 2
    or b
    jr nz,goes_in
    push de                 ; B: the others go back behind it
    ld e,a
    ld c,13
    call far7
    pop de
    ld a,[$bc84]
    ld hl,$bc85
    or [hl]
    ret nz
    ld a,4                  ; the original is the shelf's own cartridge
stays_up:
    ld [$d692],a
    ret
goes_in:
    ld a,e
    rra
    ret nc
    jp sink
drop:                       ; a cartridge that stayed up goes in after all
    ld a,[$d692]
    cp 3
    ret c
    call sink
no_drop:
    xor a
    ld [$d692],a
    ld e,a
    ld c,6
    call far9
    jp take_down
wiped:                      ; the stock blank screen on the way in or out of a folder
    ld a,[$d692]
    cp 3
    ret nc                  ; not under a cartridge that stays
    ld a,[$bc9a]
    sub 5
    cp 4
    ret c                   ; nor on the way to the first shelf: the start screen stays
    jp $b6fd
keys:                       ; the button wait
    ld a,[$bc9a]
    cp 3
    jp z,keyhook            ; a pretended A: keep the Select mark
    call keyhook
    xor a
    ld [$bcbf],a
    ret
original:
    db "Original",0
slash:
    db "/",0

versions_only:              ; bc9d kept, bc9e ROMs at the front
    ld hl,sp+0
    ld d,h
    ld e,l
    ld hl,$bcac             ; the game folder's own id: art names start "<game>/"
    call get
    ld hl,sp+0
    ld d,h
    ld e,l
    ld c,8
    call far6
    ld de,slash
    ld c,9
    call far6
    ld hl,$ffbc
    ld de,$d68c
    ld b,4
    call move
version:
    ld a,[$bc9c]
    ld hl,$bc9f
    cp [hl]
    jp z,all_versions
    ld hl,sp+0
    ld d,h
    ld e,l
    call nth
    call get
    ld hl,228
    add hl,sp
    ld a,[hl]
    or a
    jr nz,a_folder
    ld hl,sp+0
    call is_rom
    jp nz,skip_it           ; a tag or save file
    ld a,[$bc9c]
    call nth
    ld a,[hl+]              ; its id, before the others move up over it
    ld c,a
    ld a,[hl+]
    ld b,a
    ld a,[hl+]
    ld e,a
    ld d,[hl]
    push de
    push bc
    ld a,[$bc9d]
    ld hl,$bc9e
    sub [hl]                ; folders to move up one place
    add a
    add a
    ld c,a
    ld a,[$bc9d]
    call nth
    dec hl
    ld d,h
    ld e,l
    inc de
    inc de
    inc de
    inc de
    inc c
shift_up:
    dec c
    jr z,shifted
    ld a,[hl-]
    ld [de],a
    dec de
    jr shift_up
shifted:
    ld a,[$bc9e]
    call nth
    pop bc
    pop de
    ld a,c
    ld [hl+],a
    ld a,b
    ld [hl+],a
    ld a,e
    ld [hl+],a
    ld [hl],d
    ld hl,$bc9e
    inc [hl]
    jr kept_it
a_folder:
    ld hl,220               ; its place on the card
    add hl,sp
    ld c,20
    call far6
    ld a,e
    or a
    jr z,skip_it            ; an original Game Boy cannot play it
    ld a,[$bc9c]
    call nth
    ld d,h
    ld e,l
    push de
    ld a,[$bc9d]
    call nth
    ld d,h
    ld e,l
    pop hl
    ld b,4
    call move
kept_it:
    ld hl,$bc9d
    inc [hl]
skip_it:
    ld hl,$bc9c
    inc [hl]
    jp version
all_versions:
    call versions_left
trimmed:                    ; a = how many
    add sp,$7f
    add sp,$69
    ld e,a
    ld d,0
    ret

; The menu's "Hide GBCSYS" leaves that folder out of the top list; SYSTEM, which holds
; our art, goes with it. In Games, an original Game Boy leaves out GBC, which it cannot play,
; unless it is the only system or "Color games" is on (bit 0 of c135 is off). fff8 keeps the
; folder's id, for the favourites in it.
top_one:                    ; bc9d GBCSYS listed, bc9e the place + 1 of the one to leave out
    ld a,[$bc9c]
    ld hl,$bc9f
    cp [hl]
    jp z,top_done
    ld hl,sp+0
    ld d,h
    ld e,l
    call nth
    call get
    ld de,gbcsys
    ld hl,sp+0
    call same_name
    jr nz,not_menu
    ld a,1
    ld [$bc9d],a
not_menu:
    ld de,system
    ld a,[$bc86]
    or a
    jr z,not_shown
    ld de,color_system
not_shown:
    ld hl,sp+0
    call same_name
    jr nz,not_system
    ld a,[$bc9c]
    inc a
    ld [$bc9e],a
not_system:
    ld hl,$bc9c
    inc [hl]
    jp top_one
top_done:
    ld a,[$bc9d]
    or a
    jr nz,top_keep          ; GBCSYS is showing: so is SYSTEM
    ld a,[$bc9e]
    or a
    jr z,top_keep
    dec a
    call nth
    push hl
    ld de,$fff8
    ld b,4
    call move
    pop de
    ld a,[$bc86]
    or a
    jr z,leave_out
    ld a,[$c135]
    rra
    jr nc,top_keep
    ld a,[$bc9f]
    dec a
    jr z,top_keep
leave_out:
    ld a,[$bc9f]
    ld hl,$bc9e
    sub [hl]                ; entries after it move down one
    inc hl
    dec [hl]
    add a
    add a
    jr z,top_keep
    ld b,a
    ld hl,4
    add hl,de
    call move
top_keep:
    ld a,[$bc9f]
    call in_list
    jr trimmed
color_system:
    db "gbc",0


; A starts a game at once; Select (bcbf) shows its launch menu.
game_menu:                  ; in place of the menu's line picker: hl = picker, e = line picked
    ld a,[$bcbf]
    or a
    jr nz,ask
    ld a,[$bc86]
    cp 3
    jr c,ask                ; not among the games
    ld c,22                 ; "Select And Start", with the game's own choice read first
    jp far6
ask:
    ld a,2
    ldh [$a7],a             ; with a help line
    ld c,5                  ; spinner off, and add the box viewer if there is a box
    call far
    jp $b81d

; ---------------------------------------------------------------- the neighbours
; On a shelf, the games either side show 4 tiles of their cartridge, in greys (BG
; palette 3, tiles 0-87 of VRAM bank 1). ffbc-ffbf name hash, ffe1 which sides are
; up (1 left, 2 right), ffe2-ffe9 the palette they borrow.
shelf_art:                  ; de = the game's name; a = 0 when its picture is up
    push de
    call selected_ptr
    ld de,$ff81
    ld b,4
    call move
    ld a,[$bc86]
    ld [de],a
    ld c,3
    call far6               ; its star, and the line at the foot
    ld c,3
    call far9               ; an original Game Boy's columns, for a new picture
    pop de
    ld a,[$d692]
    cp 3
    jr nc,kept
    ld a,[$bc86]
    sub 3
    cp 2
    jp nc,art
    ld a,[$bc8c]
    cp 2
    jr nc,has_others
    ld a,[$bc8d]
    or a
    jp z,art                ; the only game here
has_others:
    call grey_system
    jr z,grey_others
    ld a,[$d692]
    or a
    jp nz,slide
    push de
    call load_sides         ; first: loading a file borrows the centre tiles' memory
    pop de
    call art
    or a
    jr nz,no_show
    call show_sides
    xor a
    ret
no_show:
    push af
    xor a
    ldh [$e1],a
    pop af
    ret

kept:                       ; the same cartridge with other neighbours
    push af
    call grey_system
    ld c,8
    call z,far9
    call grey_system
    call nz,numbers
    call clear_sides        ; first: a store's icon may use their palette then
    ld c,12
    call far9
    call flush
    pop af
    ldh [$ea],a
    xor a
    ld [$d692],a
    ld a,[$bc8c]
    dec a
    ld hl,$bc8d
    or [hl]
    ret z                   ; the only one here
    call load_sides
    ldh a,[$ea]
    ld e,a
    ld c,13
    call far7
    call grey_system
    call nz,show_sides
    xor a
    ldh [$ea],a
    call grey_system
    ld a,0
    ret nz
    ldh [$e1],a
    ret

grey_others:                ; an original Game Boy
    ld a,[$d692]
    or a
    jr nz,grey_move
    push de
    call load_sides
    pop de
    call art
    push af
    call plain_centre       ; the spinner turned where the picture's map does not reach
    pop af
grey_end:
    ld c,a
    xor a
    ld [$d692],a
    ldh [$e1],a
    ld a,c
    ret
grey_move:                  ; the same moved along: the picture that is up stays until then
    push af
    push de
    call flush
    pop de
    call art
    call grey_end
    pop bc
    or a
    ret nz
    ld a,2
    sub b                   ; one neighbour was the picture: load the other
    call one_only
    xor a
    jr grey_end
load_sides:
    xor a
    ldh [$e1],a
    call one_only
    ld a,1
one_only:                   ; a = 0 the game before, 1 the game after
    ld e,a
    call open_frame         ; an entry's name, then the FIL at 512
    ld a,e
    call one_side
    jp leave

open_frame:                 ; 772 bytes of stack, on 16 for the block copy; keeps de
    pop bc
    ld [$ffa8],sp
    ld hl,$fcf4
    add hl,sp
    ld a,l
    and $f0
    ld l,a
    ld sp,hl
    push bc
    ret

one_side:                   ; a = 0 the game before, 1 the game after
    push af                 ; the frame is now at sp+4
    call chosen
    pop af
    push af
    or a
    jr nz,after_it
    ld a,h
    or l
    jr nz,one_back
    call count
one_back:
    dec hl
    jr which
after_it:
    inc hl
    ld a,[$bc8c]
    cp l
    jr nz,which
    ld a,[$bc8d]
    cp h
    jr nz,which
    ld hl,0
which:
    call at_index
    push hl
    ld hl,sp+6
    ld d,h
    ld e,l
    pop hl
    call get
    ld a,e
    or a
    jp nz,side_done
    ld hl,sp+4
    ld d,h
    ld e,l
    call hash_name
    ld hl,516
    add hl,sp
    call open_art
    jr nz,side_done
    pop af
    push af
    add a
    add 2                   ; past the palettes and the other side's piece, to the first of this one
    ld b,a
    ld hl,$ce00
    call sectors
    jr nz,side_done
    call grey_system
    jr z,grey_side
    ld de,$8000
    pop af
    push af
    or a
    jr z,first_half
    ld de,$82c0
first_half:
    ld bc,512
    call to_vram
    push de
    call sector
    pop de
    jr nz,side_done
    ld bc,192
    call to_vram
    pop af
    push af
    ld e,a
    ld c,18                 ; the rest goes in the cache, for when it's in the middle
    call far7
side_up:
    pop af
    push af
    inc a
    ld hl,$ffe1
    or [hl]
    ld [hl],a
side_done:
    pop af
    ret
grey_side:
    xor a
    call grey_half
    call sector
    jr nz,side_done
    ld a,1
    call grey_half
    jr side_up
grey_half:                  ; a = which half of the side piece is in the buffer
    ld hl,sp+3              ; the side, under our return address
    add [hl]
    add [hl]
    ld e,a
    ld hl,$ce00
    ld c,7
    jp far9

in_cell:
    ld a,1
    ldh [$4f],a
    call vwait
    ld a,[hl+]
    ld [de],a
    xor a
    ldh [$4f],a
    ld a,[$d693]
    ld [de],a
    inc a
    ld [$d693],a
    ret

hash_name:                  ; de = a name: its hash to ffbc-ffbf
    ld a,[$bc86]
    ldh [$a4],a
    ld c,6
    jr far6
show_sides:                 ; a = 0 after it
    ld c,10
    call far6
    xor a
    ret
clear_sides:
    ld c,11
    jr far6

; ---------------------------------------------------------------- Left and Right
; The stock handlers move within a page of twelve; these go along the whole list.
step_right:
    call count
    ld a,h
    or l
    jp z,$a079
    ld a,[$c136]
    rra
    jr nc,may_wrap
    dec hl                  ; no wrapping: stop at the last
    ld a,[$bc84]
    cp l
    jr nz,may_wrap
    ld a,[$bc85]
    cp h
    jp z,$a079
may_wrap:
    ld hl,$bc84
    inc [hl]
    jr nz,no_high
    inc hl
    inc [hl]
no_high:
    call at_end
    call z,choose_first
    jp $a079

; ---------------------------------------------------------------- A to Z
; The stock menu lists a folder in the order the card holds it. After it has counted
; the entries, sort their ids by name. The sort works inside the list's own memory
; (1000 ids, 4000 bytes): each id grows into a record of the id and the start of the
; name, R bytes (13-44), then shrinks back. bc9c-bc9d n, bcbd R, bc9e-bc9f its end. The OS stops listing at
; 300 entries (SHELF_GAMES in patch_screen.py), so there is room for 13 bytes each.
count_sort:                 ; in place of the call that counts the folder
    call $b81d
    push de
    call sort_list
    pop de
    ld a,d
    or a
    ret nz
    or e
    ret z
    ld a,[$bc86]
    cp 4
    jr z,trim               ; a game's folder: its versions only
    cp 2
    ret nc
    or a
    jr z,trim               ; the top of the card: not SYSTEM
    call grey_system
    ret nz                  ; Games, on an original Game Boy: not GBC
trim:                       ; de = entries in the folder -> de = how many to show
    add sp,$80              ; 232 bytes for an entry
    add sp,$98
    ld hl,$bc9c             ; bc9c i, bc9d and bc9e below, bc9f count
    xor a
    ld [hl+],a
    ld [hl+],a
    ld [hl+],a
    ld [hl],e
    ld a,[$bc86]
    cp 4
    jp z,versions_only
    jp top_one

sort_list:                  ; de = how many
    call start_letters
    ld a,d
    or a
    jr nz,enough
    ld a,e
    cp 2
    ret c
enough:
    call sorted_before
    ret z
    ld hl,$bc9c             ; n; the OS's card reads leave this page alone
    ld a,e
    ld [hl+],a
    ld [hl],d
    ld hl,3984              ; room for the records; our flags sit above
    ld b,0
size:
    ld a,l
    sub e
    ld l,a
    ld a,h
    sbc d
    ld h,a
    jr c,sized
    inc b
    ld a,b
    cp 44
    jr c,size
sized:
    ld a,b
    ld [$bcbd],a
    add sp,$80              ; 230 bytes for one entry
    add sp,$9a
    call records
    call order
    call note_letters
    call ids_back           ; de = the end of the list
    add sp,$7f
    add sp,$67
    jp keep_shelf

records:                    ; a record is R-4 letters of the name, then the id
    ld hl,$bc9c
    ld e,[hl]
    inc hl
    ld d,[hl]
    push de
    call record             ; hl = where the last record ends
    ld d,h
    ld e,l
    call set_index
    pop hl
    add hl,hl
    add hl,hl
    push hl
    add hl,bc
    pop bc
ids_up:                     ; the ids to the end of that room: read first to last, as the
    dec hl                  ; card holds them, none is overwritten before its turn
    dec de
    ld a,[hl]
    ld [de],a
    dec bc
    ld a,b
    or c
    jr nz,ids_up
    ld h,d
    ld l,e
    ld de,$c6f3
record_next:                ; hl = id, de = its record
    push de
    push hl
    ld hl,sp+6              ; the entry, past these two and our return
    ld d,h
    ld e,l
    pop hl
    push hl
    call get
    pop bc
    pop de
    push bc
    call name_size
    ld hl,sp+4
keep_name:
    ld a,[hl]
    or a
    jr z,fill
    inc hl
    cp $61
    jr c,fill
    cp $7b
    jr nc,fill
    sub 32
fill:
    ld [de],a
    inc de
    dec b
    jr nz,keep_name
    pop hl
    ld b,4
    call move
    call list_over             ; both get there with the last
    jr nz,record_next
    ret

order:                      ; Shell sort, gaps n/2, n/4 ... 1: few moves however mixed
    ld a,[$bc9d]
    or a
    ld a,255
    jr nz,first_gap
    ld a,[$bc9c]
    srl a
first_gap:
    ld [$bcbe],a
    ld e,a
    ld d,0
    call record             ; hl = the first with one a gap before it
    ld a,c
    sub l
    ld c,a
    ld a,b
    sbc h
    ld b,a                  ; bc = the gap in bytes, negative
next_one:
    push hl
sort_down:
    ld d,h
    ld e,l                  ; de = this one
    add hl,bc               ; hl = the one a gap before
    ld a,l
    sub $f3
    ld a,h
    sbc $c6
    jr c,sunk
    push bc
    push hl
    call name_size
same_char:
    ld a,[de]
    cp [hl]
    jr c,swap
    jr nz,stays
    inc hl
    inc de
    dec b
    jr nz,same_char
stays:
    pop hl
    pop bc
sunk:
    pop hl
    ld a,[$bcbd]
    call further
    call list_over
    jr nz,next_one
    ld a,[$bcbe]
    srl a
    jr nz,first_gap
    ret
swap:                       ; what is before this letter is the same in both
    ld a,b
    add 4
    ld b,a
swap_byte:
    ld a,[de]
    ld c,a
    ld a,[hl]
    ld [de],a
    ld a,c
    ld [hl+],a
    inc de
    dec b
    jr nz,swap_byte
    pop hl
    pop bc
    jr sort_down

ids_back:                   ; first first: an id lands at or before its record
    ld de,$c6f3
    ld h,d
    ld l,e
back_one:
    call name_size
    call further
    ld b,4
    call move
    call list_over
    jr nz,back_one
    ret

name_size:                  ; a and b = how many letters a record has
    ld a,[$bcbd]
    sub 4
    ld b,a
    ret
further:                    ; hl + a
    add l
    ld l,a
    ret nc
    inc h
    ret
list_over:                  ; z when hl is where the last record ends
    ld a,[$bc9e]
    cp l
    ret nz
    ld a,[$bc9f]
    cp h
    ret

chosen:                     ; hl = which entry is selected
    ld a,[$bc84]
    ld l,a
    ld a,[$bc85]
    ld h,a
    ret
choose_first:
    xor a
    ld [$bc84],a
    ld [$bc85],a
    ret
vwait:                      ; until video memory is writable
    ldh a,[$41]
    and 2
    jr nz,vwait
    ret
header:                     ; "<parent> - <folder>", or the game whose versions these are
    cp 5
    ret nc                  ; inside a version
    cp 4
    jr z,game_line
    sub 2
    ld b,5
    call part
    ld a,[$bc86]
    dec a
    ld b,10
    jr top_line_end
game_line:
    ld a,3
    ld b,18
top_line_end:
    call part
    jp top_show

; The wait for a button pauses once a frame; while it does, the colours are rewritten.
unmark:                     ; forget the line colours
    ld c,3
    jr far
far6:                       ; the same for our code in parts 6, 7 and 9
    ld a,6
    jr far_to
far7:
    ld a,7
    jr far_to
far9:
    ld a,9
    jr far_to
frame:                      ; the same with the line colours, title and dot kept up
    ld c,8
far:                        ; c = which: run the code in part 8 of the menu file
    ld a,8                  ; bc00 up is swapped out with the rest; keeps hl and de
far_to:
    ldh [$87],a
    ld a,[$bd08]
    push af
    ldh a,[$87]
    ld [$bd08],a
    call route
    pop af
    ld [$bd08],a
    ret
route:                      ; each part has the address of its list of routines at bbfe
    push hl
    ld hl,$bbfe
    ld a,[hl+]
    ld h,[hl]
    ld l,a
    ld b,0
    add hl,bc
    add hl,bc
    ld a,[hl+]
    ld h,[hl]
    ld l,a
    pop bc
    push hl
    ld h,b
    ld l,c
    ret
move:                       ; b bytes from hl to de
    ld a,[hl+]
    ld [de],a
    inc de
    dec b
    jr nz,move
    ret

attr:
    push af
    inc sp
    call os_attr
    inc sp
    ret

four:
    ld [hl+],a
    inc a
    ld [hl+],a
    inc a
    ld [hl+],a
    inc a
    ld [hl+],a
    inc a
    ret
top_add:                    ; hl = another name for the top line
    ldh a,[$e0]
    ld c,a
    or a
    jr z,top_name
    push hl
    ld hl,top_dash
    call top_name
    pop hl
top_name:
    ld a,[hl+]
    or a
    jr z,top_added
    ld b,a
    ld a,c
    cp 20
    jr z,top_added
    ld d,$c1                ; row 0 of the text
    add $45
    ld e,a
    ld a,b
    ld [de],a
    inc c
    jr top_name
top_added:
    ld a,c
    ldh [$e0],a
    ret
top_dash:
    db " - ",0
top_show:                   ; along to the middle of row 0
    ldh a,[$e0]
    ld b,a
    add $45
    ld l,a
    ld h,$c1
top_rest:
    ld a,l
    cp $59
    jr z,top_whole
    ld [hl],$20
    inc l
    jr top_rest
top_whole:
    ld a,20
    sub b
    srl a
    ld b,a
    inc b
top_along:
    dec b
    jr z,top_done9
    ld hl,$c158             ; a space off its end, to its start
    ld de,$c157
top_letter:
    ld a,[de]
    ld [hl-],a
    dec e
    ld a,l
    cp $45
    jr nz,top_letter
    ld [hl],$20
    jr top_along
top_done9:
    xor a
    ldh [$e0],a
    ret
quiet:                      ; nothing to see on the way to the launch menu
    ld hl,slash+1
    ld c,18
    call far
    call top_show
    jp done
; The screen changes part way down: a list of up to five events in high memory, each run as
; its line ends. ffa6 points at the next: SCX, SCY, what to flip in LCDC, BGP, the line and the
; address of the one after. It waits for the end of the line's drawing, so the code it broke
; into still has time to write to video memory.
stat:
    push af
    push hl
    ld hl,$ff41
stat_drawing:
    bit 1,[hl]
    jr nz,stat_drawing
    ld l,$a6
    ld l,[hl]
    ld a,[hl+]
    ldh [$43],a
    ld a,[hl+]
    ldh [$42],a
    ldh a,[$40]
    xor [hl]
    ldh [$40],a
    inc l
    ld a,[hl+]
    ldh [$47],a
    ld a,[hl+]
    ldh [$45],a
    ld a,[hl]
    ldh [$a6],a
    pop hl
    pop af
    reti
copy_bytes:                 ; the end of the stock copy
    ld a,[hl+]
    ld [bc],a
    inc bc
    dec de
copy_left:
    ld a,d
    or e
    jr nz,copy_bytes
    ret
grey_system:                ; z on an original Game Boy
    ldh a,[$4f]
    inc a
    ret
at_end:                     ; z when the selected entry is past the last
    ld a,[$bc8c]
    ld hl,$bc84
    cp [hl]
    ret nz
    ld a,[$bc8d]
    inc hl
    cp [hl]
    ret
at_level:                   ; hl = the a'th id at hl
    add a
    add a
    ld c,a
    ld b,0
    add hl,bc
    ret
read_name:                  ; the selected entry to 4 in the caller's frame
    ld hl,sp+6
    ld d,h
    ld e,l
    jp selected
same_id:                    ; z when the ids at hl and de are the same; keeps bc
    push bc
    ld b,4
id_byte:
    ld a,[de]
    cp [hl]
    jr nz,differ
    inc de
    inc hl
    dec b
    jr nz,id_byte
differ:
    pop bc
    ret
fav_entry:                  ; hl = the a'th favourite to list, or an empty one; called from part 6
    ld b,a
    inc b
    ld c,33
    ld hl,favs-16
fav_next:
    ld de,16
    add hl,de
    dec c
    jr nz,fav_look
    ld hl,no_id-12
    ret
fav_look:
    push hl
    inc hl
    inc hl
    inc hl
    inc hl
    ld de,$fff8             ; in the system an original Game Boy leaves out?
    call same_id
    pop hl
    jr nz,fav_shown
    ld a,[$c135]
    rra
    jr c,fav_next
fav_shown:
    dec b
    jr nz,fav_next
    ret
console_switch:             ; hl = the switch only this console has: line colours or Color games
    ld hl,static
    call grey_system
    ret nz
    ld l,$35                ; c135, whose bit 0 is 0 when they are shown
    ret
sector_in:                  ; sector_at, from any part
    ld a,[$bd08]
    push af
    ld a,4
    ld [$bd08],a
    call sector_at
    pop bc
    ld a,b
    ld [$bd08],a
    ret

lines_in:                   ; the next sector to bc, by way of ce00; z when read
    push bc
    ld hl,$ce00
    call sector_in
    pop bc
    ret nz
    ld de,512
    call copy_bytes
    xor a
    ret
sectors:                    ; b sectors through the buffer at hl; z when read
    push bc
    call sector_at
    pop bc
    ret nz
    dec b
    jr nz,sectors
    ret

letter_of:                  ; a = a capital -> 1 to 26, 0 if it sorts before them, 27 if after
    sub $40
    jr c,before_a
    cp 27
    ret c
    ld a,27
    ret
before_a:
    xor a
    ret
bit_of:                     ; letter a of the 4 bytes at hl -> hl = its byte, a = its bit
    ld c,a
    rrca
    rrca
    rrca
    and 3
    add l
    ld l,a
    jr nc,bit_byte
    inc h
bit_byte:
    ld a,c
    and 7
    ld b,a
    inc b
    ld a,$80
bit_turn:
    rlca
    dec b
    jr nz,bit_turn
    ret
piece7:
; ---------------------------------------------------------------- the spinner
; A ring of dots, turned once per card read, so any wait shows movement. d690 = 0 off,
; else the step. Dots are tiles $7d-$7f of VRAM bank 1 (white, light, dim), palette 2.
on_read:                    ; in front of the OS's sector read
    push af
    push bc
    push de
    push hl
    ld a,[$d690]
    or a
    ld c,1
    call nz,far9
    pop hl
    pop de
    pop bc
    pop af
    add sp,$fc              ; the two instructions the jump replaced
    ld b,0
    jp $28e5
start_screen:                     ; a black screen, the name, and the ring turning; a = 0
    ld c,2
    call far9
    xor a
    ret
power_on:                   ; in place of starting the card: show the start screen first
    ld c,$80                ; our flags; nothing else uses this memory (and no interrupts yet)
    xor a
clear_flags:
    ldh [c],a
    inc c
    jr nz,clear_flags
    ld hl,$bc8f             ; not 0: the browser starts at the top of the card. After a game the OS runs
    ld [hl],h               ; again without its file being read, and it would go on from where it was:
    ld l,$9a                ; no settings, so c135 at 0 and nothing drawn by `frame`
    ld [hl],5               ; just switched on: see `boot`
    call start_screen
    call $09cc
    jp $2657
os_flush:
    ld a,[hl+]
    ld h,[hl]
    ld l,a
    jp hl
long_name:                  ; the title under the cartridge
    ld a,[$bc86]
    cp 3
    jr nz,named
    ld a,[$c136]
    bit 3,a
    jr z,its_name
    ld hl,slash+1           ; titles are switched off: an empty one
    jr say
named:
    cp 4
    jr nz,its_name
    ld hl,234               ; past our return: the entry's "is a folder" byte
    add hl,sp
    ld a,[hl]
    or a
    jr nz,its_name
    ld hl,original
    jr say
its_name:
    ld a,[$bc86]
    ldh [$a4],a
    ld hl,sp+6
    ld d,h
    ld e,l
    ld c,9
    call far7               ; hl = it without the tags its icons stand for
say:
    ld c,18
    jp far
rom_found:                  ; A on a shelf: play it, unless there are versions to choose from
    ld a,[$bc86]
    cp 4
    jr nz,play              ; already in a version's folder
    ld a,[$bcbf]
    or a
    jr nz,play              ; Select: the game's own options
    ld a,[$bc8c]
    cp 2
    jr c,play
    xor a                   ; show the versions shelf, on the first
    ld [$bc84],a
    ld [$bc9a],a
    jp $a30d
play:
    call drop
    ld a,3
    ld [$bc9a],a
    jp $a30d
piece8:
loading:                    ; in place of the first "Loading...": keep the game's name
    ld hl,sp+$29            ; the start routine's own argument, the file's entry
    ld a,[hl+]
    ld e,a
    ld d,[hl]
    ld c,4
    call far7
loading_again:              ; both print the name: the stock line, the ring under it, and then the name
    call $217a
    ld a,3                  ; the line's row less one: the stock one is where the ring goes
    call $1760
    ld c,3
    call far7
    jp $09cc
start_key:                  ; Start: our menu
    ld c,1
    call far6               ; e: 0 back to the shelf, 1 the EverDrive's menu, 2 a favourite
    ld a,1
    ld [$bc8e],a            ; as the stock menu leaves it
    ld a,e
    or a
    jp z,$a079
    dec a
    jr nz,to_favourite
stock_menu:
    ld bc,$0200
    ld hl,$0012
    jp $a2e5
to_favourite:               ; up to the top of the card, then down its path
    call path_in
    ld a,8
    ld [$bc9a],a
    jp $a079
climb:                      ; one folder up for each draw
    ld a,[$bc86]
    or a
    jr z,climbed
    call $b7ae
    jp $a30d
climbed:
    ld a,6
    ld [$bc9a],a
    jp walk
path_in:                    ; the path at d620 is the one to walk
    ld hl,$d620
    ld de,$ff94
    ld b,16
    call move
    ld a,6
    ld [$bc9a],a
    ret
sink:                       ; keeps de
    ld a,[$bc86]
    sub 3
    cp 2
    ret nc
    push de
    call clear_sides
    ld c,14
    call far
    pop de
    ret
set_colours:                ; 8 bytes at hl into palette 3
    ld a,$98
set_palette:
    ldh [$68],a
    ld b,8
set_colour:
    call vwait
    ld a,[hl+]
    ldh [$69],a
    dec b
    jr nz,set_colour
    ret
end_spin:                   ; a = 0: a picture covers the ring; else blank its place
    ld c,a
    ld a,[$d690]
    or a
    ret z
    xor a
    ld [$d690],a
    or c
    ret z
    jp plain_centre
piece10:
    jp stat                 ; the vector at 48: a line the screen was to stop at
count:                      ; hl = entries in the folder
    ld a,[$bc8c]
    ld l,a
    ld a,[$bc8d]
    ld h,a
    ret

cross:
    ld a,[$bc9a]
    ld [$bc9b],a
    call $b7ae              ; up to Games; the same direction moves to the next system
    jp $a30d

is_plain:                   ; nz when the line colours are switched off
    ld a,[static]
    or a
    ret

piece11:
sliding:                    ; e = the button; nz when it starts a slide
    ld a,[$d43c]
    cp $a5
    jr z,sliding_on         ; an original Game Boy's picture is up
    ld a,[$c136]
    bit 1,a
    jr nz,no_slide          ; animation is switched off
    ldh a,[$e1]
    cp 3
    jr nz,no_slide
sliding_on:
    ld a,e
    and $30
    ret z
    and $10
    ld a,1
    jr nz,this_way
    inc a
this_way:
    ld [$d692],a            ; 1 to the next game, $ff to the one before
    or a
    ret
no_slide:
    xor a
    ret

incoming:                   ; b = first column: the new picture into the other map
    ld de,$9c20             ; row 1
place:
    ld a,$80
    ld [$d693],a
    ld hl,attrs
in_row:
    ld c,0
in_col:
    push de
    ld a,b
    add c
    and 31
    or e
    ld e,a
    call in_cell
    pop de
    inc c
    ld a,c
    cp 10
    jr nz,in_col
    ld a,e
    add 32
    ld e,a
    ld a,d
    adc 0
    ld d,a
    ld a,[$d693]
    cp $ee                  ; all 110 cells placed
    jr nz,in_row
    ret
piece12:
other_map:                  ; 9C00 = the screen as it is, both banks, rows 0-17
    call open_frame
    ld hl,$9800
    ld de,$9c00
    ld bc,$c003             ; 3 times 192 bytes
    ld a,3
    call via_ram
    ld hl,$9800
    ld de,$9c00
    ld c,0
    ld a,3
    call via_ram
    jp leave
grey_cells:                 ; the picture's cells -> the grey tiles
    ld hl,$c145+25
    ld de,$2c00             ; d: columns 0-3, e: columns 6-9
    ld bc,$5863             ; b: column 4, c: column 5
cells_row:
    ld a,d
    call four
    ld d,a
    ld a,b
    ld [hl+],a
    inc b
    ld a,c
    ld [hl+],a
    inc c
    ld a,e
    call four
    ld e,a
    ld a,l
    add 10
    ld l,a
    ld a,h
    adc 0
    ld h,a
    ld a,c
    cp $6e
    jr nz,cells_row
    ret
piece14:
old_grey:                   ; the showing picture turns grey, the neighbours go
    call clear_sides
    ld hl,greys             ; palette 3 again: the old picture uses it
    call set_colours
    call open_frame
    ld hl,$9000             ; columns 6-9, 0-3, 4, 5 -> tiles 00, 2c, 58, 63
    ld de,$8000
    ld bc,$b001             ; a column is 176 bytes
    ld a,4
    call via_ram
    ld hl,$9400
    ld a,4
    call via_ram
    ld hl,$92c0
    ld a,1
    call via_ram
    ld hl,$96c0
    ld a,1
    call via_ram
    call grey_cells
    ld a,1
    ldh [$4f],a
    ld hl,$9825
    ld d,22
    ld a,$0b
    call box
    xor a
    ldh [$4f],a
    call flush
    jp leave

; Video memory to video memory, by way of the frame: a times b bytes (a multiple of 16) from
; hl to de, which move on. c = the banks: bit 0 to, bit 1 from. Just after open_frame only.
via_ram:
    ldh [$aa],a
    push bc
via_more:
    push de
    ld d,h
    ld e,l
    ld a,c
    rrca
    ldh [$4f],a
    ld hl,sp+6
four_in:                    ; four fit even when the line is about to end, at double speed
    call vwait
    ld a,[de]
    ld [hl+],a
    inc de
    ld a,[de]
    ld [hl+],a
    inc de
    ld a,[de]
    ld [hl+],a
    inc de
    ld a,[de]
    ld [hl+],a
    inc de
    ld a,b
    sub 4
    ld b,a
    jr nz,four_in
    pop hl
    push de
    ld d,h
    ld e,l
    ld hl,sp+2
    ld a,[hl+]
    ld c,[hl]
    ld b,0
    ld hl,sp+6
    call to_bank
    pop hl
    pop bc
    push bc
    ldh a,[$aa]
    dec a
    ldh [$aa],a
    jr nz,via_more
    pop bc
    ret
box:                        ; a over the picture's 10 x 11 cells from hl
    ld e,a
    ld b,11
box_row:
    ld c,5
box_cell:
    ldh a,[$41]
    and 2
    jr nz,box_cell
    ld a,e
    ld [hl+],a
    ld [hl+],a
    dec c
    jr nz,box_cell
    ld a,l
    add d
    ld l,a
    ld a,h
    adc 0
    ld h,a
    dec b
    jr nz,box_row
    ret

; ---------------------------------------------------------------- part 8 of the file
; Blank space at A768 of another 8 KB part, reached through `far`. Nothing here may touch
; bc00-bcff, which belongs to whichever part is mapped. Line colours are at D200: 32 bytes
; of the top state, 88 palettes (one a line, palettes 4-7 in turn), 4 averages, a mark.
; The list of games (c6f3, 4 bytes each) would reach it from 451 on, but the OS stops listing at 300.
piece15:
far5:                       ; the same for part 5
    ld a,5
    jp far_to
bank8:                      ; what `far` runs, by number
    dw paint,load_lines,slide_rows,lines_gone,combo,offer,view_run,lines_gone
    dw dot,file_open,read_one,save_list,name_get,save_settings,insert,rise,mirror_in
    dw blank_below,title_set,tick8,title_off,stops_off,help_stops
    dw view_set,show_view,wait_press,view_exit
lines_gone:                 ; 3
    xor a
    ld [$d500],a
    ldh a,[$4f]
    inc a
    ret nz
    ld c,11
    jp far9
; A magenta dot, 4 pixels square, near the top right corner while the line colours are
; switched off: sprite 0, showing tile $7f of bank 0, which no picture uses. Color only.
dot:                        ; 8: once a frame while a button is waited for
    call is_plain
    jr z,dot_paint
    ldh a,[$4f]
    inc a
    jr z,dot_paint          ; an original Game Boy has no line colours
    call blank_tick         ; the vertical blank: everything here may be written
    call mark
    jp store_only
dot_paint:
    call mark
    jp paint
blank_tick:                 ; the vertical blank, and the title a step on
    call $09c1
    jp tick8
marked_frame:               ; a viewer's frame, which ends in the vertical blank
    call view_frame
mark:                       ; show or hide the dot
    ldh a,[$4f]
    ld b,a
    inc a
    ret z
    call is_plain
    jr nz,mark_on
    ldh a,[$40]
    and $fd
    ldh [$40],a
    ret
mark_on:
    ldh a,[$40]
    bit 1,a
    jr nz,mark_colour
    ld hl,$fe00             ; sprites were off: whatever is in their table is not ours
no_sprite:
    ld [hl],0
    ld a,l
    add 4
    ld l,a
    cp $a0
    jr nz,no_sprite
mark_colour:
    xor a
    ldh [$4f],a
    ld hl,$87f0             ; four rows of four pixels, colour 3
    ld a,$f0
mark_row:
    ld [hl+],a
    bit 3,l
    jr z,mark_row
    xor a
mark_blank:
    ld [hl+],a
    bit 3,l
    jr nz,mark_blank
    ld a,b
    ldh [$4f],a
    ld a,$be                ; sprite palette 7, colour 3, stepping
    ldh [$6a],a
    ld a,$1f
    ldh [$6b],a
    ld a,$7c
    ldh [$6b],a
    ld hl,$fe00
    ld a,18                 ; 2 lines down
    ld [hl+],a
    ld a,162                ; and 2 in from the right
    ld [hl+],a
    ld a,$7f
    ld [hl+],a
    ld [hl],7
    ldh a,[$40]
    or 2                    ; sprites on
    ldh [$40],a
    ret
combo:                      ; e = the buttons; a lone Select waits to see what follows
    ld a,e
    cp 4
    ret nz
    ld a,60                 ; a second, as for B
    ldh [$93],a
held:
    push de
    call paint              ; one frame, with the colours kept up
    pop de
    call pad
    bit 3,a
    jr nz,switch
    bit 2,a
    ret z                   ; Select let go on its own: e is still Select
    ldh a,[$93]
    dec a
    ldh [$93],a
    jr nz,held
    inc a                   ; held down: its own menu, by way of Start's
    ldh [$88],a
    ld e,8
    ret
switch:
    ldh a,[$4f]
    inc a
    jr z,let_go             ; an original Game Boy has no line colours
    ld a,[static]
    xor 1
    ld [static],a
    ld a,[$d500]
    cp $53
    jr nz,let_go
    call vblank_line
    ld hl,$d4e0             ; the whole-picture palettes (painting puts the lines back)
    call four_palettes
let_go:
    call vblank_line
    call pad
    or a
    jr nz,let_go
    ld e,0
    ret
pad:                        ; a = A, B, Select, Start held (bits 0-3)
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
    ret
lines_on:                   ; z when there are line colours to show
    call is_plain
    ret nz
    ld a,[$d500]
    cp $53
    ret

load_lines:                 ; the next two sectors of the open art file -> D200
    ldh a,[$4f]
    inc a
    ld c,5
    jp z,far9               ; an original Game Boy has its picture by now: up it goes
    xor a
    ld [$d500],a
    ld bc,$d200
    call lines_in
    ret nz
    ld bc,$d400
    call lines_in
    ret nz
    ldh a,[$86]
    or a
    ret z
    call moving
    ret nz
    call vblank_line        ; it is about to rise: not to be seen until then
picture_black:              ; all in the paper's colour, in the vertical blank
    xor a
    ldh [$68],a
    ldh a,[$69]
    ld c,a
    ld a,$a0
    ldh [$68],a
    ld b,32
    ld a,c
black_picture:
    ldh [$69],a
    dec b
    jr nz,black_picture
    ret
read_one:                   ; de = buffer; z when read
    ld a,1
    push af
    inc sp
    ld hl,1
    push hl
    push de
    ld hl,$024a
    ld a,[hl+]
    ld h,[hl]
    ld l,a
    call go_hl
    add sp,5
    ld a,e
    or a
    ret
go_hl:
    jp hl

paint:                      ; one frame's colours, ending a little below the picture
    ldh a,[$4f]
    inc a
    jr z,blank_tick
    call lines_on
    jp nz,paint_store
    xor a
    ldh [$0f],a
paint_blank:
    ldh a,[$0f]
    and 1
    jr z,paint_blank
    call top_colours
    call tick8
    ld e,7
    call line_e
    ld hl,$d228             ; line 8 is in the top state already
    ld b,87
    ld e,$a8
    call stream
    jp paint_end

top_colours:                ; all four palettes, during vertical blank
    ld hl,$d200
four_palettes:              ; hl = 32 bytes
    ld a,$a0
    ldh [$68],a
    ld b,32
top_byte:
    ld a,[hl+]
    ldh [$69],a
    dec b
    jr nz,top_byte
    ret

stream:                     ; hl = palettes, e = first one's index, b = lines
    ld a,e
    ldh [$68],a
drawing:
    ldh a,[$41]
    and 3
    cp 3
    jr nz,drawing
blanking:
    ldh a,[$41]
    and 3
    jr nz,blanking
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,e
    add 8
    cp $c0
    jr nz,same_round
    ld a,$a0
same_round:
    ld e,a
    dec b
    jr nz,stream
    ret

slide_rows:                 ; rows 1-11 slide 88 pixels, the text above and below stays
    ld a,[$d692]
    cp 1
    ld c,8
    jr z,scrolling
    ld c,$f8
scrolling:
    ld d,0
    ld b,11
scroll_frame:
    ld a,d
    add c
    ld d,a
    push bc
    push de
    call vblank_line
    call lines_on
    call z,top_colours
    pop de
top_line:
    ldh a,[$44]
    cp 7
    jr nz,top_line
top_blank:
    ldh a,[$41]
    and 3
    jr nz,top_blank
    ld a,d
    ldh [$43],a
    call lines_on
    jr nz,unpainted
    push de
    ld hl,$d228             ; line 8 is in the top state already
    ld b,87
    ld e,$a8
    call stream
    pop de
unpainted:
    ldh a,[$44]
    cp 96
    jr nz,unpainted
    ldh a,[$de]
    or a
    jr nz,title_kept        ; the title's own interrupt has moved it back
    ldh [$43],a
title_kept:
    pop bc
    dec b
    jr nz,scroll_frame
    call vblank_line
    ldh a,[$40]
    and $f7                 ; back to the real screen, which now matches
    ldh [$40],a
    call lines_on
    ret nz
    ld hl,$d4e0             ; the whole-picture palettes, while the neighbours load
    jp four_palettes
blank_now:                  ; the vertical blank, or the start of the one we are in
    ldh a,[$44]
    sub 144
    cp 3
    jr nc,blank_now
    ret
vblank_line:
    ldh a,[$44]
    cp 144
    jr nz,vblank_line
    ret

; ---------------------------------------------------------------- in and out of the slot
; The picture's rows slide down behind the title and are cut off there. The rows of the
; screen map that the OS never writes, made blank, are shown above the picture as it goes.
moving:                     ; z when animation is on and there is a picture to move
    ld a,[$c136]
    and 2
    ret nz
    ld a,[$d500]
    cp $53
    ret nz
    xor a
    ret
insert:                     ; 14
    call moving
    ret nz
    ld c,13
    call far9               ; the icons go, and an original Game Boy's neighbours
    call stops_off          ; `band` watches the lines itself
    ld d,6
sinking:
    call band
    ld a,d
    add 6
    ld d,a
    cp 96
    jr c,sinking
    call vblank_line
    call grey_system
    call nz,picture_black
    call title_off
    call grey_system
    ld c,11
    call z,far9
    ld e,2
    ld c,5
    jp far7
rise:                       ; 15: once, after switching on
    ldh a,[$86]
    or a
    ret z
    call moving
    ld a,0
    ldh [$86],a
    jr nz,rise_icons
    ld e,3
    ld c,5
    call far7
    call stop_greys
    ld d,90
rising:
    call band
    ld a,d
    sub 6
    ld d,a
    jr nz,rising
    call vblank_line
    call grey_system
    jr z,rise_icons
    ld hl,$d4e0             ; the wait for a button puts the lines' colours back
    call four_palettes
rise_icons:                 ; they waited for it
    ld c,12
    jp far9
band:                       ; one frame with the picture d lines down; keeps d
    call grey_system
    jr z,band_number
    call blank_now
    ld hl,$d4e0
    call lines_on
    jr nz,band_colours
    ld hl,$d200
band_colours:
    call four_palettes
band_number:
    call grey_system
    jr nz,band_greys
    call blank_now
    ldh a,[$ee]
    ldh [$47],a
band_greys:
    ldh a,[$47]
    push af
    call grey_system
    jr nz,band_above
    ld e,6
    call line_e
band_above:
    ld e,7
    call line_e
    call grey_system
    jr nz,band_from
    ldh a,[$40]
    xor $18                 ; the picture's own map and tiles
    ldh [$40],a
    ld a,$1b
    ldh [$47],a
    ld a,[$d3dc]
    ldh [$43],a
band_from:
    ld a,184                ; line 8 shows line 192 of the map
    ldh [$42],a
    ld a,d
    cp 65
    jr c,band_picture
    ld e,71                 ; and so does line 72: the map has 8 rows to spare
    call line_e
    ld a,120
    ldh [$42],a
band_picture:
    ld a,d
    add 7
    ld e,a
    call line_e
    xor a
    sub d
    ldh [$42],a
    call grey_system
    jr z,band_foot
    call lines_on
    jr nz,band_foot
    ld a,95                 ; to line 102: it is cut off there
    sub d
    ld b,a
    ld hl,$d228
    ld e,$a8
    call stream
band_foot:
    ld e,103
    call line_e
    xor a
    ldh [$42],a
    ldh a,[$40]
    or $10
    and $f7
    ldh [$40],a
    pop af
    ldh [$47],a
    ldh a,[$cc]
    ldh [$43],a             ; the title's row
    ld a,5
    ldh [$42],a
    ld e,114
    call line_e
    xor a
    ldh [$43],a
    ld a,$f5
    ldh [$42],a
    ld e,119
    call line_e
    xor a
    ldh [$42],a
    ldh a,[$db]
    ldh [$47],a
    ret
blank_below:                ; 17: rows 24 to 31 of the map, once: nothing else uses them
    call grey_system
    ld e,$20
    jr z,below_fill
    ld a,1
    ldh [$4f],a
    ld e,0
    call below_fill
    xor a
    ldh [$4f],a
    ld e,$20
below_fill:
    ld hl,$9b00
below_byte:
    call vwait
    ld a,e
    ld [hl+],a
    ld a,h
    cp $9c
    jr nz,below_byte
    ret

; ---------------------------------------------------------------- the box viewer
; "View box art" in a game's Select menu. Each view is a ready-made screen from the card
; (see make_x7_box.py): whole faces, moved between with the d-pad, and a grid of zoomed
; screens for each: 5 by 5, but one column for a spine and one row for the top and
; underside. It is drawn in the other map, so the menu's own
; screen waits underneath. On the cart, part 8 cannot see bc00-bcff (the browser's
; variables are swapped out with part 4), so this works from a copy at d5e0, and the OS's
; file calls run with part 4 mapped, as they do for the cartridge art. Both are done by
; a few bytes that run from work memory, where no part switch can reach them.
; Working memory:
; d200 sector, d400 path, d430 face, d431 zoom, d432 column, d433 row, d434 screen being
; built, d440 the OS's file, d530 guard's copy, d550 the view's palettes, d590 the menu's.
offer:                      ; c = 5, from the launch menu: hl = its window, kept
    xor a
    ld [$d690],a
    push hl
    xor a                   ; upright: the last box may have been left tilted
    ld [$d5b6],a
    call hash_game
    jr nz,no_offer
    ld hl,sp+10             ; past hl, far's two words and game_menu's two returns
    ld a,[hl+]
    ld h,[hl]
    ld l,a
    ld de,$d620             ; the stock title and four lines, then ours
    ld b,10
    call copy_b
    ld a,$2a
    ld [$d67c],a
    call open_box
    ld bc,box_words
    ld a,0
    call z,add_line
    call man_rows
    ld bc,manual_words
    ld a,1
    call z,add_line
    call man_path
    ld hl,info_file
    call open_13
    ld bc,info_words
    ld a,3
    call z,add_line
    ld c,7
    call far6               ; the lines for "Favourite" and "In-game"
    ld hl,sp+10
    ld a,$20
    ld [hl+],a
    ld [hl],$d6
    ld de,picked
    ld hl,sp+8
    ld [hl],e
    inc hl
    ld [hl],d
no_offer:
    pop hl
    ret
add_line:                   ; a = what it does, bc = its words
    push af
    ld hl,$d67c
    ld e,[hl]
    inc [hl]
    inc [hl]
    ld d,$d6
    ld a,c
    ld [de],a
    inc de
    ld a,b
    ld [de],a
    inc de
    ld a,4                  ; the lines one apart: there may be eight
    ld [de],a
    inc de
    xor a
    ld [de],a
    ld a,e
    sub $2d                 ; 0, 2, 4, 6
    srl a
    add $74
    ld l,a
    ld h,$d6
    pop af
    ld [hl],a
    ret
info_file:
    db "/GAMEINFOTXT",0

view_run:                   ; c = 6: a line past the stock four was picked, e = which
    ld a,e
    sub 4
    cp 5
    ret nc
    add $74
    ld l,a
    ld h,$d6
    ld a,[hl]               ; 0 the box, 1 the manual, 2 favourite, 3 about the game
    ld [$d439],a
    cp 2
    jr c,to_view
    call hash_game
    ret nz
    ld a,[$d439]
    ld c,4
    rra
    jp nc,far6
    ld c,19
    jp far6
to_view:
    call hash_game
    ret nz
    ld a,4                  ; the zoom grid's last column and row; a manual's are its own
    ld [$d5ba],a
    ld [$d5bb],a
    xor a
    ld [$d5bc],a            ; the first page
    ld [$d432],a
    ld [$d433],a
    ld a,[$d439]
    or a
    jr z,box_grid
    call man_rows
    ret nz
    ld a,2
    ld [$d5ba],a
box_grid:
    call view_set
first_view:
    call show_view
    jp nz,view_exit
view_loop:
    call wait_press         ; a = A, B, Select, Start, Right, Left, Up, Down
    ld c,a
    bit 2,c
    jr z,not_switch
    bit 3,c
    jr nz,flip_lines
    ld a,c                  ; what was already held counts too
    jr held_now
select_held:                ; Select+Start switches the line colours here too
    call view_frame
    call buttons
held_now:
    bit 3,a
    jr nz,flip_lines
    ld c,a
    and $30
    jr z,no_page
    ld a,[$d439]
    or a
    jp nz,man_turn
no_page:
    ld a,c
    bit 2,a
    jr nz,select_held
    jp view_loop
flip_lines:
    ldh a,[$4f]
    inc a
    jp z,view_loop          ; an original Game Boy has none
    ld a,[static]
    xor 1
    ld [static],a
    xor a
    ld [$d5b1],a            ; drawn afresh,
    ld [$d5b2],a            ; from the other turning data
    jp redraw
not_switch:
    ld a,[$d431]
    or a
    jp nz,zoomed
    bit 1,c
    jr z,not_back
    ld a,[$d5b2]            ; with nothing to turn, the picture is all there is
    cp 2
    jp z,view_exit
    ld a,[$d5b8]
    or a
    jp z,view_exit
not_back:
    ld a,[$d439]
    or a
    jr z,box_whole
    bit 0,c
    jp nz,zoom_in
    jp man_turn
box_whole:
    ld a,[$d5b8]
    or a
    jr z,box_moves
    ld a,c                  ; a face's picture is up
    rra
    jp nc,box_again
    ld hl,$0404             ; its grid's last row and column: 5 by 5,
    ld a,[$d5b6]
    or a
    jr z,zoom_side
    ld h,0                  ; but one row for the top and underside,
zoom_side:
    ld a,[$d430]
    and 1
    jr z,zoom_grid
    ld l,0                  ; and one column for a spine
zoom_grid:
    ld a,l
    ld [$d5ba],a
    ld a,h
    ld [$d5bb],a
zoom_in:
    ld a,1
    ld [$d431],a
    xor a
    ld [$d432],a
    ld [$d433],a
    jp redraw
box_moves:
    bit 0,c
    jr z,turning
    ld hl,$d5b6             ; the side that shows the most: the top or underside only when
    ld a,[hl]               ; it is right over,
    cp 36
    jr z,face_on
    ld [hl],0
    ld hl,$d5b0             ; a spine from the last angle before it to the first after
    ld a,[$d430]
    and 1
    add a
    add a
    add [hl]
    ld [hl],0
    cp 6
    jr c,face_on
    ld b,1
    call next_face
face_on:
    ld a,1
    ld [$d5b8],a
redraw_near:
    jp redraw
turning:                    ; faces: 0 front, 1 right, 2 back, 3 left
    ld a,c
    and $30
    jr z,tilting
    ld a,[$d5b6]
    or a
    jp nz,stand_up
turn_side:
    bit 4,c
    jp nz,right_turn
    jp left_turn
tilting:
    ld a,c
    and $c0
    jp z,view_loop
    ld [$d5bf],a            ; the button, to see if it is held
    ld a,[$d430]            ; from the front or back only
    and 1
    ld b,a
    ld a,[$d5b0]
    or b
    call nz,to_face
    ld a,[$d5bf]
    rlca                    ; 1 for Down
    and 1
    ld b,a
    ld a,[$d5b6]
    or a
    jr nz,tilted
    ld a,b
    ld [$d5b7],a
    push bc
    call tilt_start
    pop bc
    jp nz,view_loop         ; no art for it
tilted:
    ld a,[$d5b7]
    cp b
    ld a,1
    jr z,tilt_way
    ld a,$ff
tilt_way:
    ld [$d5b9],a
tilt_step:                  ; 15 degrees, 2.5 a frame, and on while the button is held
    ld a,6
tilt_far:
    ld [$d5be],a
tilt_more:                  ; the lines are worked out below the box: there is no time above it
    call tilt_show
    ld a,[$d5b9]
    ld hl,$d5b6
    add [hl]
    cp 37
    jp z,view_loop          ; all the way over
    ld [hl],a
    or a
    jr z,upright
    call tilt_rows
    ld hl,$d5be
    dec [hl]
    jr nz,tilt_more
    call buttons
    ld hl,$d5bf
    and [hl]
    jr nz,tilt_step
    jp view_loop
upright:
    call tilt_end
    ld a,[$d5bf]
    and $30
    jp z,view_loop
    ld c,a                  ; Left or Right stood it up: now a step that way
    jr turn_side
zoomed:
    ld a,c
    and 3
    jr z,panning
    xor a
    ld [$d431],a
    jp redraw
panning:                    ; d432 the column, d433 the row
    ld hl,$d432
    ld a,[$d5ba]
    bit 4,c
    jr nz,pan_more
    bit 5,c
    jr nz,pan_less
    inc hl
    ld a,[$d5bb]
    bit 6,c
    jr nz,pan_less
    bit 7,c
    jp z,view_loop
pan_more:
    cp [hl]
    jp z,view_loop
    inc [hl]
    jr redraw
pan_less:
    ld a,[hl]
    or a
    jp z,view_loop
    dec [hl]
redraw:
    call show_view
    jp z,view_loop
    ld hl,$d431             ; no zoomed screens for this side: the whole of it again
    ld a,[hl]
    or a
    jp z,view_loop
    ld [hl],0
    jr redraw

view_set:                   ; 23: a viewer is about to use the screen
    ld c,4                  ; a viewer has the cache's memory for its own
    call far5
    xor a
    ld [$d500],a
    ld hl,$d436
    ld [hl+],a
    ld [hl+],a
    ld hl,$d5b0
    ld [hl+],a
    ld [hl+],a
    ld [hl+],a
    ld l,$b6
    ld [hl+],a
    inc l
    ld [hl],a               ; and d5b8. hash_game has seen to d430 and d431
    ldh a,[$4f]
    inc a
    jr z,grey_view          ; original Game Boy
    call vblank_line
    ld hl,$d590
    ld c,0
save_pal:
    ld a,c
    ldh [$68],a
    ldh a,[$69]
    ld [hl+],a
    inc c
    ld a,c
    cp 32
    jr nz,save_pal
    ld hl,$8800             ; the menu's lettering 80-ff, kept at 9000 where only the
    ld de,$9000             ; cartridge greys live, and those are loaded at every draw
    jp font_copy
grey_view:
    ldh a,[$47]
    ld [$d43b],a
    ret

view_exit:                  ; the launch menu closes next, and the shelf is drawn again
    ldh a,[$4f]
    inc a
    jp z,grey_exit
    call black_all
    xor a
    ld [$d5b4],a            ; spin.asm's code is not needed any more
    ldh [$42],a             ; a tilted box leaves the screen scrolled
    ldh [$43],a
    call vblank_line
    ldh a,[$40]
    and $f7
    ldh [$40],a
    ld hl,$9000             ; the lettering back
    ld de,$8800
    call font_copy
    call vblank_line
    ld hl,$d590
    ld a,$80
    ld b,32
    call put_pal
shelf_again:
    ld a,1
    ld [$d690],a            ; the ring turns until the shelf is up
    ldh a,[$e1]
    or a
    ret z
    ld a,1                  ; not 3: no slide, and the neighbours get cleared
    ldh [$e1],a
    jp mirror_out

grey_white:                 ; all black while tiles change under the screen
    ldh a,[$4f]
    inc a
    ret nz
    ld a,$ff
    ldh [$47],a
    ret
grey_exit:                  ; put back what the screens were loaded over: blank tiles and
    call grey_white         ; the lettering, made from the ROM as the menu makes it
    xor a                   ; a turned or tilted box leaves the screen scrolled
    ldh [$42],a
    ldh [$43],a
    ldh a,[$40]
    or $10
    and $f7
    ldh [$40],a
    ld hl,$8000
    call blank_tiles
    ld hl,$8800
    call blank_tiles
    ld c,0
    call far7               ; the letters, 8200 and 8a00
    ld hl,$9000
    ld b,4                  ; 9000-97ff
grey_blanks:
    call blank_tiles
    dec b
    jr nz,grey_blanks
    ld a,[$d43b]
    ldh [$47],a
    jr shelf_again
blank_tiles:                ; 512 bytes from hl
    push bc
    ld bc,512
blank_byte:
    call vwait
    xor a
    ld [hl+],a
    dec bc
    ld a,b
    or c
    jr nz,blank_byte
    pop bc
    ret

; An original Game Boy's screen is 360 tiles, more than one way of numbering them reaches:
; the top 9 rows count from 8000 and the rest, from line 72, from 9000.
grey_box:                   ; the file is the 360 tiles as they go to 8000-8e7f, 9000-97ff
    ld de,$8000
    ld c,12
grey_sector:
    push bc
    push de
    ld de,$d200
    call read_one
    pop de
    pop bc
    ret nz
    ld hl,$d200
    push bc
    ld bc,512
grey_byte:
    ld a,d
    cp $98
    jr z,grey_filled        ; the rest of the last sector is padding
    call vwait
    ld a,[hl+]
    ld [de],a
    inc de
    ld a,d
    cp $8e
    jr nz,grey_next
    ld a,e
    cp $80
    jr nz,grey_next
    ld de,$9000
grey_next:
    dec bc
    ld a,b
    or c
    jr nz,grey_byte
grey_filled:
    pop bc
    dec c
    jr nz,grey_sector
    ld hl,$9c00             ; numbers 0-231, then 0-127
    ld e,0
    ld b,18
grey_row:
    ld c,20
grey_cell:
    call vwait
    ld a,e
    ld [hl+],a
    inc e
    ld a,e
    cp 232
    jr nz,grey_numbered
    ld e,0
grey_numbered:
    dec c
    jr nz,grey_cell
    ld a,l
    add 12
    ld l,a
    ld a,h
    adc 0
    ld h,a
    dec b
    jr nz,grey_row
    xor a
    ldh [$42],a
    ldh [$43],a
    call vblank_line
    ldh a,[$40]
    or $18
    ldh [$40],a
    ld a,$e4
    ldh [$47],a
    ld a,3
    ld [$d437],a
    xor a
    ret
grey_frame:                 ; one frame, changing the numbering at line 72
    ldh a,[$44]
    cp 71
    jr nz,grey_frame
    call hblank_next
    ldh a,[$40]
    and $ef
    ldh [$40],a
    call vblank_line
    ldh a,[$40]
    or $10
    ldh [$40],a
    ret
font_copy:                  ; 2 KB of bank 0 video memory from hl to de
    xor a
    ldh [$4f],a
    ld bc,2048
font_byte:
    call vwait
    ld a,[hl+]
    push af
    call vwait
    pop af
    ld [de],a
    inc de
    dec bc
    ld a,b
    or c
    jr nz,font_byte
    ret
top_pals:                   ; a flat face's colours at the top
    call vblank_line
    ld hl,$d550
    ld a,$80
    ld b,64
put_pal:                    ; a = first index, b = bytes, from hl
    ldh [$68],a
put_byte:
    ld a,[hl+]
    ldh [$69],a
    dec b
    jr nz,put_byte
    ret
black_all:
    call vblank_line
    ld a,$80
    ldh [$68],a
    ld b,64
black_byte:
    xor a
    ldh [$69],a
    dec b
    jr nz,black_byte
    ret                     ; z

wait_press:                 ; all buttons up, then one down; a = what is held
    call marked_frame
    call buttons
    or a
    jr nz,wait_press
pressed:
    call marked_frame
    call buttons
    or a
    jr z,pressed
    ret
view_frame:                 ; one frame; a flat face has a palette rewritten on each line
    ld a,[$d437]
    or a
    jp z,vblank_line
    cp 3
    jp z,grey_frame
    cp 4
    jr nz,not_tilted
    call tilt_show
    jp vblank_line
not_tilted:
    cp 2
    jr nz,flat_frame
turned_frame:
    call turn_poll
    ldh a,[$44]
    cp 144
    jr nz,turned_frame
    ret
flat_frame:
    call top_pals
    ld a,$88                ; line 1 rewrites palette 1, and round the eight from there
    ldh [$68],a
line_top:
    ldh a,[$44]
    or a
    jr nz,line_top
    ld c,3                  ; 48 lines to each of work RAM banks 3 to 5, above the turning
line_bank:                  ; columns: no stack while one of those is mapped
    ld a,c
    ldh [$70],a
    ld hl,$de00
    ld b,48
    cp 5
    jr nz,line_draw
    dec b                   ; line 143 is the last
line_draw:
    ldh a,[$41]
    and 3
    cp 3
    jr nz,line_draw
line_blank:
    ldh a,[$41]
    and 3
    jr nz,line_blank
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    dec b
    jr nz,line_draw
    inc c
    ld a,c
    cp 6
    jr nz,line_bank
    ld a,1
    ldh [$70],a
    ret
buttons:
    ld a,$20
    ldh [$00],a
    ldh a,[$00]
    ldh a,[$00]
    ldh a,[$00]
    ldh a,[$00]
    cpl
    and $0f
    swap a
    ld c,a
    ld a,$10
    ldh [$00],a
    ldh a,[$00]
    ldh a,[$00]
    ldh a,[$00]
    ldh a,[$00]
    cpl
    and $0f
    or c
    ld c,a
    ld a,$30
    ldh [$00],a
    ld a,c
    ret

hash_game:                  ; z when in a game's folder, its name's hash at d60c-d60f
    call mirror_in
    ld a,[$d5e2]            ; depth 4 is the game's folder, 5 a version's
    sub 4
    cp 2
    jr c,in_a_game
    or 1
    ret
in_a_game:
    ld hl,$d608             ; the game folder's own id (bcac)
    ld de,$d200
    call name_at
    ret nz
    ld de,$d200
    ld c,8
    call far6
    call mirror_in
    xor a
    ld [$d430],a
    ld [$d431],a
    ret
name_get:                   ; the entry whose id is at d670, to d400; e = 0 when read
    ld hl,$d670
    ld de,$d400
name_at:
    push de
    ld e,[hl]
    inc hl
    ld d,[hl]
    inc hl
    ld c,[hl]
    inc hl
    ld b,[hl]
    push bc
    push de
    ld hl,$024e
    call os4
    add sp,6
    ld a,e
    or a
    ret

os4:                        ; call the OS table's entry at hl with part 4 mapped; args as usual
    ld a,[hl+]
    ld h,[hl]
    ld l,a
    ld a,l
    ld [$d64f],a
    ld a,h
    ld [$d650],a
    jp $d640
on4_os:                     ; run from d640; keeps the OS's result in e
    db $d1                  ; pop de: where to return to
    db $7b,$ea,$60,$d6
    db $7a,$ea,$61,$d6
    db $3e,4,$ea,$08,$bd
    db $cd,0,0
    db $3e,8,$ea,$08,$bd
    db $21,$60,$d6,$2a,$66,$6f,$e9

mirror_in:                  ; bc84-bcb3 as part 4 has them, to d5e0
    ld hl,on4_os
    ld de,$d640
    ld b,29
    call copy_b
    ld hl,on4
    ld de,$d5c0
    ld b,14
    call copy_b
    ld hl,move
    call aim
    ld hl,$bc84
    ld de,$d5e0
    ld b,$31
    call $d5c0
    ld hl,$ffbc             ; and the hash
    ld de,$d60c
    ld b,4
    jp copy_b
mirror_out:                 ; the selection and the side flags back again
    ld hl,move
    call aim
    ld hl,$d5e0
    ld de,$bc84
    ld b,2
    jp $d5c0
aim:                        ; hl = what the copy at d5c0 calls
    ld a,l
    ld [$d5c6],a
    ld a,h
    ld [$d5c7],a
    ret
on4:                        ; run from d5c0: call that with part 4 mapped, then part 8 again
    db $3e,4                ; ld a,4
    db $ea,$08,$bd          ; ld [$bd08],a
    db $cd,0,0              ; call
    db $3e,8                ; ld a,8
    db $ea,$08,$bd          ; ld [$bd08],a
    db $c9                  ; ret

show_view:                  ; the screen for d430-d433; nz when there is no such file
    xor a
    ld [$d437],a
    ld a,[$d439]
    or a
    jp nz,man_show
    ld a,[$d5b8]
    or a
    jr nz,face_picture
    call box_draw
    ret z
    ld a,1                  ; no turning data: the faces' pictures only
    ld [$d5b8],a
face_picture:
    call grey_white
    call open_box
    ret nz
    xor a
    ld [$d5b1],a            ; the turning screen's tiles are about to go
    ld a,1
    ld [$d436],a
    jp read_box
open_13:                    ; open the file whose name's last 13 letters are at hl, and read a sector
    ld b,13
    call copy_b
    call open_file
    ret nz
    ld de,$d200
    jp read_one
open_box:                   ; z when the file for d430-d433 is open
    call box_path
    ld hl,box_file
    ldh a,[$4f]
    inc a
    jr nz,colour_file
    ld hl,grey_file
colour_file:
    call is_plain
    jr z,named_file
    ldh a,[$4f]
    inc a
    jr z,named_file
    ld hl,steady_file
named_file:
    ld b,7
    call copy_b
    ld a,[$d5b6]
    or a
    ld a,[$d430]
    jr z,side_letter
    ld a,[$d5b7]            ; tilted right over: 4 the top, 5 the underside
    add 4
side_letter:
    ld c,a
    ld b,0
    ld hl,face_letters
    add hl,bc
    ld a,[hl]
    ld [de],a
    inc de
    ld a,[$d431]
    or a
    ld a,$5a                ; Z, the whole face (A to Y are the zoom grid)
    jr z,have_letter
    ld a,[$d433]
    ld c,a
    add a
    add a
    add c
    ld c,a
    ld a,[$d432]
    add c
    add $41
have_letter:
    ld [de],a
    inc de
    ld hl,box_end
    ld b,4
    call copy_b

open_file:                  ; open the file named at d400; z when open
    call put_away
    xor a
    call raw_open
    push af
    call bring_back
    pop af
    or a
    ret
put_away:                   ; opening a file uses the list and the folder's state
    ld c,15                 ; and runs over spin.asm's code
    call far7
    ld a,$90
put_away_at:                ; a = 98: an original Game Boy's turning box is at 9000
    push af
    ld hl,$c2df
    ld de,$d530
    ld b,20
    call copy_b
    ld hl,$c6f3
    pop de
    ld e,0
    jp park
bring_back:
    ld c,16
    call far7
    ld a,$90
bring_back_at:
    push af
    ld hl,$d530
    ld de,$c2df
    ld b,20
    call copy_b
    pop hl
    ld l,0
    ld de,$c6f3
    jp park
raw_open:                   ; a = 0 to read, 1 to write, 8 to make a new one
    ld l,a
    ld h,0
    push hl
    ld hl,$d440
    push hl
    ld hl,$d400
    push hl
    ld hl,$0248
    call os4
    add sp,6
    ld a,e
    or a
    ret
file_open:                  ; 9: the file named at d400; e = 0 when open
    call mirror_in
    call open_file
    ld e,a
    ret
save_settings:              ; 13: the OS's own settings file, whose spare end is ours
    call mirror_in
    call put_away
    ld hl,$020a
    call os4
    jr bring_back
save_list:                  ; 11: the favourites, from d200
    call mirror_in
    ld hl,list_file
    ld de,$d400
    ld b,23
    call copy_b
    call put_away
    ld a,1
    call raw_open
    jr z,list_open
    ld a,8
    call raw_open
    jr nz,bring_back
list_open:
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
    jr bring_back
list_file:
    db "/GBCSYS/favourites.bin",0

read_box:
    ldh a,[$4f]
    inc a
    jp z,grey_box
    call black_all
    ld de,$d200
    call read_one
    ret nz
    ld hl,$d200
    ld de,$d550
    ld b,64
    call copy_b
    ld hl,$d240             ; 360 cells: tile number and attributes
    ld de,$9c00
    xor a
    ld [$d434],a            ; low byte of the tile's number
    ld c,0                  ; 1 from tile 256 on
map_row:
    ld b,20
map_cell:
    push hl
    ld hl,$d434
    ld a,c
    or a
    ld a,[hl]
    jr z,low_tile
    add $80                 ; tiles 256 on are bank 0's 80 on
low_tile:
    inc [hl]
    jr nz,same_bank
    inc c
same_bank:
    pop hl
    push af
    xor a
    ldh [$4f],a
    call vwait
    pop af
    ld [de],a
    ld a,1
    ldh [$4f],a
    call vwait
    ld a,[hl+]
    ld [de],a
    inc de
    dec b
    jr nz,map_cell
    ld a,e
    add 12
    ld e,a
    jr nc,no_carry
    inc d
no_carry:
    ld a,d
    cp $9e                  ; 18 rows of 32 end at 9e40
    jr c,map_row
    ld a,e
    cp $40
    jr c,map_row
    ld hl,$8000             ; tiles 0-255, bank 1
    ld a,1
    ld c,8
    call tile_sectors
    ret nz
    ld hl,$8800             ; the rest, bank 0
    xor a
    ld c,4
    call tile_sectors
    ret nz
    call is_plain
    jr nz,no_lines          ; the plain picture's file ends here
    ld c,3                  ; then the palettes for lines 1 to 143, to banks 3 to 5
line_sector:
    push bc
    ld de,$d200
    call read_one
    pop bc
    ret nz
    ld de,$de00
    call across_banks
    inc c
    ld a,c
    cp 6
    jr nz,line_sector
no_lines:
    xor a
    ldh [$4f],a
    ldh [$42],a
    ldh [$43],a
    call top_pals
    ldh a,[$40]
    or $08
    ldh [$40],a
    ld a,[static]
    xor 1                   ; 1 = paint its lines
    ld [$d437],a
    xor a
    ret

tile_sectors:               ; c sectors to hl in VRAM bank a; nz when a read fails
    ld b,a
tile_sector:
    push bc
    push hl
    ld de,$d200
    call read_one
    pop hl
    pop bc
    ret nz
    ld a,b
    ldh [$4f],a
    ld de,$d200
    push bc
    ld bc,512
tile_byte:
    call vwait
    ld a,[de]
    inc de
    ld [hl+],a
    dec bc
    ld a,b
    or c
    jr nz,tile_byte
    pop bc
    xor a
    ldh [$4f],a
    dec c
    jr nz,tile_sector
    ret

park:                       ; 4 bytes for each of the folder's entries, hl to de (bank 1)
    ld a,1
    ldh [$4f],a
    ld a,[$d5e8]
    ld c,a
    ld a,[$d5e9]
    ld b,a
    sla c
    rl b
    sla c
    rl b
park_byte:
    ld a,b
    or c
    jr z,parked
    call vwait
    ld a,[hl+]
    ld [de],a
    inc de
    dec bc
    jr park_byte
parked:
    xor a
    ldh [$4f],a
    ret
copy_b:                     ; b bytes from hl to de
    ld a,[hl+]
    ld [de],a
    inc de
    dec b
    jr nz,copy_b
    ret
nibble:                     ; low nibble of a -> [de+]
    and $0f
    cp 10
    jr c,nibble_digit
    add 7
nibble_digit:
    add $30
    ld [de],a
    inc de
    ret
box_dir:
    db "/SYSTEM/SLOT/BOXES/X7/"
box_file:
    db "/SCREEN"
grey_file:
    db "/SHADES"
box_end:
    db "BIN",0
steady_file:
    db "/STEADY"
flat_turn_file:
    db "/TURNFLATBIN",0
face_letters:
    db "FRBLTU"

box_path:                   ; /SYSTEM/SLOT/BOXES/X7/<hash> at d400; de = its end
    ld hl,box_dir
    ld de,$d400
    ld b,22
    call copy_b
    ld hl,$d60f
    ld b,4
box_hex:
    ld a,[hl-]
    ld c,a
    swap a
    call nibble
    ld a,c
    call nibble
    dec b
    jr nz,box_hex
    ret

; ---------------------------------------------------------------- the turning box
; Left and Right go round in 15 degree or so steps: each face, then six angles to the next, worked out here from TURNDATA.BIN. The faces are held as
; columns in work RAM banks 2-7, which the menu never uses. Working memory: d5b0 step
; (0 flat), d5b1 turning screen set up, d5b2 faces loaded (1) or missing (2), d5b3 which
; half of the map shows, d5b4/5 loading counters, d620-2a this step's figures, d62b
; column, d62c left margin, d62d big face, d62e u, d630 height, d632 height mapped,
; d634 this column, d636 row count. c700 eight columns being drawn, c800 the
; face's column, c900 which of its rows goes on each line (the list, parked meanwhile).
right_turn:
    ld a,[$d5b0]
    inc a
    cp 7
    jr c,angled
    ld b,1
    call next_face
    xor a
    jr angled
left_turn:
    ld a,[$d5b0]
    dec a
    cp $ff
    jr nz,angled
    ld b,3
    call next_face
    ld a,6
angled:
    ld [$d5b0],a
    ld a,[$d5b2]
    dec a
    call z,draw_step
    jp view_loop
next_face:
    ld a,[$d430]
    add b
    and 3
    ld [$d430],a
    ret
box_draw:                   ; the box as d430, d5b0 and d5b6 have it; z when it can be drawn
    ld a,[$d5b1]
    or a
    call z,black_all
    call z,grey_white
    ld a,[$d5b2]
    or a
    call z,load_ring
    ld a,[$d5b2]
    dec a
    ret nz
    call draw_step
    ld a,[$d5b6]
    or a
    call nz,tilt_start
    xor a
    ret

load_turn:
    ld a,2
    ld [$d5b2],a
    ld [$d5b5],a            ; not 1: nothing to tilt yet
    call grey_system
    jr nz,turn_colour
    call grey_turn_open     ; read as it is drawn, for want of memory
    ret nz
    ld a,1
    ld [$d5b2],a
    ld [$d5b5],a
    ret
turn_colour:                ; spin.asm turns it smoothly, if the card has the file
    call box_path
    ld hl,turn_code
    ld de,$d415
    call open_13
    call z,$d200
    ret z
turn_steps:
    call box_path
    ld hl,turn_file
    call is_plain
    jr z,turn_named
    ld hl,flat_turn_file
turn_named:
    call open_13
    ret nz
    ld c,2                  ; the faces' palettes, 96 bytes each
    ld de,$de00
    call across_banks
    ld a,2
    ld [$d5b4],a
    ld de,$d000
fill_bank:
    ld a,7
    ld [$d5b5],a
fill_sector:
    push de
    ld de,$d200
    call read_one
    pop de
    ret nz
    ld hl,$d200
    call half_sector
    ld hl,$d300
    call half_sector
    ld hl,$d5b5
    dec [hl]
    jr nz,fill_sector
    ld de,$d000
    ld hl,$d5b4
    inc [hl]
    ld a,[hl]
    cp 8
    jr c,fill_bank
    ld a,1
    ld [$d5b2],a
    ld c,6                  ; the top to bank 6 and the underside to 7: 24 tiles, 2 palettes
end_sector:
    push bc
    ld de,$d200
    call read_one
    pop bc
    ret nz                  ; art made before there was tilting
    ld de,$de00
    call across_banks
    inc c
    bit 3,c
    jr z,end_sector
    ld a,1
    ld [$d5b5],a
    ret
across_banks:               ; 400 bytes at d200 (itself banked) to de in bank c, by way
    ld hl,$d200             ; of the text buffer
across_half:
    push de
    ld de,$c145
    ld b,200
    call copy_b
    pop de
    push hl
    ld hl,$c145
    ld b,200
    call bank_copy
    pop hl
    ld a,l
    cp $90                  ; both halves, to d390
    jr nz,across_half
    ret
half_sector:                ; 256 bytes at hl to de in the bank being filled
    push de
    ld de,$c145
    ld b,0
    call copy_b
    pop de
    ld a,[$d5b4]
    ld c,a
    ld hl,$c145
    ld b,0
bank_copy:                    ; b bytes from hl to de with work RAM bank c at d000
    ld a,c
    ldh [$70],a
banked:
    ld a,[hl+]
    ld [de],a
    inc de
    dec b
    jr nz,banked
    ld a,1
    ldh [$70],a
    ret

draw_step:
    ld a,[$d5b4]            ; set by spin.asm
    cp $40
    jp z,spin_go
    ld a,[$d5b1]
    or a
    call z,set_up
    ld c,0
    call far5               ; this step's figures
    ld a,[$d620]
    ld b,a
    ld a,[$d621]
    add b
    ld b,a
    ld a,96
    sub b
    rrca
    and $7c
    and $f8
    ld [$d62c],a
    xor a
    ld [$d62b],a
    ld [$d632],a
    call grey_system
    jr nz,no_stream
    call grey_turn_open
    ret nz
no_stream:
    call aside_at           ; put aside what is in the way, list or not
    ld e,l
    ld d,h
    ld hl,$c700
    call aside
eight:
    ld hl,$c700
    ld b,192
    xor a
wipe_eight:
    ld [hl+],a
    dec b
    jr nz,wipe_eight
one_column:
    call column
    ld hl,$d62b
    inc [hl]
    ld a,[hl]
    and 7
    jr nz,one_column
    call put_tiles
    call turn_poll
    call grey_system
    call nz,put_attrs
    call turn_poll
    ld a,[$d62b]
    cp 96
    jr c,eight
    call aside_at
    ld de,$c700
    call aside
    call grey_system
    jp z,grey_flip
    ld a,[$d430]            ; the big face's six for rows 0-5 and six for rows 6-11,
    bit 0,a                 ; then the spine's two
    jr z,big_is_q
    inc a
    and 3
big_is_q:
    ld de,$c145             ; d550 and d200 are banked: by way of the text buffer
    ld bc,$6000
    call palettes_of
    ld a,[$d430]
    bit 0,a
    jr nz,thin_is_q
    inc a
    and 3
thin_is_q:
    ld bc,$1000
    call palettes_of
    call view_frame         ; to the foot of the screen, the old colours kept up
    ld hl,$c145             ; straight from the text buffer, while there is blanking
    ld a,$80
    ld b,48
    call put_pal
    ld hl,$c1a5
    ld a,$b0
    ld b,16
    call put_pal
    ld a,[$d5b3]
    xor 1
    ld [$d5b3],a
    rrca                    ; 0 or $80
    ldh [$43],a
    ld hl,$c145             ; then kept: rows 0-5 at d550, rows 6-11 at d200
    ld de,$d550
    ld b,48
    call copy_b
    ld de,$d200
    ld b,48
    call copy_b
    xor a
    ld [$d43a],a
    call is_plain
    ret nz
    ld a,2
    ld [$d437],a            ; from now the lower rows' palettes go in every frame
    ret
aside_at:
    ld hl,$9000
    call grey_system
    ret nz
    ld h,$98
    ret
aside:                      ; 608 bytes from hl to de; one of them is video memory
    ld a,1
    ldh [$4f],a
    ld bc,608
aside_byte:
    ld a,c
    and 15
    call z,turn_poll
    call vwait
    ld a,[hl+]
    ld [de],a
    inc de
    dec bc
    ld a,b
    or c
    jr nz,aside_byte
    xor a
    ldh [$4f],a
    ret
palettes_of:                ; b bytes of face a's palettes, from byte c of them, to de
    swap a                  ; 16 a
    ld l,a
    add a
    add l                   ; 48 a
    add a                   ; 96 a, carrying for face 3
    ld l,a
    ld a,$de
    adc 0
    ld h,a
    ld a,l
    add c
    ld l,a
    ld c,2
    jp bank_copy

; A turned box has twelve palettes down its big face and six places to put them, so rows
; 6-11 are written over rows 0-5 part way down each frame, and put back below the box.
; That has to carry on while the next step is drawn: the drawing calls this every few
; lines. d43a is how far this frame has got.
turn_poll:
    ld a,[$d437]
    cp 2
    ret nz
    push bc
    push de
    push hl
poll_again:
    ldh a,[$44]
    ld b,0                  ; line 120 to 39: rows 0-5
    cp 120
    jr nc,poll_due
    cp 40                   ; 40: palettes 0 and 1 are done with
    jr c,poll_due
    inc b
    cp 56                   ; 56: 2 and 3
    jr c,poll_due
    inc b
    cp 72                   ; 72: 4 and 5
    jr c,poll_due
    inc b
poll_due:
    ld a,[$d43a]
    cp b
    jr z,polled
    inc a
    and 3
    ld [$d43a],a
    jr z,put_back
    dec a
    swap a                  ; 16 bytes a time
    ld l,a
    ld h,$d2
    or $80
    ld c,2
    call pal_lines
    jr poll_again
put_back:
    call upper_pals
    jr poll_again
upper_pals:                 ; the upper rows' six
    ld hl,$d550
    ld a,$80
    ld c,6
pal_lines:                  ; c palettes from hl to index a, one as each line ends
    ldh [$68],a
pal_line:
    call hblank_next
    call pal8
    dec c
    jr nz,pal_line
    ret
pal8:                       ; one palette
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ld a,[hl+]
    ldh [$69],a
    ret
end_turned:                 ; from the back on an original: 384 bytes at d200 to de, turned right round
    ld hl,$d37e
turned_row:
    ld a,[hl+]
    call turned_byte
    ld a,[hl-]
    call turned_byte
    dec hl
    dec hl
    ld a,h
    cp $d1
    jr nz,turned_row
    jp end_there
turned_byte:
    ld c,a
    ld b,8
turned_bit:
    rr c
    rla
    dec b
    jr nz,turned_bit
    ld c,a
    call vwait
    ld a,c
    ld [de],a
    inc de
    ret
polled:
    pop hl
    pop de
    pop bc
    ret
hblank_next:                ; returns as a line's drawing ends, or at once below the screen
    ldh a,[$44]
    cp 153
    jr z,hblank_next        ; too near the top to start: line 0's
    cp 144
    ret nc
    ldh a,[$41]
    and 3
    cp 3
    jr nz,hblank_next
drawn_yet:
    ldh a,[$41]
    and 3
    cp 3
    jr z,drawn_yet
    ret

column:                     ; add column d5cb to the eight at c700
    call turn_poll
    ld a,[$d62c]
    ld b,a
    ld a,[$d62b]
    sub b
    jp c,blank
    ld c,a                  ; how far into the box
    ld a,[$d620]
    ld b,a
    ld a,c
    sub b
    jr nc,second
    ld a,c
    or a
    jr nz,more_a
    ld a,[$d623]            ; start half a step in, at the far edge's height
    srl a
    ld [$d62f],a
    ld a,[$d622]
    rra
    ld [$d62e],a
    xor a
    ld [$d630],a
    ld a,[$d626]
    ld [$d631],a
    jr have_a
more_a:
    ld hl,$d622
    ld de,$d62e
    call add_word
    ld hl,$d627
    ld de,$d630
    call add_word
have_a:
    ld a,[$d430]
    jr sample
second:
    ld c,a
    ld a,[$d621]
    ld b,a
    ld a,c
    sub b
    jp nc,blank
    ld a,c
    or a
    jr nz,more_b
    ld a,[$d625]
    srl a
    ld [$d62f],a
    ld a,[$d624]
    rra
    ld [$d62e],a
    xor a
    ld [$d630],a
    ld a,96
    ld [$d631],a
    jr have_b
more_b:
    ld hl,$d624
    ld de,$d62e
    call add_word
    ld a,[$d629]
    ld b,a
    ld a,[$d630]
    sub b
    ld [$d630],a
    ld a,[$d62a]
    ld b,a
    ld a,[$d631]
    sbc b
    ld [$d631],a
have_b:
    ld a,[$d430]
    inc a
    and 3
sample:                     ; a = the face
    ld c,a
    ld b,0
    ld hl,face_bases
    add hl,bc
    ld a,[$d62f]
    add [hl]                ; the column among all four faces'
    ld c,2
    ld b,a
    call grey_system
    ld a,b
    jp z,grey_column
which_bank:
    cp 37
    jr c,in_bank
    sub 37
    inc c
    jr which_bank
in_bank:
    ld l,a
    ld h,0
    add hl,hl
    add hl,hl
    add hl,hl
    add hl,hl
    add hl,hl
    ld d,h
    ld e,l
    add hl,hl
    add hl,de               ; 96 to a column
    ld de,$d000
    add hl,de
    ld de,$c800
    ld b,96
    call bank_copy
have_column:
    xor a
    ld [$c860],a            ; row 96 is the black above and below
    ld a,[$d631]
    ld b,a
    ld a,[$d632]
    cp b
    call nz,map_rows
    call turn_poll
    ld de,$c900
    ld hl,$c700
    ld b,$c8
draw_rows:
    ld a,[de]
    ld c,a
    ld a,[bc]
    rra
    rl [hl]
    inc l
    rra
    rl [hl]
    inc l
    inc e
    ld a,[de]
    ld c,a
    ld a,[bc]
    rra
    rl [hl]
    inc l
    rra
    rl [hl]
    inc l
    inc e
    ld a,e
    cp 96
    jr nz,draw_rows
    ret
blank:
    ld hl,$c700
    ld b,192
shift:
    sla [hl]
    inc l
    dec b
    jr nz,shift
    ret
add_word:                   ; [de] += [hl], 16 bits
    ld a,[de]
    add [hl]
    ld [de],a
    inc hl
    inc de
    ld a,[de]
    adc [hl]
    ld [de],a
    ret
tile_of:                    ; hl = tile number for row c of the column just drawn
    ld a,[$d62b]
    sub 8
    rrca
    ld b,a                  ; 4 * tile column
    add a
    add b                   ; 12 * tile column
    add c
    ld l,a
    ld h,0
    ld a,[$d5b3]
    or a
    ret nz                  ; map half 1 shows: draw half 0's tiles
    ld de,144
    add hl,de
    ret
tile_at:                    ; the same tile: a = its number in the map, hl = its address
    xor a
    ldh [$4f],a             ; with bank 1 in place a Color looks like an original
    call tile_of
    ld de,$8000
    call grey_system
    jr z,grey_tile
    ld a,h
    or a
    ld a,1
    jr z,tile_bank
    ld a,l
    add $80                 ; 256 on are bank 0's 80 on
    ld l,a
    ld h,0
    xor a
tile_bank:
    ldh [$4f],a
    jr tile_place
grey_tile:                  ; half 0 counts from 8000, half 1 from 9000 and then 8f00
    ld a,[$d5b3]
    or a
    jr nz,tile_place
    ld a,l
    sub 144
    ld l,a
    ld h,0
    ld d,$90
    bit 7,a
    jr z,tile_place
    add 112
    ld l,a
    ld d,$80
tile_place:
    ld a,l
    push af
    add hl,hl
    add hl,hl
    add hl,hl
    add hl,hl
    add hl,de
    pop af
    ret
put_tiles:
    ld c,0
tile_row:
    call turn_poll
    call tile_at
    ld a,c
    swap a
    ld e,a
    ld d,$c7
    ld b,16
tile_copy:
    call vwait
    ld a,[de]
    inc de
    ld [hl+],a
    dec b
    jr nz,tile_copy
    inc c
    ld a,c
    cp 12
    jr c,tile_row
    xor a
    ldh [$4f],a
    ret

map_place:                  ; hl = the hidden map cell of row c, column e
    ld a,c
    ld l,a
    ld h,0
    add hl,hl
    add hl,hl
    add hl,hl
    add hl,hl
    add hl,hl
    ld a,[$d5b3]
    xor 1
    swap a                  ; 0 or 16 columns along
    add e
    add $64                 ; row 3, column 4
    add l
    ld l,a
    ld a,h
    adc $9c
    ld h,a
    ret
put_attrs:
    ld a,[$d62c]
    ld b,a
    ld a,[$d62b]
    sub 8
    sub b
    ld d,0                  ; 0 nothing, 1 the big face, 2 the spine
    jr c,have_kind
    ld b,a
    ld a,[$d620]
    ld c,a
    ld a,b
    sub c
    jr c,first_face
    ld c,a
    ld a,[$d621]
    ld b,a
    ld a,c
    sub b
    jr nc,have_kind
    ld d,2
    jr either
first_face:
    ld d,1
either:
    ld a,[$d430]            ; in the odd quarters the second face is the big one
    bit 0,a
    jr z,have_kind
    ld a,d
    xor 3
    ld d,a
have_kind:
    ld c,0
attr_row:
    ld a,d
    or a
    jr z,have_pal
    cp 2
    ld a,c
    jr z,thin_pal
    call is_plain
    ld a,c
    jr z,banded
    srl a                   ; plain: a palette for every two rows
    jr have_pal
banded:
    cp 6                    ; rows 6-11 take rows 0-5's places
    jr c,have_pal
    sub 6
    jr have_pal
thin_pal:
    cp 6
    ld a,6
    jr c,have_pal
    inc a
have_pal:
    push af
    push de
    call tile_of
    ld a,h
    or a
    pop de
    pop hl                  ; the palette, without touching c
    ld a,h
    jr nz,attr_low
    or $08
attr_low:
    push af
    push de
    ld a,[$d62b]
    sub 8
    rrca
    rrca
    rrca
    and 15
    ld e,a
    call map_place
    ld a,1
    ldh [$4f],a
    pop de
    call vwait
    pop af
    ld [hl],a
    xor a
    ldh [$4f],a
    inc c
    ld a,c
    cp 12
    jr c,attr_row
    ret

face_bases:
    db 0,93,109,202
grey_turn_file:
    db "/TURNGREYBIN",0
turn_file:
    db "/TURNDATABIN",0
turn_code:
    db "/TURNCODEBIN",0
; ---------------------------------------------------------------- the manual viewer
; "Read manual" in the same menu. A page is one file of screens in the box viewer's
; layout (see make_x7_manual.py): the whole page, then the zoomed grid, three across.
; The system cannot skip through a file, so the screens before the wanted one are read
; and dropped. d438 1 when line 4 is the manual's, d439 1 in a manual, d5ba/b the grid's
; last column and row, d5bc the page, d5bd the number of pages.
man_dir:
    db "/SYSTEM/SLOT/MANUALS/X7/"
man_index:
    db "/MANPAGESBIN",0
man_page:
    db "/PAGE"
man_path:                   ; /SYSTEM/SLOT/MANUALS/X7/<hash> at d400; de = its end
    ld hl,man_dir
    ld de,$d400
    ld b,24
    call copy_b
    ld hl,$d60f
    ld b,4
    jp box_hex
man_rows:                   ; page d5bc's last row to d5bb; nz when there is no manual
    call man_path
    ld hl,man_index
    call open_13
    ret nz
    ld hl,$d200
    ld a,[hl+]
    ld [$d5bd],a
    ld a,[$d5bc]
    ld c,a
    ld b,0
    add hl,bc
    ld a,[hl]
    dec a
    ld [$d5bb],a
    xor a
    ret

man_turn:                   ; c = the buttons: Left and Right go a page
    ld hl,$d5bc
    bit 4,c
    jr z,man_back
    ld a,[$d5bd]
    dec a
    cp [hl]
    jp z,view_loop
    inc [hl]
    jr page_moved
man_back:
    bit 5,c
    jp z,view_loop
    ld a,[hl]
    or a
    jp z,view_loop
    dec [hl]
page_moved:
    xor a
    ld [$d432],a
    ld [$d433],a
    call man_rows
    jp redraw

man_show:                   ; the screen for d5bc and d431-d433; nz when it will not load
    xor a
    ld [$d437],a
    call grey_white
    ldh a,[$4f]
    inc a
    call nz,black_all       ; the old picture's line colours have stopped
    call man_path
    ld hl,man_page
    ld b,5
    call copy_b
    ld a,[$d5bc]
    inc a
    ld c,100
    call man_digit
    ld c,10
    call man_digit
    add $30
    ld [de],a
    inc de
    ldh a,[$4f]
    inc a
    ld bc,$470c             ; "G", 12 sectors a screen: an original Game Boy
    jr z,man_kind
    call is_plain
    ld bc,$4310             ; "C", 16
    jr z,man_kind
    ld bc,$530d             ; "S", 13
man_kind:
    ld a,b
    ld [de],a
    inc de
    ld a,c
    ld [$d5b9],a
    ld hl,box_end
    ld b,4
    call copy_b
    call open_file
    ret nz
    ld hl,0                 ; sectors before the screen
    ld a,[$d431]
    or a
    jr z,man_seek
    ld a,[$d433]
    ld c,a
    add a
    add c
    ld c,a
    ld a,[$d432]
    add c
    inc a                   ; past the whole page
    ld b,a
    ld a,[$d5b9]
    ld e,a
    ld d,0
man_times:
    add hl,de
    dec b
    jr nz,man_times
man_seek:
    ld a,h
    or l
    jr z,man_there
    push hl
    ld de,$d200
    call read_one
    pop hl
    ret nz
    dec hl
    jr man_seek
man_there:
    ld a,1
    ld [$d436],a
    jp read_box
man_digit:                  ; a / c -> [de+], a = the rest
    ld b,$2f
man_count:
    inc b
    sub c
    jr nc,man_count
    add c
    push af
    ld a,b
    ld [de],a
    inc de
    pop af
    ret

; ---------------------------------------------------------------- part 6 of the file
; Our menu, the settings and the favourites. The settings are 16 bytes behind the OS's own
; at c02b, which it writes to its file with them but does not read back:
; c135 $a7, less 1 for an original Game Boy to show Color games too, less 2 for an SGB2 in the border, c136 switches (1 = off: 0 wrapping, 1 animation, 2 sounds, 3 titles, 4 footer;
; 5 thin letters; 6-7 start: 0 last game, 1 first shelf, 2 the shelf at c139), c137 theme,
; c138 line colours off, c139 three folder ids.
; In high memory: ff80 the folder's count / 256, ff81 the selected entry's id, ff85 depth,
; ff86 the cartridge is to come up, ff87 scratch, ff88 held Select's menu asked for, ff89 the icons'
; palette and count, ff92 the count for an
; original Game Boy + 1, ffa7 set when the stock picker is to have a help line (Select's), fff8 the id of the system it leaves out, ff93 how long Select has been held.
; ---------------------------------------------------------------- the title and the top line
; The title is one line, row 14 drawn 5 lines higher to sit 3 under the cartridge, centred to
; the half letter with SCX. One wider
; than the screen waits, scrolls to its end, waits and starts again, as in the GBA menus:
; a pixel every two frames, a second each end.
title_set:                  ; 18: hl = it
    push hl
    ld hl,$c249             ; rows 13 to 17, where the stock menu has a bar
    ld b,100
no_bar:
    ld a,$20
    ld [hl+],a
    dec b
    jr nz,no_bar
    pop hl
    ld de,title_text
    ld b,56
title_char:
    ld a,[hl+]
    or a
    jr z,title_ends
    ld [de],a
    inc de
    dec b
    jr nz,title_char
title_ends:
    ld a,$20
    ld [de],a
    ld a,56
    sub b
    ldh [$f2],a
    ld b,a
    xor a
    ldh [$f3],a
    ldh [$f6],a
    ld a,60
    ldh [$f5],a
    ld a,b
    cp 21
    jr nc,title_wide
    call title_blank
    ld a,21
    sub b
    srl a
    add $5d                 ; row 14
    ld e,a
    ld d,$c2
    ld hl,title_text
    ld a,b
    or a
    jr z,title_put
title_middle:
    ld a,[hl+]
    ld [de],a
    inc de
    dec b
    jr nz,title_middle
    ldh a,[$f2]
    and 1
    add a
    add a
    ld b,a
title_put:                  ; b = SCX for its row
    ldh a,[$de]
    or a
    ld a,b
    jr z,title_later        ; the screen is drawn later: with the rest
    call vblank_line
    call title_shown
    ld a,b
title_later:
    ldh [$cc],a
    ret
title_wide:
    call title_window
    ld b,0
    jr title_put
title_blank:
    ld hl,$c25d
title_space:
    ld [hl],$20
    inc l
    ld a,l
    cp $71
    jr nz,title_space
    ld a,$20
    ldh [$f7],a
    ret
title_window:               ; the 21 letters from $fff3
    call scroll_from
window_char:
    ld a,[hl+]
    ld [de],a
    inc e
    dec b
    jr nz,window_char
    ld a,[hl]
    ldh [$f7],a
    ret
title_shown:                ; the text's row 14, or the help line's 17, on the screen, in the vertical blank
    ld a,$20                ; the row above can show some of the cell past its end
    ld [$99b4],a
    call scroll_row
shown_char:
    ld a,[hl+]
    ld [de],a
    inc e
    ld a,e
    and $1f
    cp 20
    jr nz,shown_char
    ldh a,[$f7]
    ld [de],a
    ret
tick8:                      ; 19: once a frame, in the vertical blank
    ldh a,[$de]
    or a
    call z,stops_on
    ldh a,[$f2]
    cp 21
    ret c
    ld hl,$fff5
    ld a,[hl]
    or a
    jr z,title_moves
    dec [hl]
    ret nz
    ldh a,[$f6]
    or a
    ret z
    xor a                   ; back to its start
    ldh [$f6],a
    ldh [$f3],a
    ld [hl],60
    jr title_step
title_moves:
    ld hl,$fff4
    ld a,[hl]
    xor 1
    ld [hl],a
    ret z
    ldh a,[$cc]
    inc a
    ldh [$cc],a
    cp 8
    ret nz
    ld hl,$fff3
    inc [hl]
    ldh a,[$f2]
    sub 20
    cp [hl]
    jr nz,title_step
    ld a,1
    ldh [$f6],a
    ld a,60
    ldh [$f5],a
title_step:
    xor a
    ldh [$cc],a
    call title_window
    jr title_shown
title_off:                  ; 20: a button that takes the shelf down
    call stops_off
    ld c,13
    call far6
    ldh a,[$f2]
    or a
    ret z
    xor a
    ldh [$f2],a
    ldh [$cc],a
    call title_blank
    ld hl,$99c0
title_cell:
    call vwait
    ld [hl],$20
    inc l
    ld a,l
    cp $d5
    jr nz,title_cell
    ret
; High memory: fff2 the title's length, f3 where it has scrolled to, f4 every other frame, f5
; frames to wait, f6 at its end, f7 its last letter; ffeb-fff0 the last stop, fff1 a console.
; The lines the screen stops at: 7 the picture's rows, 95 the icons', 103 the title's, 114 a
; blank row, 119 the console, 144 the top again. On Color only from the title on.
stops_on:
    ld a,[$d43c]
    cp $5a
    call grey_only
    jr z,stops_picture
    ldh a,[$f2]
    ld b,a
    ldh a,[$f1]
    or b
    ret z                   ; no title, picture or console
stops_picture:
    ldh a,[$cc]
    push af
    ld hl,stops
    ld de,$ffc0
    ld b,30
    call stops_copy
    ld e,$eb
    ld b,6
    call stops_copy
    pop af
    ldh [$cc],a
    call stop_greys
    call grey_system
    jr nz,stops_title
    ld a,[$d43c]
    cp $5a
    jr nz,stops_title
    ld a,$a5
    ld [$d43c],a
    ld a,[$d3dc]
    ldh [$c0],a
    ldh [$c6],a
    ld hl,$ffce
    ld [hl],8
    ld l,$ef
    ld [hl],7
    inc l
    ld [hl],$c0
    jr stops_title
help_stops:                 ; 22: the help line's own two, which are ready
    call vblank_line
stops_title:
    ldh a,[$ef]
    ldh [$45],a
    ldh a,[$f0]
    ldh [$a6],a
    ld a,$40
    ldh [$41],a
    xor a
    ldh [$0f],a
    ld a,2
    ldh [$ff],a
    ldh [$de],a
    ei
    jp title_shown
grey_only:                  ; keeps z only on an original Game Boy
    ret nz
    jp grey_system
stop_greys:                 ; BGP for each stop: the text's, or the console's
    ldh a,[$47]
    ldh [$cf],a
    ldh [$d5],a
    ldh [$db],a
    ldh [$ee],a
    cp $23
    ldh a,[$f1]
    ld b,a
    ld a,$f2                ; the console, dark
    jr z,stops_console
    ld a,$cd                ; and light
stops_console:
    dec b
    ret nz
    ldh [$db],a
    ret
stops_copy:
    ld a,[hl+]
    ld [de],a
    inc e
    dec b
    jr nz,stops_copy
    ret
stops:
    db 0,0,$18,$1b,95,$c6
    db 0,0,$10,$1b,103,$cc
    db 0,5,0,0,114,$d2
    db 0,$f5,0,0,119,$d8
    db 0,0,0,0,144,$eb
    db 0,0,0,0,103,$cc
stops_off:                  ; 21
    ldh a,[$de]
    or a
    ret z
    call vblank_line
    di
    xor a
    ldh [$ff],a
    ldh [$41],a
    ldh [$42],a
    ldh [$43],a
    ldh [$de],a
    ret
title_text:                 ; 57 bytes from here
piece16:
part6:
    dw part6,our_menu,settings_in,decorate,line_pick,fav_line,hash_name6,game_row
    dw from_start,hash_more,show_sides6,clear_sides6
    dw side_greys,console_off,console_now,cache_find,letters
    dw message_place,message_gone,about_game,color_only,shelf_known,game_quiet
; The same folder has the same first entry, and as many: only the menu itself could have changed it.
shelf_known:                ; 21: de = how many; e = 0 when the list is back as it was sorted, hl = its end
    push de
    ld b,0
    ld hl,kept_key
    ld a,e
    call key_byte
    ld a,d
    call key_byte
    ld de,$c6f3
key_id:
    ld a,[de]
    inc de
    call key_byte
    ld a,e
    cp $f7
    jr nz,key_id
    ldh a,[$fd]             ; 1 when there is one
    dec a
    or b
    pop hl
    add hl,hl
    add hl,hl
    ld de,$c6f3
    add hl,de
    ld e,a
    ret nz
    push hl
    ld e,$9b
    ld c,5
    ld a,5
    call far_to
    pop hl
    xor a
    ldh [$ab],a
    ld e,a
    ret
key_byte:                   ; b = 0 while they are the same as last time
    ld c,a
    xor [hl]
    or b
    ld b,a
    ld a,c
    ld [hl+],a
    ret
kept_key:
    db 0,0,0,0,0,0
about_game:                 ; 19: about.asm
    ld b,12
    jr run_part
letters:                    ; 16: held B's list, from the menu's file
    xor a
    ld [$d690],a
    call grey_system
    jr z,letters_in         ; its shelf is down already
    ld c,20                 ; the title and console go; the cartridges stay
    call far
    ld a,[$d500]
    cp $53
    jr nz,letters_in
    call $09c1
    ld hl,$d4e0             ; the whole-picture palettes: no line colours meanwhile
    ld a,$a0
whole_picture:
    push af
    call set_palette
    pop af
    add 8
    cp $c0
    jr nz,whole_picture
    ld c,3
    call far
letters_in:
    ld c,16                 ; the browser's variables, to d5e0, for the file
    call far
    ld b,9
run_part:
    call load_menu
    ret nz                  ; not on the card, or another build's
    jp $ce04
message_gone:               ; 18: after it, a blank screen in the menu's own colours
    call grey_system
    ret z
    ld e,0
    jr message_cells
message_place:              ; 17: before one of the OS's messages. The ring and the cartridges leave
    xor a                   ; their marks on the map, and the letters over them would be lost
    ld [$d690],a
    call grey_system
    ret z
    call paper_colour       ; on black the text is white, and on any other it is the theme's own
    or e
    ld e,0
    jr nz,message_cells
    ld hl,message_white
    ld a,$98                ; palette 3, stepping
    call set_palette
    ld e,3
message_cells:
    ld hl,$9800
message_cell:
    ld d,0                  ; the heading's three rows are in the menu's own colours
    ld a,h
    cp $98
    jr nz,message_text
    ld a,l
    cp $60
    jr c,message_put
message_text:
    ld d,e
message_put:
    call vwait
    ld [hl],$20
    ld a,1
    ldh [$4f],a
    ld [hl],d
    xor a
    ldh [$4f],a
    inc hl
    ld a,h
    cp $9b
    jr nz,message_cell
    ret
message_white:
    db 0,0,$ff,$7f,$ff,$7f,$ff,$7f
cache_find:                 ; the hash at ffbc: sets ffab, and gives it a place if it has none
    ld hl,$ffac
find_art:
    ld de,$ffbc
find_byte:
    ld a,[de]
    cp [hl]
    jr nz,find_next
    inc l
    inc e
    bit 6,e
    jr z,find_byte
    ld a,$80
    jp cache_at
find_next:
    ld a,l
    or 3
    inc a
    ld l,a
    cp $bc
    jr nz,find_art
    ldh a,[$fc]             ; the one that has been there longest goes
    add 4
    and 12
    ldh [$fc],a
    add $ac
    ld l,a
cache_name:
    ld e,$bc
name_byte:
    ld a,[de]
    ld [hl+],a
    inc e
    bit 6,e
    jr z,name_byte
    xor a
cache_at:                   ; l = past its hash: its first sector is 3 times that
    add l
    add l
    add l
    ldh [$ab],a
    ret
our_menu:                   ; e: 0 back to the shelf, 1 the EverDrive's menu, 2 the path at d620
    xor a
    ld [$d690],a
    ld hl,$d5b0             ; the row and page it opens on
    ld [hl+],a
    ld [hl+],a
    ld [hl],a
    ld c,16
    call far                ; the browser's variables, to d5e0
    ldh a,[$88]
    or a
    jr z,menu_again
    xor a
    ldh [$88],a
    ld e,0                  ; its own menu: held.asm
    call in_held
    ld e,a                  ; 2 when a favourite was chosen
    ret
menu_again:                 ; the menu itself is in menu.asm
    ld b,3
    call load_menu
    ld e,1
    ret nz                  ; not on the card, or another build's
    call $ce04
    cp 1
    jr z,menu_favourites
    cp 4
    jr nc,menu_page
    push af
    ld c,13
    call far                ; our settings, to the card
    pop af
    ld e,0
    or a
    ret z
    inc e
    cp 3
    ret nz
    ld b,6                  ; the stock OS: leave.asm, the file's second part
    call load_menu
    ld e,1
    ret nz
    jp $ce04
menu_page:                  ; 4 the help, 5 about: in about.asm, which finds the number at d5b2. 6 SGB or SGB2: sgb.asm.
    call load_menu          ; the menu gave b, where in the file that is
    call z,$ce06
    jr menu_again
menu_favourites:
    ld e,3                  ; the list, in held.asm too
    call in_held
    cp 2
    jr nz,menu_again
    ld c,13
    call far
    ld e,2
    ret
in_held:                    ; held.asm, its entry e bytes along; a = 0 without it
    push de
    ld b,15
    call load_menu
    pop de
    ld a,0
    ret nz
    ld hl,$ce04
    ld d,a
    add hl,de
    jp hl
; "In-game features" for one game. ffec is what the launch reads in place of c030, the EverDrive's own switch.
game_row:                   ; 7: the launch menu's last two lines: "Favourite", then "In-game"
    call fav_line
    ld bc,$d668
    ld a,2
    call row_add
    ld e,6
    jr in_held
row_add:                    ; a = what it does, bc = its words: `add_line`, for parts 6 and the menu file
    push af
    ld hl,$d67c
    ld e,[hl]
    inc [hl]
    inc [hl]
    ld d,$d6
    ld a,c
    ld [de],a
    inc de
    ld a,b
    ld [de],a
    inc de
    ld a,4
    ld [de],a
    inc de
    xor a
    ld [de],a
    ld a,e
    sub $2d
    srl a
    add $74
    ld l,a
    ld h,$d6
    pop af
    ld [hl],a
    ret
game_quiet:                 ; 22: A is starting a game; e = 0, "Select And Start"
    ld e,9
    call in_held
    ld e,0
    ret
line_pick:                  ; 4: our own lines of the launch menu that are not for the viewers
    ld a,[$d439]
    cp 4
    jp nz,fav_toggle
    ld e,12
    jr in_held

load_menu:                  ; b sectors of the file, three at a time to ce00; z when they are ours
    push bc
    ld hl,menu_file
    ld de,$d400
    ld b,20
    call move6
    ld c,9
    call far
    pop bc
    ld a,e
    or a
    ret nz
load_from:
    ld de,$ce00
load_one:
    push bc
    push de
    ld c,10
    call far
    ld a,e
    pop de
    pop bc
    or a
    ret nz
    inc d
    inc d
    dec b
    jr z,loaded
    ld a,d
    cp $d4
    jr z,load_from
    jr load_one
loaded:
    ld hl,$ce00
    ld de,menu_mark
    jp same_id
; Rows of the menu, as menu.asm has them.
everdrive:
    db "EverDrive settings",0
    db "Cheats",24,17,0
    db "Swap A/B",25,18,0
    db "Hide GBCSYS",26,19,0
    db "Sys button",27,20,0
    db "Pocket fix",28,21,0
    db "Clock and tools",6,22,0
    db "Exit to stock OS",7,23,0,0
menu_file:
    db "/GBCSYS/AMOLEOOSBIN",0
menu_mark:                  ; the build's, as in the file
    db 0,0,0,0
move6:
    ld a,[hl+]
    ld [de],a
    inc de
    dec b
    jr nz,move6
    ret

; ---------------------------------------------------------------- the favourites
; 32 entries of 16 bytes: the ids of the four folders that lead to a game, as the OS's
; recent games carry them. The last is the game's own folder.
fav_words:
    db "Unfavourite",0

fav_find:                   ; de = a game folder's id: z, and hl at the id in its entry
    ld hl,favs+12
    ld b,32
fav_one:
    push hl
    push de
    call same_id
    pop de
    pop hl
    ret z
    ld a,l
    add 16
    ld l,a
    jr nc,fav_low
    inc h
fav_low:
    dec b
    jr nz,fav_one
    or 1
    ret
fav_line:                   ; the launch menu's words for this game, to d668
    ld de,$d608
    call fav_find
    ld de,$d668
    ld hl,fav_words
    ld b,12
    jp z,move6
    ld a,$46                ; "F", then "avourite"
    ld [de],a
    inc de
    inc hl
    inc hl
    inc hl
    ld b,9
    jp move6
fav_toggle:                 ; 4
    ld de,$d608
    call fav_find
    jr z,fav_remove
    ld de,no_id
    call fav_find
    ret nz                  ; all 32 are taken
    ld de,$fff4             ; back to the entry's start
    add hl,de
    ld d,h
    ld e,l
    ld hl,$d5fc             ; the browser's path: Games, system, shelf, game
    ld b,16
    call move6
    jr fav_save
fav_remove:                 ; the ones after it move up
    ld bc,$fff4
    add hl,bc
    ld d,h
    ld e,l
    ld bc,16
    add hl,bc
fav_up:
    ld a,h
    cp favs_end_high
    jr nz,fav_shift
    ld a,l
    cp favs_end_low
    jr z,fav_blank
fav_shift:
    ld a,[hl+]
    ld [de],a
    inc de
    jr fav_up
fav_blank:
    ld b,16
    xor a
fav_zero:
    ld [de],a
    inc de
    dec b
    jr nz,fav_zero
fav_save:
    ld hl,favs
    ld de,$d200
    call sector6
    ld c,11
    jp far
sector6:                    ; 512 bytes from hl to de
    call half6
half6:
    ld b,0
    jr move6
no_id:
    db 0,0,0,0

; ---------------------------------------------------------------- at power on, and each draw
settings_in:                ; e: 0 start with the last game, 1 the first shelf, 2 the path at d620
    ld hl,settings_file
    call read_file
    jr nz,no_settings
    ld hl,$d30a
    ld a,[hl]
    or 3                    ; bits 0 and 1 are switches
    cp $a7
    jr nz,no_settings
    ld de,$c135
    ld b,16
    call move6
    jr have_settings
no_settings:
    ld hl,$c135
    ld a,$a7
    ld [hl+],a
    ld b,15
    xor a
settings_zero:
    ld [hl+],a
    dec b
    jr nz,settings_zero
have_settings:
    ld a,[$c2b3]
    cp 2
    ld b,18                 ; an SGB: its border, by sgb.asm
    call z,run_part
    ld hl,name_file
    call read_file
    ld e,a
    ld c,8
    call far7               ; the player's name, and the theme and letters
    ld hl,favs_file
    call read_file
    jr nz,no_favs
    ld hl,$d200
    ld de,favs
    call sector6
no_favs:
    ld hl,$c139
    ld de,$d620
    ld b,12
    call move6
    xor a
    ld [de],a               ; the shelf has no game picked out
    inc de
    ld [de],a
    inc de
    ld [de],a
    inc de
    ld [de],a
    ld a,[$c136]
    rlca
    rlca
    and 3
    ld e,a
    ret
read_file:                  ; the file named at hl, its first sector to d200; z when read
    ld de,$d400
    ld b,24
    call move6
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
settings_file:
    db "/GBCSYS/REGISTRYBIN",0
name_file:
    db "/USERNAMETXT",0
favs_file:
    db "/GBCSYS/favourites.bin",0

decorate:                   ; 3: at the start of a draw, before the picture
    ld a,[$c030]            ; games follow the main setting unless their own says otherwise
    ldh [$ec],a
    ld c,6
    call far7               ; the line at the foot
    ldh a,[$85]
    cp 3
    ret nz
    ld de,$ff81
    call fav_find
    ret nz
    ld hl,$81e0             ; a star, in the top left corner
    ld de,star
star_row:
    call vwait
    ld a,[de]
    ld [hl+],a
    call vwait
    xor a
    ld [hl+],a
    inc de
    ld a,l
    cp $f0
    jr nz,star_row
    ld a,$1e
    ld [$c145],a
    ret
star:
    db $10,$10,$fe,$7c,$38,$6c,$44,$00
block28:                    ; on the screen, whose rows are 32 long
    ld c,28
block:                      ; 4 x 11 from hl: d = value, e = step, c = rest of the row
    ld b,11
block_row:
    call cells
    call cells
    ld a,l
    add c
    ld l,a
    ld a,h
    adc 0
    ld h,a
    dec b
    jr nz,block_row
    ret

cells:                      ; two of them
    ldh a,[$41]
    and 2
    jr nz,cells
    ld a,d
    ld [hl+],a
    add e
    ld [hl+],a
    add e
    ld d,a
    ret
show_sides6:
    ldh a,[$e1]
    or a
    ret z
    and 1
    jr z,no_left_text
    ld hl,$c145+20
    ld de,$0001
    ld c,16
    call block
no_left_text:
    ldh a,[$e1]
    and 2
    jr z,no_right_text
    ld hl,$c145+36
    ld de,$2c01
    ld c,16
    call block
no_right_text:
    call borrow
borrowed:                   ; black until both the tiles and their attributes are in
    ldh a,[$40]
    and 8                   ; not while a slide shows the other map in these greys
    jr nz,no_black
    ldh a,[$ea]             ; nor when they are up already
    cp 3
    call nz,black
no_black:
    ld a,1
    ldh [$4f],a
    ldh a,[$e1]
    and 1
    jr z,no_left_attr
    ld hl,$9820
    ld de,$0b00             ; bank 1, palette 3
    call block28
no_left_attr:
    ldh a,[$e1]
    and 2
    jr z,no_right_attr
    ld hl,$9830
    ld de,$0b00
    call block28
no_right_attr:
    xor a
    ldh [$4f],a
    call flush6
    ld hl,greys6
    call set_colours
    xor a
    ret

console_off:                ; 13: the console goes, and the text's colours come back there
    ld hl,$fff1
    ld a,[hl]
    or a
    ret z
    ld [hl],0
console_line:               ; early in the vertical blank
    ldh a,[$44]
    sub 144
    cp 3
    jr nc,console_line
    call grey_system
    jr nz,console_wipe
    ldh a,[$ee]
    ldh [$47],a
console_wipe:
    ld hl,$99e0
    ld b,84
    ld a,$20
console_gone:
    ld [hl+],a
    dec b
    jr nz,console_gone
console_back:               ; palette 1 as palette 0
    ld a,b
    ldh [$68],a
    ldh a,[$69]
    ld c,a
    ld a,b
    add 8
    ldh [$68],a
    ld a,c
    ldh [$69],a
    inc b
    bit 3,b
    jr z,console_back
    ret
side_greys:                 ; 12: palette 3 in greys
    call borrow
    ld hl,greys6
    jp set_colours
borrow:
    ld a,[$d691]
    or a
    ret nz
    inc a
    ld [$d691],a
    ld hl,$ffe2             ; borrow palette 3
    ld c,$18
save_colour:
    ld a,c
    ldh [$68],a
    call vwait
    ldh a,[$69]
    ld [hl+],a
    inc c
    ld a,c
    cp $20
    jr nz,save_colour
    ret

paper_colour:               ; de = the paper's colour, and a = d
    xor a
    ldh [$68],a
    call vwait
    ldh a,[$69]
    ld e,a
    ld a,1
    ldh [$68],a
    call vwait
    ldh a,[$69]
    ld d,a
    ret
black:                      ; palette 3 all in the paper's colour, so nothing of it shows
    call paper_colour
    ld a,$98
    ldh [$68],a
    ld b,4
black_one:
    call vwait
    ld a,e
    ldh [$69],a
    ld a,d
    ldh [$69],a
    dec b
    jr nz,black_one
    ret

clear_sides6:               ; not by a flush: the text buffer may be the next screen's already
    ldh a,[$e1]
    or a
    ret z
    call black              ; so neither half of the change can be seen
    ld hl,$c145+20
    ld de,$2000
    ld c,16
    call block
    ld hl,$c145+36          ; a side that isn't up is blank already
    call block
    ld hl,$9820
    call block28
    ld hl,$9830
    call block
    ld a,1
    ldh [$4f],a
    ld hl,$9820             ; blank cells use palette 0 again
    ld de,0
    call block28
    ld hl,$9830
    call block
    xor a
    ldh [$4f],a
    ldh [$e1],a
    ld hl,$ffe2
    jp set_colours

flush6:
    ld hl,$0236
    jp os_flush
greys6:
    db 0,0,$a5,$14,$4a,$29,$ef,$3d
hash_name6:                  ; de = name; ffbc-ffbf = 5381, then hash * 33 + byte
    ldh a,[$a4]
    cp 4
    jr nz,from_start
    ld hl,228               ; a version's folder goes on from "<game>/"
    add hl,de
    ld a,[hl]
    or a
    jr z,from_start
    push de
    ld hl,$d68c
    ld de,$ffbc
    ld b,4
    call move6
    pop de
    jr hash_more
from_start:
    ld hl,$ffbc
    ld a,$05
    ld [hl+],a
    ld a,$15
    ld [hl+],a
    xor a
    ld [hl+],a
    ld [hl],a
hash_more:
    ld a,[de]
    or a
    ret z
    inc de
    push de
    push af
    ld hl,$ffbc
    ld a,[hl+]
    ld c,a
    ld a,[hl+]
    ld b,a
    ld a,[hl+]
    ld e,a
    ld d,[hl]
    ld a,5
double:
    sla c
    rl b
    rl e
    rl d
    dec a
    jr nz,double
    pop af
    ld hl,$ffbc             ; the byte
    add [hl]
    ld [hl+],a
    ld a,0
    adc [hl]
    ld [hl+],a
    ld a,0
    adc [hl]
    ld [hl+],a
    ld a,0
    adc [hl]
    ld [hl],a
    ld l,$bc                ; and 32 times what it was
    ld a,c
    add [hl]
    ld [hl+],a
    ld a,b
    adc [hl]
    ld [hl+],a
    ld a,e
    adc [hl]
    ld [hl+],a
    ld a,d
    adc [hl]
    ld [hl],a
    pop de
    jr hash_more

; Among a game's versions, an original Game Boy leaves out those that only a Color plays, unless
; "Color games" is on. The game's own header says so (0143: both top bits), as many color hacks
; still play on both. That is two sectors a version: its folder, for where the ROM is, and the ROM's
; first. A ROM not listed in the folder's first sector, or not read, leaves the version showing.
color_only:                 ; 20: hl -> the first cluster of a version's folder; e = 0 to leave it out
    call grey_system
    jr nz,playable
    ld a,[$c135]
    rra
    jr nc,playable
    call folder_in
    jr nz,playable
    ld hl,$c2f3
    ld b,16
in_folder:
    push hl
    ld a,[hl]
    cp $e5                  ; deleted
    jr z,not_it
    ld de,8
    add hl,de
    ld a,[hl+]
    cp $47                  ; .GB or .GBC
    jr nz,not_it
    ld a,[hl+]
    cp $42
    inc hl
    jp z,may_be_rom
not_it:
    jp not_the_rom

favs:                       ; last: the favourites are kept in the memory after it

; ---------------------------------------------------------------- part 7 of the file
; The letters, themes, sounds, the footer, the loading screen's title, and finding art on the card.
piece17:
part7:
    dw letters,part7,theme,load_words,load_name,sound,footer,part7,start_look,plain,plain_here,plain_short,plain_line
    dw split,part7,keep_code,give_code,find_art_file,rest
; Opening a game's art. The OS would list each of the five folders on the way, and look at each file
; in them. This reads the folders itself, one sector at a time, and remembers where X7 is. The OS then
; opens the file by its id, as it does those of its own list.
find_art_file:              ; 17: hl = where its FIL goes, its hash at ffbc; e = 0 when open
    push hl
in_way:
    ld hl,x7_folder
    ld de,dir_at
    ld b,4
    call move
    ld a,[on_way]           ; which folder is next: four, then the digit, then the file
    cp 4
    jr nc,in_x7
    add a
    add a
    add a
    ld de,way
    add e
    ld e,a
    jr nc,way_here
    inc d
way_here:
    call dir_look
    jr nz,not_found
    ld hl,on_way
    inc [hl]
    ld hl,dir_at
    ld de,x7_folder
    ld b,4
    call move
    jr in_way
in_x7:
    ld de,dir_name
    ld hl,$ffbf
    ld b,4
name_digits:
    ld a,[hl-]
    ld c,a
    swap a
    call digit7
    ld a,c
    call digit7
    dec b
    jr nz,name_digits
    ld a,[dir_name]         ; its folder is its first digit: de = `digit_name`
    ld [de],a
    call dir_look
    jr nz,not_found
    ld de,dir_name
    call dir_look
    jr nz,not_found
    ld bc,$3d0d             ; its id: the sector and, in the low 4 bits, which entry it is
    add hl,bc               ; less c2f3
    add hl,hl
    add hl,hl
    add hl,hl
    ld c,h
    ld hl,$c2cb
    ld de,dir_at
    ld b,4
id_part:
    ld a,[hl+]
    swap a
    push af
    and $f0
    or c
    ld [de],a
    inc de
    pop af
    and $0f
    ld c,a
    dec b
    jr nz,id_part
    pop hl
    push hl
    push hl
    ld hl,dir_at
    ld a,[hl+]
    ld c,a
    ld a,[hl+]
    ld b,a
    ld a,[hl+]
    ld d,[hl]
    ld e,a
    push de
    push bc
    call $36a4              ; the entry with that id
    add sp,6
    pop hl
    ld a,e
    or a
    ret nz
    ld d,a
    push de                 ; to read
    push hl
    call $3a77              ; from its start
    add sp,4
    ret
not_found:
    pop hl
    ld e,1
    ret
digit7:                     ; low nibble of a -> [de+]
    and $0f
    add $90
    daa
    adc $40
    daa
    ld [de],a
    inc de
    ret
dir_look:                   ; for the 8 letters at de in the folder at `dir_at`; z when they are there,
    ld hl,dir_at            ; hl = the entry in c2f3, and its first cluster at `dir_at`
    push de
    call folder_in
    pop de
    ret nz
    ld a,[$c2e5]            ; sectors in a cluster
    ld c,a
look_sector:
    ld hl,$c2f3
look_entry:
    ld a,[hl]
    or a
    jr z,not_there          ; no more after this one
    push de
    push hl
    ld b,8
same_letter:
    ld a,[de]
    cp [hl]
    jr nz,other_name
    inc hl
    inc de
    dec b
    jr nz,same_letter
    pop hl
    pop de
    push hl
    ld bc,20
    add hl,bc
    ld de,dir_at+2
    ld b,2
    call move
    inc hl
    inc hl
    inc hl
    inc hl
    ld de,dir_at
    ld b,2
    call move
    pop hl
    ret                     ; z, from `move`
other_name:
    pop hl
    ld de,32
    add hl,de
    pop de
    ld a,h
    cp $c4
    jr nz,look_entry
    ld a,l
    cp $f3
    jr nz,look_entry
    dec c
    jr z,next_cluster
    push de
    push bc
    ld hl,$c2cb             ; the sector after the one that is in
    ld a,[hl+]
    ld c,a
    ld a,[hl+]
    ld b,a
    ld a,[hl+]
    ld d,[hl]
    ld e,a
    inc bc
    ld a,b
    or c
    jr nz,same_half
    inc de
same_half:
    push de
    push bc
    call $30f1
    add sp,4
    pop bc
    ld a,e
    pop de
    or a
    jr z,look_sector
    ret
next_cluster:
    push de
    ld hl,dir_at
    push hl
    call $3679              ; the one after it
    add sp,2
    ld a,e
    pop de
    or a
    ret nz
    ld a,[dir_at+3]
    and $0f
    cp $0f                  ; it was the last
    jr nz,dir_look
not_there:
    or 1
    ret
way:
    db "SYSTEM  SLOT    CARTS   X7      "
on_way:                     ; how many of those four are behind `x7_folder`
    db 0
x7_folder:                  ; the first cluster of the folder to start from: the root is 2 to the OS
    db 2,0,0,0
dir_at:
    db 0,0,0,0
dir_name:
    db 0,0,0,0,0,0,0,0
digit_name:                 ; after it
    db "0       "

; A game at the side is the next one in the middle, so the rest of its art goes in the cache. That
; can wait if a button is down, unless it is the one that brings this game in.
rest:                       ; 18: e = 0 the game before, 1 the game after
    ldh a,[$ab]
    dec a
    cp $80
    ret nc                  ; it came from there, or there is none
    ld a,4
    sub e
    add a
    ld b,a                  ; 8 more, or 6
rest_one:
    ld hl,$ff00
    ld [hl],$10             ; A, B, Select and Start
    ld a,[hl]
    ld a,[hl]
    and $0f
    ld c,a
    ld [hl],$20
    ld a,[hl]
    ld a,[hl]
    ld [hl],$30
    and $0f
    ld d,a
    ld a,2                  ; Left is bit 1, and Right bit 0
    sub e
    or d
    and c
    cp $0f
    jr nz,rest_left
    push bc
    push de
    ld hl,$ce00
    call sector_in
    pop de
    pop bc
    ret nz
    dec b
    jr nz,rest_one
    ret
rest_left:                  ; what the cache has of it doesn't count: as art_bad
    ldh a,[$fc]
    add $af
    ld l,a
    inc [hl]
    ret

; To open a file the OS lists each folder on the way from c6f3 up, 4 bytes an entry: over spin.asm's
; code once there are more than some 67 boxes, or files for one. So that waits in video memory bank 1,
; past the game's own list: c8c0-ca0f and ca80-cfff at 9130-97ff. d5b4 is 40 with it in place, 41 without.
keep_code:                  ; 15
    ld a,[$ca80]            ; `jp go`: d5b4 may be anything after power on
    cp $c3
    ret nz
    ld e,$40
    jr code_move
give_code:                  ; 16
    ld e,$41
code_move:
    ldh a,[$4f]
    inc a
    ret z
    ld hl,$d5b4
    ld a,[hl]
    cp e
    ret nz
    xor 1
    ld [hl],a
    ld d,a                  ; odd: to video memory
    ld a,1
    ldh [$4f],a
    ld hl,$9130
    ld bc,$c8c0
code_byte:
    call vwait
    bit 0,d
    jr z,code_back
    ld a,[bc]
    ld [hl+],a
    jr code_next
code_back:
    ld a,[hl+]
    ld [bc],a
code_next:
    inc bc
    ld a,c
    cp $10
    jr nz,code_on
    ld a,b
    cp $ca
    jr nz,code_on
    ld c,$80
code_on:
    ld a,b
    cp $d0
    jr nz,code_byte
    xor a
    ldh [$4f],a
    ret
letters:                    ; 0: the ROM's 96 letters to 8200 and, the other way out, 8a00
    ld hl,$8200
    ld b,0
    call letter_set
    ld hl,$8a00
    ld b,$ff
letter_set:                 ; b = their second plane
    ld de,$7d00
letter_row:
    ld a,[de]
    ld c,a
    ld a,[$c136]
    bit 5,a
    jr z,letter_put
    push hl                 ; thin: a pixel off the right of every stroke, but not the last
    ld h,c
    ld a,c
    add a
    ld l,a                  ; its right-hand neighbours
    and h
    ld c,a                  ; those with one stay
    ld a,h
    srl a
    or l
    cpl
    and h                   ; and those with neither
    or c
    ld c,a
    pop hl
letter_put:                 ; two bytes fit at an original Game Boy's speed, if this isn't a `call vwait`
    ldh a,[$41]
    and 2
    jr nz,letter_put
    ld a,c
    ld [hl+],a
    ld a,b
    ld [hl+],a
    inc de
    ld a,d
    cp $80
    jr nz,letter_row
    ret

clock:                      ; the time to `now`; carry when it makes sense
    add sp,$f0              ; the clock chip's first 16 bytes
    ld hl,sp+$00
    push hl
    call $5acd
    pop hl
    inc hl
    ld a,[hl+]
    and $7f
    ld [now+1],a
    ld a,[hl]
    and $3f
    ld [now+2],a
    ld b,a
    add sp,$10
    ld a,[now+1]
    cp $60
    ret nc
    ld a,b
    cp $24
    ret
now:
    db 0,0,0
theme_colours:              ; paper, letters, highlight, its letters
    dw 0,$7fff,$2108,$7fff
    dw $7fff,0,$5ad6,0
    dw 0,$1adf,$04c9,$1adf
    dw 0,$7ecd,$30c3,$7ecd
    dw 0,$6a7f,$208b,$6a7f
stock_colours:              ; the next of them: what the menu came with
    dw 0,0,0,0

start_look:                 ; 8: e = 0 when the player's name file is at d200
    ld a,e
    ld hl,$d200
    ld de,player
    ld b,10
    or a
    jr nz,name_over
name_char:
    ld a,[hl+]
    cp $20
    jr c,name_over
    cp $7f
    jr nc,name_over
    ld [de],a
    inc de
    dec b
    jr nz,name_char
name_over:
    xor a
    ld [de],a
    ld hl,stock_colours     ; what the menu came with, for "Standard"
    call grey_system
    jr nz,keep_colours
    ldh a,[$47]
    ld [hl],a
    jr look_on7
keep_colours:
    ld a,b
    ld c,0
keep_colour:
    ld a,c
    ldh [$68],a
    call vwait
    ldh a,[$69]
    ld [hl+],a
    inc c
    ld a,c
    cp 8
    jr nz,keep_colour
look_on7:
    ld c,17
    call far
    call theme
    ld a,[$c136]
    bit 5,a
    jp nz,letters
    ret

footer:                     ; 6: the console, the player's name and the time, on the last lines
    ldh a,[$85]
    cp 3
    ret c
    call console
    call grey_system
    ld c,14
    call nz,far6            ; on the screen at once
    ld a,[$c136]
    bit 4,a
    ret nz
    ld hl,player
    ld de,$c145+340
    call foot_text
    call clock
    ret nc
    ld de,$c145+355
    ld a,[now+2]
    call foot_two
    ld a,$3a
    ld [de],a
    inc de
    ld a,[now+1]
foot_two:                   ; a, two decimal digits
    ld c,a
    swap a
    call foot_digit
    ld a,c
foot_digit:
    and $0f
    add $30
    ld [de],a
    inc de
    ret
foot_text:
    ld a,[hl+]
    or a
    ret z
    ld [de],a
    inc de
    jr foot_text


; A game's versions slide out from behind it, and back when they are left. At each step the
; one on the right has its left edge at column l (6 to 16), the other mirrors it. Only the
; four columns that show at the end are in memory: until then the outer edge of each is the
; other's, which has the same shell, and the two columns between are their neighbours' again.
split:                      ; 13: e = 3 out, 0 back, or 4 for neither
    ld a,e
    cp 4
    jr z,split_end
    ldh a,[$e1]             ; both, or there is nothing to borrow
    cp 3
    jr nz,split_end
    ld a,[$c136]
    bit 1,a
    jr nz,split_end         ; no animation
    push de
    ld e,1
    call sound
    call grey_system
    ld c,12
    call nz,far6
    pop de
    ld l,16
    ld a,e
    or a
    jr z,split_step
    ld l,6
split_step:
    push de
    push hl
    call split_wait
    pop hl
    ld c,15                 ; the columns right of the middle
split_right:
    ld a,c
    sub l
    call split_column
    inc c
    ld a,c
    cp 20
    jr nz,split_right
    ld c,0
split_left:
    ld a,c
    add l
    sub 10
    call split_column
    inc c
    ld a,c
    cp 5
    jr nz,split_left
    pop de
    ld a,e
    or a
    jr z,split_back
    inc l
    ld a,l
    cp 17
    jr nz,split_step
split_end:
    call grey_system
    ret nz
    ld c,9
    jp far9                 ; the whole map, as it should be
split_back:
    dec l
    ld a,l
    cp 4
    jr nz,split_step
    ret
split_wait:                 ; until the picture has been drawn
    ld a,[static]
    or a
    jr nz,split_line
    call grey_system
    ld c,0
    jp nz,far               ; the line colours of a frame
split_line:
    ldh a,[$44]
    cp 104
    jr nz,split_line
    ret
split_column:               ; c = column of the screen, a = the cartridge's column there
    push hl
    push bc
    cp 10
    jr nc,split_none
    cp 4
    jr c,split_near
    cp 6
    jr nc,split_far
    cp 5                    ; the middle two
    ld a,6
    jr z,split_far
    ld a,3
split_near:                 ; 0-3: the right-hand one's
    add 16
    jr split_which
split_far:                  ; 6-9: the left-hand one's
    sub 6
split_which:                ; a = the column of the screen where it is at the end
    ld l,a
    call grey_system
    jr z,split_slot
    ld a,l
    ld de,$0b04             ; bank 1 in greys; four tiles to a row
    cp 16
    jr c,split_draw
    add 28                  ; the right-hand one's from $2c
    jr split_draw
split_slot:
    call split_edge
    add l
    and 31
    ld l,a
    ld h,$d3
    ld a,[hl]
    ld e,a
    add a
    add a
    add e
    add a
    add e
    ld e,1
    jr split_draw
split_edge:                 ; the column of the map at the left of the screen
    ld a,[$d3dc]
    rrca
    rrca
    rrca
    ret
split_none:
    ld de,0
    call grey_system
    ld a,$20
    jr nz,split_draw
    ld a,$fd
split_draw:                 ; a = tile, e = step, d = attribute, c = column of the screen
    ld b,a
    ld h,$98
    call grey_system
    ld a,c
    jr nz,split_at
    call split_edge
    add c
    and 31
    ld h,$9c
split_at:
    add $20
    ld l,a
    ld c,11
split_cell:
    ld a,1
    ldh [$4f],a
    call vwait
    ld [hl],d               ; an original Game Boy has the one bank: put right at once
    xor a
    ldh [$4f],a
    call vwait
    ld [hl],b
    ld a,b
    add e
    ld b,a
    push de
    ld de,32
    add hl,de
    pop de
    dec c
    jr nz,split_cell
    pop bc
    pop hl
    ret

load_name:                  ; 4: de = the file's name, kept for both loading screens
    ld hl,title
    ld b,56
load_char:
    ld a,[de]
    or a
    jr z,load_kept
    cp $2e                  ; up to ".gb"
    jr nz,load_keep
    inc de
    ld a,[de]
    dec de
    and $df
    cp $47
    jr z,load_kept
load_keep:
    ld a,[de]
    ld [hl+],a
    inc de
    dec b
    jr nz,load_char
load_kept:
    ld [hl],0
    ret
load_words:                 ; 3: under the ring, which is under the stock "Loading..."
    ld hl,title
    ld de,$c145+220
load_line:                  ; a line's worth, centred, broken at a space where there is one
    ld a,[hl]
    or a
    ret z
    push hl
    ld bc,0                 ; b letters seen, c where the last space was
load_count:
    ld a,[hl+]
    or a
    jr z,load_all
    cp $20
    jr nz,load_letter
    ld c,b
load_letter:
    inc b
    ld a,b
    cp 21
    jr nz,load_count
    ld b,20
    ld a,c
    or a
    jr z,load_all
    ld b,c
load_all:
    pop hl
    push de
    ld a,20
    sub b
    srl a
    add e
    ld e,a
    jr nc,load_put
    inc d
load_put:
    ld a,[hl+]
    ld [de],a
    inc de
    dec b
    jr nz,load_put
    ld a,[hl]
    cp $20
    jr nz,load_next
    inc hl
load_next:
    pop de
    ld a,e
    add 20
    ld e,a
    jr nc,load_line
    inc d
    jr load_line

sound:                      ; 5: e = 1 a tick, 2 a cartridge going in, 3 coming out
    ld a,[$c136]
    bit 2,a
    ret nz
    ld a,$80
    ldh [$26],a
    ld a,$77
    ldh [$24],a
    ld a,$ff
    ldh [$25],a
    ld hl,noises-4
    ld bc,4
sound_find:
    add hl,bc
    dec e
    jr nz,sound_find
    ld c,$20
sound_put:                  ; length, volume, pitch, go: the noise channel
    ld a,[hl+]
    ldh [c],a
    inc c
    ld a,c
    cp $24
    jr nz,sound_put
    ret
noises:
    db $3a,$41,$22,$c0
    db $20,$c1,$63,$c0
    db $10,$1b,$44,$c0

; Tags such as [3DS eShop] have an icon under the cartridge, so titles leave them out, and
; a version's [Japan] too. docs/TAGS.md has the rules.
plain:                      ; 9: de = a name -> hl = the text to show
    ld h,d
    ld l,e
    ld hl,$d600             ; d200 has the colours of the picture that is still up
plain_to:
    ld b,60                 ; three lines
plain_char:
    ld a,[de]
    or a
    jr z,plain_end
    cp $5b
    jr nz,plain_keep
    push hl
    push de
    inc de
    call hidden_tag
    jr nz,plain_tag
    pop hl                  ; de is past it
    pop hl
plain_space:
    ld a,[de]
    cp $20
    jr nz,plain_char
    inc de
    jr plain_space
plain_tag:
    pop de
    pop hl
plain_keep:
    ld a,[de]
    ld [hl+],a
    inc de
    dec b
    jr nz,plain_char
plain_end:
    ld [hl],0
    ld a,l
    or a
    jr z,plain_none
    dec hl                  ; no space or dash left hanging
    ld a,[hl]
    cp $20
    jr z,plain_end
    cp $2d
    jr z,plain_end
    ld l,0
    ret
plain_here:                 ; 10: the same for a game's name at d400, in place
    xor a
    ldh [$a4],a
    ld de,$d400
    ld h,d
    ld l,e
    jr plain_to
plain_none:                 ; nothing left. This part goes away, so in work memory too
    push hl
    ld de,first_words
    ld b,9
plain_word:
    ld a,[de]
    ld [hl+],a
    inc de
    dec b
    jr nz,plain_word
    pop hl
    ret
plain_line:                 ; 12: a folder's name at de, in place, for the top line
    xor a
    ldh [$a4],a
    ld b,20
    jr plain_some
plain_short:                ; 11: the same for a file, or a version's folder, with no picture
    ld a,1
    ldh [$a5],a
    ld b,14
plain_some:
    push bc
    push de
    call plain
    pop de
    pop bc
short_letter:
    ld a,[hl+]
    ld [de],a
    inc de
    dec b
    jr nz,short_letter
    xor a
    ld [de],a
    ret

hidden_tag:                 ; de = after a "[": z, and de past its "]", if it has a picture
    push bc
    ld hl,start_words9
    call any_word
    jr z,tag_past
    push de
tag_within:                 ; these count anywhere in it
    ld hl,inner_words
    call any_word
    jr z,tag_inner
    ld a,[de]
    inc de
    or a
    jr z,tag_not_inner
    cp $5d
    jr nz,tag_within
tag_not_inner:
    pop de
    ldh a,[$a4]
    cp 4
    jr nz,tag_shown         ; a region counts in a version's name only
tag_region:                 ; every part of "USA, Europe" has to be one
    ld hl,region_words
region_word:
    ld a,[hl]
    or a
    jr z,tag_shown
    push de
    call word_at
    jr nz,region_next
    ld a,[de]
    cp $5d
    jr z,region_whole
    cp $2c
    jr z,region_part
    cp $20
    jr z,region_part
region_next:
    pop de
    jr region_word
region_part:                ; over ", " or " & " to the next
    pop bc
region_gap:
    inc de
    ld a,[de]
    cp $26
    jr z,region_gap
    cp $20
    jr z,region_gap
    jr tag_region
region_whole:
    pop bc
    jr tag_past
tag_inner:
    pop bc
tag_past:                   ; to the "]"
    ld a,[de]
    inc de
    or a
    jr z,tag_shown          ; there is none
    cp $5d
    jr nz,tag_past
    pop bc
    ret
tag_shown:
    pop bc
    or 1
    ret
any_word:                   ; z when one of the words at hl is at de, which goes past it
    ld a,[hl]
    or a
    jr z,no_word
    call word_at
    jr nz,any_word
    ret
no_word:
    or 1
    ret
word_at:                    ; z when the word at hl is at de; hl goes to the next either way
    push de
word_letter:
    ld a,[hl+]
    or a
    jr z,word_whole
    ld c,a
    ld a,[de]
    inc de
    or $20
    cp c
    jr z,word_letter
word_skip:
    ld a,[hl+]
    or a
    jr nz,word_skip
    pop de
    or 1
    ret
word_whole:
    add sp,2
    xor a
    ret
first_words:
    db "Original",0
start_words9:
    db "3ds",0,"wii",0,"switch",0,"steam",0,"evercade",0,"itch",0,"no-intro",0
    db "sonic advance +",0,"pokemon box",0,"teenage",0,"charlie",0,0
inner_words:
    db "collection",0,"remix",0,"anthology",0,0
region_words:
    db "japan",0,"japanese",0,"usa",0,"english",0,"europe",0,"pal",0,"germany",0
    db "german",0,"france",0,"french",0,"italy",0,"italian",0,"spain",0,"spanish",0
    db "korea",0,"china",0,"australia",0,"world",0,0

front:                      ; rows 15 and 16
    db $11,$12,$16,$16,$17,$18,$18,$18,$18,$18,$18,$18,$18,$18,$18,$19,$16,$16,$12,$14
    db $13,$15,$13,$13,$13,$13,$13,$13,$13,$13,$13,$13,$13,$13,$13,$13,$13,$13,$15,$13
shells:                     ; shell, letters, lines: Grape, Berry, Kiwi, Dandelion, Teal, the Pocket's
    dw $44eb,$7fff,$1843
    dw $28b7,$7fff,$0c27
    dw $1f11,$0000,$04e4
    dw $171e,$0000,$00ea
    dw $4a20,$7fff,$1480
    dw $2529,$7fff,$0000
    dw $6f7b,$0000,$2108
player:
    db 0,0,0,0,0,0,0,0,0,0,0
title:
    db 0

; ---------------------------------------------------------------- part 9 of the file
; The spinner, the start screen, the icons under a cartridge, the title and top line, and
; everything an original Game Boy does for its shelf.
piece18:
part9:
    dw part9,turn,start_words,grey_new,sort_sector,grey_up,button,grey_half9,grey_alone,columns
    dw console_tiles,grey_off,icons,sink_alone
turn:
    ldh a,[$4f]
    ld c,a
    push bc
    xor a                   ; a Color with bank 1 in place would look like an original
    ldh [$4f],a
    ld hl,$d690
    inc [hl]
    jr nz,still_on
    ld [hl],8               ; a long wait: 0 would be off
still_on:
    call grey_system
    ld hl,$81b0             ; it has one bank, with letters there, and no palette for them
    jr z,dot_place
    call paper9
    ld hl,dim
    jr z,ring_colours
    ld hl,dim_light
ring_colours:
    ld a,$90                ; palette 2, stepping
    call set_palette        ; every time: the theme may have come off the card since
    ld a,1
    ldh [$4f],a
    ld hl,$87d0
dot_place:                  ; the three dot tiles, which stay once they are drawn
    ld a,[$d690]
    cp 2
    jr nz,ring_on
    ld bc,$00ff             ; plane bits: tile $7d low, $7e high, $7f both
    call dot_tile
    ld bc,$ff00
    call dot_tile
    ld bc,$ffff
    call dot_tile
ring_on:
    xor a
    ldh [$4f],a
ring:                       ; ages 0 white, 1-2 light, the rest dim
    ld hl,places
    ld b,0
ring_dot:
    ld a,[$d690]
    sub b
    and 7
    ld d,a
    ldh a,[$4f]
    inc a
    ld a,d
    ld c,$7d
    jr nz,ring_age
    ld c,$1b                ; black, then grey for all the rest
    or a
    jr z,aged
    ld a,1
ring_age:
    or a
    jr z,aged
    inc c
    cp 3
    jr c,aged
    inc c
aged:
    ld a,[hl+]
    ld e,a
    ld a,[hl+]
    ld d,a                  ; de = place in the map
    push hl
    call grey_system
    jr z,ring_tile
    ld a,1
    ldh [$4f],a
    call vwait
    ld a,$0a                ; bank 1 tile, palette 2
    ld [de],a
    xor a
    ldh [$4f],a
ring_tile:
    call vwait
    ld a,c
    ld [de],a
    pop hl
    ld a,[hl+]
    ld e,a
    ld a,[hl+]
    ld d,a                  ; the same place in the text buffer
    ld a,c
    ld [de],a
    inc b
    ld a,b
    cp 8
    jr nz,ring_dot
    pop bc
    ld a,c
    ldh [$4f],a
    ret
dot_tile:                   ; b and c: whether the high and low planes carry the dot
    ld de,shape
    ld a,8
dot_row:
    push af
    ld a,[de]
    and c
    call put
    ld a,[de]
    and b
    call put
    inc de
    pop af
    dec a
    jr nz,dot_row
    ret
put:
    push af
    call vwait
    pop af
    ld [hl+],a
    ret
places:                     ; map address, text buffer address
    db $c9,$98,$c6,$c1
    db $ca,$98,$c7,$c1
    db $eb,$98,$dc,$c1
    db $0b,$99,$f0,$c1
    db $2a,$99,$03,$c2
    db $29,$99,$02,$c2
    db $08,$99,$ed,$c1
    db $e8,$98,$d9,$c1


shape:
    db $00,$18,$3c,$7e,$7e,$3c,$18,$00
dim:
    db 0,0,$ff,$7f,$94,$52,$08,$21
dim_light:                  ; on white paper
    db $ff,$7f,0,0,$ce,$39,$b5,$56
paper9:                     ; de = the paper; z when it is black
    xor a
    ldh [$68],a
    call vwait
    ldh a,[$69]
    ld e,a
    ld a,1
    ldh [$68],a
    call vwait
    ldh a,[$69]
    ld d,a
    or e
    ret
start_words:                ; 2
    ld hl,$c145
    ld bc,360
wipe:
    ld a,$20
    ld [hl+],a
    dec bc
    ld a,b
    or c
    jr nz,wipe
    call start_name
    xor a
    ld hl,$d692
    ld [hl-],a
    ld [hl-],a
    ld [hl],1
    ld c,3
    call far                ; no line colours
white_name:                 ; "Amoleo OS" in white, not the menu's green: palette 3, which
    ldh a,[$4f]             ; the neighbours load for themselves; returns a = 0
    inc a
    ret z                   ; original Game Boy
    ld a,$9a                ; colours 1-3, stepping
    ldh [$68],a
    ld b,6
white_byte:
    call vwait
    ld a,$ff
    ldh [$69],a
    dec b
    jr nz,white_byte
    ld a,1
    ldh [$4f],a
    ld hl,$9885
    call vwait
    ld a,3                  ; the name's nine places
    ld b,9
white_place:
    ld [hl+],a
    dec b
    jr nz,white_place
    xor a
    ldh [$4f],a
    ret
start_name:                 ; the start screen's words
    ld hl,name_word
    ld de,$c145+85          ; row 4
    ld b,9
    jp console_tile
name_word:
    db "Amoleo OS"
console_tiles:              ; 10: 11 to 19, and 1b and 1c for a Color with its infrared window
    ld hl,slot_tiles
    ld de,$8160
    ld b,64
    call console_tile
    ld e,$10
    ld b,80
    ld a,[$c137]
    cp $50
    jr c,front_shape
    ld hl,pocket_tiles
    ld b,48
    call console_tile
    jp pocket_map
front_shape:
    call console_tile
    call grey_system
    ret z                   ; the spinner's there
    ld de,$c145+329
    ld a,$1b
    ld [de],a
    inc de
    inc a
    ld [de],a
    ld de,$81b0             ; hl has come to them
    ld b,32
console_tile:               ; b bytes from hl to de
    call vwait
    ld a,[hl+]
    ld [de],a
    inc de
    dec b
    jr nz,console_tile
    ret
; Up to 16 tiles of icons sit in the spare ends of the art file's tiles, so they are in video
; memory with the picture; ff89 has their palette, ff91 how many. They go in row 12, under the
; cartridge, from its left edge; 16 start a column sooner, to end with the screen.
icon_place:                 ; b = how many, c = 0; hl in the text, de on the screen; z when none
    ldh a,[$91]
    ld b,a
    dec a
    cp 16
    jr c,some_icons
no_icons:
    xor a
    ret
some_icons:
    ldh a,[$86]             ; nor while the cartridge is still to come up
    or a
    jr nz,no_icons
    ld hl,$c145+245
    ld de,$9985
    ld c,a
    bit 4,b
    jr z,icons_from
    dec l
    dec e
icons_from:
    or 1
    ret
icons:                      ; 12: on Color tiles ee-fd of bank 1 in palette 2
    ldh a,[$4f]
    inc a
    jp z,grey_icons
    call icon_place
    ret z
    push hl
    push bc
    ld hl,$ff89             ; on black whatever the paper: some of them are white
    ld a,$90
    call set_palette
    call store_first
    pop bc
    pop hl
icon_cell:
    ld a,c
    add $ee
    ld [hl+],a
    push af
    call store_cell
    ld [de],a
    xor a
    ldh [$4f],a
    call vwait
    pop af
    ld [de],a
    inc de
    inc c
    dec b
    jr nz,icon_cell
    ret
button:                     ; 6: e = the button just pressed
    ld a,e
    and $f0
    ld e,1
    ld c,5
    call nz,far7
    ldh a,[$a5]
    or a
    jr z,icons_away
    xor a                   ; a name was in the picture's place: the ends that reach past it
    ldh [$a5],a
    ld a,$20
    ld hl,$c1e8
    ld [hl+],a
    ld [hl],a
    ld l,$f4
    ld [hl+],a
    ld [hl],a
icons_away:
    call icon_place
    ret z
    xor a
    ldh [$91],a
    call grey_system
    jp z,grey_no_icons
icon_gone:
    ld a,$20
    ld [hl+],a
    call vwait
    ld a,$20
    ld [de],a
    call grey_system
    jr z,icon_plain
    ld a,1
    ldh [$4f],a
    call vwait
    xor a
    ld [de],a
    ldh [$4f],a
icon_plain:
    inc de
    dec b
    jr nz,icon_gone
    ret

; ---------------------------------------------------------------- an original Game Boy's shelf
; The picture's rows have a map of their own (9C00) and all of the tiles from 8800 to 97FF:
; 23 columns of 11, of which the shelf shows 18. The text's map and its letters, at 8200, are
; in use above and below, so the highlighted letters are lost while a picture is up. Each
; column of the map holds one column of a cartridge: d300 has which tiles, $ff for none.
; Moving along the shelf only scrolls that map: the neighbour's columns are there already,
; and those that are new are loaded into the five spare ones out of sight. d320 keeps the one
; there was no room for until the first has gone. d3d0 = where each column of the file being
; read goes ($ff nowhere, $fe d320), d3dc = SCX. d43c = $5a ready to be shown, $a5 shown.
grey_new:                   ; 3: a new picture, unless this is a move along the shelf
    call grey_system
    ret nz
    ld a,[$d692]
    or a
    ret nz
    ld [$d43c],a
    ld [$d3dc],a
    ld hl,$d300
new_column:
    ld [hl],$ff
    inc l
    bit 5,l
    jr z,new_column
    ret
across_from:                ; d = the map's column at the left of the screen
    ld a,[$d3dc]
    rrca
    rrca
    rrca
    and 31
    ld d,a
    ret
plan_middle:                ; the ten columns of the game to show
    call across_from
    ld bc,$000a
    ld e,1
    ld a,[$d692]
    or a
    ld a,5
    jr z,plan_from
    ld a,[$d692]
    dec a
    ld a,16                 ; the next game: 11 further on
    jr z,plan_from
    ld b,9                  ; the one before: its last column comes in first
    ld e,$ff
    ld a,$fa
plan_from:
    add d
    ld d,a
plan:                       ; d = the map's column for column 0; from column b, c of them, e = step
    ld hl,$d3d0
plan_none:
    ld [hl],$ff
    inc l
    ld a,l
    cp $da
    jr nz,plan_none
plan_one:
    ld a,d
    add b
    and 31
    ld l,a
    ld h,$d3
    ld a,[hl]
    inc a
    ld a,$ff
    jr nz,plan_put          ; there already
    call spare
    cp $fe
    jr z,plan_put
    ld [hl],a
plan_put:
    ld h,a
    ld a,b
    add $d0
    ld l,a
    ld a,h
    ld h,$d3
    ld [hl],a
    ld a,b
    add e
    ld b,a
    dec c
    jr nz,plan_one
    ret
spare:                      ; a = 11 tiles no column has, or $fe
    push hl
    push bc
    ld b,0
spare_next:
    ld hl,$d300
spare_look:
    ld a,[hl+]
    cp b
    jr z,spare_used
    bit 5,l
    jr z,spare_look
    ld a,b
    jr spare_found
spare_used:
    inc b
    ld a,b
    cp 23
    jr nz,spare_next
    ld a,$fe
spare_found:
    pop bc
    pop hl
    ret
tiles_of:                   ; a = a column's tiles, c = row -> hl = the address
    ld l,a
    add a
    ld h,a
    add a
    add a
    add h
    add l                   ; 11 to a column
    add c
    ld l,a
    ld h,0
    add hl,hl
    add hl,hl
    add hl,hl
    add hl,hl
    bit 3,h
    ld a,h
    jr nz,tiles_high
    add $10
tiles_high:
    add $80
    ld h,a
    ret
sort_sector:                ; 4: hl = one of the middle picture's four sectors, d = 90, 92, 94, 96
    ld a,d
    sub $90
    rra
    ld e,a
    or a
    jr nz,sort_all
    push hl
    push de
    call plan_middle
    pop de
    pop hl
sort_all:
    ld a,1
    jr sort
grey_half9:                 ; 7: hl = half a neighbour, e = the side times 2, and the half
    bit 0,e
    jr nz,sort_side
    push hl
    push de
    call across_from
    ld a,e
    or a
    ld bc,$0604             ; the last four columns of the game before
    ld e,1
    ld a,$fa
    jr z,side_from9
    ld b,0                  ; the first four of the game after
    ld a,16
side_from9:
    call plan_from
    pop de
    pop hl
sort_side:
    push de
    xor a
    call sort
    pop de
    ldh a,[$ea]
    cp 3
    ret z                   ; they are to slide out
    bit 0,e
    jp nz,columns
    ret
sort:                       ; e = which sector of the greys is at hl; a = 1 with its icons
    ld [$d3da],a
    ld a,e
    swap a
    add a
    ld b,a                  ; the number of its first tile
sort_tile:
    ld a,b
    and 63
    cp 55
    jr nc,sort_icon
    cp 44
    jr nc,sort_fifth
    ld c,a
    srl c
    srl c                   ; row
    and 3
    bit 6,b
    jr nz,sort_to
    add 6
    jr sort_to
sort_fifth:
    sub 44
    ld c,a
    ld a,4
    bit 6,b
    jr z,sort_to
    inc a
sort_to:                    ; a = column, c = row
    push hl
    add $d0
    ld l,a
    ld h,$d3
    ld a,[hl]
    cp $ff
    jr z,sort_not
    cp $fe
    jr z,sort_late
    call tiles_of
    jr sort_copy
sort_late:
    ld a,c
    swap a
    add $20
    ld l,a
    ld h,$d3
sort_copy:
    pop de
sort_copy16:                ; de = from, hl = to, on 16
    push bc
sort_byte:                  ; both are fetched first: the line interrupt can leave time for no more
    ld a,[de]
    inc de
    ld c,a
    ld a,[de]
    inc de
    ld b,a
sort_wait:
    ldh a,[$41]
    and 2
    jr nz,sort_wait
    ld a,c
    ld [hl+],a
    ld a,b
    ld [hl+],a
    ld a,l
    and 15
    jr nz,sort_byte
    pop bc
    ld h,d
    ld l,e
    jr sort_next
sort_not:
    pop hl
sort_skip:
    ld de,16
    add hl,de
sort_next:
    inc b
    ld a,b
    and 31
    jr nz,sort_tile
    ret
sort_icon:                  ; eight tiles of icons after each half: tiles 0 to 15 of the text's
    cp 63
    jr z,sort_skip
    sub 55
    ld c,a
    ld a,[$d3da]
    or a
    jr z,sort_skip
    ld a,c
    bit 6,b
    jr z,sort_icon_at
    add 8
sort_icon_at:
    swap a
    ld d,h
    ld e,l
    ld l,a
    ld h,$80
    jr sort_copy16
columns:                    ; the map, from d300
    ld hl,$d300
map_column:
    ld a,[hl]
    ld bc,$fd00             ; tile $fd is the paper
    cp $ff
    jr z,column_from
    push hl
    ld l,a
    add a
    ld h,a
    add a
    add a
    add h
    add l
    pop hl
    ld b,a
    ld c,1
column_from:
    ld a,l
    add $20                 ; row 1
    ld e,a
    ld d,$9c
column_cell:
    call vwait
    ld a,b
    ld [de],a
    add c
    ld b,a
    ld a,e
    add 32
    ld e,a
    jr nc,column_low
    inc d
column_low:
    ld a,d
    cp $9d
    jr nz,column_cell
    ld a,e
    cp $80
    jr c,column_cell
    inc l
    bit 5,l
    jr z,map_column
    ret
grey_up:                    ; 5: the picture is in: show it, or scroll to it
    ld a,[$d692]
    or a
    jr nz,grey_scroll
    ldh a,[$47]             ; the paper: white, or black in a dark theme
    cpl
    and 3
    jr z,paper
    ld a,$ff
paper:
    ld c,a
    ld hl,$8fd0
    call paper_tile
    ld hl,$9d80             ; all of the map below the picture's rows
    ld b,$fd
map_paper:
    ldh a,[$41]
    and 2
    jr nz,map_paper
    ld a,b
    ld [hl+],a
    ld [hl+],a
    ld a,h
    cp $a0
    jr nz,map_paper
    call columns
    call grey_icons
    ld a,$5a
    ld [$d43c],a
    ld a,$53
    ld [$d500],a
grey_placed:
    ld a,1
    ld [$d692],a            ; art_show is for the coloured tiles: not wanted
    ret
paper_tile:
    ld b,8
paper_row:
    ldh a,[$41]
    and 2
    jr nz,paper_row
    ld a,c
    ld [hl+],a
    ld [hl+],a
    dec b
    jr nz,paper_row
    ret
grey_scroll:
    call columns
    call grey_step
    call across_from        ; the column that has just left: at the left or the right
    ld a,[$d692]
    dec a
    ld a,$ff
    jr z,left_out
    ld a,20
left_out:
    call column_gone
    call plan_again         ; its tiles are for the one still waiting
    ld hl,$d3d0
late_look:
    ld a,[hl+]
    cp $ff
    jr nz,late_in
    ld a,l
    cp $da
    jr nz,late_look
    jr late_done
late_in:
    ld de,$d320
    ld c,0
late_tile:                  ; one at a time: a column can run past the end at 97ff, to 8800
    push af
    call tiles_of
    push bc
late_byte:
    ld a,[de]
    inc de
    ld c,a
    ld a,[de]
    inc de
    ld b,a
late_wait:
    ldh a,[$41]
    and 2
    jr nz,late_wait
    ld a,c
    ld [hl+],a
    ld a,b
    ld [hl+],a
    ld a,l
    and 15
    jr nz,late_byte
    pop bc
    pop af
    inc c
    ld b,a
    ld a,c
    cp 11
    ld a,b
    jr nz,late_tile
    call columns
late_done:
    ld b,10
grey_steps:
    push bc
    ld a,[$c136]
    bit 1,a
    call z,vblank9          ; no animation: the rest all at once
    call grey_add
    pop bc
    dec b
    jr nz,grey_steps
    call vblank9
    call grey_set
    call across_from
    ld b,12                 ; the columns out of sight
    ld a,20
gone_column:
    push af
    call column_gone
    pop af
    inc a
    dec b
    jr nz,gone_column
    call columns
    call grey_icons
    jr grey_placed
column_gone:                ; a = columns from the left of the screen
    add d
    and 31
    ld l,a
    ld h,$d3
    ld [hl],$ff
    ret
plan_again:                 ; as before the step
    ld a,[$d3dc]
    push af
    ld a,[$d3dd]
    ld [$d3dc],a
    call plan_middle
    pop af
    ld [$d3dc],a
    ret
grey_step:
    ld a,[$d3dc]
    ld [$d3dd],a
    call vblank9
grey_add:                   ; 8 pixels further
    ld a,[$d692]
    dec a
    ld a,8
    jr z,grey_right
    ld a,$f8
grey_right:
    ld hl,$d3dc
    add [hl]
    ld [hl],a
    ld a,[$c136]
    bit 1,a
    ret nz
grey_set:
    ld a,[$d3dc]
    ldh [$c0],a
    ldh [$c6],a
    ret
vblank9:                    ; the start of the vertical blank
    ldh a,[$44]
    cp 144
    jr z,vblank9
vblank_start:
    ldh a,[$44]
    cp 144
    jr nz,vblank_start
    ret
grey_no_icons:              ; row 12 of the picture's map: the paper, whose number is the same either way
    ld hl,$9d80
no_icon:
    call vwait
    ld [hl],$fd
    inc l
    bit 5,l
    jr z,no_icon
    ret
grey_icons:
    call icon_place
    ret z
    push bc
    call across_from
    pop bc
    ld a,e
    and 31
    add d
    ld e,a
grey_icon:
    ld a,e
    and 31
    add $80
    ld l,a
    ld h,$9d
    call vwait
    ld [hl],c
    inc e
    inc c
    dec b
    jr nz,grey_icon
    ret
sink_alone:                 ; 13: as it goes into the slot
    call icons_away
    call grey_system
    ret nz
grey_alone:                 ; 8: only the middle cartridge
    call across_from
    ld b,4
alone_one:
    ld a,b
    dec a
    push af
    call column_gone
    pop af
    add 16
    call column_gone
    dec b
    jr nz,alone_one
    jp columns
grey_off:                   ; 11: the picture goes; the highlighted letters come back
    ld a,[$d43c]
    or a
    ret z
    ld c,21
    call far
    xor a
    ld [$d43c],a
    ld c,a
    jp far7
; ---------------------------------------------------------------- the ends of parts 6, 7 and 9
; The stock code of these parts keeps its variables in the first few bytes from BC00, like
; part 4; from BC20 to BCFF is spare.
piece19:
console_now:                ; 14: rows 15 to 17 of the text, to the screen
    ld hl,$99e0
    ld de,$c145+300
now_cell:
    call vwait
    ld a,[de]
    ld [hl+],a
    inc de
    ld a,l
    cp $f4
    jr nz,now_row
    ld hl,$9a00
now_row:
    cp $14
    jr nz,now_cell
    ret
; what the settings can be, for menu.asm
switch_names:
    db "On"
none:
    db 0,"Off",0
letter_names:
    db "Chunky",0,"Thin",0
start_names:
    db "Last",0,"First",0,"This",0
grey_themes:                ; an original Game Boy's, as places in the list
    db 7,1,0,6
theme_names:
    db "Dark",0,"Light",0,"Amber",0,"Blue",0,"Pink",0,"Original",0,"Time of day",0,"Standard",0
console_names:
    db "Grape",0,"Berry",0,"Kiwi",0,"Dandelion",0,"Teal",0,"Pocket Black",0,"Pocket White",0
may_be_rom:
    ld a,[hl]
    and $1a                 ; a folder, hidden, or part of a long name
    jr nz,not_the_rom
    ld de,9
    add hl,de
    ld a,[hl+]
    ld e,a
    ld d,[hl]
    ld bc,5
    add hl,bc
    ld a,[hl+]
    ld b,[hl]
    ld c,a
    pop hl
    call cluster_in
    jr nz,playable
    ld a,[$c436]            ; 0143 of the ROM
    cpl
    and $c0
    ld e,a
    ret
not_the_rom:
    pop hl
    ld de,32
    add hl,de
    dec b
    jr nz,in_folder
playable:
    ld e,1
    ret

piece20:
theme:                      ; 2: the text's colours
    ld a,[$c137]
    and $0f
    ld c,a
    call grey_system
    jr z,grey_theme
    ld a,c
    cp 6
    jr nz,theme_fixed
    call night
    ld a,0                  ; Light by day, Dark at night
    jr c,theme_fixed
    inc a
theme_fixed:
    add a
    add a
    add a
    ld c,a
    ld b,0
    ld hl,theme_colours
    add hl,bc
    push hl
    ld a,$80
    call set_palette
    pop hl
    push hl
    ld a,$88                ; the foot's too, until there is a console there
    call set_palette
    pop hl
    ld a,$98                ; and the start screen's name
    jp set_palette
grey_theme:
    ld a,c
    or a
    ld a,[stock_colours]
    jr z,grey_put
    ld a,c
    cp 3
    jr nz,grey_fixed
    call night
    ld c,1
    jr nc,grey_fixed
    inc c
grey_fixed:
    dec c
    ld a,$dc                ; black on white, the highlight light grey
    jr z,grey_put
    ld a,$23                ; white on black, dark grey
grey_put:
    ldh [$47],a
    ret
night:                      ; carry from 7 in the evening to 7 in the morning
    call clock
    ld a,[now+2]
    cp $19
    ccf
    ret c
    cp $07
    ret
console:                    ; the top of the console the cartridge goes into, rows 15 to 17: its
    ld a,[$c2b3]
    cp 2
    ret z                   ; an SGB's is in the border
    ld hl,front             ; tiles have the shell as colour 0, so the letters of the text fit in
    ld de,$c145+300
    ld b,40
console_cell:
    ld a,[hl+]
    ld [de],a
    inc de
    dec b
    jr nz,console_cell
    ld c,10
    call far9               ; the tiles, and what else the map needs
    ld a,1
    ldh [$f1],a             ; it is up: for the frame's own work
    call grey_system
    ret z                   ; an original Game Boy changes its greys at line 119
    xor a
    ldh [$68],a
    call vwait
    ldh a,[$69]
    ld e,a                  ; the paper
    ld a,1
    ldh [$68],a
    call vwait
    ldh a,[$69]
    ld d,a
    ld a,[$c137]
    swap a
    and $0f
    ld c,a
    add a
    add c
    add a
    ld c,a
    ld b,0
    ld hl,shells
    add hl,bc
    ld a,$88                ; palette 1: shell, letters, paper, lines
    ldh [$68],a
    ld b,4
    call console_colours
    call vwait
    ld a,e
    ldh [$69],a
    ld a,d
    ldh [$69],a
    ld b,2
    call console_colours
    ld a,1
    ldh [$4f],a
    ld hl,$99e0
    ld b,84
console_attr:
    call vwait
    ld a,1
    ld [hl+],a
    dec b
    jr nz,console_attr
    xor a
    ldh [$4f],a
    ret
console_colours:
    call vwait
    ld a,[hl+]
    ldh [$69],a
    dec b
    jr nz,console_colours
    ret
piece21:
pocket_tiles:               ; the ends of L and R, which do for both sides, and ribs
    db $00,$ff,$00,$ff,$3f,$ff,$c0,$c0,$80,$80,$80,$80,$c0,$c0,$3f,$3f
    db $00,$ff,$00,$ff,$fc,$ff,$03,$03,$01,$01,$01,$01,$03,$03,$fc,$fc
    db $00,$00,$ff,$ff,$00,$00,$00,$00,$ff,$ff,$00,$00,$00,$00,$ff,$ff
slot_tiles:                 ; 16 to 19, then 11 to 15, then 1b and 1c
    db $00,$ff,$00,$ff,$00,$ff,$ff,$ff,$00,$00,$00,$00,$00,$00,$00,$00   ; edge
    db $07,$ff,$08,$f8,$09,$f9,$f9,$f9,$01,$01,$01,$01,$00,$00,$00,$00   ; slotl
    db $ff,$ff,$00,$00,$ff,$ff,$ff,$ff,$ff,$ff,$ff,$ff,$00,$00,$00,$00   ; slot
    db $e0,$ff,$10,$1f,$90,$9f,$9f,$9f,$80,$80,$80,$80,$00,$00,$00,$00   ; slotr
    db $00,$ff,$00,$ff,$00,$ff,$03,$ff,$0c,$fc,$10,$f0,$20,$e0,$40,$c0   ; tl
    db $00,$ff,$00,$ff,$00,$ff,$ff,$ff,$10,$10,$10,$10,$10,$10,$10,$10   ; notch
    db $00,$00,$00,$00,$ff,$ff,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00   ; groove
    db $00,$ff,$00,$ff,$00,$ff,$c0,$ff,$30,$3f,$08,$0f,$04,$07,$02,$03   ; tr
    db $10,$10,$10,$10,$ff,$ff,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00   ; tick
    db $1f,$1f,$3f,$3f,$ff,$ff,$3f,$3f,$3f,$3f,$1f,$1f,$00,$00,$00,$00   ; irl
    db $f8,$f8,$fc,$fc,$ff,$ff,$fc,$fc,$fc,$fc,$f8,$f8,$00,$00,$00,$00   ; irr

piece22:
; ---------------------------------------------------------------- part 8, past its variables
box_again:                  ; a button other than A or B with a picture up
    ld a,[$d5b2]
    cp 2
    jr nz,box_back          ; Left and the rest do nothing to a picture
    ld a,c                  ; there is no box to go back to: another face's picture
    ld [$d5bf],a
    ld c,1
    call far5
    jr box_drawn
box_back:                   ; B: the box, that side on
    bit 1,c
    jp z,view_loop
    xor a
    ld [$d5b8],a
box_drawn:
    jp redraw
; Up and Down tilt the box from the front or back. Its faces stay as they were drawn; each
; line of the screen is given a row of the map by SCY, so a face squashes as it goes. The map
; has the top's two rows above the big face and the underside's below. d5b6 how far, 0 to 36
; (2.5 degrees each), d5b7 0 the top or 1 the underside, d5b9 which way it is going, d5be
; steps to go, d5bf the button. d43c the line before the box, d43d its lines, d230 the
; lines: SCY, then 0 or 8 times the lower palette (1 to 6) whose upper one is finished with.
tilt_rows:                  ; the lines for d5b6
    ld a,[$d5b6]
    ld e,a
    ld a,36
    sub e
    call sine
    ld b,a                  ; the big face's lines
    ld a,e
    call sine
    ld c,$ff
sixth:                      ; the box is a sixth as deep as it is high
    inc c
    sub 6
    jr nc,sixth
    ld a,b
    add c
    inc a                   ; and one to put the screen back
    ld [$d43d],a
    dec a
    srl a
    cpl
    add 72
    ld [$d43c],a
    cpl                     ; -(first line)
    ld l,a
    ld de,$d230
    ld a,[$d5b7]
    or a
    ld a,l
    jr nz,tilt_down
    push bc
    add 8
    ld b,a
    ld h,16
    call tilt_face
    ld a,e
    ld [$d43e],a
    ld l,b
    pop bc
    push bc
    ld c,b
    ld b,l
    ld h,96
    call tilt_face
    ld a,120                ; from here on, only blank rows
    jr tilt_foot
tilt_down:
    push bc
    ld l,c
    ld c,b
    add 24
    ld b,a
    ld h,96
    ld a,e
    ld [$d43e],a
    push hl
    call tilt_face
    pop hl
    ld c,l
    ld h,16
    call tilt_face
    ld a,136
tilt_foot:
    ld [de],a
    inc e
    xor a
    ld [de],a
    pop bc
    call is_plain
    ret nz                  ; plain colours: one set of palettes
    ld a,[$d43e]            ; palette n goes in before the first line of row n + 1
    ld l,a
    ld h,$d2
    inc l
    ld c,8
    xor a
tilt_mark:                  ; ceil(n lines / 12) lines down
    add b
tilt_twelfth:
    or a
    jr z,tilt_put
    bit 7,a
    jr nz,tilt_put
    sub 12
    inc l
    inc l
    jr tilt_twelfth
tilt_put:
    ld [hl],c
    ld e,a
    ld a,c
    add 8
    ld c,a
    cp 56
    ld a,e
    jr nz,tilt_mark
    ret
tilt_face:                  ; h rows of the map on c lines; b = row - line, kept up
    ld a,c
    or a
    jr nz,tilt_lines
    ld a,b
    add h
    ld b,a
    ret
tilt_lines:
    ld [$d43f],a
    ld l,0
tilt_line:
    ld a,b
    ld [de],a
    inc e
    xor a
    ld [de],a
    inc e
    dec b
    ld a,l
    add h
tilt_row:
    cp c
    jr c,tilt_same
    sub c
    inc b
    jr tilt_row
tilt_same:
    ld l,a
    ld a,[$d43f]
    dec a
    ld [$d43f],a
    jr nz,tilt_line
    ret
piece23:
; ---------------------------------------------------------------- part 5 of the file
part5:
    dw step_figures,other_face,facing,cache_sector,cache_clear,shelf_copy
other_face:                 ; 1: from picture to picture, by the button in d5bf
    ld a,[$d5bf]
    ld c,a
    ld hl,$d5b6             ; 0, or 36 for the top or underside
    and $30
    jr z,over_under
    ld a,[hl]
    or a
    ld [hl],0
    ret nz                  ; back to the side it was on
    ld b,1
    bit 4,c
    jr nz,face_by
    ld b,3
face_by:
    ld a,[$d430]
    add b
    and 3
    ld [$d430],a
    ret
over_under:
    ld a,c
    and $c0
    ret z
    rlca                    ; 1 for Down
    and 1
    ld b,a
    ld a,[hl]
    or a
    ld [hl],0
    jr z,tip_over
    ld a,[$d5b7]
    cp b
    ret nz                  ; the other way: upright
tip_over:
    ld [hl],36
    ld a,b
    ld [$d5b7],a
    ret
step_figures:               ; 0: for d430 and d5b0, to d620
    ld a,[$d430]
    rra
    ld a,[$d5b0]
    jr nc,big_first
    add 7                   ; the spine first
big_first:
    ld c,a
    add a
    add a
    add c
    add a
    add c                   ; 11 bytes a step
    ld c,a
    ld b,0
    ld hl,steps
    add hl,bc
    ld de,$d620
    ld b,11
    jp move

piece24:
facing:                     ; 2: d430 and d5b0 for the front or back it is turned from
    ld hl,$d5b0
    ld a,[$d430]
    rra
    jr nc,face_kept         ; already its first side
    ld a,[hl]
    or a
    jr z,face_front         ; a spine: the front
    ld a,[$d430]
    inc a
    and 3
face_front:
    ld [$d430],a
face_kept:
    ld [hl],0
    ret
steps:                      ; 11 bytes each: face on, then six angles to the next
    db 96,0,248,0,0,0,96,0,0,0,0
    db 88,8,14,1,0,2,94,5,0,64,1
    db 80,8,41,1,0,2,92,12,0,0,1
    db 64,16,116,1,0,1,90,24,0,128,0
    db 48,16,240,1,0,1,88,42,0,96,0
    db 32,16,232,2,0,1,88,64,0,64,0
    db 16,16,208,5,0,1,86,160,0,32,0
    db 16,0,0,1,0,0,96,0,0,0,0
    db 16,16,0,1,208,5,94,32,0,160,0
    db 16,32,0,1,232,2,92,64,0,64,0
    db 16,48,0,1,240,1,90,96,0,42,0
    db 16,64,0,1,116,1,88,128,0,24,0
    db 8,80,0,2,41,1,88,0,1,12,0
    db 8,88,0,2,14,1,86,64,1,5,0

; ---------------------------------------------------------------- in place of stock ROM routines nothing calls
; These are part 8's: only its code may call them, as they call it back.
cache_clear:                ; 4
    ld hl,$ffac
    ld b,16
    xor a
cache_none:
    ld [hl+],a
    dec b
    jr nz,cache_none
    ldh [$fd],a             ; nor the shelf's list
    ret

piece25:
; ---- tilting
tilt_start:                 ; the end's tiles, palettes and map cells; nz when there is none
    ld a,[$d5b5]
    dec a
    ret nz
    ld de,$8ab0             ; tiles 171 to 194 of bank 0
    call grey_system
    jr z,dmg_end
    ld a,[$d5b7]
    add 6
    ld c,a
    ld a,[$d5b4]
    cp $40
    jr nz,end_steps
    call spin_ends
    jr end_there
end_steps:
    ld hl,$de00
    call end_half
    call end_half
    ld de,$c145
    ld b,16
    call bank_copy
    jr end_there
dmg_end:
    push de
    call grey_file_open
    pop de
    ret nz
    ld a,[$d5b7]
    inc a
dmg_end_read:
    push af
    push de
    ld de,$d200
    call read_one
    pop de
    pop af
    dec a
    jr nz,dmg_end_read
    ld a,[$d430]
    or a
    jp nz,end_turned
    call end_whole
end_there:
    call tilt_rows
    call view_frame
    ld hl,$c145
    ld a,$b0                ; the spine's palettes: it is out of sight
    ld b,16
    call put_pal
    ld a,[$d430]
    or a
    ld bc,$01ab             ; from the front, tile 171 on
    ld de,$0106
    jr z,end_cells
    call grey_system        ; its tiles were turned round themselves
    jr z,end_cells
    ld bc,$ffc2             ; from the back, turned right round
    ld de,$ff67
end_cells:
    call tilt_cells
    ld a,[$d5b7]
    swap a
    add 120
    ldh [$42],a             ; 120 or 136: only blank rows, where the box is not
    ld a,4
    ld [$d437],a
    xor a
    ret
end_half:                   ; 192 bytes at hl in bank c to video memory at de
    push de
    ld de,$c145
    ld b,192
    call bank_copy
    pop de
    push hl
    push bc
    ld hl,$c145
    ld b,192
    call end_bytes
    pop bc
    pop hl
    ret
tilt_cells:                 ; two rows: tile c, b more each cell; attribute e, d more each row
    ld hl,$9c24
    ld a,[$d5b7]
    or a
    jr z,cells_above
    ld hl,$9de4
cells_above:
    ld a,[$d5b3]
    swap a
    add l
    ld l,a
    call cell_row
    ld a,e
    add d
    ld e,a
    ld a,l
    add 20
    ld l,a
    jr nc,cell_row
    inc h
cell_row:
    push de
    ld d,12
one_cell:
    ld a,1
    ldh [$4f],a
    ld [hl],e
    xor a
    ldh [$4f],a
    ld [hl],c               ; second, as in `empty_map`
    inc hl
    ld a,c
    add b
    ld c,a
    dec d
    jr nz,one_cell
    pop de
    ret

wait_frame:                 ; in place of the wait routine's wait for vertical blank
    ld a,[$c135]
    or a                    ; 0 in the menu over a game: see `in_game`
    jp z,$09c1
    jp frame
piece26:
; ---- the original Game Boy's box: the same drawing, its columns read from the card as they
; are wanted (TURNGREY.BIN: the left side, front, right, back and left again, 21 to a sector)
grey_file_open:
    call box_path
    ld hl,grey_turn_file
    ld b,13
    call copy_b
    ld a,$98
    call put_away_at
    xor a
    call raw_open
    push af
    ld a,$98
    call bring_back_at
    pop af
    or a
    ret
grey_turn_open:             ; past the top and underside
    call grey_file_open
    ret nz
    ld a,$fd                ; sectors 0 and 1 are those
    ld [$d5b4],a
    ld c,$ff
    jr grey_seek
grey_sector_on:
    inc [hl]
    push bc
    ld de,$d200
    call read_one
    pop bc
    ret nz
grey_seek:                  ; read on to sector c of the columns
    ld hl,$d5b4
    ld a,[hl]
    cp c
    jr nz,grey_sector_on
    ret
grey_column:                ; a = the column among all four faces', to c800
    add 16
    ld c,a
    ld a,[$d430]
    cp 3
    ld a,c
    jr nz,grey_order
    cp 218
    jr c,grey_order
    sub 218                 ; the left side leading to the front is the first one
grey_order:
    ld c,0
grey_which:
    cp 21
    jr c,grey_in
    sub 21
    inc c
    jr grey_which
grey_in:
    push af
    call grey_seek
    pop af
    ld l,a
    ld h,0
    add hl,hl
    add hl,hl
    add hl,hl
    ld e,l
    ld d,h
    add hl,hl
    add hl,de               ; 24 to a column
    ld de,$d200
    add hl,de
    ld de,$c800
grey_four:                  ; four rows a byte
    ld a,[hl+]
    ld c,a
    ld b,4
grey_pixel:
    xor a
    rlc c
    rla
    rlc c
    rla
    ld [de],a
    inc e
    dec b
    jr nz,grey_pixel
    ld a,e
    cp 96
    jr nz,grey_four
    jp have_column
grey_flip:
    call vblank_line
    ldh a,[$40]
    or $10
    ld b,a
    ld a,[$d5b3]
    xor 1
    ld [$d5b3],a
    jr z,flip_half
    res 4,b                 ; half 1's tiles count from 9000
flip_half:
    rrca
    ldh [$43],a
    ld a,b
    ldh [$40],a
    ld a,$1b                ; 0 is black, as in Color's
    ldh [$47],a
    xor a
    ret
ids:                        ; tile numbers for the half that is not d5b3's
    ld a,8
    ld [$d62b],a
ids_column:
    ld c,0
ids_row:
    call tile_at
    push af
    xor a
    ldh [$4f],a
    ld a,[$d62b]
    sub 8
    rrca
    rrca
    rrca
    and 15
    ld e,a
    call map_place
    call vwait
    pop af
    ld [hl],a
    inc c
    ld a,c
    cp 12
    jr c,ids_row
    ld a,[$d62b]
    add 8
    ld [$d62b],a
    cp 104
    jr c,ids_column
    ret

piece27:
tilt_show:                  ; one frame, to just below the box
    ld a,[$d43d]
    ld b,a
    ld hl,$d230
tilt_wait:
    ld a,[$d43c]
    ld c,a
    ldh a,[$44]
    cp c
    jr nz,tilt_wait
tilt_drawing:
    ldh a,[$41]
    and 3
    cp 3
    jr nz,tilt_drawing
    ld a,[hl+]
    ld e,a
    ld a,[hl+]
    or a
    jr z,tilt_blank
    push hl
    ld l,a
    add $78
    ldh [$68],a
    ld a,l
    sub 8
    ld l,a
    ld h,$d2
tilt_colours:
    ldh a,[$41]
    and 3
    jr nz,tilt_colours
    ld a,e
    ldh [$42],a
    call pal8
    pop hl
    jr tilt_next
tilt_blank:
    ldh a,[$41]
    and 3
    jr nz,tilt_blank
    ld a,e
    ldh [$42],a
tilt_next:
    dec b
    jr nz,tilt_drawing
    call is_plain
    ret nz
    jp upper_pals
end_bytes:
    ld a,e
    and 15
    call z,turn_poll
    call vwait
    ld a,[hl+]
    ld [de],a
    inc de
    dec b
    jr nz,end_bytes
    ret
tilt_end:                   ; upright again
    call vblank_line
    ld bc,170
    ld de,0
    call tilt_cells
    xor a
    ldh [$42],a
    ld [$d43a],a
    ld [$d437],a
    call is_plain
    ret nz
    call grey_system
    ret z
    ld a,2
    ld [$d437],a
    ret
set_up:                     ; black, an empty map, and both halves' tile numbers
    xor a
    ld [$d437],a            ; a flat face's line colours stop
    call black_all
    xor a
    ldh [$42],a
    ldh a,[$40]
    or $18
    ldh [$40],a
    ld hl,$9c00
empty_map:
    ld a,1
    ldh [$4f],a
    call vwait
    xor a
    ld [hl],a
    ldh [$4f],a
    call vwait
    ld a,170                ; second: an original Game Boy has only the one map
    ld [hl+],a
    ld a,h
    cp $a0
    jr c,empty_map
    ld hl,$8aa0             ; tile 170, black
    ld b,16
empty_tile:
    call vwait
    xor a
    ld [hl+],a
    dec b
    jr nz,empty_tile
    ld a,1
    ld [$d5b3],a
    call ids                ; half 0, then half 1
    xor a
    ld [$d5b3],a
    call ids
    ld a,1
    ld [$d5b1],a
    ret
stand_up:                   ; upright, then a turn by the button in c
    ld a,c
    ld [$d5bf],a
    ld a,$ff
    ld [$d5b9],a
    ld a,37
    jp tilt_far

piece28:
sine:                       ; 96 sin(2.5 a degrees)
    ld hl,sines
    add l
    ld l,a
    ld a,[hl]
    ret
sines:
    db 0,4,8,13,17,21,25,29,33,37,41,44,48,52,55,58,62,65,68,71,74,76,79,81,83,85,87,89,90,92,93,94,95,95,96,96,96
end_whole:                  ; 384 bytes at d200
    ld hl,$d200
    ld b,192
    call end_bytes
    ld b,192
    jp end_bytes

piece29:
map_rows:                   ; b = height: which face row (or 96) goes on each of 96 lines
    ld a,b
    ld [$d632],a
    cpl
    inc a
    ld e,a
    ld d,$ff                ; -height
    ld hl,24576             ; 96 * 256
    ld bc,0
divide:
    add hl,de
    jr nc,divided
    inc bc
    jr divide
divided:
    call turn_poll
    ld de,$c900
    ld a,[$d632]
    ld l,a
    ld a,96
    sub l
    srl a                   ; lines above
    jr z,rows_in
    ld l,a
    ld a,96
above:
    ld [de],a
    inc de
    dec l
    jr nz,above
rows_in:
    ld a,[$d632]
    ld [$d636],a
    ld hl,0
down:
    ld a,h
    ld [de],a
    inc de
    add hl,bc
    ld a,[$d636]
    dec a
    ld [$d636],a
    jr nz,down
below:
    ld a,e
    cp 96
    ret nc
    ld a,96
    ld [de],a
    inc de
    jr below
to_face:                    ; from an angle or a spine to the front or back
    ld c,2
    call far5
    jp draw_step
in_game:                    ; in place of the jump to the menu over a game. All of high memory is the game's there,
    xor a                   ; and what the OS does not use of work RAM: c135 = 0 keeps our code out of it.
    ld [$c135],a            ; The OS puts work RAM back afterwards
    jp $0a88
; two stock library routines of part 4 that nothing calls
piece30:
step_left:
    call count
    ld a,h
    or l
    jp z,$a079
    ld a,[$bc84]
    ld c,a
    ld a,[$bc85]
    ld b,a
    or c
    jr nz,has_before
    ld a,[$c136]
    rra
    jp c,$a079
    ld b,h
    ld c,l
has_before:
    dec bc
    ld a,c
    ld [$bc84],a
    ld a,b
    ld [$bc85],a
    jp $a079
nth:                        ; hl = the a'th id in the folder's list
    ld l,a
    ld h,0
    add hl,hl
    add hl,hl
    ld a,[$bc94]
    add l
    ld l,a
    ld a,[$bc95]
    adc h
    ld h,a
    ret
; A Color keeps the shelf's list as it was sorted, for coming back from a game's versions, the Select
; menu and the like: in the twelfth sectors of the art cache, which art files don't reach.
sorted_before:              ; de = how many; z when it is the same folder's, and has been put back
    call may_keep
    ret nz
    push de
    ld c,21
    call far6
    ld a,e
    pop de
    or a
    ret nz
    ld de,initials          ; behind the list, where hl is
    ld b,4
    jp move
keep_shelf:                 ; de = where the sorted list ends
    call may_keep
    ret nz
    ld hl,initials
    ld b,4
    call move
    ld e,27
    ld c,5
    ld a,5
    call far_to
    xor a
    ldh [$ab],a
    inc a
    ldh [$fd],a
    ret
open_art:                   ; hl = where the FIL goes; z when it is there
    xor a
    ldh [$ab],a
    call grey_system
    jr z,from_card
    push hl
    ld c,15
    call far6
    pop hl
    ldh a,[$ab]
    cpl
    and $80
    ret z                   ; the cache has it
from_card:
    ld c,17
    call far7
    ld a,e
    or a
    ret z
    jp art_bad
versions_left:              ; the same, for a game's versions
    ld a,[$bc9d]
in_list:                    ; a = how many there are now: the one we came out of may have just gone
    ld hl,$bc84
    dec a
    cp [hl]
    jr nc,still_there
    ld [hl],a
still_there:
    inc a
    ret

piece31:
; ---------------------------------------------------------------- the art cache (Color)
; Work RAM banks 2 to 7 hold the last four art files: 12 sectors of room each, 11 used.
; ffac-ffbb their hashes, fffc the one filled last (0, 4, 8 or 12), ffab the sector to come,
; 16 to 63 (an eighth of it is the bank), with bit 7 when it is there already; without, a
; sector read from the card is kept there. 0 is no cache. A file is always read to its end.
cache_sector:               ; 3: that sector to hl, or from hl, which is below d000
    ldh a,[$ab]
    ld b,a
    inc a
    ldh [$ab],a
    ld a,b
    add a
    and $0e
    or $d0
    ld d,a
    ld e,0
    bit 7,b
    jr z,cache_to
    push hl
    ld h,d
    ld l,e
    pop de
cache_to:
    ld a,b
    rrca
    rrca
    rrca
    and 7
    ld b,a                  ; its bank
    ld c,64
cache_eight:                ; the stack is at d000 too, in bank 1: eight bytes at a time, and no
    di                      ; interrupt while another bank is there
    ld a,b
    ldh [$70],a
    ld a,[hl+]
    ld [de],a
    inc de
    ld a,[hl+]
    ld [de],a
    inc de
    ld a,[hl+]
    ld [de],a
    inc de
    ld a,[hl+]
    ld [de],a
    inc de
    ld a,[hl+]
    ld [de],a
    inc de
    ld a,[hl+]
    ld [de],a
    inc de
    ld a,[hl+]
    ld [de],a
    inc de
    ld a,[hl+]
    ld [de],a
    inc de
    ld a,1
    ldh [$70],a
    ei
    dec c
    jr nz,cache_eight
    ret
piece32:
; ---------------------------------------------------------------- an unused routine of the OS's ROM
pocket_map:                 ; what the Pocket's front has in other places
    ld hl,$c145+318
    ld a,$11
    ld [hl+],a
    inc a
    ld [hl+],a
    ld [hl],$20             ; the ribs stop short of its sides
    inc hl
    inc a
    ld [hl],a
    ld l,$97                ; c145+338
    ld [hl+],a
    ld [hl],$20
    ret

; ---------------------------------------------------------------- a store's icon, in its colours
; It is on lines 96 to 103 in palette 3, which is the neighbours' greys above it. So its colours
; go in as line 95's drawing ends, and the greys come back below.
; They are at D508, behind the line colours, with $49 at D501. In the OS's own ROM, for parts
; 8 and 9. Nothing else needs what was in palette 3.
piece33:
store_first:                ; as the icons go up: now, unless something on screen is in greys
    ldh a,[$e1]
    or a
    ret nz
    ldh a,[$40]
    bit 3,a
    ret nz
    call store_known
    ret nz
    jp set_colours
store_known:                ; z when there are any, at hl
    ld hl,$d500
    ld a,[hl+]
    cp $53
    ret nz
    ld a,[hl]
    cp $49
    ld l,8
    ret
paint_store:                ; a frame without line colours
    call blank_tick
store_only:                 ; before line 95
    call store_known
    ret nz
store_wait:
    ldh a,[$44]
    cp 95
    jr nz,store_wait
    call store_line
store_out:
    ldh a,[$44]
    cp 103
    jr nz,store_out
    ld hl,store_greys
store_line:
    ld b,1
    ld e,$98
    jp stream
store_greys:                ; as `greys`
    db 0,0,$a5,$14,$4a,$29,$ef,$3d
store_cell:                 ; c = which tile; bank 1 and its attributes in a, for writing now
    push hl
    ld h,$0a
    ld a,c
    cp 4
    jr nc,store_none
    add a
    add $8a                 ; the palette's c'th colour: bit 15 is set for a store's tile
    push hl
    ld l,a
    ld h,$ff
    ld a,[hl]
    pop hl
    rla
    jr nc,store_none
    inc h
store_none:
    call vwait
    ld a,1
    ldh [$4f],a
    ld a,h
    pop hl
    ret
piece34:
; ---------------------------------------------------------------- the help line
; What the picked line of a menu does, on the bottom row, as in the GBA menus (help_text.py has
; the words). One too wide scrolls as the title does, by the same code, between two stops of
; the screen: line 135, and 144 for the top again. The pieces are where the stock menu has
; routines that nothing calls. This one is in the OS's ROM.
help_wait:                  ; in place of the stock picker's own drawing and wait; e = the button
    ld b,a                  ; a = c135, 0 over a game, whose ffa7 it is
    ldh a,[$a7]
    and b
    jr nz,help_wanted
    call $09cc
    jp $1fb5
help_wanted:
    ld hl,sp+$19            ; the picker's own argument, the line picked
    ld e,[hl]
    ld a,[$bd08]
    push af
    ld a,5                  ; the rest of this is there
    ld [$bd08],a
    add sp,-96
    ld hl,sp+$00            ; room for the words
    call help_on
    call $1fb5
    call help_off
    add sp,96
    pop af
    ld [$bd08],a
    ret
scroll_from:                ; hl = the letters to show, of the title or the help line; de = where
    ld de,$c25d             ; they go in the OS's copy of the screen, b = 20
    ld b,20
    ld hl,title_text
    ldh a,[$ef]
    cp 135                  ; the help line's own stop
    jr nz,scroll_add
    ldh a,[$c0]
    ld l,a
    ldh a,[$c1]
    ld h,a
    ld e,$99
scroll_add:
    ldh a,[$f3]
scroll_along:               ; hl + a
    add l
    ld l,a
    ret nc
    inc h
    ret
scroll_row:                 ; hl = that place, de = its row on the screen
    ld hl,$c25d
    ld de,$99c0
    ldh a,[$ef]
    cp 135
    ret nz
    ld l,$99
    ld de,$9a20
    ret
help_unpack:                ; the b'th line of help to de, a space after it; c = its length
    ld hl,help_text
unpack_from:                ; of those at hl
    ld a,[$bd08]
    push af
    ld a,4                  ; some of the words are there
    ld [$bd08],a
    ld c,0
    inc b
unpack_skip:
    dec b
    jr z,unpack_line
unpack_over:
    call help_byte
    or a
    jr nz,unpack_over
    jr unpack_skip
unpack_line:
    call help_byte
    or a
    jr z,unpack_done
    call unpack_put
    jr unpack_line
unpack_done:
    ld a,$20
    ld [de],a
    pop af
    ld [$bd08],a
    ret
unpack_put:
    bit 7,a
    jr nz,unpack_pair
    ld [de],a
    inc de
    inc c
    ret
unpack_pair:                ; two others, each a letter or a pair itself
    push hl
    ld hl,help_pairs
    add a
    call scroll_along
    ld a,[hl+]
    push hl
    call unpack_put
    pop hl
    ld a,[hl]
    pop hl
    jr unpack_put
help_byte:                  ; the next one; 1 and an address: it goes on there
    ld a,[hl+]
    cp 1
    ret nz
    ld a,[hl+]
    ld h,[hl]
    ld l,a
    jr help_byte
help_on:                    ; hl = room for the words, e = the line picked
    push hl
    call help_select
    pop de
    push de
    call help_unpack
    ld hl,$c299             ; row 17
    ld b,20
    ld a,$20
help_blank:
    ld [hl+],a
    dec b
    jr nz,help_blank
    pop hl
    jp help_placed
piece35:
help_placed:                ; a short one goes in the middle
    ld de,$c299
    ld a,20
    sub c
    jp c,help_wide
    srl a
    add e
    ld e,a
    call help_letters
    jp $09cc
shelf_copy:                 ; 5: the shelf's list, 1536 bytes of it: e = 27 to the cache, $9b from it
    ld hl,$c6f3
kept_sector:
    ld a,e
    ldh [$ab],a
    push de
    push hl
    call cache_sector
    pop hl
    pop de
    inc h
    inc h
    ld a,e
    add 12
    ld e,a
    bit 3,a                 ; 27, 39, 51, then 63
    jr z,kept_sector
    ret
piece36:
help_select:
    ld a,e
    cp 4
    jr c,help_stock
    add $70
    ld l,a
    ld h,$d6
    ld a,[hl]               ; 0 the box, 1 the manual, 2 favourite, 3 about the game
    add 4
help_stock:
    ld b,a
    ret
help_off:                   ; e = the button, kept
    ld a,e
    and 3
    jr z,help_stays
    xor a                   ; A or B: what comes next has none
    ldh [$a7],a
help_stays:
    ldh a,[$f2]
    or a
    ret z
    push de
    ld c,21
    call far
    pop de
    xor a
    ldh [$ef],a
    ldh [$f2],a
    ldh [$cc],a
    ret
help_first:                 ; SCX, SCY, LCDC, BGP, the next line and stop
    db 0,0,0,0,144,$d2
    db 0,0,0,0,135,$cc
piece37:
help_wide:                  ; from the start, after a second
    ld a,c
    ldh [$f2],a
    ld a,l
    ldh [$c0],a             ; the shelf's own stops are not in use
    ld a,h
    ldh [$c1],a
    ld c,20
    call help_letters
    ld a,[hl]
    ldh [$f7],a
    xor a
    ldh [$f3],a
    ldh [$f6],a
    ld a,60
    ldh [$f5],a
    call $09cc
    ld hl,help_first
    ld de,$ffcc
    ld c,12
    call help_letters
    ldh a,[$47]
    ldh [$cf],a
    ldh [$d5],a
    ld a,135
    ldh [$ef],a
    ld a,$cc
    ldh [$f0],a
    ld c,22
    jp far
help_letters:               ; c of them from hl to de
    ld a,[hl+]
    ld [de],a
    inc de
    dec c
    jr nz,help_letters
    ret
; ---------------------------------------------------------------- the letters of a shelf
; B held for a second lists the letters that have games (letters.asm). The sort notes them, so
; they need no reading. This is in a stock routine that nothing calls.
piece38:
held_b:                     ; e = 2 -> on a shelf 0, for no button, if it is let go within a second
    ld a,[$bc86]
    cp 3
    ret nz
    ld b,60
held_frame:
    push bc
    call frame              ; as the wait for a button does
    pop bc
    ld a,$10
    ldh [$00],a
    ldh a,[$00]
    ldh a,[$00]
    ldh a,[$00]
    and $0f
    ld c,a
    ld a,$30
    ldh [$00],a
    ld a,c
    cp $0d                  ; B and nothing with it
    ld e,0
    ret nz
    dec b
    jr nz,held_frame
    inc e
    ld c,5                  ; a tick
    call far7
    call grey_system
    call z,take_down        ; its picture needs the letters' tile numbers
    ld c,16
    call far6
    ld e,2                  ; then as B, which draws the shelf again
    ret
start_letters:
    ld hl,initials
    ld b,4
    xor a
no_letter:
    ld [hl+],a
    dec b
    jr nz,no_letter
    ret
note_letters:               ; from the sorted records
    ld hl,$c6f3
note_one:
    push hl
    ld a,[hl]
    call letter_of
    ld hl,initials
    call bit_of
    or [hl]
    ld [hl],a
    pop hl
    ld a,[$bcbd]
    call further
    call list_over
    jr nz,note_one
    ret
folder_in:                  ; hl -> a cluster
    ld a,[hl+]
    ld c,a
    ld a,[hl+]
    ld b,a
    ld a,[hl+]
    ld e,a
    ld d,[hl]
cluster_in:                 ; de, bc = a cluster: its first sector, to the OS's own c2f3; z when read
    push de
    push bc
    call $34df
    add sp,4
    push hl
    push de
    call $30f1
    add sp,4
    ld a,e
    or a
    ret

piece39:
; ---------------------------------------------------------------- the last of a frame's colours
; For part 8, in a routine of the OS's ROM that nothing calls.
paint_end:
    push hl
    call store_only         ; the icons' row
    pop hl
    ld b,4
    ld e,$a0
    jp stream
line_e:                     ; the end of line e
    ldh a,[$44]
    cp e
    jr nz,line_e
    jp hblank_next
load_ring:                  ; the box's files, with the ring turning on the black screen (Color: the other's is all black)
    ld a,1
    ld [$d690],a
    call load_turn
    xor a
    ld [$d690],a
    jp black_all            ; its tiles are about to go
piece40:
; ---------------------------------------------------------------- the list of recent games
; For the stock part 8, whose list is in work RAM (RECENT in patch_screen.py), over some of our marks: any game's
; name could look like one. In a routine of the OS's ROM that nothing calls.
recent_shown:               ; in place of the call that shows it: c135 = 0 keeps our code out, as over a game
    ld a,[$c135]
    ld [$bc1a],a
    xor a
    ld [$c135],a
    call $a07b
    ld a,[$bc1a]
    ld [$c135],a
    ret
recent_over:                ; in place of part 8's end; keeps e
    add sp,5
    xor a
    ld [$d500],a            ; no line colours,
    ld [$d43c],a            ; and no picture to show
    ret
to_kind:                    ; hl on to the end of the words
    ld a,[hl]
    cp $20
    ret c
    inc hl
    jr to_kind
