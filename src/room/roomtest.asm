; roomtest.asm — rendu d'une salle sur Neo6502 avec le code d'origine (US-030, étape 2)
;
; Le .NEO charge les modules d'origine traduits à leurs adresses (GRAFIX $400,
; TABLES $E00, FRAMEADV $1290, GAMEBG $4C00, CTRLSUBS $D000, niveau $B700) et ce
; banc de test en $6000. Déroulement :
;   1. installe les images du décor en flash (banques identiques non réécrites) ;
;   2. VisScrn/SCRNUM/level/BGset1, puis GETSCRNS, ZEROLSTS et SURE d'origine ;
;   3. HAL : dessine les listes bg, mid, fore avec le blitter (ADR-003), mode 0 ;
;   4. relit la zone de jeu (280x192) et la compacte en 1 bit/pixel en $8000.
; Journal en $2000 (longueur en $1FFE), comme les tests d'API de Trinity.
; Données générées : roomdata.inc (tools/roomtest_build.py).

NEO = 0

API_COMMAND    = $FF00
API_FUNCTION   = $FF01
API_ERROR      = $FF02
P              = $FF04

logLen  = $1FFE
WIN     = $8000               ; fenêtre d'écriture des banques, puis écran compacté
PACKED  = $8000               ; 192 lignes x 35 octets
LINEBUF = $7C00               ; une ligne relue (280 octets)
COLOR   = 15                  ; couleur unique (rendu monochrome)

; page zéro : utilisée seulement hors des appels au code d'origine
ptr     = $F0
ptr2    = $F2
tptr    = $F4
pptr    = $F6

        * = $6000

start:
        sei
        cld                   ; pile conservée : retour à l'appelant (chargeur SWD, NeoDOS)
        stz logLen
        lda #$20
        sta logLen+1
        ldx #<s_title
        ldy #>s_title
        jsr println

        jsr install_banks

        lda #0                ; mode 0
        sta P
        lda #9
        ldx #5
        jsr api

        ; ---- 2. code d'origine
        lda #SCRN
        sta POP_VisScrn
        sta POP_SCRNUM
        lda #LEVELNO
        sta POP_level
        lda #BGSET
        sta POP_BGset1
        stz POP_KidScrn       ; prince absent (DrawGateBF? ne dessine rien)
        jsr POP_GETSCRNS
        jsr POP_ZEROLSTS
        jsr POP_SURE

        lda #'L'
        jsr wchar
        lda POP_bgX
        jsr hex8sp
        lda POP_midX
        jsr hex8sp
        lda POP_fgX
        jsr hex8
        jsr cr

        ; ---- 3. HAL drawall : bg, mid, fore
        stz errors
        lda #0                ; liste bg
        jsr draw_list
        lda #1                ; liste mid
        jsr draw_list
        lda #2                ; liste fore
        jsr draw_list
        lda #'E'
        jsr wchar
        lda errors
        jsr hex8
        jsr cr

        ; ---- 4. relecture compacte
        jsr readback

        ldx #<s_end
        ldy #>s_end
        jsr println
.if NEO
        jmp $FFFF
.endif
        rts

; ------------------------------------------------------------------
; draw_list : A = 0 bg, 1 mid, 2 fore
draw_list:
        sta list
        ldx #1
dl_loop:
        stx entry
        lda list
        beq dl_bg
        cmp #1
        beq dl_mid
        ; fore
        cpx POP_fgX
        beq +
        bcs dl_done
+       lda POP_fgX,x
        sta ex
        lda POP_fgY,x
        sta ey
        lda POP_fgIMG,x
        sta eimg
        lda POP_fgOP,x
        sta eop
        stz eoff
        bra dl_draw
dl_mid:
        cpx POP_midX
        beq +
        bcs dl_done
+       lda POP_midX,x
        sta ex
        lda POP_midOFF,x
        sta eoff
        lda POP_midY,x
        sta ey
        lda POP_midIMG,x
        sta eimg
        lda POP_midOP,x
        sta eop
        bra dl_draw
dl_bg:
        cpx POP_bgX
        beq +
        bcs dl_done
