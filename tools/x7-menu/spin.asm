; The box turning smoothly on a Color. This runs in work RAM, read from the card when the box viewer
; opens (SYSTEM/SLOT/BOXES/X7/TURNCODE.BIN), as the OS file has no room for it. Without the file, or
; with another build's, screen.asm turns the box in steps. It calls routines in part 8 and the ROM.
;
; screen.asm says where the box should be (d430 the side, d5b0 the angle, 0-6) and `go` turns it
; there, two pictures to an angle, and on for as long as Left or Right is held. A picture takes
; two to four frames. The two take turns in the map: rows 3-14 (d5b3 = 0 while they show), then
; rows 19-30, shown by SCY. The faces' edge between them is always between two tiles and SCX
; keeps the box in the middle, so their widths can be any number of pixels.
;
; The faces are held by rows: row n is in work RAM bank 2 + n / 16, page d0 + n % 16, a byte a pixel
; (0, 1, 16 or 17: a bit in each nibble), 218 across, then black. A tile's 8 pixels are then 8 reads
; from places on the page that are written into the code. The last 32 bytes of the pages hold
;   bank 2, pages 0-11   the faces' palettes, 96 bytes each
;   banks 3-5, 0-11      a copy of de00-df7f there, which a flat picture's line colours go over
;   banks 6-7, 0-12      the top and underside, which `ends` swaps with de00-df8f while it reads them
; c800 and c900 are tile columns being drawn and copied. The game's own list of files is before them.
; Opening any file writes over all of this: `keep_code` in screen.asm puts it away meanwhile.

piece_start:                ; at d200, from the file's first sector: is it all right to go on?
    ld a,[$d5e9]
    or a
    ret nz
    ld a,[$d5e8]            ; the folder's list ends before c800
    cp 68
    jr c,room_for_it
    or a
    ret
room_for_it:
    ld hl,$a768             ; and is this the menu it was made with?
    ld de,0
sum_byte:
    ld a,[hl+]
    add e
    ld e,a
    ld a,0
    adc d
    rlca
    ld d,a
    ld a,h
    cp $bb
    jr nz,sum_byte
    ld a,d
    cp menu_sum_high
    ret nz
    ld a,e
    cp menu_sum_low
    ret nz
    ld de,$c800
read_on:
    push de
    call read_one
    pop de
    ret nz
    inc d
    inc d
    ld a,d
    cp $d0
    jr c,read_on
    ld a,$40                ; screen.asm looks after this code from now on, and sends the drawing
    ld [$d5b4],a            ; here once the faces are in
    jp $c900

piece_tables:               ; at c8c0, past the first tile column being drawn
bases:                      ; each side's first column
    db 0,93,109,202
gaps:                       ; rows from one left out to the next, by half how many are
    db 200,48,24,16,12,10,8
big_pals:
    db 0,1,2,3,4,5,0,1,2,3,4,5
flat_pals:
    db 0,0,1,1,2,2,3,3,4,4,5,5
thin_pals:
    db 6,6,6,6,6,6,7,7,7,7,7,7
w1:
    db 0
w2:
    db 0
n1:
    db 0
n:
    db 0
j:
    db 0
pad:
    db 0
drop:
    db 0
ht_which:
    db 0
ht_n:
    db 0
ht_step:
    db 0
ht_step2:
    db 0
kind:
    db 0
lost:
    db 0
gap:
    db 0
skip:
    db 0
row:
    db 0

piece_load:                 ; at c900, and drawn over later: the faces; z when they are in
    call box_path
    ld hl,turn_file
    call is_plain
    jr z,ld_named
    ld hl,flat_turn_file
ld_named:
    call open_13
    ret nz
    ld bc,$0c02             ; the palettes
    call to_strips
    xor a
    ld [ld_column],a
    ld [ld_third],a
    ld b,42                 ; sectors of columns, 96 bytes to each
ld_sector:
    push bc
    ld de,$d200
    call read_one
    pop bc
    ret nz
    ld hl,$d200
ld_piece:
    push bc
    ld de,$c145             ; d200 is banked too: by way of the text buffer
    ld b,32
    call copy_b
    pop bc
    push hl
    ld a,l
    or a
    jr nz,ld_spread
    ld a,h
    cp $d4
    jr nz,ld_spread
    ld a,b                  ; every seventh sector ends with 32 spare
    dec a
