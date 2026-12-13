; roomtest.asm — rendu d'une salle sur Neo6502 avec le code d'origine et la HAL (US-030, US-040)
;
; Le .NEO charge les modules d'origine traduits à leurs adresses (GRAFIX $400 corrigé :
; « drawall » saute dans la HAL, TABLES $E00, FRAMEADV $1290, GAMEBG $4C00,
; CTRLSUBS $D000, niveau $B700), la HAL (src/hal/hal.asm) et ce banc de test en $6000.
; Déroulement :
;   1. HAL : mode 0 et images du décor depuis la clé en mémoire graphique (ADR-004) ;
;   2. VisScrn/SCRNUM/level/BGset1, puis GETSCRNS, ZEROLSTS et SURE d'origine ;
;   3. ajoute une entrée retournée synthétique à la liste mid (test du miroir) ;
;   4. « jsr drawall » par la table de sauts de GRAFIX -> HAL ;
;   5. relit la zone de jeu (280x192) et la compacte en 1 bit/pixel en $9000.
; Mode KID=1 : startkid, décor (DoSure), puis prince (addchars, fast, drawall).
; Journal en $2000 (longueur en $1FFE). Données générées : roomdata.inc.

NEO = 0

API_COMMAND    = $FF00
API_FUNCTION   = $FF01
API_ERROR      = $FF02
P              = $FF04

logLen  = $1FFE
PACKED  = $9000               ; 192 lignes x 35 octets
LINEBUF = $8E00               ; une ligne relue (280 octets)

ptr     = $F0
ptr2    = $F2
tptr    = $F4
pptr    = $F6
jptr    = $F8

        .include "roomdata.inc"

        * = $6000

start:
        sei
        cld                   ; pile conservée : retour à NeoDOS ou au chargeur
        stz logLen
        lda #$20
        sta logLen+1
        ldx #<s_title
        ldy #>s_title
        jsr println

        jsr HAL_INIT          ; mode 0 + images -> mémoire graphique
        pha
        lda #'G'
        jsr wchar
        pla
        jsr hex8
        jsr cr

.if KID
        ; ---- prince : sous-ensemble de RESTART (TOPCTRL.S:256) sans matériel Apple
        lda #LEVELNO
        sta POP_level
        lda #BGSET
        sta POP_BGset1
        stz POP_timebomb      ; decodeim fait « ora timebomb »
        lda #86               ; pas d'adversaire
        sta POP_ShadFace
        stz POP_nummob
        stz POP_createshad
        stz POP_mergetimer
        stz POP_backtolife
        stz POP_ChgKidStr
        stz POP_gotsword
        lda #3                ; initmaxstr
        sta POP_origstrength
        jsr POP_startkid
        lda POP_KidScrn       ; FirstFrame : cutscrn <- KidScrn
        sta POP_VisScrn
        sta POP_SCRNUM
        jsr POP_GETSCRNS
        ; DoSure : décor
        jsr POP_ZEROLSTS
        jsr POP_SURE
        jsr POP_zeropeels
        jsr POP_zerored
        jsr POP_drawall
        lda #'S'
        jsr wchar
        lda POP_KidScrn
        jsr hex8
        jsr cr
        ; DoFast : personnages
        jsr POP_ZEROLSTS
        lda POP_VisScrn
        sta POP_SCRNUM
        jsr POP_addchars
        jsr POP_fast
        lda #'L'
        jsr wchar
        lda POP_bgX
        jsr hex8sp
        lda POP_midX
        jsr hex8sp
        lda POP_fgX
        jsr hex8
        jsr cr
        jsr POP_drawall

.if FRAMES > 1
        ; ---- trames suivantes : DoKid sans les commandes du joueur, puis DoFast
        lda #FRAMES-1
        sta nframes
