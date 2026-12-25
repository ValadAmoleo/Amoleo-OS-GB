; What the SNES version draws over the shelf: the Game Boy's screens of text, as the GBA menus' panels, and the letters of a
; shelf. The rest of shelf.asm's program, with which it is assembled: it comes behind the letters in their block, and runs here.
; A panel is drawn in CANVAS, 32 tiles across and 26 down, in the first four palettes' colours 1 (its ground), 2 (what is
; chosen) and 3 (letters); `panel_job` sends what changed, and then the words' map with the panel's place in it. The take-everything
; loop in shelf.asm draws, in its own time; only what is in `nmi`'s part below runs between frames.
CANVAS = $4000                  ; bank 7e, $3400 bytes
TEXT = $7e7400                  ; the screen of text as it came, 512 bytes, and the one that is drawn
OLD = $7e7600
CELLS = TEXT+16
HELP = TEXT+384
MAP7E = $7e7800                 ; BGMAP
KIND = $7e3e00                  ; for each of the 18 rows, a word: 0 nothing, 1 a title, 2 a menu's, 3 as it is; $8000 chosen
ROW_Y = $7e3e40
FROM = $7e3e80                  ; its first letter, and past the last
TO = $7e3ec0
WERE = $100                     ; behind each, the same for what is drawn
SHELF_IS = $7e3d00              ; the name of the shelf that is up
LETTERS_IN = $7e3d80            ; the letters it has, a byte each
; the direct page goes on
boxed = $a4                     ; the panel's cells are the lit ones
menu = $a6                      ; it is a menu, not a page
row2 = $a8
cells = $aa                     ; the row's first
y_at = $ac
ink_to = $ae
items = $b0
pitch = $b2
whole_new = $b4
has_help = $b6
left = $b8                      ; the panel's place, in tiles
across = $ba
top = $bc
down = $be
shown = $c0                     ; how many of its columns are seen, from the right
f0 = $c2
f1 = $c4
f2 = $c6
select_for = $c8                ; frames held
b_for = $ca
options = $cc                   ; c136
many = $ce                      ; the letters: how many there are, which is chosen and was, and lines
chosen = $d0
chosen_was = $d2
lines = $d4
repeat = $d6
closing = $d8
blink = $da                     ; another panel comes where one is: not seen until it is all there

STARS = $7e3a00                 ; for the SNES's sprites: 128 of four bytes, and two bits more for each

org $7e8000
more:
; ---- the star of a favourite, on its cartridge: four sprites for each of the five slots
star_tiles:                     ; the picture is off
    .a16
    .i16
    ldx #508
no_star_yet:
    lda #$f000
    sta.l STARS,x
    txa
    lsr
    lsr
    and #3
    ora #$20fc                  ; in front of the cartridges, not of the consoles
    sta.l STARS+2,x
    dex
    dex
    dex
    dex
    bpl no_star_yet
    ldx #30
no_more_yet:
    lda #0
    sta.l STARS+512,x
    dex
    dex
    bpl no_more_yet
    lda #$4fc0
    sta $2116
    jsr star_tile_out
    .a16
    lda #$59d0                  ; behind the first console's tiles: two lines of a shadow
    sta $2116
    lda #$ffff
    sta $2118
    sta $2118
    ldx #14
shadow_blank:
    stz $2118
    dex
    bne shadow_blank
    lda #$219d                  ; its eleven sprites are behind the stars'
    ldx #40
shadow_tile:
    sta.l STARS+82,x
    dex
    dex
    dex
    dex
    bpl shadow_tile
    sep #$20
    lda #129
    sta $2121
    lda #$3f                    ; gold, and its edge
    sta $2122
    lda #$1b
    sta $2122
    lda #$86
    sta $2122
    lda #$04
    sta $2122
    rep #$20
    rts
star_tile_out:
    ldx #0
star_tile:
    ldy #8
star_line:
    lda.l star,x
    inx
    inx
    sta $2118
    dey
    bne star_line
    ldy #8
star_blank:                     ; its other two bits
    stz $2118
    dey
    bne star_blank
    cpx #64
    bne star_tile
    rts
star:
    db 0,4,4,10,4,10,14,$f1,$7f,$80,$1f,$60,$1f,$20,$1b,$24
    db 0,0,0,0,0,0,0,$e0,$c0,$20,0,$c0,0,$80,0,$80
    db $20,$5b,0,$71,0,0,0,0,0,0,0,0,0,0,0,0
    db $80,$40,0,$c0,0,0,0,0,0,0,0,0,0,0,0,0
; the GBA menus' path into the console (Slot_CartQ8), frame by frame: to the slot, a catch there, and in
way_in:
    db 0,1,4,10,17,24,32,39,43,46,46,47,48,49,50,51,52,52,58,69,86,103,122,136,147,152,154
glide:                          ; what is left to go, as the GBA menus' spring (slot_navigation.h) has it: 34/128 is 16/60, 98/128 its exp
    .a16
    .i16
    lda.b options
    and #2
    bne glide_over              ; animation is off
    lda.b position
    ora.b velocity
    beq glided
    lda.b position
    ldx #34
    jsr part_of
    .a16
    clc
    adc.b velocity
    sta.b n0
    clc
    adc.b position
    ldx #98
    jsr part_of
    .a16
    sta.b position
    lda.b n0
    ldx #34
    jsr part_of
    .a16
    eor #$ffff
    sec
    adc.b velocity
    ldx #98
    jsr part_of
    .a16
    sta.b velocity
    clc
    adc #40
    cmp #81
    bcs glides
    lda.b position
    clc
    adc #40
    cmp #81
    bcs glides