ld_seven:
    sub 7
    jr z,ld_skip
    jr nc,ld_seven
    ld a,b
    dec a
    jr z,ld_skip
ld_spread:
    push bc
    ld a,[ld_third]
    add a
    add 2
    ld [ld_at],a
    ld a,[ld_column]
    ld l,a
    ld de,$c145
    ld c,2
ld_bank:
    ld a,[ld_at]
    ldh [$70],a
    inc a
    ld [ld_at],a
    ld h,$d0
ld_pixel:
    ld a,[de]
    inc de
    bit 1,a
    jr z,ld_low
    add 14                  ; 2 and 3 are 16 and 17
ld_low:
    ld [hl],a
    inc h
    bit 5,h                 ; e0
    jr z,ld_pixel
    dec c
    jr nz,ld_bank
    ld a,1
    ldh [$70],a
    ld hl,ld_third
    inc [hl]
    ld a,[hl]
    cp 3
    jr nz,ld_thirds
    ld [hl],0
    ld hl,ld_column
    inc [hl]
ld_thirds:
    pop bc
ld_skip:
    pop hl
    ld a,h
    cp $d4
    jr nz,ld_piece
    dec b
    jr nz,ld_sector
    ld a,3                  ; what the line colours will go over
ld_keep:
    ldh [$70],a
    ld b,a
    ld hl,$de00
    ld de,$d0e0
ld_kept:
    ld a,[hl+]
    ld [de],a
    inc de
    ld a,e
    or a
    jr nz,ld_kept
    ld e,$e0
    ld a,d
    cp $dc
    jr nz,ld_kept
    ld a,b
    inc a
    cp 6
    jr nz,ld_keep
    ld a,1
    ldh [$70],a
    ld [$d5b2],a
    ld c,6                  ; the top and underside, if the art is new enough to have them
ld_end:
    push bc
    ld de,$d200
    call read_one
    pop bc
    jr nz,ld_done
    push bc
    ld b,13
    call to_strips
    pop bc
    inc c
    bit 3,c
    jr z,ld_end
    ld a,1
    ld [$d5b5],a
ld_done:
    xor a
    ret
to_strips:                  ; b pieces of 32 bytes at d200 to the ends of bank c's pages
    ld hl,$d200
    ld d,$d0
ts_piece:
    push bc
    push de
    ld de,$c145
    ld b,32
    call copy_b
    pop de
    push hl
    ld hl,$c145
    ld e,$e0
    ld b,32
    push de
    call bank_copy
    pop de
    inc d
    pop hl
    pop bc
    dec b
    jr nz,ts_piece
    ret
ld_column:
    db 0
ld_third:
    db 0
ld_at:
    db 0

piece_turn:                 ; at ca80, for as long as the viewer is open
    db $c3                  ; jp go, never shortened: `ends` has to be 3 bytes on
    dw go
ends:                       ; for `tilt_start`: the top or underside to video memory at de, its palettes to c145
    push de
    push bc
    xor a                   ; a tilted box can show the lower half of the map: nothing may be there
    ld [j],a
    ld [n],a
    call wipe_rest
    pop bc
    call swap_ends
    pop de
    ld hl,$de00
    call end_half
    call end_half
    ld de,$c145
    ld b,16
    call bank_copy
swap_ends:                  ; c = its bank
    ld a,c
    ldh [$70],a
    ld hl,$de00
    ld de,$d0e0
se_byte:
    ld b,[hl]
    ld a,[de]
    ld [hl+],a
    ld a,b
    ld [de],a
    inc de
    ld a,e
    or a
    jr nz,se_byte
    ld e,$e0
    ld a,d
    cp $dd
    jr nz,se_byte
    ld a,1
    ldh [$70],a
    ret

go:
    ld a,[$d430]            ; where to: 0-55, 14 from side to side
    ld b,a
    add a
    add a
    add a
    sub b
    ld b,a
    ld a,[$d5b0]
    add b
    add a
    ld [target],a
    ld a,[$d5b1]
    or a
    jr nz,go_shown
    call lay_out
    ld a,255                ; none yet: nothing may show before the first is drawn
    ld [pals_for],a
    ld a,[target]
    ld [place],a
    call draw               ; twice, to end in the upper half of the map as every turn does
    call pals
    call lines_on
    jp draw
