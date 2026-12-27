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
;   HAL+6  hal_dimchar  remplace DIMCHAR : A = image, X = table perso -> A = largeur en
;                       octets Apple, X = hauteur (0, 0 si l'image est absente)
;   HAL+9  hal_nohires  appel au module HIRES, absent : erreur « H »
; Variables publiques : hal_errors (compteur), hal_unsup (listes non gérées non vides),
; hal_lasterr (motif, liste, entrée, image, opération de la dernière erreur).
;
; Trame : attente du retour de trame, restauration des fonds de la trame précédente
; (peel), wipe, bg, mid (fond sauvegardé sous les entrées « layrsave »), fore, msg
; (jauges de vie). hal_unsup reste à 0 : toutes les listes sont dessinées. La liste obj
; (personnages) est transférée dans mid par FAST d'origine.
; Page zéro : $F0-$F7, uniquement pendant les appels (le code d'origine ne l'utilise
; pas entre deux appels de drawall pour ses propres données).

API_COMMAND    = $FF00
API_FUNCTION   = $FF01
API_ERROR      = $FF02
P              = $FF04
COLOR          = 15                   ; personnages : blanc
DUNGEON        = 12                   ; décor du donjon : bleu (palette définie par hal_palette)
PALACE         = 13                   ; décor du palais : orange
METER          = 11                   ; orange : jauges de vie (liste msg)
; PEELBUF, PEELEND (halcfg.inc) : fonds sauvegardés ($C000-$C0FF : commutateurs Apple)
PEELMAX        = 12                   ; nombre de rectangles sauvegardés par trame

ptr     = $F0
tptr    = $F2
sptr    = $F4
dptr    = $F6

        .include "halcfg.inc"         ; équates seulement (adresses, symboles d'origine)

        * = HAL

        jmp hal_init
        jmp hal_drawall
        jmp hal_dimchar
        jmp hal_nohires
; Réglages, écrits par l'écran titre avant de lancer le jeu : volume (0 à 100), puis les codes des
; touches gauche, droite, haut, bas, action ; première touche nulle : manette 7,1 du firmware
hal_cfg     .byte snd_volume
            .fill 5, 0
; État du jeu, rendu par les scènes (src/scene/scene.asm) : niveau (0 : partie neuve), force, temps
; écoulé, prochaine annonce, annonce demandée. À la suite des réglages.
hal_state   .fill 6, 0

; ------------------------------------------------------------------
hal_init:
        stz peel_n
        stz POP_invert
        lda #0                        ; mode 0
        sta P
        lda #9
        ldx #5
        jsr api
        jsr hal_palette               ; couleurs du décor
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
; DIMCHAR d'origine lit l'en-tête de l'image dans les tables à leurs adresses Apple, par le
; module HIRES : les deux sont absents. La taille est dans l'index des images (octets 3, 4).
; Appelée par la logique du jeu : la page zéro utilisée est rendue intacte.
hal_dimchar:
        and #$7F
        sta dim_img
        cmp slot_count+4,x
        bcs dim_none
        lda ptr
        pha
        lda ptr+1
        pha
        txa                           ; emplacement 4 + table
        clc
        adc #4
        asl a
        tax
        lda dim_img                   ; + image*4
        stz dim_hi
        asl a
        rol dim_hi
        asl a
        rol dim_hi
        clc
        adc idx_ptr,x
        sta ptr
        lda dim_hi
        adc idx_ptr+1,x
        sta ptr+1
        ldy #2
        lda (ptr),y
        tax                           ; hauteur
        iny
        lda (ptr),y                   ; largeur (bit 7 : en RAM)
        and #$7F
        ply
        sty ptr+1
        ply
        sty ptr
        rts
dim_none:
        lda #0
        tax
        rts
dim_img .byte 0
dim_hi  .byte 0

hal_nohires:
        lda #'H'
        jmp report

; ------------------------------------------------------------------
hal_drawall:
        stz hal_unsup
        jsr wait_frame
        lda POP_genCLS
        beq +
        stz peel_n                    ; écran effacé : les fonds sauvegardés sont périmés
        jsr clear_area
        bra ++
+       jsr restore_under
+       lda #<PEELBUF
        sta peel_free
        lda #>PEELBUF
        sta peel_free+1
        jsr draw_wipes
        lda #0
        jsr draw_list
        lda #1
        jsr draw_list
        lda #2
        jsr draw_list
        lda #3                        ; DRAWMSG d'origine, en dernier
        jmp draw_list

; wait_frame : attend le changement du compteur de trames (5,37)
wait_frame:
        jsr frame_count
        sta tmp
-       jsr frame_count
        cmp tmp
        beq -
        rts
frame_count:
        lda #37
        ldx #5
        jsr api
        lda P
        rts

; draw_wipes : rectangles pleins de la liste wipe (DRAWWIPE / FASTBLACK d'origine)
draw_wipes:
        ldx #1
wp_loop:
        cpx POP_wipeX
        beq +
        bcs wp_done
+       stx entry
        lda POP_wipeX,x               ; px = SX0 + x*7
        sta left
        stz left+1
        lda POP_wipeW,x               ; largeur = octets*7
        sta right
        stz right+1
        jsr times7
        ldx #right-left
        jsr times7x
        clc
        lda left
        adc #SX0
        sta px
        lda left+1
        adc #0
        sta px+1
        lda right
        sta rwreal
        lda right+1
        sta rwreal+1
        ldx entry
        lda POP_wipeH,x
        sta rows
        lda POP_wipeY,x               ; haut = y - h + 1, coupé en 0
        sec
        sbc rows
        bcs +
        lda POP_wipeY,x
        ina
        sta rows
        lda #$FF
+       ina
        clc
        adc #SY0
        sta py
        lda POP_wipeCOL,x             ; noir Apple $00/$80, sinon couleur
        and #$7F
        beq +
        jsr bg_color
+       jsr blit_ones
        ldx entry
        inx
        bne wp_loop
wp_done:
        rts

; save_under : mémorise le fond du rectangle (px-1, py, rw+2, rows) dans PEELBUF, à raison
; d'un bit par pixel (le décor est monochrome : un octet par pixel ne tient pas en combat)
save_under:
        lda rows
        bne +
        rts
+       ldx peel_n
        cpx #PEELMAX
        bcc +
        jmp su_full
+
        lda rw                        ; largeur arrondie à l'octet supérieur : en 1 bit par
        clc                           ; pixel, le blitter ne copie que des octets entiers
        adc #2+7
        lsr a
        lsr a
        lsr a
        sta peel_stride
        sta peel_s,x
        asl a
        asl a
        asl a
        sta peel_w,x
        lda rows
        sta peel_h,x
        sta su_rows
        lda peel_free
        sta peel_lo,x
        sta dptr
        lda peel_free+1
        sta peel_hi,x
        sta dptr+1
        ldy rows                      ; réserve (octets par ligne)*h
-       clc
        lda peel_free
        adc peel_stride
        sta peel_free
        bcc +
        inc peel_free+1
+       dey
        bne -
        lda peel_free+1
        cmp #>PEELEND
        bcc +
        jmp su_full
+
        lda px                        ; px d'origine, rétabli à la fin
        pha
        lda px+1
        pha
        lda py
        pha
        lda px                        ; une colonne à gauche (halo du masque)
        ora px+1
        beq ++
        lda px
        bne +
        dec px+1
+       dec px
+       ldx peel_n
        lda px
        sta peel_xl,x
        lda px+1
        sta peel_xh,x
        lda py
        sta peel_y,x
        inc peel_n
su_line:
        jsr calc_vaddr                ; 12,2 : ligne de l'écran -> linebuf
        lda tgtrect+2
        sta P
        lda tgtrect
        sta P+1
        lda tgtrect+1
        sta P+2
        stz P+3
        lda #<linebuf
        sta P+4
        lda #>linebuf
        sta P+5
        ldx peel_n
        lda peel_w-1,x
        sta P+6
        stz P+7
        lda #2
        ldx #12
        jsr api
        lda API_ERROR
        beq +
        lda #'R'
        jsr report
+       ldx #0                        ; linebuf -> bits (bit 7 = pixel de gauche)
        ldy #0
su_byte:
        lda #1                        ; la sentinelle sort en C après 8 pixels
        sta su_acc
su_bit: lda linebuf,x
        cmp #1
        rol su_acc
        inx
        bcc su_bit
        lda su_acc
        sta (dptr),y
        iny
        cpy peel_stride
        bne su_byte
        clc
        lda dptr
        adc peel_stride
        sta dptr
        bcc +
        inc dptr+1
+       inc py
        dec su_rows
        beq +
        jmp su_line
+       pla
        sta py
        pla
        sta px+1
        pla
        sta px
        rts
su_full:
        lda #'P'
        jmp report

; restore_under : repose les fonds sauvegardés, du dernier au premier
restore_under:
        lda peel_n
        bne +
        rts
+       dec peel_n
        ldx peel_n
        lda peel_xl,x
        sta px
        lda peel_xh,x
        sta px+1
        lda peel_y,x
        sta py
        lda peel_h,x
        sta rows
        lda peel_w,x
        sta rw
        lda peel_s,x
        sta rstride
        lda peel_lo,x
        sta roff
        lda peel_hi,x
        sta roff+1
        stz rpage
        ; deux passes sans état intermédiaire (l'écran n'a qu'une page) : les pixels allumés,
        ; puis les éteints avec le tampon inversé. Un rectangle noir préalable se voyait.
        jsr bg_color
        jsr blit_img
        jsr invert_saved
        lda #0
        jsr blit_img
        bra restore_under

; invert_saved : inverse les rstride*rows octets à roff (le tampon n'est plus relu après)
invert_saved:
        lda roff
        sta dptr
        lda roff+1
        sta dptr+1
        ldx rows
iv_line:
        ldy rstride
iv_byte:
        dey
        lda (dptr),y
        eor #$FF
        sta (dptr),y
        cpy #0
        bne iv_byte
        clc
        lda dptr
        adc rstride
        sta dptr
        bcc +
        inc dptr+1
+       dex
        bne iv_line
        rts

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
; draw_list : A = 0 bg, 1 mid, 2 fore, 3 msg
draw_list:
        sta list
        ldx #1
dl_loop:
        stx entry
        lda list
        bne +
        jmp dl_bg
+       cmp #1
        beq dl_mid
        cmp #3
        beq dl_msg
        cpx POP_fgX
        beq +
        bcc +
        jmp dl_done
+       lda POP_fgX,x
        sta ex
        lda POP_fgY,x
        sta ey
        lda POP_fgIMG,x
        sta eimg
        lda POP_fgOP,x
        sta eop
        jsr full_window
        bra dl_draw
dl_mid:
        cpx POP_midX
        beq +
        bcc +
        jmp dl_done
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
        jsr load_mid
        bra dl_draw
dl_msg:
        cpx POP_msgX
        beq +
        bcc +
        jmp dl_done
+       jsr full_window               ; images du décor, avec décalage en pixels
        lda POP_msgX,x
        sta ex
        lda POP_msgOFF,x
        sta eoff
        lda POP_msgY,x
        sta ey
        lda POP_msgIMG,x
        sta eimg
        lda POP_msgOP,x
        sta eop
        bra dl_draw
dl_bg:
        cpx POP_bgX
        beq +
        bcc +
        jmp dl_done
+       lda POP_bgX,x
        sta ex
        lda POP_bgY,x
        sta ey
        lda POP_bgIMG,x
        sta eimg
        lda POP_bgOP,x
        sta eop
        jsr full_window
dl_draw:
        jsr draw_entry
        ldx entry
        inx
        beq dl_done
        jmp dl_loop
dl_done:
        rts

; load_mid : type, table et fenêtre de l'entrée mid X
load_mid:
        lda POP_midTYP,x
        sta etyp
        lda POP_midTAB,x
        sta etab
        lda POP_midCU,x
        sta ecu
        lda POP_midCD,x
        sta ecd
        lda POP_midCL,x
        sta ecl
        lda POP_midCR,x
        sta ecr
        lda etyp                      ; type 0 = fastlay : ni décalage ni découpe
        and #$7F
        bne +
        lda etyp
        pha
        jsr full_window
        pla
        sta etyp
+       rts

; full_window : pas de table perso, pas de décalage, fenêtre plein écran (FASTLAY)
full_window:
        stz etyp
        stz etab
        stz eoff
        stz ecu
        stz ecl
        lda #192
        sta ecd
        lda #40
        sta ecr
        rts

; draw_entry : ex, ey, eimg, eop (bit 7 = miroir), eoff, etyp, etab, fenêtre -> blits
draw_entry:
        lda eimg
        and #$7F
        bne +
        rts
+       inc hal_entries               ; statistiques (essais) : éléments dessinés (un élément = 1 à 4 dessins)
        bne +
        inc hal_entries+1
+       lda eop
        and #$80
        sta mirror
        lda eop
        and #$7F
        sta eop
        ; répertoire : 0-3 décor (table 1/2 x normal/inversé), 4-10 tables perso 0-6
        lda etyp
        bpl dt_bg
        lda eop
        bne +
        lda #'V'                      ; AND sur une table perso : variante absente
        jmp report
+       lda etab
        clc
        adc #4
        bra dt_go
dt_bg:  lda eimg                      ; bit 7 de l'image : table 2
        rol a
        lda #0
        rol a
        asl a
        ldx eop
        bne dt_go
        ora #1                        ; AND -> variante inversée
dt_go:  sta slot
        jsr lookup
        bcc +
        lda #'I'
        jmp report
+       ; x relatif (signé 16 bits) = xb*7 + eoff, xb = ex (ou ex - largeur si miroir : MLAY)
        lda ex
        sta xrel
        stz xrel+1
        lda mirror
        beq +
        sec
        lda xrel
        sbc rbytes
        sta xrel
        lda #0
        sbc #0
        sta xrel+1
+       lda xrel                      ; *7 = *8 - *1
        sta tmp
        lda xrel+1
        sta tmp+1
        ldx #3
-       asl xrel
        rol xrel+1
        dex
        bne -
        sec
        lda xrel
        sbc tmp
        sta xrel
        lda xrel+1
        sbc tmp+1
        sta xrel+1
        clc
        lda xrel
        adc eoff
        sta xrel
        bcc +
        inc xrel+1
+       ; retournement : l'image est préparée dans le tampon en RAM
        stz inbuf
        lda mirror
        beq +
        jsr copy_to_buf
        jsr mirror_buf
        bra ++
+       lda eop                       ; ombre : contours calculés dans le tampon
        cmp #3
        bne +
        jsr copy_to_buf
+       ; découpe horizontale (fenêtre ecl..ecr en octets)
        jsr hcrop
        bcc +
        rts                           ; rien de visible
+       ; px = SX0 + xrel ; octets entièrement à gauche de l'écran : sautés
        clc
        lda xrel
        adc #SX0
        sta px
        lda xrel+1
        adc #0
        sta px+1
-       lda px+1
        bpl +
        inc roff                      ; source : octet suivant (déjà effacé)
        bne ++
        inc roff+1
+
+       bit px+1
        bpl vcrop
        clc
        lda px
        adc #8
        sta px
        bcc +
        inc px+1
+       sec
        lda rw
        sbc #8
        sta rw
        bra -
vcrop:  ; découpe verticale : haut = ey-rh+1 (signé), fenêtre ecu..ecd-1, ligne >= 0
        sec
        lda ey
        sbc rh
        sta top
        lda #0
        sbc #0
        sta top+1
        inc top
        bne +
        inc top+1
+       lda top+1                     ; vis_top = max(top, ecu)
        bmi vt_cu
        lda top
        cmp ecu
        bcs vt_top
vt_cu:  lda ecu
        bra +
vt_top: lda top
+       sta vtop
        lda ecd                       ; vis_bot = min(ey, ecd-1)
        sec
        sbc #1
        cmp ey
        bcc +
        lda ey
+       sta vbot
        cmp vtop
        bcs +
        rts                           ; rien de visible
+       sec
        lda vbot
        sbc vtop
        ina
        sta rows
        sec                           ; lignes sautées = vis_top - top
        lda vtop
        sbc top
        tax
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
        clc
        lda vtop
        adc #SY0
        sta py
        lda list                      ; fond sauvegardé sous les entrées mid « layrsave »
        cmp #1
        bne +
        lda etyp
        and #$7F
        cmp #2
        bne +
        jsr save_under
+
        lda eop
        cmp #1
        beq op_ora
        cmp #2
        beq op_sta
        cmp #0
        beq op_and
        cmp #4
        beq op_mask
        cmp #3
        beq op_eor
        lda #'O'
        jmp report
op_eor:                               ; ombre (DrawEored), ADR-003 : image en noir,
        lda #0                        ; puis son contour
        jsr blit_img
        jsr contour
        lda #COLOR
        jmp blit_img
op_ora:
        jmp blit_fill
op_and:
        lda #0
        jmp blit_img
op_sta:
        lda cropped
        beq +
        lda #'C'                      ; STA découpé horizontalement : pas encore géré
        jmp report
+       lda rwreal0
        sta rwreal
        stz rwreal+1
        lda #0
        jsr blit_ones
        lda list
        cmp #3
        beq op_meter
        jmp blit_fill
op_meter:
        ; jauges : l'Apple II rend ces pixels alternés en orange plein ; on les dessine
        ; deux fois, à un pixel d'écart, sur le fond noir du rectangle
        lda #METER
        jsr blit_img
        inc px
        bne +
        inc px+1
+       lda #METER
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
        jsr blit_img
        ; liste mid : LayMask (HIRES.S:833) dessine aussi l'image (OR) ; liste fore :
        ; FASTMASK ne fait que le masque (l'image suit dans une entrée ORA, maddfore)
        lda list
        cmp #1
        beq +
        rts
+       jmp blit_fill

; ------------------------------------------------------------------
; Couleurs (US-009) : le décor (listes bg et fore) prend la teinte du jeu d'images, bleu pour le
; donjon et orange pour le palais, comme les artefacts NTSC de l'Apple II ; les personnages (mid)
; et les messages restent blancs. bg_color : toujours la teinte du décor.
bg_color:
        lda POP_BGset1
        and #1
        clc
        adc #DUNGEON
        rts
list_color:
        lda list
        cmp #1
        bne lc_not_mid
        bit etyp                      ; mid : une image de personnage (table perso, bit 7) est
        bmi lc_white                  ; blanche ; une image du décor (sol, grille...) garde la teinte
        bra bg_color
lc_not_mid:
        cmp #3
        beq lc_white                  ; messages : blanc
        cmp #2
        beq bg_color                  ; fore : décor
        lda eimg                      ; flammes des torches (SETUPFLAME : $52-$56, $61-$64 de la
        cmp #$52                      ; table 1) : orange
        bcc bg_color
        cmp #$57
        bcc flame
        cmp #$61
        bcc bg_color
        cmp #$65
        bcs bg_color
flame:  lda #METER
        rts
lc_white:
        lda #COLOR
        rts

; blit_fill : couleur finale de l'image courante selon sa liste (décor : teinte ; mid : blanc et
; orange, blit_mid)
blit_fill:
        lda list
        cmp #1
        bne +
        lda etyp
        bmi blit_mid                  ; personnage : deux plans
+       jsr list_color
        jmp blit_img

; blit_mid : personnages. L'image entière est dessinée en blanc tout de suite (comme avant : sur
; l'unique page d'écran, un sprite qui tarde à reparaître après l'effacement clignote), puis les
; pixels isolés (sans voisin allumé à gauche ni à droite) sont repassés en orange, comme les
; artefacts NTSC de l'Apple II pour la peau et les détails. L'image visible (rows lignes depuis
; roff) est copiée en RAM et son plan des pixels isolés est calculé dans isobuf.
blit_mid:
        lda #COLOR
        jsr blit_img
        lda inbuf
        bne +
        lda rows                      ; copy_to_buf copie rh lignes depuis roff : seulement les visibles
        sta rh
        jsr copy_to_buf
+       lda roff
        sta dptr
        lda roff+1
        sta dptr+1
        lda #<isobuf
        sta ptr
        lda #>isobuf
        sta ptr+1
        ldx rows
bm_line:
        stz lsbmask                   ; pas de pixel à gauche de la ligne
        ldy #0
bm_byte:
        lda (dptr),y
        sta tmp                       ; b
        lsr a                         ; voisin de gauche : bit au-dessus (MSB = pixel de gauche)
        ora lsbmask                   ; ... ou dernier pixel de l'octet précédent
        sta tmp+1                     ; L
        lda tmp
        and #1
        beq +
        lda #$80
+       sta lsbmask                   ; pour l'octet suivant
        lda tmp
        asl a                         ; voisin de droite : bit au-dessous
        sta lastbyte
        iny
        cpy rstride
        bcs +                         ; dernier octet de la ligne : rien à droite
        lda (dptr),y
        bpl +
        inc lastbyte                  ; MSB de l'octet suivant
+       dey
        lda lastbyte
        ora tmp+1                     ; L | R
        and tmp                       ; pixels avec voisin
        eor tmp                       ; pixels isolés
        sta (ptr),y
        iny
        cpy rstride
        bne bm_byte
        clc
        lda dptr
        adc rstride
        sta dptr
        bcc +
        inc dptr+1
+       clc
        lda ptr
        adc rstride
        sta ptr
        bcc +
        inc ptr+1
+       dex
        bne bm_line
        lda #<isobuf
        sta roff
        lda #>isobuf
        sta roff+1
        lda #METER
        jmp blit_img                  ; plan orange

; hal_palette : définit les couleurs du décor (API 5,32 : indice, rouge, vert, bleu)
hal_palette:
        ldx #0
-       lda pal_index,x
        sta P
        lda pal_red,x
        sta P+1
        lda pal_green,x
        sta P+2
        lda pal_blue,x
        sta P+3
        phx
        lda #32                       ; api : A = fonction, X = groupe (5,32)
        ldx #5
        jsr api
        plx
        inx
        cpx #2
        bne -
        rts
pal_index .byte DUNGEON, PALACE
pal_red   .byte 110, 235
pal_green .byte 170, 140
pal_blue  .byte 255, 50

; ------------------------------------------------------------------
; lookup : slot, eimg -> roff, rw, rh, rstride, rwreal0, rbytes ; C=1 si absente
lookup:
        ldx slot
        lda eimg
        and #$7F
        sta lk_idx
        cpx #1                        ; tables inversées : le numéro devient un rang
        bne lk_not1
        ldx slot_count+1
-       dex
        bmi lk_absent
        cmp inv1_keys,x
        bne -
        bra lk_ranked
lk_not1:
        cpx #3
        bne lk_dense
        ldx slot_count+3
-       dex
        bmi lk_absent
        cmp inv3_keys,x
        bne -
lk_ranked:
        stx lk_idx
        bra lk_found
lk_dense:
        cmp slot_count,x              ; au-delà de l'index de sa table : absente
        bcc lk_found
lk_absent:
        jmp lk_none
lk_found:
        lda slot
        asl a
        tax
        lda idx_ptr,x
        sta ptr
        lda idx_ptr+1,x
        sta ptr+1
        ora ptr
        beq lk_none                   ; table non chargée
        lda lk_idx
        sta tmp                       ; + rang*4
        stz tmp+1
        asl tmp
        rol tmp+1
        asl tmp
        rol tmp+1
        clc
        lda ptr
        adc tmp
        sta ptr
        lda ptr+1
        adc tmp+1
        sta ptr+1
        ldy #3
        lda (ptr),y                   ; largeur Apple en octets (8 au plus), 0 : absente
        beq lk_none
        ldx #$90                      ; page de la source : graphique, ou $00 (RAM) si bit 7
        bit #$80
        beq +
        ldx #0
+       stx rpage
        and #$7F
        sta rbytes
        dey
        lda (ptr),y
        sta rh
        dey
        lda (ptr),y
        sta roff+1
        dey
        lda (ptr),y
        sta roff
        lda rbytes
        asl a
        asl a
        asl a
        sec
        sbc rbytes                    ; *7 = largeur réelle en pixels
        sta rwreal0
        clc
        adc #7
        lsr a
        lsr a
        lsr a
        sta rstride
        asl a
        asl a
        asl a
        sta rw                        ; largeur de blit, multiple de 8
        clc
        rts
lk_none:
        sec
        rts

; ------------------------------------------------------------------
; copy_to_buf : copie l'image ($90:roff) dans mbuf et bascule la source sur mbuf
copy_to_buf:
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
        lda rpage                     ; 12,2 : rpage:roff -> $00:mbuf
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
        lda #<mbuf
        sta roff
        lda #>mbuf
        sta roff+1
        stz rpage
        lda #1
        sta inbuf
        rts

; mirror_buf : retourne chaque ligne de rwreal0 pixels dans mbuf
mirror_buf:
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
        rts

; contour : chaque ligne devient ligne XOR ligne décalée d'un pixel à droite (rows lignes de
; rstride octets à roff, dans le tampon)
contour:
        lda roff
        sta dptr
        lda roff+1
        sta dptr+1
        ldx rows
ct_line:
        ldy #0
        clc                           ; pixel sorti de l'octet précédent
ct_byte:
        lda (dptr),y
        sta tmp
        ror a                         ; décalée ; C <- dernier pixel de l'octet
        eor tmp
        sta (dptr),y
        iny
        tya
        eor rstride                   ; C intact
        bne ct_byte
        clc
        lda dptr
        adc rstride
        sta dptr
        bcc +
        inc dptr+1
+       dex
        bne ct_line
        rts

; hcrop : efface dans le tampon les colonnes hors de la fenêtre [ecl*7, ecr*7) ;
; C=1 si l'image est entièrement hors fenêtre. cropped = 1 si une découpe a eu lieu.
hcrop:
        stz cropped
        lda ecl                       ; left = ecl*7
        sta left
        stz left+1
        jsr times7
        lda ecr                       ; right = ecr*7
        sta right
        stz right+1
        ldx #right-left
        jsr times7x
        ; besoin de découpe si xrel < left ou xrel + rwreal0 > right (signé)
        sec
        lda xrel
        sbc left
        lda xrel+1
        sbc left+1
        bvc +
        eor #$80
+       bmi hc_need
        clc
        lda xrel
        adc rwreal0
        sta tmp
        lda xrel+1
        adc #0
        sta tmp+1
        sec
        lda right
        sbc tmp
        lda right+1
        sbc tmp+1
        bvc +
        eor #$80
+       bmi hc_need
        clc
        rts
hc_need:
        lda #1
        sta cropped
        lda inbuf
        bne +
        jsr copy_to_buf
+       lda #<mbuf
        sta sptr
        lda #>mbuf
        sta sptr+1
        stz visible
        ldx rh
hc_row:
        phx
        stz col
hc_col:
        ; x = xrel + col (signé) ; hors fenêtre si x < left ou x >= right
        clc
        lda xrel
        adc col
        sta tmp
        lda xrel+1
        adc #0
        sta tmp+1
        sec
        lda tmp
        sbc left
        lda tmp+1
        sbc left+1
        bvc +
        eor #$80
+       bmi hc_clear
        sec
        lda tmp
        sbc right
        lda tmp+1
        sbc right+1
        bvc +
        eor #$80
+       bpl hc_clear
        lda #1
        sta visible
        bra hc_next
hc_clear:
        lda col                       ; efface le bit col de la ligne
        lsr a
        lsr a
        lsr a
        tay
        lda col
        and #7
        tax
        lda bitmask,x
        eor #$FF
        and (sptr),y
        sta (sptr),y
hc_next:
        inc col
        lda col
        cmp rwreal0
        bne hc_col
        clc
        lda sptr
        adc rstride
        sta sptr
        bcc +
        inc sptr+1
+       plx
        dex
        bne hc_row
        lda visible
        bne +
        sec
        rts
+       clc
        rts

; times7 : left (16 bits) *= 7 ; times7x : même chose sur left+X
times7:
        ldx #0
times7x:
        lda left,x
        sta tmp
        lda left+1,x
        sta tmp+1
        asl left,x
        rol left+1,x
        asl left,x
        rol left+1,x
        asl left,x
        rol left+1,x
        sec
        lda left,x
        sbc tmp
        sta left,x
        lda left+1,x
        sbc tmp+1
        sta left+1,x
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
; (le format « bits » du blitter arrondit la largeur à 8 : il ne convient pas)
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
        inc hal_blits                 ; statistiques (essais) : dessins, et lignes dessinées par largeur
        bne +
        inc hal_blits+1
+       lda rstride
        and #15
        asl a
        tax
        clc
        lda hal_lines,x
        adc rows
        sta hal_lines,x
        bcc +
        inc hal_lines+1,x
+       jsr calc_vaddr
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

; calc_vaddr : tgtrect (24 bits, page $80) = py*320 + px
calc_vaddr:
        lda POP_invert                ; écran retourné (potion) : ligne en miroir dans la fenêtre,
        beq cv_up                     ; et pas négatif (les blits remontent)
        lda #<-320
        sta tgtrect+4
        lda #>-320
        sta tgtrect+5
        lda #SY0*2+191
        sec
        sbc py
        bra cv_row
cv_up:  lda #<320
        sta tgtrect+4
        lda #>320
        sta tgtrect+5
        lda py
cv_row: pha
        sta tgtrect+1                 ; cible = ligne*320 + px
        stz tgtrect
        stz tgtrect+2
        pla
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
+       lda px+1                      ; px négatif (halo du masque au bord gauche) : le report
        bpl +                         ; de l'addition non signée est de trop
        dec tgtrect+2
+       clc
        lda tgtrect+2
        adc #$80
        sta tgtrect+2
        rts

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

; ------------------------------------------------------------------
; hal_playback : PLAYBACK d'origine (SOUND.S, entrée $EA00). Joue les sons de la table de la
; trame : chaque ton est mis en file sur le canal 0 du synthétiseur (API 8,7), à la place des
; basculements du haut-parleur de l'Apple II. Fréquences et durées : tools/hal_build.py.
hal_playback:
        lda POP_soundon
        beq pb_rts                    ; son coupé
        ldx POP_soundtable            ; nombre de sons de la trame
        beq pb_rts
pb_loop:
        phx
        lda POP_soundtable,x
        cmp #snd_count
        bcs pb_next                   ; numéro inconnu
        tax
        ldy snd_off,x
        lda snd_off+1,x
        sta tmp                       ; fin de la suite de tons
pb_tone:
        stz P                         ; canal 0
        lda snd_tones,y
        sta P+1
        lda snd_tones+1,y
        sta P+2
        lda snd_tones+2,y
        sta P+3                       ; durée, en centièmes de seconde
        stz P+4
        stz P+5                       ; pas de glissement
        stz P+6
        lda snd_tones+3,y
        sta P+7                       ; 0 : carré, 1 : bruit
        lda hal_cfg
        sta P+8
        phy
        lda #7                        ; api : A = fonction, X = groupe (8,7)
        ldx #8
        jsr api
        ply
        lda API_ERROR
        beq +
        lda #'S'
        jsr report
        bra pb_next
+       inc hal_sounds
        iny
        iny
        iny
        iny
        cpy tmp
        bcc pb_tone
pb_next:
        plx
        dex
        bne pb_loop
pb_rts: rts
; ------------------------------------------------------------------
; hal_pause (US-088) : vide la file du clavier ; Entrée fige le jeu jusqu'à la prochaine Entrée.
; C = 1 : Q frappé pendant la pause, le joueur quitte. Échap n'est pas utilisé : l'émulateur
; se ferme avec cette touche. Message sous la zone de jeu, effacé à la reprise.
PAUSE_X = 64
PAUSE_Y = SY0+192+8
hal_pause:
        jsr read_key
        beq pa_no                     ; file vide : le jeu continue
        cmp #13
        bne hal_pause                 ; touches du jeu : ignorées
        lda #<pa_text
        ldx #>pa_text
        jsr pa_say
-       jsr read_key                  ; touches déjà en file : ignorées
        bne -
pa_wait:
        jsr read_key
        cmp #13
        beq pa_resume
        and #$DF                      ; majuscule
        cmp #'Q'
        bne pa_wait
        sec
        rts
pa_resume:
        lda #<pa_blank
        ldx #>pa_blank
        jsr pa_say
pa_no:  clc
        rts

; hal_input : A = commandes du joueur, comme 7,1 (bits 0 gauche, 1 droite, 2 haut, 3 bas, 4 à 7
; boutons). Touches réglées : état de chacune (1,2), plus les manettes USB (7,2 et 7,3).
hal_input:
        lda hal_cfg+1
        bne +
        lda #1
        ldx #7
        jsr api
        lda P
        rts
+       stz in_bits
        ldy #5
-       lda hal_cfg,y                 ; bouton en premier : il finit au bit 4
        sta P
        lda #2
        ldx #1
        jsr api
        lda P
        cmp #1                        ; C = 1 : enfoncée
        rol in_bits
        dey
        bne -
        lda #2                        ; 7,2 : nombre de manettes
        ldx #7
        jsr api
        ldy P
        beq +
-       sty P
        lda #3
        ldx #7
        jsr api
        lda P
        tsb in_bits
        dey
        bne -
+       lda in_bits
        rts
in_bits .byte 0

; hal_title : recharge l'écran titre et y saute. L'appelant a rétabli la pile. Ne revient que si
; POP.NEO manque (jeu lancé seul). Le code qui charge est en $0300, hors des deux programmes.
hal_title:
        tsx                           ; oublie le retour vers le jeu
        inx
        inx
        lda #<ti_name
ti_go:                                ; A : nom du programme, X : pile à lui rendre
        phx
        pha
        ldx #ti_end-ti_code-1
-       lda ti_code,x
        sta $0300,x
        dex
        bpl -
        pla
        sta $0301
        pla
        sta ti_stack+1
        jmp $0300
; hal_scene (US-034) : scène avant le niveau A (2 à 14), à la victoire (15) ou au temps écoulé (16).
; X : pile à l'entrée du jeu. Ne revient que sans scène, ou si SCENE.NEO manque.
hal_scene:
        tay
        lda scene_step-2,y
        beq sc_none
        phx
        sta XFER
        phy
        jsr POP_getminleft
        ply
        sty XFER+8                    ; état : à la suite des réglages, comme en hal_cfg
        ldx #5
-       lda hal_cfg,x
        sta XFER+2,x
        dex
        bpl -
        lda POP_origstrength
        sta XFER+9
        lda POP_FrameCount
        sta XFER+10
        lda POP_FrameCount+1
        sta XFER+11
        lda POP_NextTimeMsg
        sta XFER+12
        lda POP_timerequest
        sta XFER+13
        ldx #'7'                      ; getglass d'origine : sablier d'après les minutes (BCD)
        ldy #3
-       lda POP_MinLeft
        cmp sc_minutes,y
        bcc +
        dex
        dey
        bpl -
+       stx XFER+1
        plx
        lda #<sc_name
        bra ti_go
sc_minutes .byte $41, $21, $11, $06
sc_none:
        rts
; hal_resume : au retour d'une scène, reprend l'état ; A = niveau, 0 pour une partie neuve
hal_resume:
        lda hal_state
        beq sc_none
        ldx hal_state+1
        stx POP_origstrength
        ldx hal_state+2
        stx POP_FrameCount
        ldx hal_state+3
        stx POP_FrameCount+1
        ldx hal_state+4
        stx POP_NextTimeMsg
        ldx hal_state+5
        stx POP_timerequest
        stz hal_state
        tax                           ; Z : A nul ou non
        rts
ti_code:
        .logical $0300
        lda #<ti_name
        sta P
        lda #>ti_name
        sta P+1
        stz P+2
        stz P+3
        lda #2                        ; 3,2
        sta API_FUNCTION
        lda #3
        sta API_COMMAND
-       lda API_COMMAND
        bne -
        lda API_ERROR
        bne +
ti_stack:
        ldx #0
        txs
        jmp $FF08
+       rts
ti_name .ptext "POP.NEO"
sc_name .ptext "SCENE.NEO"
        .here
ti_end:

read_key:                             ; 2,1 : A = touche, 0 si la file est vide
        lda #1
        ldx #2
        jsr api
        lda P
        rts

pa_say:                               ; texte X:A en blanc, fond opaque
        pha
        phx
        lda #COLOR
        sta P
        lda #64                       ; 5,64
        ldx #5
        jsr api
        lda #1
        sta P
        lda #65                       ; 5,65
        ldx #5
        jsr api
        lda #PAUSE_X
        sta P
        stz P+1
        lda #PAUSE_Y
        sta P+2
        stz P+3
        plx
        stx P+5
        pla
        sta P+4
        lda #6                        ; 5,6
        ldx #5
        jmp api
pa_text  .ptext "PAUSE - Enter: resume - Q: quit"
pa_blank .ptext "                               "
hal_sounds .byte 0                    ; tons mis en file (essais)
hal_blits  .word 0                    ; dessins faits (essais)
hal_entries .word 0                   ; éléments dessinés par draw_entry (essais)
hal_lines  .fill 32, 0               ; lignes dessinées, par largeur en octets (16 entrées de 2 octets)
; textes du temps (messages de la boucle du jeu) : chaînes préfixées par leur longueur
hal_tmin .ptext "00 minutes left"
hal_tsec .ptext "00 seconds left"
hal_tup  .ptext "Time is up!"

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
slot     .byte 0
etyp     .byte 0
etab     .byte 0
ecu      .byte 0
ecd      .byte 0
ecl      .byte 0
ecr      .byte 0
xrel     .word 0
left     .word 0
right    .word 0
top      .word 0
vtop     .byte 0
vbot     .byte 0
col      .byte 0
inbuf    .byte 0
lsbmask  .byte 0
lastbyte .byte 0
isobuf   .fill 362, 0                 ; plan des pixels isolés d'une image de personnage
cropped  .byte 0
visible  .byte 0
bitmask  .byte $80, $40, $20, $10, $08, $04, $02, $01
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
tmp      .word 0
rowbuf   .fill 8, 0
lk_idx   .byte 0

srcrect  .byte 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0
tgtrect  .byte 0, 0, $80, 0, <320, >320, 0, 0, 0, 0, 0, 0
peel_n     .byte 0
peel_free  .word 0
peel_w     = PEELTAB              ; PEELTAB, linebuf, mbuf : hors de la HAL (halcfg.inc)
peel_h     = PEELTAB + PEELMAX
peel_lo    = PEELTAB + PEELMAX*2
peel_hi    = PEELTAB + PEELMAX*3
peel_s     = PEELTAB + PEELMAX*4
peel_xl    .fill PEELMAX, 0
peel_xh    .fill PEELMAX, 0
peel_y     .fill PEELMAX, 0
peel_stride .byte 0
su_rows     .byte 0
su_acc      .byte 0

ones     .fill 280, $01           ; 1 octet par pixel, non nul (rectangles STA, effacement)

revbits                           ; inversion des 8 bits d'un octet
        .for i := 0, i < 256, i += 1
        .byte ((i & 1) << 7) | ((i & 2) << 5) | ((i & 4) << 3) | ((i & 8) << 1) | ((i & 16) >> 1) | ((i & 32) >> 3) | ((i & 64) >> 5) | ((i & 128) >> 7)
        .endfor

        .include "halsound.inc"       ; tons des sons (générés) : avant les index, de taille variable
        .include "haldata.inc"        ; nom du fichier d'images, index des images (générés)
hal_end