glide_over:
    stz.b position
    stz.b velocity
glides:
    lda.b position              ; in whole pixels
    clc
    adc #64
    asl
    xba
    and #$00ff
    bcc glides_left
    ora #$ff00
glides_left:
    sta.b offset
glided:
    rts
part_of:                        ; a times x, over 128, by the picture chip: the letters use the other multiplier
    .a16
    sep #$20
    sta $211b
    xba
    sta $211b
    txa
    sta $211c
    rep #$20
    lda $2133                   ; its lowest byte is at 2134
    asl
    lda $2135
    rol
    rts
send_stars:
    .a16
    .i16
    stz $2102
    lda #$0400
    sta $4300
    lda #STARS-$7e0000
    sta $4302
    lda #544
    sta $4305
    sep #$20
    lda #$7e
    sta $4304
    lda #1
    sta $420b
    rep #$20
    rts
stars:                          ; where they are in the next frame
    .a16
    .i16
    ldx #8
star_slot:
    phx
    stz.b n2                    ; none
    lda.b opening               ; nor while versions open or close: split.asm moves them
    lsr
    bne star_none
    lda.b slot_state,x
    cmp #4
    bne star_none
    lda.b mode                  ; only the picked one goes in
    beq star_seen
    cmp #8
    bcs star_seen
    cpx.b slot
    bne star_none
star_seen:
    sec                         ; how far it is from the left
    lda.b slot_column,x
    sbc.b at_column
    and #63
    cmp #32
    bcc star_right
    ora #$ffc0
star_right:
    asl
    asl
    asl
    sec
    sbc.b offset
    sec
    sbc.b lean
    clc
    adc #80
    sta.b n0
    jsr raised                  ; 8 higher then
    .a16
    lsr
    sta.b n1
    txa
    xba
    asl
    asl
    asl
    asl
    tax
    lda.l $7f0000+STORE+11,x
    and #$00ff
    beq star_none
    lda.l $7f0000+STORE+12,x
    and #$00ff
    clc
    adc.b n0
    sta.b n0
    clc
    adc #16
    cmp #272
    bcs star_none
    lda.l $7f0000+STORE+13,x
    and #$00ff
    adc #32
    adc.b sunk
    lsr.b n1
    bcc star_height
    sbc #8
star_height:
    cmp #224
    bcs star_none
    xba
    sta.b n1
    inc.b n2
star_none:
    lda 1,s                     ; 16 bytes a slot
    asl
    asl
    asl
    tax
    lda.b n2
    bne star_there
    lda #$f000
    sta.l STARS,x
    sta.l STARS+4,x
    sta.l STARS+8,x
    sta.l STARS+12,x
    bra star_next
star_there:
    stz.b n2
    inx
    inx
    inx
    inx
    lda.b n0                    ; its right half
    clc
    adc #8
    jsr star_half
    .a16
    asl.b n2
    asl.b n2
    dex
    dex
    dex
    dex
    lda.b n0
    jsr star_half
    .a16
star_next:
    lda 1,s
    lsr
    tax
    sep #$20
    lda.b n2
    sta.l STARS+512,x
    rep #$20
    plx
    dex
    dex
    bpl star_slot
    lda #$f000                  ; and the shadow under the picked one, when it is where it belongs
    sta.b n1
    ldx.b slot
    lda.b slot_state,x
    cmp #4
    bne shadow_is
    lda.b sunk
    ora.b in_versions
    bne shadow_is
    lda.b offset
    clc
    adc #6
    cmp #13
    bcs shadow_is
    lda #$8a00
    sta.b n1
shadow_is:
    lda #163                    ; from its right end
    sec
    sbc.b offset
    ldx #40
shadow_part:
    pha
    ora.b n1
    sta.l STARS+80,x
    pla
    sec
    sbc #8
    cpx #4
    bne shadow_on
    adc #1                      ; the last two overlap: 86 across
shadow_on:
    dex
    dex
    dex
    dex
    bpl shadow_part
    rts
star_half:                      ; two sprites, one under the other, at a
    .a16
    pha
    and #$00ff
    ora.b n1
    sta.l STARS,x
    clc
    adc #$0800
    sta.l STARS+8,x
    pla
    and #$0100                  ; bit 8 of where they are
    beq star_on_screen
    lda.b n2
    ora #$0011
    sta.b n2
star_on_screen:
    rts

; ---- a screen of text has come: called from `row` when its two rows are there
text_here:
    .a8
    .i16
    rep #$20
    ldx.b dest
    lda.l $7f0002,x
    cmp #WANT_TEXT
    bne no_text
    lda.l $7f0000,x
    cmp #$4f41
    bne no_text
    lda.b mode                  ; the shelf, or a text already
    beq may_have_text
    cmp #8
    beq may_have_text
    lda.l $7f0006,x             ; a game goes in: is it in place?
    cmp #$ff00
    bcc no_text
    inc.b is_up
    bra no_text
