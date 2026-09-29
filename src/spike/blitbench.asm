; blitbench.asm — spike de rendu US-006 (Neo6502, firmware Trinity)
;
; 1. Installe les images du prince (1 bit/pixel, miroirs) dans les banques de flash,
;    en n'écrivant que les banques dont la somme 1,26 diffère (la flash s'use).
; 2. Mode 0 : dessine chaque image de test depuis la flash avec le blitter 12,3
;    (source 1 bit, action solidmasked, couleur 15), puis relit les pixels (5,33)
;    et journalise : T n compte somme_x somme_y.
; 3. Mesures : durée d'un blit (5,42 P0=1, µs, carte seulement), série de blits
;    (timer 1,1, 1/100 s), copie brute de 8 Ko flash -> VRAM (12,2) en modes 0, 1, 2
;    avec les mesures d'affichage du cœur 1 (5,42 P0=2,3,4).
;
; Journal : RAM $2000.., longueur en $1FFE (compatible tests/toolbox/run_neo.sh
; de Trinity) et console. Construire : tools/run_neo.py (émulateur) ou
;   64tass --mw65c02 --nostart -o BLITBENCH.neo6502 blitbench.asm

NEO = 0                       ; 1 : sortie de l'émulateur par jmp $FFFF

API_COMMAND    = $FF00
API_FUNCTION   = $FF01
API_ERROR      = $FF02
API_PARAMETERS = $FF04
P              = API_PARAMETERS

ptr     = $F0                 ; pointeur de travail
ptr2    = $F2                 ; journal
tptr    = $F4                 ; entrée de test courante
pptr    = $F6                 ; chaîne à afficher
logLen  = $1FFE
WIN     = $6000               ; fenêtre de 8 Ko pour écrire les banques
SCREENW = 320

        * = $800

start:
        stz logLen
        lda #$20
        sta logLen+1
        lda #12
        jsr wchar
        ldx #<s_title
        ldy #>s_title
        jsr println

        jsr install_banks

        lda #0                ; mode 0 : 320x240, 256 couleurs
        jsr setmode

        ; ---- 2. dessin et relecture de chaque image de test
        stz testnum
t_loop:
        lda testnum
        cmp #NTESTS
        beq t_done
        jsr select_test
        jsr blit
        jsr readback
        lda #'T'
        jsr wchar
        lda testnum
        jsr hex8sp
        lda blit_err
        jsr hex8sp
        lda cnt+1
        ldx cnt
        jsr hex16sp
        lda sumx+1
        ldx sumx
        jsr hex16sp
        lda sumy+1
        ldx sumy
        jsr hex16
        jsr cr
        inc testnum
        bra t_loop
t_done:

        ; ---- 3a. durée d'un blit (µs, 0 dans l'émulateur)
        lda #BULKTEST
        sta testnum
        jsr select_test
        jsr resetstats
        jsr blit
        ldx #<s_us
        ldy #>s_us
        jsr print
        lda #1
        jsr timing
        jsr cr

        ; ---- 3b. série de BULKCOUNT blits, en 1/100 s
        jsr timer
        lda P
        sta t0
        lda P+1
        sta t0+1
        lda #BULKCOUNT
        sta bulk
b_loop:
        jsr blit
        dec bulk
        bne b_loop
        jsr timer
        ldx #<s_bulk
        ldy #>s_bulk
        jsr print
        sec
        lda P
        sbc t0
        tax
        lda P+1
        sbc t0+1
        jsr hex16
        jsr cr

        ; ---- 3c. copie brute 8 Ko flash -> VRAM dans les modes 0, 1, 2
        stz mode
m_loop:
        lda mode
        jsr setmode
        pha                   ; erreur de 5,9
        jsr resetstats
        stz P                 ; 12,2 : banque 0 ($A0:0000) -> $80:0000, 8192 octets
        lda #$A0
        sta P
        stz P+1
        stz P+2
        lda #$80
        sta P+3
        stz P+4
        stz P+5
        stz P+6
        lda #$20
        sta P+7
        lda #2
        ldx #12
        jsr api
        lda API_ERROR
        sta copy_err
        lda #'M'
        jsr wchar
        lda mode
        jsr hex8sp
        pla
        jsr hex8sp
        lda copy_err
        jsr hex8sp
        lda #1                ; plus longue commande API (µs)
        jsr timing
        lda #' '
        jsr wchar
        lda #2                ; plus long rappel de ligne du cœur 1 (µs)
        jsr timing
        lda #' '
        jsr wchar
        lda #3                ; pire écart entre deux lignes (32 nominal)
        jsr timing
        lda #' '
        jsr wchar
        lda #4                ; lignes en retard
        jsr timing
        jsr cr
        inc mode
        lda mode
        cmp #3
        bne m_loop

        lda #0
        jsr setmode
        ldx #<s_end
        ldy #>s_end
        jsr println
halt:
.if NEO
        jmp $FFFF
.endif
        rts

