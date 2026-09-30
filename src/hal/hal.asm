; hal.asm — couche matérielle Neo6502 du portage (US-040)
;
; Remplace DRAWALL d'origine (GRAFIX) : l'entrée « drawall » de la table de sauts de
; GRAFIX ($403) est corrigée pour sauter ici (tools/popdata/patches.py). Les listes
; d'images d'origine (bg, mid, fore) sont dessinées avec le blitter depuis la mémoire
; graphique ($90), selon l'ADR-003 ; images chargées depuis la clé (ADR-004).
;
; Points d'entrée (table de sauts en tête) :
;   HAL+0  hal_init     charge le fichier d'images (3,2 vers $FFFF), passe en mode 0 ;
;                       A = erreur de chargement
;   HAL+3  hal_drawall  remplace DRAWALL
; Variables publiques : hal_errors (compteur), hal_unsup (listes non gérées non vides),
; hal_lasterr (motif, liste, entrée, image, opération de la dernière erreur).
;
; Ne dessine pas encore : wipe, peel, obj (personnages), msg -> comptés dans hal_unsup.
; Page zéro : $F0-$F7, uniquement pendant les appels (le code d'origine ne l'utilise
; pas entre deux appels de drawall pour ses propres données).

API_COMMAND    = $FF00
API_FUNCTION   = $FF01
API_ERROR      = $FF02
P              = $FF04
COLOR          = 15                   ; rendu monochrome (couleurs : US-009)