may_have_text:
    lda.l $7f0006,x
    cmp.b text_seq
    beq same_text
    txy
    stz.b t0
    ldx #5
    jsr sum_bytes
    .a16
    tya
    clc
    adc #5                      ; from 16
    tay
    ldx #360
    jsr sum_bytes
    .a16
    ldx.b dest
    lda.b t0
    cmp.l $7f0004,x
    bne no_text
    lda.l $7f0006,x
    sta.b text_seq
    cmp #$ff00
    bcc is_text
    inc.b panel_shut            ; a game chosen there starts
    lda #$ffff
    sta $6004
    stz.b speed
    lda #2
    sta.b mode
    bra no_text
is_text:
    ldy #TEXT-$7e0000
    lda #511
    phb
    mvn $7f,$7e
    plb
    lda.l TEXT+8
    sta.b t0
    lda.l TEXT+9
    jsr settings_are
    .a16
    lda #1
    sta.b text_new
    lda #8
    sta.b mode
same_text:
    stz.b text_age
no_text:
    sep #$20
    rts
sum_bytes:                      ; x bytes from 7f:0006+y, which moves on, to t0
    .a16
    .i16
    phx
    tyx
    lda.l $7f0006,x
    plx
    and #$00ff
    clc
    adc.b t0
    sta.b t0
    iny
    dex
    bne sum_bytes
    rts

settings_are:                   ; t0 = c135, a = c136 and c137: nothing if they have not changed, or X and Y would not last
    .a16
    .i16
    sta.b t1
    and #$00ff
    sta.b options
    lda.b t0
    and #$0002
    sta.b t0
    lda.b t1
    and #$0f00
    ora.b t0
    cmp.b settings_was
    beq settings_kept
    sta.b settings_was
    lsr.b t0
    lda.b t0
    eor #1
    sta.b console
    inc.b recolour
    lda.b settings_was          ; what an SGB has: Standard, Light, Dark, and by the time
    xba
    and #$000f
    cmp #1
    beq is_light
    lda #0
is_light:
    sta.b theme
    inc.b look
settings_kept:
    rts

; ---- drawing. a = 8 bits outside
draw_text:
    .a8
    .i16
    lda.b text_new
    stz.b text_new
    cmp #2
    bcc draw_page
    jmp draw_letters
draw_page:
    phb
    lda #$7f                    ; the letters' bank
    pha
    plb
    rep #$20
    stz.b boxed                 ; a window is lit but for what is chosen in it; elsewhere it is the other way round
    ldx #0
    ldy #18
count_row:
    stz.b f0
    lda #20
    sta.b f1
count_cell:
    lda.l CELLS,x
    inx
    and #$0080
    beq not_lit
    inc.b f0
not_lit:
    dec.b f1
    bne count_cell
    lda.b f0
    cmp #10
    bcc not_wide
    inc.b boxed
not_wide:
    dey
    bne count_row
    lda.b boxed
    cmp #3
    lda #0
    rol
    sta.b boxed
    sta.b menu
    stz.b items
    stz.b row2
    stz.b cells
look_row:                       ; what there is in each
    lda #0
    ldx.b row2
    sta.l KIND,x
    ldx.b cells
    lda.b boxed
    beq in_window
    lda.l CELLS+1,x
    ora.l CELLS+18,x
    and #$0080
    beq row_looked
in_window:
    ldy #0
find_first:
    lda.l CELLS,x
    and #$007f
    cmp #$21
    bcs has_first
    inx
    iny
    cpy #20
    bne find_first
    bra row_looked
has_first:
    cmp #$2d
    bne no_line
    lda.l CELLS+1,x             ; a line across
    and #$007f
    cmp #$2d
    beq row_looked
no_line:
    lda.l CELLS,x
    asl
    xba
    and #$0001
    eor.b boxed
    sta.b f0
    txa
    ldx.b row2
    sta.l FROM,x
    lda.b cells
    clc
    adc #20
    tax
find_last:
    dex
    lda.l CELLS,x
    and #$007f
    cmp #$21
    bcc find_last
    txa
    inc
    ldx.b row2
    sta.l TO,x
    inc.b items
    lda.b f0
    beq not_chosen
    cpx #0                      ; a page's title and foot can be lit
    beq is_lit
    cpx #34
    beq is_lit
    lda #1
    sta.b menu
is_lit:
    lda #$8000
not_chosen:
    ora #3
    sta.l KIND,x
row_looked:
    lda.b cells
    clc
    adc #20
    sta.b cells
    ldx.b row2
    inx
    inx
    stx.b row2
    cpx #36
    bne look_row
    lda.l TEXT+7
    and #$00ff
    sta.b has_help
    lda.b menu
    bne lay_menu
; a page: every line where it is
    lda #5
    sta.b y_at
    ldx #0
    lda.b items
    beq pages_laid
page_top:                       ; from the first that has something
    lda.l KIND,x
    bne page_line
    inx
    inx
    cpx #36
    bne page_top
page_line:
    lda.b y_at
    sta.l ROW_Y,x
    clc
    adc #11
    sta.b y_at
    lda.l KIND,x
    beq empty_line
    lda.b y_at
    sta.b f0                    ; the foot of the last that has
empty_line:
    inx
    inx
    cpx #36
    bcc page_line
    lda.b f0
    sta.b y_at
pages_laid:
    lda #6
    sta.b left
    lda #20
    bra laid_out