; ------------------------------------------------------------------
; Banques : compare 1,26 à la somme attendue ; sinon charge BANKnn.BIN
; dans WIN (3,2) et programme la banque (1,22). Journal : B n = | B n W e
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
        ldy #0                ; s1, s2 attendus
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
        lda tptr              ; 3,2 : nom (longueur en tête) -> WIN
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
        lda bank              ; 1,22 : WIN -> banque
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
        clc                   ; entrée suivante : sommes +4, noms +11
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
; select_test : entrée testnum de la table -> rectangles du blitter
select_test:
        lda #<tests
        sta tptr
        lda #>tests
        sta tptr+1
        ldx testnum
        beq st_copy
-       clc
        lda tptr
        adc #13
        sta tptr
        bcc +
        inc tptr+1
+       dex
        bne -
st_copy:
        ldy #0
        lda (tptr),y          ; page source
        sta srcrect+2
        iny
        lda (tptr),y          ; adresse source
        sta srcrect
        iny
        lda (tptr),y
        sta srcrect+1
        iny
        lda (tptr),y          ; stride
        sta srcrect+4
        iny
        lda (tptr),y          ; hauteur
        sta srcrect+9
        sta imgh
        iny
        lda (tptr),y          ; largeur (pixels, multiple de 8)
        sta srcrect+10
        sta imgw
        iny
        lda (tptr),y
        sta srcrect+11
        iny
        lda (tptr),y          ; adresse cible
        sta tgtrect
        iny
        lda (tptr),y
        sta tgtrect+1
        iny
        lda (tptr),y          ; page cible
        sta tgtrect+2
        iny
        lda (tptr),y          ; x
        sta posx
        iny
        lda (tptr),y
        sta posx+1
        iny
        lda (tptr),y          ; y
        sta posy
        rts

; blit : 12,3 solidmasked, source 1 bit -> octets
blit:
        lda #2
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
        sta blit_err
        rts

; readback : compte les pixels non nuls du rectangle, sommes des x et des y relatifs
readback:
        stz cnt
        stz cnt+1
        stz sumx
        stz sumx+1
        stz sumy
        stz sumy+1
        stz yy
rb_y:
        stz xx
rb_x:
        clc
        lda posx
        adc xx
        sta P
        lda posx+1
        adc #0
        sta P+1
        clc
        lda posy
        adc yy
        sta P+2
        lda #0
        adc #0
        sta P+3
        lda #33
        ldx #5
        jsr api
        lda P
        beq rb_next
        inc cnt
        bne +
        inc cnt+1
+       clc
        lda sumx
        adc xx
        sta sumx
        bcc +
        inc sumx+1
+       clc
        lda sumy
        adc yy
        sta sumy
        bcc rb_next
        inc sumy+1
rb_next:
        inc xx
        lda xx
        cmp imgw
        bne rb_x
        inc yy
        lda yy
        cmp imgh
        bne rb_y
        rts

; ------------------------------------------------------------------
setmode:                      ; A = mode ; renvoie l'erreur dans A
        sta P
        lda #9
        ldx #5
        jsr api
        lda API_ERROR
        rts

resetstats:                   ; 5,41 $FF : remet à zéro les mesures du bus
        lda #$FF
        sta P
        lda #41
        ldx #5
        jmp api

timing:                       ; A = mesure 5,42 ; affiche 32 bits
        sta P
        lda #42
        ldx #5
        jsr api
        lda P+3
        ldx P+2
        jsr hex16
        lda P+1
        ldx P
        jmp hex16

timer:                        ; 1,1 : timer 100 Hz dans P..P+3
        lda #1
        ldx #1
        jmp api

api:                          ; A = fonction, X = groupe ; attend la fin
        sta API_FUNCTION
        stx API_COMMAND
-       lda API_COMMAND
        bne -
        rts

; ---- journal ------------------------------------------------------
wchar:
        pha
        phy
        ldy logLen
        sty ptr2
        ldy logLen+1
        sty ptr2+1
        ldy #0
        sta (ptr2),y
        inc logLen
        bne +
        inc logLen+1
+       ply
        pla
        pha                   ; les paramètres courants sont préservés
        lda P
        sta savep
        pla
        sta P
        lda #6
        sta API_FUNCTION
        lda #2
        sta API_COMMAND
-       lda API_COMMAND
        bne -
        lda savep
        sta P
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

hex16sp:                      ; A = octet haut, X = octet bas, puis espace
        jsr hex16
        lda #' '
        jmp wchar
hex16:
        jsr hex8
        txa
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
s_title .null "BLITBENCH 1"
s_us    .null "US "
s_bulk  .null "BULK "
s_end   .null "FIN"

testnum  .byte 0
bank     .byte 0
mode     .byte 0
bulk     .byte 0
blit_err .byte 0
copy_err .byte 0
savep    .byte 0
t0       .word 0
posx     .word 0
posy     .byte 0
imgw     .byte 0
imgh     .byte 0
xx       .byte 0
yy       .byte 0
cnt      .word 0
sumx     .word 0
sumy     .word 0

srcrect  .byte 0, 0, 0, 0, 0, 0, 2, 0, 15, 0, 0, 0   ; format 2 = bits, transparent 0, couleur 15
tgtrect  .byte 0, 0, $80, 0, <SCREENW, >SCREENW, 0, 0, 0, 0, 0, 0

        .include "spike_data.inc"
