; The box up close, as common/slot_box_view.h has it: R or A goes nearer and L away, by steps, up to 2.5 times; the arrows then
; move over it, or turn it with Select; and at the nearest, R or A held for longer shows the picture of the side in front. B is all of it.
; Of box.asm's, which has no room: a block of its own (WANT_ZOOM), asked for behind it.
; Nearer is not larger dots: each dot is less of the box. All that changes is how much more a dot to the right and down is (SHRINK),
; how far the corners are (FOCUS), and where the middle is (MIDDLE).
WANT_ZOOM = $7005
ZOOM = $18a0                    ; 256 to 640
SHRINK = $18a2                  ; 65536 over that
PAN = $18a4                     ; how far to the right and down it is moved, across and down: about 8.5 to a dot, for the whole box
MIDDLE = $18a8                  ; the same in halves of a dot of what is drawn, for this zoom
MIDDLE_8 = $18ac                ; and in sixteenths
OVER = $18b0                    ; frames that it has been held at the nearest
RESETS = $18b2                  ; L and R, until both are let go
MOVED = $18b4                   ; it is to be drawn again
TURNS = $18b6                   ; what is held, if it is to turn it
MULT = $18b8
PART = $18ba
WAS = $18be                     ; ZOOM and PAN, as they were
LINE_WAS = $18c4
ZOOM_MOST = 640
ZOOM_ROOM = 768

org $7e3d00
box_zoom:
all_of_it:
    .a16
    .i16
    lda #256
    sta ZOOM
    sta SHRINK
    stz PAN
    stz PAN+2
    stz OVER
    stz TURNS
    rts

zooms:                          ; once each time round, t_3 frames later. c is set if the side in front, x, is to be shown
    .a16
    stz MOVED
    lda.b b_held
    sta TURNS
    lda RESETS
    beq not_resetting
    lda.b b_held                ; or one of them would zoom again
    and #$0030
    sta RESETS
    stz TURNS
    clc
    rts
not_resetting:
    lda.b b_new
    bmi back_to_all
    lda.b b_held
    and #$0030
    cmp #$0030
    bne not_reset
    sta RESETS
    lda #24
    sta.b b_angle
    stz.b b_pitch
    stz.b b_speed
    stz.b b_tilt
back_to_all:
    jsr all_of_it
    .a16
    inc MOVED
    clc
    rts
not_reset:
    lda.b t_3                   ; 4 a frame
    asl
    asl
    sta.b t_2
    lda.b b_held
    bit #$0020
    bne goes_away
    bit #$0090
    beq no_nearer
    lda ZOOM
    cmp #ZOOM_MOST
    bcs at_most
    adc.b t_2
    cmp #ZOOM_MOST
    bcc zoom_is
    lda #ZOOM_MOST
    bra zoom_is
at_most:
    lda OVER
    clc
    adc.b t_3
    sta OVER
    cmp #18
    bcc zoomed
    stz OVER
    jsr facing
    .a16
    lda INFO+4                  ; has it a picture of its own?
    and.l bits,x
    beq zoomed
    sec
    rts
goes_away:
    bit #$0090
    bne no_nearer
    lda ZOOM
    sec
    sbc.b t_2
    cmp #256
    bcs zoom_is
    lda #256
zoom_is:
    sta ZOOM
    sta.b t_1
    stz.b v_0
    lda #1
    sta.b v_2
    jsr divide
    .a16
    lda.b v_0
    sta SHRINK
no_nearer:
    stz OVER
zoomed:
    lda ZOOM
    cmp #256
    beq pans                    ; for the limits
    lda.b b_held
    bit #$2000
    bne pans
    stz TURNS                   ; the arrows move it: 3 dots a frame
    lda.b t_3
    asl
    adc.b t_3
    asl
    asl
    adc.b t_3
    asl                         ; 26
    sta.b m_a
    lda SHRINK
    sta.b m_b
    jsr umul
    .a16
    lda.b m_0+1
    and #$00ff
    sta.b t_2
    lda.b b_held
    bit #$0200
    beq not_to_right
    lda PAN
    clc
    adc.b t_2
    sta PAN
not_to_right:
    lda.b b_held
    bit #$0100
    beq not_to_left
    lda PAN
    sec
    sbc.b t_2
    sta PAN