lay_menu:                       ; a title, and the rest a line each
    ldx #0
menu_top:
    lda.l KIND,x
    bne has_top
    inx
    inx
    cpx #36
    bne menu_top
has_top:
    bmi no_heading
    lda #1
    sta.l KIND,x
    dec.b items
no_heading:
    ldy #17                     ; as far apart as in the GBA menus
    lda.b items
    cmp #9
    bcc few_items
    ldy #12
few_items:
    sty.b pitch
    lda #26
    sta.b y_at
    ldx #0
menu_line:
    lda.l KIND,x
    beq menu_next
    cmp #1
    bne menu_item
    lda #7
    sta.l ROW_Y,x
    bra menu_next
menu_item:
    and #$8000
    ora #2
    sta.l KIND,x
    lda.b y_at
    sta.l ROW_Y,x
    clc
    adc.b pitch
    sta.b y_at
menu_next:
    inx
    inx
    cpx #36
    bne menu_line
    lda #1
    sta.b left
    lda #30
laid_out:
    sta.b across
    lda.b y_at                  ; the help line goes below, and from the start of a tile
    clc
    adc #11
    ldx.b has_help
    beq no_help_here
    adc #40
no_help_here:
    lsr
    lsr
    lsr
    cmp #26
    bcc not_too_tall
    lda #26
not_too_tall:
    sta.b down
    lda #22
    sec
    sbc.b down
    bcs has_room
    lda #0
has_room:
    lsr
    sta.b top
; is it what is there, but for some lines?
    stz.b whole_new
    lda.b panel_on
    cmp #1
    bne all_new
    lda.l TEXT+7
    eor.l OLD+7
    and #$00ff
    beq help_same
    lda.b has_help              ; another line of help is still a line of help
    beq all_new
    lda.l OLD+7
    and #$00ff
    beq all_new
help_same:
    ldx #34
same_layout:
    lda.l KIND,x
    eor.l KIND+WERE,x
    and #$7fff
    bne all_new
    lda.l KIND,x
    beq same_line
    lda.l ROW_Y,x
    cmp.l ROW_Y+WERE,x
    bne all_new
same_line:
    dex
    dex
    bpl same_layout
    bra lay_it
all_new:
    inc.b whole_new
    lda.b panel_on
    sta.b blink
    lda #0
    sta.b y_at
    lda.b down
    asl
    asl
    asl
    ldx #$00ff                  ; colour 1
    jsr fill_panel
    .a16
lay_it:
    lda #26
    sta.b up_row
    stz.b up_end
    stz.b row2
    stz.b cells
draw_row:
    ldx.b row2
    lda.l KIND,x
    beq row_drawn
    lda.b whole_new
    bne row_changed
    ldx.b cells
    ldy #10
same_cells:
    lda.l CELLS,x
    cmp.l CELLS+512,x
    bne row_changed
    inx
    inx
    dey
    bne same_cells
    bra row_drawn
row_changed:
    jsr draw_line
    .a16
row_drawn:
    lda.b cells
    clc
    adc #20
    sta.b cells
    ldx.b row2
    inx
    inx
    stx.b row2
    cpx #36
    bne draw_row
    lda.b has_help
    beq text_is_drawn
    lda.b whole_new
    bne help_changed
    ldx.b has_help
    dex
same_help:
    lda.l HELP,x
    eor.l HELP+512,x
    and #$00ff
    bne help_changed
    dex
    bpl same_help
    lda.l TEXT+7
    eor.l OLD+7
    and #$00ff
    beq text_is_drawn
help_changed:
    jsr draw_help
    .a16
text_is_drawn:
    ldx #TEXT-$7e0000
    ldy #OLD-$7e0000
    lda #511
    phb
    mvn $7e,$7e
    plb
    ldx #KIND-$7e0000
    ldy #KIND+WERE-$7e0000
    lda #255
    phb
    mvn $7e,$7e
    plb
    lda #1
    sta.b panel_on
    lda.b across
    sta.b shown
    lda.b whole_new
    beq send_lines
    stz.b up_row
    lda.b down
    sta.b up_end
    jsr place_panel
    .a16
send_lines:
    lda.b up_row
    cmp.b up_end
    bcs nothing_to_send
    lda #1
    sta.b panel_up
nothing_to_send:
    plb
    sep #$20
    rts

draw_line:                      ; the row at row2
    .a16
    .i16
    ldx.b row2
    lda.l ROW_Y,x
    sta.b y_at
    lda.l KIND,x
    pha
    and #$7fff
    cmp #1
    beq a_title
    ldx.b pitch                 ; the ground behind it: a menu's bar is 14 high
    dex
    dex
    dex
    cmp #2
    beq bar_high
    ldx #11
bar_high:
    cpx #9
    bne bar_is
    ldx #12
bar_is:
    pla
    pha
    stx.b f2
    ldx #$00ff
    asl
    bcc plain_line
    ldx #$ff00                  ; colour 2
plain_line:
    lda.b f2
    jsr fill_inner
    .a16
    pla
    and #$7fff
    cmp #3
    beq as_it_is
    lda.b pitch
    cmp #17
    bne tight_line
    inc.b y_at
tight_line:
    lda.b left                  ; the words on the left, up to two spaces, and what is past them on the right
    inc
    asl
    asl
    asl
    adc #7
    sta.b x_at
    ldx.b row2
    lda.l TO,x
    sta.b ink_to
    lda.l FROM,x
    tax