go_shown:
    ld a,254                ; a tilt may have changed them
    ld [pals_for],a
    call lines_on
go_which:                   ; the short way round
    ld a,[place]
    ld b,a
    ld a,[target]
    sub b
    ret z
    jr nc,go_ahead
    add 56
go_ahead:
    cp 29
    ld a,1
    jr c,go_way
    ld a,55
go_way:
    ld [way],a
go_on:
    ld a,[place]
    call move_on
    ld [place],a
    call draw
    ld a,[place]
    ld hl,target
    cp [hl]
    jr nz,go_on
    call buttons            ; still held: the next angle too
    ld b,$10
    ld hl,way
    bit 1,[hl]
    jr z,go_held
    ld b,$20
go_held:
    cp b
    jr nz,go_there
    ld a,[target]
    call move_on
    call move_on
    ld [target],a
    jr go_on
go_there:                   ; say where it has stopped
    ld a,[place]
    srl a
    ld bc,$ff07
go_side:
    inc b
    sub c
    jr nc,go_side
    add c
    ld [$d5b0],a
    ld a,b
    ld [$d430],a
    ret
move_on:                    ; place a, one on the way
    ld hl,way
    add [hl]
    cp 56
    ret c
    sub 56
    ret
lines_on:                   ; twelve palettes in six places (`turn_poll`), unless the colours are plain
    call is_plain
    ret nz
    ld a,[$d437]
    cp 2
    ret z
    ld a,3
    ld [$d43a],a            ; so that all six go in
    dec a
    ld [$d437],a
    ret
lay_out:                    ; an empty map, then the tile numbers
    call set_up
    ld a,3                  ; and what the line colours went over
lo_bank:
    ldh [$70],a
    ld b,a
    ld hl,$d0e0
    ld de,$de00
lo_byte:
    ld a,[hl+]
    ld [de],a
    inc de
    ld a,l
    or a
    jr nz,lo_byte
    ld l,$e0
    ld a,h
    cp $dc
    jr nz,lo_byte
    ld a,b
    inc a
    cp 6
    jr nz,lo_bank
    ld a,1
    ldh [$70],a
    ld hl,$9c74             ; the stepped turn's other half, blank
    ld bc,$0caa
lo_blank:
    ld d,0
    call id_column
    dec b
    jr nz,lo_blank
    ld hl,$9c70
    ld c,144
    inc d
    call id_column
    ld l,$64
    ld h,$9e
    ld bc,$0d9c
lo_lower:
    ld a,b
    cp 5
    jr nz,lo_same
    ld c,195                ; bank 0's, past the top and underside
lo_same:
    call id_column
    dec b
    jr nz,lo_lower
    ld a,13                 ; the first picture in each half blanks all it does not use
    ld [had],a
    ld [had+1],a
    ret
id_column:                  ; 12 cells down from hl: c, and d more each; hl a cell along
    push hl
    ld e,12
ic_cell:
    call vwait
    ld [hl],c
    ld a,c
    add d
    ld c,a
    ld a,l
    add 32
    ld l,a
    jr nc,ic_same
    inc h
ic_same:
    dec e
    jr nz,ic_cell
    pop hl
    inc hl
    ret

draw:                       ; the box at `place`, to the half not showing, and show it
    ld a,[place]
    ld bc,$ff0e
dr_side:
    inc b
    sub c
    jr nc,dr_side
    add c
    ld [k],a
    ld hl,quarter
    ld [hl],b
    or a
    jr z,dr_kept            ; face on, what still shows needs the last quarter's palettes
    ld a,[pals_for]
    inc a
    jr z,dr_kept
    dec a
    cp b
    call nz,pals