anim_loop:
        jsr POP_LoadKid
        jsr POP_rereadblocks
        jsr POP_animchar
        jsr POP_gravity
        jsr POP_addfall
        jsr POP_setupchar
        jsr POP_rereadblocks
        jsr POP_getedges
        jsr POP_checkfloor
        jsr POP_SaveKid
        jsr POP_ZEROLSTS
        lda POP_VisScrn
        sta POP_SCRNUM
        jsr POP_addchars
        jsr POP_fast
        jsr POP_drawall
        lda #'F'              ; F posn y x erreurs non_gérées
        jsr wchar
        lda #' '
        jsr wchar
        lda POP_CharPosn
        jsr hex8sp
        lda POP_CharY
        jsr hex8sp
        lda POP_CharX
        jsr hex8sp
        lda HAL_ERRORS
        jsr hex8sp
        lda HAL_UNSUP
        jsr hex8
        jsr cr
        dec nframes
        bne anim_loop
.endif
.else
        lda #SCRN
        sta POP_VisScrn
        sta POP_SCRNUM
        lda #LEVELNO
        sta POP_level
        lda #BGSET
        sta POP_BGset1
        stz POP_KidScrn
        jsr POP_GETSCRNS
        jsr POP_ZEROLSTS
        jsr POP_SURE

        ; entrée retournée synthétique (miroir à la volée)
        ldx POP_midX
        inx
        stx POP_midX
        lda #MIR_X
        sta POP_midX,x
        lda #MIR_OFF
        sta POP_midOFF,x
        lda #MIR_Y
        sta POP_midY,x
        lda #MIR_IMG
        sta POP_midIMG,x
        lda #MIR_OP
        sta POP_midOP,x
        lda #1                ; type 1 = lay (décalage), comme addmidezo d'origine
        sta POP_midTYP,x
        stz POP_midTAB,x
        stz POP_midCU,x       ; fenêtre plein écran
        stz POP_midCL,x
        lda #192
        sta POP_midCD,x
        lda #40
        sta POP_midCR,x

        lda #'L'
        jsr wchar
        lda POP_bgX
        jsr hex8sp
        lda POP_midX
        jsr hex8sp
        lda POP_fgX
        jsr hex8
        jsr cr

        jsr POP_drawall       ; table de sauts d'origine de GRAFIX -> HAL
.endif

        lda #'E'
        jsr wchar
        lda HAL_ERRORS
        jsr hex8sp
        lda HAL_UNSUP
        jsr hex8
        jsr cr

        jsr readback
        ldx #<s_end
        ldy #>s_end
        jsr println
.if NEO
        jmp $FFFF
.endif
        rts

; ------------------------------------------------------------------
; readback : zone de jeu -> PACKED (bit 7 = pixel de gauche, 35 octets par ligne)
readback:
        stz py
        lda #<PACKED
        sta ptr2
        lda #>PACKED
        sta ptr2+1
rb_line:
        clc
        lda py
        adc #SY0
        sta tptr
        sta addr+1            ; y*256
        stz addr
        stz addr+2
        lda tptr              ; + y*64
        sta ptr
        stz ptr+1
        ldx #6
-       asl ptr
        rol ptr+1
        dex
        bne -
        clc
        lda addr
        adc ptr
        sta addr
        lda addr+1
        adc ptr+1
        sta addr+1
        bcc +
        inc addr+2
+       clc
        lda addr
        adc #SX0
        sta addr
        bcc +
        inc addr+1
        bne +
        inc addr+2
+       clc
        lda addr+2
        adc #$80
        sta P
        lda addr
        sta P+1
        lda addr+1
        sta P+2
        stz P+3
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
        lda #<LINEBUF
        sta ptr
        lda #>LINEBUF
        sta ptr+1
        ldy #0
pk_byte:
        stz acc
        ldx #8
pk_bit:
        lda (ptr)
        cmp #1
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
api:
        sta API_FUNCTION
        stx API_COMMAND
-       lda API_COMMAND
        bne -
        rts

wchar:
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

s_title .null "ROOMTEST 2"
s_end   .null "FIN"
nframes  .byte 0
py       .byte 0
acc      .byte 0
addr     .fill 3, 0