label_letter:
    cpx.b ink_to
    beq label_over
    lda.l CELLS,x
    and #$7f7f
    cmp #$2020
    beq label_gap
    and #$00ff
    jsr put_letter
    .a16
    inx
    bra label_letter
label_gap:
    inx
    lda.l CELLS,x
    and #$007f
    cmp #$0020
    beq label_gap
    stx.b f0
    lda.b ink_to                ; as long as it is, from the right
    sec
    sbc.b f0
    jsr times_six
    .a16
    eor #$ffff
    sec
    adc #234
    sta.b x_at
rest_of_line:
    cpx.b ink_to
    bcs label_over
    lda.l CELLS,x
    and #$007f
    jsr put_letter
    .a16
    inx
    bra rest_of_line
label_over:
    rts
as_it_is:                       ; all 20, in the middle
    lda #68
    sta.b x_at
    lda.b cells
    tax
    clc
    adc #20
    sta.b ink_to
    bra rest_of_line
a_title:
    pla
    ldx.b row2
    lda.l TO,x
    sta.b ink_to
    sec
    sbc.l FROM,x
    jsr times_six
    .a16
    lsr
    eor #$ffff
    sec
    adc #128
    sta.b x_at
    lda #12
    ldx #$00ff
    jsr fill_inner
    .a16
    ldx.b row2
    lda.l FROM,x
    tax
    bra rest_of_line
times_six:
    asl
    sta.b f1
    asl
    adc.b f1
    rts

draw_help:                      ; in lines of 36 letters, whole words
    .a16
    .i16
    lda.b down
    asl
    asl
    asl
    sec
    sbc #40
    sta.b y_at
    lda #40
    ldx #$00ff
    jsr fill_panel
    .a16
    ldx #0
help_line:
    lda.l HELP,x                ; none at the start of a line
    and #$00ff
    cmp #$0020
    bne help_starts
    inx
help_starts:
    cpx.b has_help
    bcs help_over
    stx.b f0                    ; how much of it goes here
    stx.b ink_to
    ldy #0
help_fits:
    cpx.b has_help
    bcs help_all
    lda.l HELP,x
    and #$00ff
    cmp #$0020
    bne help_on
    stx.b ink_to
help_on:
    inx
    iny
    cpy #37
    bne help_fits
    bra help_cut
help_all:
    ldx.b has_help
    stx.b ink_to
help_cut:
    ldx.b f0
    lda #23
    sta.b x_at
help_letter:
    cpx.b ink_to
    bcs help_line_over
    lda.l HELP,x
    and #$007f
    jsr put_letter
    .a16
    inx
    bra help_letter
help_line_over:
    lda.b y_at
    clc
    adc #12
    sta.b y_at
    bra help_line
help_over:
    rts

put_letter:                     ; a at x_at, y_at, in colour 3; keeps x
    .a16
    .i16
    phx
    sec
    sbc #32
    bcc no_letter
    beq no_letter
    asl
    asl
    sta.b f1
    asl
    adc.b f1
    adc #LETTERS
    tay
    lda.b x_at
    and #7
    tax
    lda.l powers,x
    sep #$20
    sta.l $004202
    rep #$20
    lda.b y_at
    and #7
    sta.b t0
    asl
    sta.b t1
    lda.b y_at
    and #$fff8                  ; 512 bytes a row of tiles
    asl
    asl
    asl
    asl
    asl
    asl
    adc.b t1
    sta.b t1
    lda.b x_at
    and #$fff8
    asl
    adc.b t1
    adc #CANVAS
    tax
    lda #12
    sta.b t2
    sep #$20
letter_down:
    lda 0,y
    iny
    asl
    sta.l $004203
    inc.b t0
    nop
    nop
    lda.l $004217
    beq none_here
    pha
    ora.l $7e0000,x
    sta.l $7e0000,x
    pla
    ora.l $7e0001,x
    sta.l $7e0001,x
none_here:
    lda.l $004216
    beq none_beside
    pha
    ora.l $7e0010,x
    sta.l $7e0010,x
    pla
    ora.l $7e0011,x
    sta.l $7e0011,x
none_beside:
    inx
    inx
    lda.b t0
    cmp #8
    bne in_same_tile
    stz.b t0
    rep #$20
    txa
    clc
    adc #496
    tax
    sep #$20
in_same_tile:
    dec.b t2
    bne letter_down
    rep #$20
no_letter:
    lda.b x_at
    clc
    adc #6
    sta.b x_at
    plx
    rts

fill_panel:                     ; a lines from y_at in x (what a line of a tile is), all the panel's width
    .a16
    .i16
    sta.b f2
    stx.b f1
    lda.b left
    sta.b t0
    lda.b across
    sta.b t1
    bra fill
fill_inner:                     ; the same, but a tile at each side
    .a16
    .i16
    sta.b f2
    stx.b f1
    lda.b left
    inc
    sta.b t0
    lda.b across
    dec
    dec
    sta.b t1
fill:                           ; t1 tiles from t0
    lda.b y_at
    lsr
    lsr
    lsr
    cmp.b up_row
    bcs not_above
    sta.b up_row
not_above:
    lda.b y_at
    clc
    adc.b f2
    adc #7
    lsr
    lsr
    lsr
    cmp.b up_end
    bcc not_below
    sta.b up_end