dr_kept:
    ; ---- widths: w1,w2 pixels, big or thin
    ld a,[k]
    ld c,a
    ld b,0
    ld hl,big
    add hl,bc
    ld d,[hl]           ; big, second
    ld hl,thin
    add hl,bc
    ld e,[hl]           ; thin, second
    ld a,14
    sub c
    ld c,a
    ld hl,big
    add hl,bc
    ld a,[hl]           ; big, first
    ld hl,thin
    add hl,bc
    ld l,[hl]           ; thin, first
    ld h,a
    ld a,[quarter]
    rra
    jr c,thin_first
    ld a,h
    ld [w1],a
    ld a,e
    ld [w2],a
    ld a,d              ; how far the big face's far edge has gone back
    jr widths
thin_first:
    ld a,l
    ld [w1],a
    ld a,d
    ld [w2],a
    ld a,h
widths:
    srl a
    srl a
    srl a
    ld [drop],a
    ; ---- which face column each pixel shows, 8 to a tile, and each tile's kind and height
    ld de,offsets
    ld a,[w1]
    cpl
    inc a
    and 7
    ld [pad],a
    jr z,no_pad
    ld b,a
    call blanks
no_pad:
    ld a,[quarter]
    ld b,a
    ld a,[w1]
    call face_columns
    ld a,e
    call tiles_of
    ld [n1],a
    ld a,[w2]
    or a
    jr z,one_face
    ld a,[quarter]
    inc a
    and 3
    ld b,a
    ld a,[w2]
    call face_columns
    ld a,e
    cpl
    inc a
    and 7
    ld b,a
    call nz,blanks
one_face:
    ld a,e
    call tiles_of
    ld [n],a
    ; ---- heights
    ld a,[quarter]
    ld c,a
    ld b,0              ; first
    ld de,kinds
    ld a,[n1]
    call heights
    ld a,[n1]
    ld b,a
    ld a,[n]
    sub b
    jr z,all_heights
    inc c
    ld b,1
    call heights
all_heights:
    ; ---- a tile column at a time
    xor a
    ld [j],a
columns:
    call one_column
    ld hl,j
    inc [hl]
    ld a,[n]
    cp [hl]
    jr nz,columns
    call wipe_rest
    ; ---- show it
    ld a,[w1]
    ld b,a
    ld a,[w2]
    add b
    srl a
    ld b,a
    ld a,[pad]
    add b
    sub 48
    ld b,a
    push bc
    call view_frame
    pop bc
    ld a,b
    ldh [$43],a
    ld a,[$d5b3]
    xor 1
    ld [$d5b3],a
    rrca
    ldh [$42],a
    ret

wipe_rest:              ; whatever the hidden half had last time from tile column j on; it has n now
    ld a,[$d5b3]
    ld c,a
    ld b,0
    ld hl,had
    add hl,bc
    ld a,[n]
    ld b,a
    ld a,[hl]
    ld [hl],b
    ld b,a              ; as many as there were
wipe_more:
    ld a,[j]
    cp b
    jr nc,wiped_all
    push bc
    call wipe_column
    pop bc
    ld hl,j
    inc [hl]
    jr wipe_more
wiped_all:
    call dma_done
    xor a
    ldh [$4f],a
    ret
tiles_of:               ; an address in the offsets, as tiles
    sub offsets_low
    rrca
    rrca
    rrca
    and 31
    ret
blanks:
    ld a,218            ; a black column
    ld [de],a
    inc e
    dec b
    jr nz,blanks
    ret
face_columns:           ; a pixels of face b
    ld c,a
    ld a,e
    add c
    ld [fc_end+1],a
    ld a,b
    ld hl,bases
    add l
    ld l,a
    jr nc,fc_in
    inc h
fc_in:
    ld a,[hl]
    ld [fc_base+1],a
    ld h,93
    bit 0,b
    jr z,fc_big
    ld h,16
fc_big:
    ld l,0
    call divide16
    ld b,h
    ld c,l
    srl h
    rr l
fc_loop:
    ld a,h
fc_base:
    add 0
    ld [de],a
    inc e
    add hl,bc
    ld a,e
fc_end:
    cp 0
    jr nz,fc_loop
    ret
divide16:               ; hl / c
    xor a
    ld b,16
dv:
    add hl,hl
    rla
    cp c
    jr c,dv_no
    sub c
    inc l
dv_no:
    dec b
    jr nz,dv
    ret
heights:                ; a tiles of face c, b = 1 when it goes back to the right: kind, lines lost
    ld [ht_n],a
    ld a,b
    ld [ht_which],a
    push bc
    bit 0,c
    ld h,2              ; a thin face hardly goes back
    jr nz,ht_drop
    ld a,[drop]
    ld h,a