+       lda POP_bgX,x
        sta ex
        lda POP_bgY,x
        sta ey
        lda POP_bgIMG,x
        sta eimg
        lda POP_bgOP,x
        sta eop
        stz eoff
dl_draw:
        jsr draw_entry
        ldx entry
        inx
        beq dl_done
        jmp dl_loop
dl_done:
        rts

; draw_entry : ex, ey, eimg, eop, eoff -> blits
draw_entry:
        lda eimg
        and #$7F
        bne +
        rts
+       ; variante : inversée pour AND
        ldx #0
        lda eop
        bne +
        ldx #1
+       stx variant
        jsr lookup            ; -> rbank, roff, rw, rh, rstride ; C=1 si absente
        bcc +
        lda #'I'              ; image absente de l'index
        jmp report

+       ; x écran = SX0 + ex*7 + eoff
        lda ex
        sta px
        stz px+1
        ldx #3                ; ex*8
-       asl px
        rol px+1
        dex
        bne -
        sec                   ; - ex = ex*7
        lda px
        sbc ex
        sta px
        lda px+1
        sbc #0
        sta px+1
        clc
        lda px
        adc eoff
        sta px
        bcc +
        inc px+1
+       clc
        lda px
        adc #SX0
        sta px
        bcc +
        inc px+1
+       ; lignes : du haut = ey-rh+1, coupe en haut (FASTLAY)
        lda rh
        sta rows
        sec
        lda ey
        sbc rh
        bcs clip_ok           ; ey >= rh : top = ey-rh+1 >= 1
        ; ey < rh : on saute rh-1-ey lignes du haut de l'image
        lda rh
        clc
        sbc ey                ; rh-ey-1
        tax
        lda ey
        ina
        sta rows
        cpx #0
        beq skip_done
skip_loop:
        clc
        lda roff
        adc rstride
        sta roff
        bcc +
        inc roff+1
+       dex
        bne skip_loop
skip_done:
        lda #0
        bra set_top
clip_ok:
        ina                   ; ey-rh+1
set_top:
        clc
        adc #SY0
        sta py
        ; opération
        lda eop
        cmp #1
        beq op_ora
        cmp #2
        beq op_sta
        cmp #0
        beq op_and
        cmp #4
        beq op_mask
        lda #'O'              ; opération inconnue
        jmp report
op_ora:
        lda #COLOR
        jmp blit_img
op_and:
        lda #0
        jmp blit_img
op_sta:
        lda #0
        jsr blit_ones
        lda #COLOR
        jmp blit_img
op_mask:
        lda px                ; x-1
        bne +
        dec px+1
+       dec px
        lda #0
        jsr blit_img
        clc                   ; x+1
        lda px
        adc #2
        sta px
        bcc +
        inc px+1
+       lda #0
        jsr blit_img
        lda px                ; x
        bne +
        dec px+1
+       dec px
        lda #0
        jmp blit_img

; lookup : eimg (bit 7 = table 2), variant -> rbank.. ; C=1 si absente
lookup:
        lda eimg
        and #$7F
        sta ptr               ; idx*8
        stz ptr+1
        ldx #3
-       asl ptr
        rol ptr+1
        dex
        bne -
        ; bloc = (table*2 + variante) * 1024
        lda eimg
        rol a                 ; bit 7 -> C
        lda #0
        rol a                 ; table 0/1
        asl a
        ora variant           ; 0..3
        tax
        lda #0
-       cpx #0
        beq +
        clc
        adc #4                ; 1024 = 4 pages
        dex
        bra -
+       clc
        adc ptr+1
        sta ptr+1
        clc
        lda ptr
        adc #<img_index
        sta ptr
        lda ptr+1
        adc #>img_index
        sta ptr+1
        ldy #0
        lda (ptr),y
        cmp #$FF
        beq lk_none
        sta rbank
        iny
        lda (ptr),y
        sta roff
        iny
        lda (ptr),y
        sta roff+1
        iny
        lda (ptr),y
        sta rw
        iny
        lda (ptr),y
        sta rh
        iny
        lda (ptr),y
        sta rstride
        iny
        lda (ptr),y
        sta rwreal
        clc
        rts
lk_none:
        sec
        rts