not_below:
    lda.b y_at
fill_line:
    pha
    pha
    and #7
    asl
    sta.b t2
    pla
    and #$fff8
    asl
    asl
    asl
    asl
    asl
    asl
    adc.b t2
    sta.b t2
    lda.b t0
    asl
    asl
    asl
    asl
    adc.b t2
    adc #CANVAS
    tax
    ldy.b t1
fill_tile:
    lda.b f1
    sta.l $7e0000,x
    txa
    clc
    adc #16
    tax
    dey
    bne fill_tile
    pla
    inc
    dec.b f2
    bne fill_line
    rts

; ---- the words' map: the title and the shelf's name, and a panel over them
plain_map:
    .a16
    .i16
    lda #NO_TILE
    ldx #2046
no_words:
    sta.l MAP7E,x
    dex
    dex
    bpl no_words
    lda.b in_versions           ; those names are in a panel's colours: palette 1
    xba
    asl
    asl
    adc #$2038
    sta.b f0
    ldx #126
some_words:
    txa
    lsr
    clc
    adc.b f0
    sta.l MAP7E+$480,x          ; the title, from row 18
    txa
    lsr
    clc
    adc #$2078
    sta.l MAP7E+$40,x           ; the name, from row 1
    dex
    dex
    bpl some_words
    rts
place_panel:                    ; the last `shown` columns of it, at its left
    .a16
    .i16
    jsr plain_map
    .a16
    lda.b shown
    beq placed
    stz.b f0                    ; its row
place_row:
    lda.b f0
    clc
    adc.b top
    asl
    asl
    asl
    asl
    asl
    adc.b left
    asl
    tax
    lda.b f0
    asl
    asl
    asl
    asl
    asl
    adc.b left
    adc.b across
    sec
    sbc.b shown
    clc
    adc #$24b8                  ; palette 1, from tile b8
    sta.b f1
    lda.b has_help              ; the help line is dimmer: palette 2
    beq place_cells
    lda.b f0
    clc
    adc #5
    cmp.b down
    bcc place_cells
    lda.b f1
    adc #$03ff
    sta.b f1
place_cells:
    ldy.b shown
place_cell:
    lda.b f1
    sta.l MAP7E,x
    inc.b f1
    inx
    inx
    dey
    bne place_cell
    inc.b f0
    lda.b f0
    cmp.b down
    bne place_row
placed:
    rts
shut_panel:
    .a8
    .i16
    stz.b panel_shut
    rep #$20
    stz.b text_new
    lda.b panel_on
    cmp #2                      ; the letters go as they came
    beq go_on_shutting
    stz.b panel_on
    jsr plain_map
    .a16
    lda #2
    sta.b panel_up
go_on_shutting:
    sep #$20
    rts

; ---- the letters of the shelf
draw_letters:                   ; text_new was 2: all of it, 3: another is chosen, 4: more or less of it is seen
    .a8
    .i16
    phb
    pha
    lda #$7f
    pha
    plb
    pla
    rep #$20
    and #$00ff
    cmp #4
    beq letters_slide
    pha
    lda #26
    sta.b up_row
    stz.b up_end
    pla
    cmp #3
    beq another_letter
    stz.b left
    stz.b top
    stz.b has_help
    stz.b y_at
    lda #22
    sta.b down
    lda #176
    ldx #$00ff
    jsr fill_panel
    .a16
    stz.b f0
all_letters:
    lda.b f0
    jsr one_letter
    .a16
    inc.b f0
    lda.b f0
    cmp.b many
    bne all_letters
letters_slide:
    jsr place_panel
    .a16
    lda.b up_end
    beq only_map
    lda #1
    bra letters_go
only_map:
    lda #2
letters_go:
    sta.b panel_up
    plb
    sep #$20
    rts
another_letter:
    lda.b chosen_was
    jsr one_letter
    .a16
    lda.b chosen
    sta.b chosen_was
    jsr one_letter
    .a16
    lda #1
    bra letters_go
one_letter:                     ; the a'th
    .a16
    .i16
    pha
    ldy #1                      ; which column, in tiles, and line
    cmp.b lines
    bcc in_first
    sbc.b lines
    ldy #5
in_first:
    sty.b t0
    sta.b f1                    ; 11 lines each, in the middle of 176
    asl
    asl
    adc.b f1
    asl
    adc.b f1
    sta.b y_at
    lda.b lines
    asl
    asl
    adc.b lines
    asl
    adc.b lines
    lsr
    eor #$ffff
    sec
    adc #88
    clc
    adc.b y_at
    sta.b y_at
    lda #3
    sta.b t1
    lda #11
    sta.b f2
    lda.b t0
    asl
    asl
    asl
    adc #9
    sta.b x_at
    ldx #$00ff
    lda 1,s
    cmp.b chosen
    bne not_this_one
    ldx #$ff00
not_this_one:
    stx.b f1
    jsr fill
    .a16
    dec.b y_at
    plx
    lda.l LETTERS_IN,x
    and #$00ff
    beq number_sign
    cmp #27
    beq number_sign
    adc #$40
    bra put_it
number_sign:
    lda #$23
put_it:
    jmp put_letter