ht_drop:
    ld l,0
    push hl
    ld c,a
    ld a,[ht_n]
    ld c,a
    call divide16       ; for each tile
    pop bc              ; the whole
    ld a,l
    ld [ht_step],a
    ld a,h
    ld [ht_step+1],a
    srl h
    rr l                ; half a tile in
    ld a,[ht_which]
    dec a
    jr z,ht_go
    ld a,c              ; first: from the far edge
    sub l
    ld l,a
    ld a,b
    sbc h
    ld h,a
ht_go:
    pop bc              ; b which, c face
ht_loop:
    ld a,c
    and 1
    ld [de],a
    inc e
    ld a,h
    inc a
    and $fe
    ld [de],a
    inc e
    push bc
    ld a,[ht_step]
    ld c,a
    ld a,[ht_step+1]
    ld b,a
    ld a,[ht_n]
    dec a
    ld [ht_n],a
    ld a,[ht_which]
    dec a
    jr z,ht_add
    ld a,l
    sub c
    ld l,a
    ld a,h
    sbc b
    ld h,a
    jr ht_next
ht_add:
    add hl,bc
ht_next:
    pop bc
    ld a,[ht_n]
    or a
    jr nz,ht_loop
    ret

one_column:             ; draw tile column j
    call turn_poll
    ld a,[j]
    add a
    add a
    add a
    add offsets_low
    ld l,a
    ld h,offsets_high
    ld a,[hl+]
    ld [px0+1],a
    ld a,[hl+]
    ld [px1+1],a
    ld a,[hl+]
    ld [px2+1],a
    ld a,[hl+]
    ld [px3+1],a
    ld a,[hl+]
    ld [px4+1],a
    ld a,[hl+]
    ld [px5+1],a
    ld a,[hl+]
    ld [px6+1],a
    ld a,[hl+]
    ld [px7+1],a
    ld a,[j]
    add a
    add kinds_low
    ld l,a
    ld h,kinds_high
    ld a,[hl+]
    ld [kind],a
    ld a,[hl]
    ld [lost],a
    call other_buf
    call zeros_lost
    ld a,[lost]
    rra
    ld c,a
    ld b,0
    ld hl,gaps
    add hl,bc
    ld a,[hl]
    ld [gap],a
    srl a
    ld [skip],a         ; the first row left out
    xor a
    ld [row],a
run:
    ld a,[row]
    ld b,a
    and 15
    ld c,a
    or $d0
    ld h,a
    ld a,16
    sub c
    ld c,a              ; rows left in this bank
    ld a,[skip]
    sub b
    cp c
    jr nc,run_long
    ld c,a
run_long:
    ld a,b
    swap a
    and 15
    add 2
    ldh [$70],a
    ld a,b
    add c
    ld [row],a
    ld a,c
    add a
    add e
    ld [bound+1],a
    ld a,c
    or a
    jr z,row_end
row_loop:
px0:
    ld l,0
    ld a,[hl]
    add a
px1:
    ld l,0
    or [hl]
    add a
px2:
    ld l,0
    or [hl]
    add a
px3:
    ld l,0
    or [hl]
    ld b,a
px4:
    ld l,0
    ld a,[hl]
    add a
px5:
    ld l,0
    or [hl]
    add a
px6:
    ld l,0
    or [hl]
    add a
px7:
    ld l,0
    or [hl]
    ld c,a
    swap b
    xor b
    and $0f
    xor b
    ld [de],a
    inc e
    ld a,c
    xor b
    and $f0
    xor b
    swap a
    ld [de],a
    inc e
    inc h
    ld a,e
bound:
    cp 0
    jr nz,row_loop
row_end:
    ld a,1
    ldh [$70],a
    call turn_poll
    ld a,[row]
    cp 96
    jr nc,run_done
    ld hl,skip
    cp [hl]
    jr nz,run
    ld a,[gap]
    add [hl]
    ld [hl],a
    ld hl,row
    inc [hl]
    ld a,[hl]
    cp 96
    jr c,run
run_done:
    call zeros_lost
    ; ---- its palettes, then the copy, which goes on while the next is drawn