; blit_img : A = valeur ; image (rbank, roff, rstride, rows, rw) en (px, py)
blit_img:
        sta srcrect+8
        clc
        lda rbank
        adc #$A0
        sta srcrect+2
        lda roff
        sta srcrect
        lda roff+1
        sta srcrect+1
        lda rstride
        sta srcrect+4
        jmp blit_common

; blit_ones : A = valeur ; rectangle plein de la largeur RÉELLE de l'image
; (source 1 octet par pixel : pas d'arrondi à 8 pixels, comme STA d'origine)
blit_ones:
        sta srcrect+8
        lda #<ones
        sta srcrect
        lda #>ones
        sta srcrect+1
        stz srcrect+2
        stz srcrect+4         ; pas nul : même ligne répétée
        stz srcrect+6         ; format 0 = octets
        lda rwreal
        bra bc_width
blit_common:
        lda #2                ; format 2 = bits
        sta srcrect+6
        lda rw
bc_width:
        sta srcrect+10
        lda rows
        bne +
        rts
+
        sta srcrect+9
        stz srcrect+11
        ; cible = py*320 + px (24 bits)
        lda py
        sta tgtrect+1         ; py*256
        stz tgtrect
        stz tgtrect+2
        lda py                ; + py*64
        sta ptr
        stz ptr+1
        ldx #6
-       asl ptr
        rol ptr+1
        dex
        bne -
        clc
        lda tgtrect
        adc ptr
        sta tgtrect
        lda tgtrect+1
        adc ptr+1
        sta tgtrect+1
        bcc +
        inc tgtrect+2
+       clc
        lda tgtrect
        adc px
        sta tgtrect
        lda tgtrect+1
        adc px+1
        sta tgtrect+1
        bcc +
        inc tgtrect+2
+       clc
        lda tgtrect+2
        adc #$80
        sta tgtrect+2
        lda #2                ; solidmasked
        sta P
        lda #<srcrect
        sta P+1
        lda #>srcrect
        sta P+2
        lda #<tgtrect
        sta P+3
        lda #>tgtrect
        sta P+4
        lda #3
        ldx #12
        jsr api
        lda API_ERROR
        beq bc_rts
        lda #'B'              ; erreur du blitter
        jmp report
bc_rts:
        rts

; report : A = motif ; journal « X motif liste entrée image op y x »
report:
        pha
        inc errors
        lda #'X'
        jsr wchar
        pla
        jsr wchar
        lda #' '
        jsr wchar
        lda list
        jsr hex8sp
        lda entry
        jsr hex8sp
        lda eimg
        jsr hex8sp
        lda eop
        jsr hex8sp
        lda ey
        jsr hex8sp
        lda ex
        jsr hex8
        jmp cr

; ------------------------------------------------------------------
; readback : zone de jeu -> PACKED (bit 7 = pixel de gauche, 35 octets par ligne)
readback:
        stz py
        lda #<PACKED
        sta ptr2
        lda #>PACKED
        sta ptr2+1
rb_line:
        ; 12,2 : VRAM (py+SY0)*320+SX0 -> LINEBUF, 280 octets
        clc
        lda py
        adc #SY0
        sta tptr              ; y écran
        sta tgtrect+1         ; calcul de l'adresse (réutilise tgtrect)
        stz tgtrect
        stz tgtrect+2
        lda tptr
        sta ptr
        stz ptr+1
        ldx #6
-       asl ptr
        rol ptr+1
        dex
        bne -
        clc
        lda tgtrect
        adc ptr
        sta tgtrect
        lda tgtrect+1
        adc ptr+1
        sta tgtrect+1
        bcc +
        inc tgtrect+2
+       clc
        lda tgtrect
        adc #SX0
        sta tgtrect
        bcc +
        inc tgtrect+1
        bne +
        inc tgtrect+2
+       clc
        lda tgtrect+2
        adc #$80
        sta P                 ; page source
        lda tgtrect
        sta P+1
        lda tgtrect+1
        sta P+2
        stz P+3               ; page cible : RAM 6502
        lda #<LINEBUF
        sta P+4
        lda #>LINEBUF
        sta P+5
        lda #<280
        sta P+6
        lda #>280
        sta P+7
        lda #2
        ldx #12
        jsr api
        ; compactage
        lda #<LINEBUF
        sta ptr
        lda #>LINEBUF
        sta ptr+1
        ldy #0                ; octet de sortie