; ---- between frames
send_look:                      ; the theme
    .a16
    .i16
    stz.b look
    lda.b theme
    asl
    asl
    asl
    asl
    tax
    sep #$20
    stz $2121
    ldy #2
    jsr look_colours
    .a8
    lda #5
    sta $2121
    ldy #3
    jsr look_colours
    .a8
    lda #9
    sta $2121
    ldy #3
    jsr look_colours
    .a8
    lda #131                    ; the shadow
    sta $2121
    rep #$20
    lda.b theme
    asl
    tax
    sep #$20
    lda.l shades,x
    sta $2122
    lda.l shades+1,x
    sta $2122
    rep #$20
    rts
look_colours:
    .a8
    lda.l looks,x
    sta $2122
    lda.l looks+1,x
    sta $2122
    inx
    inx
    dey
    bne look_colours
    rts
; behind everything, the title; then a panel's ground, what is chosen and its letters; and the same for the line of help
looks:
    dw 0,$7fff,$1ce7,$1d09,$7fff,$1ce7,$1d09,$56b5
    dw $77de,$14a5,$6318,$4e73,$14a5,$6318,$4e73,$318c
    dw 0,$1adf,$0465,$052d,$1adf,$0465,$052d,$11d5
    dw 0,$7ecd,$2082,$4124,$7ecd,$2082,$4124,$5609
    dw 0,$6a7f,$1467,$28ad,$6a7f,$1467,$28ad,$49b5
shades:
    dw $0843,$6339,0,0,0
next_theme:
    .a16
    lda.b theme
    inc
    cmp #5
    bcc theme_is
    lda #0
theme_is:
    sta.b theme
    inc.b look
    rts

panel_job:                      ; eight rows of tiles a frame, and at the end the map
    .a16
    .i16
    cmp #2
    beq send_map
    lda.b up_row
    xba                         ; 256 words a row
    clc
    adc #$35c0
    sta $2116
    lda.b up_row
    xba
    asl
    adc #CANVAS
    tax
    lda.b up_end
    sec
    sbc.b up_row
    cmp #8
    bcc last_rows
    lda #8
last_rows:
    pha
    clc
    adc.b up_row
    sta.b up_row
    pla
    xba
    asl
    tay
    lda.b up_row
    cmp.b up_end
    bcc send_words7e
    stz.b up_end
    lda #2
    sta.b panel_up
    bra send_words7e
send_map:
    .a16
    .i16
    stz.b panel_up
    stz.b blink
    lda #$6c00
    sta $2116
    ldx #BGMAP
    ldy #2048
send_words7e:                   ; y bytes from x in bank 7e
    .a16
    .i16
    stx $4302
    sty $4305
    lda #$1801
    sta $4300
    sep #$20
    lda #$7e
    sta $4304
    lda #$80
    sta $2115
    lda #1
    sta $420b
    rep #$20
    rts

came_back:                      ; a shelf is at 7f:0000: c set if it is the one that is up, at the same game
    .a16
    .i16
    lda.b t0                    ; letters may be being drawn
    pha
    lda.b t1
    pha
    jsr is_it_back
    .a16
    pla
    sta.b t1
    pla
    sta.b t0
    rts
is_it_back:
    lda.b mode
    cmp #8
    bne not_from_text
    inc.b panel_shut
    stz.b mode
not_from_text:
    lda.l $7f0000+WORDS+100
    sta.b t0
    lda.l $7f0000+WORDS+101
    jsr settings_are
    .a16
    jsr which_letters
    .a16
    lda.l $7f000a
    eor.b in_versions
    and #$00ff
    ora.b alone
    sta.b t0
    lda.l $7f0006
    eor.b games
    ora.b t0
    sta.b t0
    lda.l $7f0008
    eor.b game
    ora.b t0
    sta.b t0
    ldx #62
same_name:
    lda.l $7f0000+WORDS,x
    pha
    eor.l SHELF_IS,x
    ora.b t0
    sta.b t0
    pla
    sta.l SHELF_IS,x
    sta.l $7fcf00,x             ; for `draw_head`
    dex
    dex
    bpl same_name
    lda.b t0
    bne other_shelf
    ldx.b slot                  ; its star may have come or gone: with versions, of them all
    lda.b in_versions
    beq star_again
    ldx #8
star_again:
    phx
    txa
    xba
    asl
    asl
    asl
    asl
    tax
    sep #$20
    lda.l $7f000b
    sta.l $7f0000+STORE+11,x
    rep #$20
    plx
    lda.b in_versions
    beq stars_known
    dex
    dex
    bpl star_again
stars_known:
    lda #1                      ; the time may be another
    sta.b name_state
    sec
    rts
other_shelf:
    clc
    rts
which_letters:                  ; from the 32 bits behind the words
    .a16
    .i16
    stz.b many
    ldx #0
which_byte:
    phx
    txa
    lsr
    lsr
    lsr
    tax
    lda.l $7f0000+WORDS+96,x
    and #$00ff
    sta.b t0
    lda 1,s
    and #7
    tax
    lda.l powers_up,x
    and #$00ff
    plx
    and.b t0
    beq not_there
    phx
    txa
    ldx.b many
    sep #$20
    sta.l LETTERS_IN,x
    rep #$20
    plx
    inc.b many
not_there:
    inx
    cpx #28
    bne which_byte
    lda.b many
    cmp #15
    bcc single_column
    inc
    lsr
single_column:
    sta.b lines
    rts