send:
    call dma_done
    ld a,1
    ldh [$4f],a
    ld a,[j]
    add $64
    ld l,a
    ld h,$9c            ; row 3, or row 19 for half 1's
    ld a,[$d5b3]
    ld b,a              ; what shows: 0 the upper half of the map
    ld c,$08
    or a
    jr nz,attr_upper
    ld h,$9e
    ld a,[j]
    cp 8
    jr c,attr_upper
    ld c,0
attr_upper:
    ld a,[kind]
    or a
    ld de,thin_pals
    jr nz,attr_go
    ld de,big_pals
    call is_plain
    jr z,attr_go
    ld de,flat_pals
attr_go:
    ld b,12
attr_cell:
    ld a,[de]
    inc de
    or c
    push af
    call vwait
    pop af
    ld [hl],a
    ld a,l
    add 32
    ld l,a
    jr nc,attr_same
    inc h
attr_same:
    dec b
    jr nz,attr_cell
    ld a,[buf]
copy_column:            ; page a to column j's tiles
    ldh [$51],a
    xor a
    ldh [$52],a
    ld a,[j]
    add a
    add a
    ld b,a
    add a
    add b               ; 12 j
    ld c,a
    ld a,[$d5b3]
    or a
    ld b,1
    ld a,c
    jr nz,cc_at
    add 160
    jr c,cc_low
    sub 4               ; 156 on in bank 1,
    jr cc_at
cc_low:
    add 195             ; and from the ninth, 195 on in bank 0
    ld b,0
cc_at:
    ld c,a
    ld a,b
    ldh [$4f],a
    ld a,c
    swap a
    ld b,a
    and 15
    or $80
    ldh [$53],a
    ld a,b
    and $f0
    ldh [$54],a
    ld a,$8b
    ldh [$55],a
    ret
wipe_column:                ; black, palettes and all: what was there may be anything
    call turn_poll
    call other_buf
    ld b,192
    call zeros
    jr send
other_buf:              ; de = the tile column buffer that is not being copied, c8 or c9
    ld a,[buf]
    xor 1
    ld [buf],a
    ld d,a
    ld e,0
    ret
zeros_lost:             ; the lines above or below the face
    ld a,[lost]
    ld b,a
    or a
    ret z
zeros:                  ; b bytes at de
    xor a
zero:
    ld [de],a
    inc e
    dec b
    jr nz,zero
    ret
dma_done:
    call turn_poll
    ldh a,[$55]
    rla
    jr nc,dma_done
    ret

pals:                       ; the quarter's palettes, while one side is all that shows
    ld a,[quarter]
    ld [pals_for],a
    ld b,a
    bit 0,a
    jr z,pl_big
    inc a
    and 3
pl_big:
    ld c,3
    ld de,offsets
    call take
    ld a,b
    bit 0,a
    jr nz,pl_thin
    inc a
pl_thin:
    ld c,1
    call take
    ld hl,offsets
    call is_plain
    ld a,$80
    ld c,6
    call nz,pal_lines       ; plain: the big face's six
    ld hl,offsets
    ld de,$d550
    ld b,48
    call copy_b
    ld de,$d200
    ld b,48
    call copy_b
    ld a,$b0                ; and the thin face's two
    ld c,2
    jp pal_lines
take:                       ; c lots of 32 bytes of side a's to de
    ld h,a
    add a
    add h
    add $d0
    ld h,a
    ld l,$e0
    ld a,2
    ldh [$70],a
tk_byte:
    ld a,[hl+]
    ld [de],a
    inc e
    ld a,l
    or a
    jr nz,tk_byte
    ld l,$e0                ; h has moved on by itself
    dec c
    jr nz,tk_byte
    ld a,1
    ldh [$70],a
    ret
big:                        ; 96 and 16 sin(90 n / 14 degrees)
    db 0,11,21,32,42,51,60,68,75,81,86,91,94,95,96
thin:
    db 0,2,4,5,7,9,10,11,13,14,14,15,16,16,16
target:
    db 0
place:
    db 0
way:
    db 0
quarter:
    db 0
k:
    db 0
had:
    db 0
had2:
    db 0
pals_for:
    db 0
buf:
    db $c8
