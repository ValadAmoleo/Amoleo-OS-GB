; The Game Boy's end of the SNES version's pictures (view.asm has what they are): a part of GBCSYS/AMOLEOOS.BIN like part.asm, which
; goes on to it, with link.asm and link_both.asm behind it. At the end the SNES starts again from the beginning, and so does part.asm.
; d439 is 0 for the box, 1 the manual and 3 About this game's screenshots, d5bc which to start at. d60c-d60f the game's hash.
    db 0,0,0,0
    xor a
    ld [$d690],a                ; the ring would draw in video memory
    ld a,[$d439]
    or a
    ld hl,manuals
    jr nz,has_kind
    ld hl,boxes
has_kind:
    ld de,view_path
kind_on:
    ld a,[hl+]
    ld [de],a
    inc de
    or a
    jr nz,kind_on
    dec de
    ld hl,$d60f                 ; last byte first
    ld b,4
hash_byte:
    ld a,[hl]
    swap a
    call hex_digit
    ld a,[hl-]
    call hex_digit
    dec b
    jr nz,hash_byte
    ld a,e
    ld [page_at],a
    ld a,d
    ld [page_at+1],a
    ld a,$1b
    call send_now               ; until the SNES lets go
    ld a,$a5
    ldh [$f3],a
    ld b,PART_SECTORS
    jp run_part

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
from_file:                      ; only box.asm and then box_zoom.asm, which are behind this, before any picture
    jp next_sector

supply:
    ld a,b
    cp $58
    jr z,more
    cp $5c
    jr z,piece
    cp $70
    jr nz,a_screen
    ld a,[$d439]                ; what it is
    ld [head+2],a
    ld b,a
    ld a,[$d5bc]
    ld [head+6],a
    ld a,b
    cp 3
    jr nz,empty
    ld a,200
    ld [head+4],a
    jr empty
a_screen:                       ; page * 8 + screen
    ld a,b
    and 7
    ld b,a
    ld a,c
    and 7
    ld l,a
    srl b
    rr c
    srl b
    rr c
    srl b
    rr c
    ld a,l
    push af
    ld a,[page_at]
    ld e,a
    ld a,[page_at+1]
    ld d,a
    ld hl,page_words
    call add_text
    ld a,c
    inc a
    ld b,100
    call number
    ld b,10
    call number
    call last_digit
    ld hl,screen_words
    call add_text
    pop af
    call last_digit
    ld hl,bin_words
    call add_text
    ld [de],a
    ld hl,view_path             ; the OS wants it there
    ld de,$d400
path_on:
    ld a,[hl+]
    ld [de],a
    inc de
    or a
    jr nz,path_on
    ld c,9
    call far
    ld a,e
    or a
    jr nz,empty
    ld hl,$d693                 ; where the OS is in the file, as it starts
    ld de,file_start
    call file_place
    xor a
    ld [file_at],a
more:
    ld hl,file_at
    inc [hl]
    ld de,$8000
    ld b,10
next_sector:
    push bc
    push de
    ld c,10
    call far
    ld a,e
    pop de
    pop bc
    or a
    jr nz,empty
    inc d
    inc d
    dec b
    jr nz,next_sector
    ret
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

piece:                          ; block c: from the start again if it is behind
    ld a,[file_at]
    cp c
    jr c,on_to_it
    jr z,more
    ld hl,file_start
    ld de,$d693
    call file_place
    xor a
on_to_it:
    ld [file_at],a
    ld b,a
    ld a,c
    sub b
    jr z,more
    ld b,a
skip_block:
    push bc
    ld b,10
skip_sector:                    ; the OS can't, but what it goes by is known (3d1c): the sector and how many are left. Only for the next
    ld a,[$d6a2]                ; cluster it has to read, the last sector of this one
    inc a
    ld hl,$c2e5
    cp [hl]
    jr z,skip_reads
    ld [$d6a2],a
    ld hl,$d697
skip_carry:
    inc [hl]
    jr nz,skip_count
    inc hl
    ld a,l
    cp $9b
    jr nz,skip_carry
skip_count:
    ld hl,$d69f
    ld a,[hl]
    sub 1
    ld [hl+],a
    jr nc,skipped
    dec [hl]
    jr skipped
skip_reads:
    push bc
    ld de,$8000                 ; the block comes over it
    ld c,10
    call far
    pop bc
skipped:
    dec b
    jr nz,skip_sector
    pop bc
    dec b
    jr nz,skip_block
    ld a,c
    ld [file_at],a
    jr more
file_place:
    ld b,16
    jp move

add_text:                       ; from hl to de, up to its 0, which a then is
    ld a,[hl+]
    or a
    ret z
    ld [de],a
    inc de
    jr add_text
number:                         ; how many b there are in a, and the rest in a
    ld l,$2f
one_more:
    inc l
    sub b
    jr nc,one_more
    add b
    push af
    ld a,l
    ld [de],a
    inc de
    pop af
    ret
last_digit:
    add $30
    ld [de],a
    inc de
    ret

page_words:
    db "/PAGE",0
screen_words:
    db "/SCREEN0",0
bin_words:
    db "BIN",0
manuals:
    db "/SYSTEM/SLOT/MANUALS/SNES/",0
boxes:
    db "/SYSTEM/SLOT/BOXES/SNES/",0
page_at:
    db 0,0
file_at:                        ; the block that comes next
    db 0
file_start:
    db 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