powers_up:
    db 1,2,4,8,16,32,64,128

holds:                          ; Select let go again, or held; and B held
    .a16
    .i16
    lda.b shelf_wanted
    bne holds_over
    lda.b pad
    bit #$2000
    beq select_up
    inc.b select_for
    lda.b select_for
    cmp #60
    bne holds_over
    lda #WANT_HELD
    sta.b shelf_wanted
    rts
select_up:
    lda.b select_for
    stz.b select_for
    beq not_select
    cmp #60
    bcs not_select
    lda #WANT_SELECT
    sta.b shelf_wanted
    rts
not_select:
    lda.b pad
    bmi b_down
    stz.b b_for
holds_over:
    rts
b_down:
    inc.b b_for
    lda.b b_for
    cmp #60
    bne holds_over
    lda.b in_versions
    bne holds_over
    lda.b many
    beq holds_over
    lda.b panel_on              ; the last are not gone yet
    bne holds_over
    ldy #5                      ; its width in tiles: one column or two
    lda.b many
    cmp #15
    bcc letters_wide
    ldy #9
letters_wide:
    sty.b across
    lda.b slot                  ; from the letter of the game that is up
    xba
    asl
    asl
    asl
    asl
    tax
    lda.l $7f0000+STORE+WORDS,x
    and #$00ff
    cmp #$0061
    bcc is_capital
    cmp #$007b
    bcs is_capital
    sbc #31
is_capital:
    sec
    sbc #$0040
    bcs from_a
    lda #0
from_a:
    cmp #27
    bcc to_z
    lda #27
to_z:
    sta.b t0
    ldx #0
which_one:
    lda.l LETTERS_IN,x
    and #$00ff
    cmp.b t0
    bcs that_one
    inx
    cpx.b many
    bne which_one
    dex
that_one:
    stx.b chosen
    stx.b chosen_was
    stz.b shown
    stz.b closing
    lda #2
    sta.b panel_on
    sta.b text_new
    lda #10
    sta.b mode
    rts

letters_mode:
    .a16
    .i16
    lda.b text_new              ; one thing at a time
    ora.b panel_up
    bne letters_wait
    lda.b closing
    bne letters_out
    lda.b shown
    cmp.b across
    beq letters_ready
    inc.b shown
    lda.b options
    and #2
    beq letters_move
    lda.b across
    sta.b shown
letters_move:
    lda #4
    sta.b text_new
letters_wait:
    rts
letters_out:
    lda.b shown
    beq letters_gone
    dec.b shown
    lda.b options
    and #2
    beq letters_move
    stz.b shown
    bra letters_move
letters_gone:
    stz.b panel_on
    stz.b mode
    rts
letters_ready:
    lda.b pad_new
    bmi letters_close           ; B
    bit #$0080
    beq not_a_letter
    ldx.b chosen
    lda.l LETTERS_IN,x
    and #$00ff
    clc
    adc #WANT_LETTER
    sta.b shelf_wanted
letters_close:
    inc.b closing
    rts
not_a_letter:
    lda.b pad
    and #$0f00
    beq letters_still
    inc.b repeat
    lda.b pad_new
    and #$0f00
    bne letters_step
    lda.b repeat
    cmp #20
    bcc letters_wait
    lda #15
    sta.b repeat
    lda.b pad
letters_step:
    ldx.b chosen
    bit #$0800
    bne letter_up
    bit #$0400
    bne letter_down_one
    lda.b many                  ; the other column
    cmp #15
    bcc letters_wait
    txa
    cmp.b lines
    bcs to_first
    adc.b lines
    cmp.b many
    bcc letter_is
    lda.b many
    dec
    bra letter_is
to_first:
    sbc.b lines
    bra letter_is
letter_up:
    txa
    dec
    bpl letter_is
    lda.b many
    dec
    bra letter_is
letter_down_one:
    txa
    inc
    cmp.b many
    bne letter_is
    lda #0
letter_is:
    sta.b chosen
    lda #3
    sta.b text_new
    rts
letters_still:
    stz.b repeat
    rts

text_mode:                      ; the buttons are the Game Boy's
    .a16
    .i16
    lda.b bright
    cmp #15
    bcs text_lit
    inc.b bright
text_lit:
    inc.b text_age
    lda.b text_age
    cmp #600                    ; nothing of ours for ten seconds: it runs something else now
    bcc still_ours
    ldx #6
    stx.b mode
    rts
still_ours:
    lda.b pad
    and #$0f00                  ; the four ways
    xba                         ; right, left, down, up: the Game Boy's last two are the other way round
    tax
    lda.l gb_ways,x
    and #$00ff
    sta.b n0
    lda.b pad
    bit #$0080                  ; A
    beq no_a
    lda #$10
    tsb.b n0
    lda.b pad
no_a:
    asl
    bcc no_b
    pha
    lda #$20
    tsb.b n0
    pla
no_b:
    bit #$4000                  ; Select, and Start
    beq no_select
    pha
    lda #$40
    tsb.b n0
    pla
no_select:
    bit #$2000
    beq no_start
    lda #$80
    tsb.b n0
no_start:
    lda.b n0
    xba
    ora.b n0
    eor #$ffff
    sta $6004
    rts
gb_ways:
    db 0,1,2,3,8,9,10,11,4,5,6,7,12,13,14,15