ptr     = $F0
tptr    = $F2
sptr    = $F4
dptr    = $F6

        .include "halcfg.inc"         ; équates seulement (adresses, symboles d'origine)

        * = HAL

        jmp hal_init
        jmp hal_drawall

; ------------------------------------------------------------------
hal_init:
        lda #0                        ; mode 0
        sta P
        lda #9
        ldx #5
        jsr api
        lda #<gfx_name                ; 3,2 : images -> mémoire graphique
        sta P
        lda #>gfx_name
        sta P+1
        lda #$FF
        sta P+2
        sta P+3
        lda #2
        ldx #3
        jsr api
        lda API_ERROR
        rts

; ------------------------------------------------------------------
hal_drawall:
        stz hal_unsup
        lda POP_wipeX                 ; listes pas encore gérées
        ora POP_objX
        ora POP_msgX
        beq +
        inc hal_unsup
+       lda POP_genCLS
        beq +
        jsr clear_area
+       lda #0
        jsr draw_list
        lda #1
        jsr draw_list
        lda #2
        jmp draw_list

; clear_area : zone de jeu 280x192 en noir (rectangle STA plein)
clear_area:
        lda #192
        sta rows
        lda #<280
        sta rwreal
        lda #>280
        sta rwreal+1
        stz px
        stz px+1
        lda #SY0
        sta py
        lda #SX0
        sta px
        lda #0
        jmp blit_ones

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

; draw_entry : ex, ey, eimg, eop (bit 7 = miroir), eoff -> blits
draw_entry:
        lda eimg
        and #$7F
        bne +
        rts
+       lda eop
        and #$80
        sta mirror
        lda eop
        and #$7F
        sta eop
        ldx #0                        ; variante inversée pour AND
        lda eop
        bne +
        ldx #1
+       stx variant
        jsr lookup
        bcc +
        lda #'I'
        jmp report
+       ; x écran = SX0 + xb*7 + eoff, xb = ex (ou ex - largeur si miroir : MLAY)
        lda ex
        ldx mirror
        beq +
        sec
        sbc rbytes
+       sta xb
        sta px
        stz px+1
        ldx #3
-       asl px
        rol px+1
        dex
        bne -
        sec
        lda px
        sbc xb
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
+       ; retournement : l'image est préparée dans le tampon en RAM
        lda mirror
        beq +
        jsr make_mirror
+       ; lignes : du haut = ey-rh+1, coupe en haut (FASTLAY)
        lda rh
        sta rows
        sec
        lda ey
        sbc rh
        bcs clip_ok
        lda rh
        clc
        sbc ey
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
        ina
set_top:
        clc
        adc #SY0
        sta py
        lda eop
        cmp #1
        beq op_ora
        cmp #2
        beq op_sta
        cmp #0
        beq op_and
        cmp #4
        beq op_mask
        lda #'O'
        jmp report
op_ora:
        lda #COLOR
        jmp blit_img
op_and:
        lda #0
        jmp blit_img
op_sta:
        lda rwreal0
        sta rwreal
        stz rwreal+1
        lda #0
        jsr blit_ones
        lda #COLOR
        jmp blit_img
op_mask:
        lda px
        bne +
        dec px+1
+       dec px
        lda #0
        jsr blit_img
        clc
        lda px
        adc #2
        sta px
        bcc +
        inc px+1
+       lda #0
        jsr blit_img
        lda px
        bne +
        dec px+1
+       dec px
        lda #0
        jmp blit_img

; ------------------------------------------------------------------
; lookup : eimg, variant -> roff, rw, rh, rstride, rwreal0, rbytes ; C=1 si absente
lookup:
        lda eimg
        and #$7F
        sta ptr
        stz ptr+1
        ldx #3
-       asl ptr
        rol ptr+1
        dex
        bne -
        lda eimg
        rol a
        lda #0
        rol a
        asl a
        ora variant
        tax
        lda #0
-       cpx #0
        beq +
        clc
        adc #4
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
        sta rwreal0
        iny
        lda (ptr),y
        sta rbytes
        lda #$90                      ; source : mémoire graphique
        sta rpage
        clc
        rts
lk_none:
        sec
        rts

; ------------------------------------------------------------------
; make_mirror : copie l'image ($90:roff) dans mbuf, retourne chaque ligne de rwreal0
; pixels, puis bascule la source sur mbuf (page $00)
make_mirror:
        ; taille = rstride * rh (<= 8 * 64)
        stz tmp
        stz tmp+1
        ldx rh
-       clc
        lda tmp
        adc rstride
        sta tmp
        bcc +
        inc tmp+1
+       dex
        bne -
        lda #$90                      ; 12,2 : $90:roff -> $00:mbuf
        sta P
        lda roff
        sta P+1
        lda roff+1
        sta P+2
        stz P+3
        lda #<mbuf
        sta P+4
        lda #>mbuf
        sta P+5
        lda tmp
        sta P+6
        lda tmp+1
        sta P+7
        lda #2
        ldx #12
        jsr api
        ; pad = rstride*8 - rwreal0
        lda rstride
        asl a
        asl a
        asl a
        sec
        sbc rwreal0
        sta pad
        lda #<mbuf
        sta sptr
        lda #>mbuf
        sta sptr+1
        ldx rh
mm_row:
        phx
        ; inverse l'ordre des octets et les bits de chaque octet (ligne dans rowbuf)
        ldy #0
        lda rstride
        sta tmp
-       dec tmp
        ldx tmp
        phy
        txa
        tay
        lda (sptr),y                  ; octet d'indice stride-1-i
        ply
        tax
        lda revbits,x
        sta rowbuf,y
        iny
        cpy rstride
        bne -
        ; décale la ligne de pad bits vers la gauche
        ldy pad
        beq mm_copy
mm_shift:
        ldx rstride
        dex
        clc
-       rol rowbuf,x
        dex
        bpl -
        dey
        bne mm_shift
mm_copy:
        ldy #0
-       lda rowbuf,y
        sta (sptr),y
        iny
        cpy rstride
        bne -
        clc
        lda sptr
        adc rstride
        sta sptr
        bcc +
        inc sptr+1
+       plx
        dex
        bne mm_row
        lda #<mbuf                    ; la source devient le tampon
        sta roff
        lda #>mbuf
        sta roff+1
        stz rpage
        rts

; ------------------------------------------------------------------
; blit_img : A = valeur ; source rpage:roff, rstride, rows, largeur rw ; cible (px, py)
blit_img:
        sta srcrect+8
        lda rpage
        sta srcrect+2
        lda roff
        sta srcrect
        lda roff+1
        sta srcrect+1
        lda rstride
        sta srcrect+4
        lda #2                        ; format 2 = bits
        sta srcrect+6
        lda rw
        sta srcrect+10
        stz srcrect+11
        jmp blit_common

; blit_ones : A = valeur ; rectangle plein de rwreal (16 bits) x rows, source 1 octet/pixel
blit_ones:
        sta srcrect+8
        lda #<ones
        sta srcrect
        lda #>ones
        sta srcrect+1
        stz srcrect+2
        stz srcrect+4                 ; pas nul : même ligne répétée
        stz srcrect+6                 ; format 0 = octets
        lda rwreal
        sta srcrect+10
        lda rwreal+1
        sta srcrect+11
blit_common:
        lda rows
        bne +
        rts
+       sta srcrect+9
        lda py                        ; cible = py*320 + px
        sta tgtrect+1
        stz tgtrect
        stz tgtrect+2
        lda py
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
        lda #2                        ; solidmasked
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
        beq +
        lda #'B'
        jmp report
+       rts

; report : A = motif -> hal_lasterr, hal_errors++
report:
        sta hal_lasterr
        lda list
        sta hal_lasterr+1
        lda entry
        sta hal_lasterr+2
        lda eimg
        sta hal_lasterr+3
        lda eop
        sta hal_lasterr+4
        inc hal_errors
        rts

api:
        sta API_FUNCTION
        stx API_COMMAND
-       lda API_COMMAND
        bne -
        rts

; ---- données ------------------------------------------------------
hal_errors  .byte 0
hal_unsup   .byte 0
hal_lasterr .fill 5, 0
list     .byte 0
entry    .byte 0
ex       .byte 0
ey       .byte 0
eimg     .byte 0
eop      .byte 0
eoff     .byte 0
mirror   .byte 0
variant  .byte 0
rpage    .byte 0
roff     .word 0
rw       .byte 0
rh       .byte 0
rstride  .byte 0
rwreal0  .byte 0
rbytes   .byte 0
rwreal   .word 0
rows     .byte 0
px       .word 0
py       .byte 0
pad      .byte 0
xb       .byte 0
tmp      .word 0
rowbuf   .fill 8, 0

srcrect  .byte 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0
tgtrect  .byte 0, 0, $80, 0, <320, >320, 0, 0, 0, 0, 0, 0
ones     .fill 280, $01           ; 1 octet par pixel, non nul (rectangles STA, effacement)

revbits                           ; inversion des 8 bits d'un octet
        .for i := 0, i < 256, i += 1
        .byte ((i & 1) << 7) | ((i & 2) << 5) | ((i & 4) << 3) | ((i & 8) << 1) | ((i & 16) >> 1) | ((i & 32) >> 3) | ((i & 64) >> 5) | ((i & 128) >> 7)
        .endfor
mbuf     .fill 512, 0             ; image retournée (8 octets x 64 lignes au plus)

        .include "haldata.inc"        ; nom du fichier d'images, img_index (générés)