pk_byte:
        stz acc
        ldx #8
pk_bit:
        lda (ptr)
        cmp #1                ; C = pixel non nul
        rol acc
        inc ptr
        bne +
        inc ptr+1
+       dex
        bne pk_bit
        lda acc
        sta (ptr2),y
        iny
        cpy #35
        bne pk_byte
        clc
        lda ptr2
        adc #35
        sta ptr2
        bcc +
        inc ptr2+1
+       inc py
        lda py
        cmp #192
        beq +
        jmp rb_line
+       rts

; ------------------------------------------------------------------
install_banks:
        stz bank
        lda #<bank_sums
        sta ptr
        lda #>bank_sums
        sta ptr+1
        lda #<bank_names
        sta tptr
        lda #>bank_names
        sta tptr+1
ib_loop:
        lda bank
        cmp #NBANKS
        bne +
        rts
+       lda #'B'
        jsr wchar
        lda bank
        jsr hex8sp
        lda bank
        sta P
        lda #26
        ldx #1
        jsr api
        ldy #0
-       lda (ptr),y
        cmp P,y
        bne ib_write
        iny
        cpy #4
        bne -
        lda #'='
        jsr wchar
        bra ib_next
ib_write:
        lda tptr
        sta P
        lda tptr+1
        sta P+1
        lda #<WIN
        sta P+2
        lda #>WIN
        sta P+3
        lda #2
        ldx #3
        jsr api
        lda API_ERROR
        bne ib_err
        lda bank
        sta P
        lda #<WIN
        sta P+1
        lda #>WIN
        sta P+2
        lda #22
        ldx #1
        jsr api
        lda API_ERROR
ib_err:
        pha
        lda #'W'
        jsr wchar
        lda #' '
        jsr wchar
        pla
        jsr hex8
ib_next:
        jsr cr
        clc
        lda ptr
        adc #4
        sta ptr
        bcc +
        inc ptr+1
+       clc
        lda tptr
        adc #11
        sta tptr
        bcc +
        inc tptr+1
+       inc bank
        jmp ib_loop

; ------------------------------------------------------------------
api:
        sta API_FUNCTION
        stx API_COMMAND
-       lda API_COMMAND
        bne -
        rts

wchar:                        ; journal seulement (pas de console : écran de test)
        phy
        ldy logLen
        sty jptr
        ldy logLen+1
        sty jptr+1
        sta (jptr)
        inc logLen
        bne +
        inc logLen+1
+       ply
        rts

print:
        stx pptr
        sty pptr+1
        ldy #0
-       lda (pptr),y
        beq +
        jsr wchar
        iny
        bra -
+       rts
println:
        jsr print
cr:
        lda #13
        jmp wchar
hex8:
        pha
        lsr a
        lsr a
        lsr a
        lsr a
        jsr nib
        pla
        and #$0F
nib:
        cmp #10
        bcc +
        adc #6
+       adc #'0'
        jmp wchar
hex8sp:
        jsr hex8
        lda #' '
        jmp wchar

; ---- données ------------------------------------------------------
s_title .null "ROOMTEST 1"
s_end   .null "FIN"

jptr     = $F8
list     .byte 0
entry    .byte 0
ex       .byte 0
ey       .byte 0
eimg     .byte 0
eop      .byte 0
eoff     .byte 0
variant  .byte 0
rbank    .byte 0
roff     .word 0
rw       .byte 0
rh       .byte 0
rstride  .byte 0
rwreal   .byte 0
rows     .byte 0
px       .word 0
py       .byte 0
errors   .byte 0
bank     .byte 0
acc      .byte 0

srcrect  .byte 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0   ; format 2 = bits, transparent 0
tgtrect  .byte 0, 0, $80, 0, <320, >320, 0, 0, 0, 0, 0, 0
ones     .fill 64, $01          ; 1 octet par pixel, non nul

        .include "roomdata.inc"