not_to_left:
    lda.b b_held
    bit #$0800
    beq not_to_foot
    lda PAN+2
    clc
    adc.b t_2
    sta PAN+2
not_to_foot:
    lda.b b_held
    bit #$0400
    beq pans
    lda PAN+2
    sec
    sbc.b t_2
    sta PAN+2
pans:
    ldy #0
    jsr pan_fits
    .a16
    ldy #2
    jsr pan_fits
    .a16
    ldx #4                      ; is any of it other than it was?
any_other:
    lda ZOOM,x
    cpx #0
    beq same_place
    lda PAN-2,x
same_place:
    cmp WAS,x
    beq not_other
    sta WAS,x
    inc MOVED
not_other:
    dex
    dex
    bpl any_other
    clc
    rts
pan_fits:                       ; PAN at y: no further than the edges of the front
    .a16
    tya
    lsr
    tax
    lda INFO+1,x
    and #$00ff
    sta.b t_0                   ; 17 times
    asl
    asl
    asl
    asl
    adc.b t_0
    sta.b m_a
    lda #256
    sec
    sbc SHRINK
    sta.b m_b
    jsr umul
    .a16
    lda.b m_0+1
    lsr
    lsr
    sta.b t_0
    lda PAN,y
    bmi pan_minus
    cmp.b t_0
    bcc pan_is
    lda.b t_0
    bra pan_is
pan_minus:
    eor #$ffff
    inc
    cmp.b t_0
    bcc pan_small
    lda.b t_0
pan_small:
    eor #$ffff
    inc
pan_is:
    sta PAN,y
    rts

of_zoom:                        ; at the end of of_size: FOCUS as it is for this zoom, and MIDDLE
    .a16
    lda FOCUS
    xba
    pha
    and #$ff00
    sta.b v_0
    pla
    and #$00ff
    sta.b v_2
    lda SHRINK
    sta.b t_1
    jsr divide
    .a16
    lda.b v_0
    sta FOCUS
    ldy #2
middles:
    lda PAN,y
    sta.b m_a
    lda FOCUS
    sta.b m_b
    jsr sumul
    .a16
    lda.b m_1
    sta MIDDLE,y
    asl
    asl
    asl
    sta MIDDLE_8,y
    dey
    dey
    bpl middles
    rts

shrinks:                        ; how much more half a dot is, to the right and down
    .a16
    lda SHRINK
    cmp #256
    beq shrunk
    sta.b v_n
    ldx #20
shrinks_on:
    lda.b b_hx+1,x              ; a 256th of it, and times that
    sta.b v_0
    lda.b b_hx+2,x
    xba
    and #$00ff
    cmp #$0080
    bcc shrinks_plus
    ora #$ff00
shrinks_plus:
    sta.b v_2
    phx
    jsr mul8
    .a16
    plx
    lda.b v_0
    sta.b b_hx,x
    lda.b v_2
    sta.b b_hx+2,x
    dex
    dex
    dex
    dex
    bpl shrinks_on
shrunk:
    rts

times:                          ; the 32 bits of v_0 times a, both signed
    .a16
    sta MULT
    cmp #0
    bpl times_plus
    eor #$ffff
    inc
    sta MULT
    lda #0
    sec
    sbc.b v_0
    sta.b v_0
    lda #0
    sbc.b v_2
    sta.b v_2
times_plus:
    lda.b v_2
    pha
    lda.b v_0
    pha
    lda MULT
    sta.b v_n
    jsr mul8
    .a16
    lda.b v_0
    sta PART
    lda.b v_2
    sta PART+2
    pla
    sta.b v_0
    pla
    sta.b v_2
    lda MULT+1
    and #$00ff
    sta.b v_n
    jsr mul8
    .a16
    lda.b v_0
    xba
    and #$ff00
    clc
    adc PART
    sta PART
    lda.b v_0+1
    adc PART+2
    sta.b v_2
    lda PART
    sta.b v_0
    rts

ticks:                          ; counts frames: one has gone by when the picture's line is less than it was. More often than once a frame
    .a16
    sep #$20
    lda $213f                   ; the low byte first
    lda $2137
    lda $213d
    xba
    lda $213d
    and #1
    xba
    rep #$20
    cmp LINE_WAS
    sta LINE_WAS
    bcs same_frame
    inc.b b_frames
same_frame:
    rts
