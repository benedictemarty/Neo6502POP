; chaine.asm — essai de chaînage de programmes (US-068)
;
; DEPART (SECOND = 0) remplit la mémoire graphique, pose des repères en RAM, ouvre un fichier,
; puis charge le programme suivant (3,2 d'un .NEO) et saute à son adresse (« jmp $FF08 »).
; SUITE (SECOND = 1) contrôle ce qui a survécu et mesure la durée du chargement. Le rapport est
; écrit dans CHAINEn.TXT et dans le journal ($2000, longueur en $1FFE) : « Txxxx » durée en
; centièmes de seconde, « Zee » « Ree » octets de repère faux (page zéro, RAM), « Gssss » somme
; de la mémoire graphique, « Cee » 0 si le fichier resté ouvert se lit à la suite, puis « FIN ».
; tools/chaine.py construit et traduit.

NEO = 0                       ; 1 (émulateur) : sortie par jmp $FFFF
SECOND = 0
GRAND = 0                     ; DEPART : charge GRANDE.NEO (rapport 2) au lieu de SUITE.NEO

API_COMMAND  = $FF00
API_FUNCTION = $FF01
API_ERROR    = $FF02
P            = $FF04
API_EXEC     = $FF08          ; après 3,2 d'un .NEO : « jmp entrée » (ou « rts »)

STUB    = $0300               ; le saut de chaînage, hors de tout programme chargé
ETAT    = $0380               ; 8 octets passés au programme suivant : t0, numéro du rapport
ZP      = $E0                 ; 16 octets de repère en page zéro
MARQUE  = $E000               ; 256 octets de repère en RAM haute
TAMPON  = $1800
TEXT    = $1C00
LOG_LEN = $1FFE
LOG     = $2000

ptr     = $F0
sum     = $F2
bloc    = $F4

        * = $0800

.if !SECOND
start:
        ldx #15               ; repères
-       txa
        eor #$A5
        sta ZP,x
        dex
        bpl -
        ldx #0
-       txa
        eor #$5A
        sta MARQUE,x
        inx
        bne -

        lda #<gfx_name        ; 3,2 : 32 Ko vers la mémoire graphique
        sta P
        lda #>gfx_name
        sta P+1
        lda #$FF
        sta P+2
        sta P+3
        lda #2
        ldx #3
        jsr api
        jsr verifier

        lda #1                ; 3,4 : fichier ouvert sur le canal 1
        sta P
        lda #<gfx_name
        sta P+1
        lda #>gfx_name
        sta P+2
        stz P+3
        lda #4
        ldx #3
        jsr api
        jsr verifier
        jsr lire4             ; les 4 premiers octets

        lda #('1'+GRAND)
        sta ETAT+4
        lda #1                ; 1,1 : compteur à 100 Hz
        ldx #1
        jsr api
        ldx #3
-       lda P,x
        sta ETAT,x
        dex
        bpl -

        ldx #stub_end-stub_code-1
-       lda stub_code,x
        sta STUB,x
        dex
        bpl -
        lda #<suite_name
        sta P
        lda #>suite_name
        sta P+1
        jmp STUB

stub_code:                    ; recopié en STUB : position indépendante
        lda #2                ; 3,2
        sta API_FUNCTION
        lda #3
        sta API_COMMAND
-       lda API_COMMAND
        bne -
        lda API_ERROR
        bne +
        jmp API_EXEC
+       rts
stub_end:

verifier:                     ; une erreur avant le chaînage : on s'arrête là
        lda API_ERROR
        beq +
        pla
        pla
.if NEO
        jmp $FFFF
.endif
+       rts

gfx_name   .ptext "GFX.BIN"
.if GRAND
suite_name .ptext "GRANDE.NEO"
.else
suite_name .ptext "SUITE.NEO"
.endif

.else
start:
        lda #1                ; 1,1, tout de suite
        ldx #1
        jsr api
        sec
        lda P
        sbc ETAT
        sta duree
        lda P+1
        sbc ETAT+1
        sta duree+1
        stz len

        lda #'T'
        jsr put
        lda duree+1
        jsr hex8
        lda duree
        jsr hex8
        jsr cr

        stz bloc              ; page zéro
        ldx #15
-       txa
        eor #$A5
        cmp ZP,x
        beq +
        inc bloc
+       dex
        bpl -
        lda #'Z'
        jsr put
        lda bloc
        jsr hex8
        jsr cr

        stz bloc              ; RAM haute
        ldx #0
-       txa
        eor #$5A
        cmp MARQUE,x
        beq +
        inc bloc
+       inx
        bne -
        lda #'R'
        jsr put
        lda bloc
        jsr hex8
        jsr cr

        stz sum               ; somme des 32 Ko de mémoire graphique, par pages de 256
        stz sum+1
        stz bloc
page:   lda #$90              ; 12,2 : page graphique -> RAM
        sta P
        stz P+1
        lda bloc
        sta P+2
        stz P+3
        lda #<TAMPON
        sta P+4
        lda #>TAMPON
        sta P+5
        stz P+6
        lda #1
        sta P+7
        lda #2
        ldx #12
        jsr api
        ldx #0
-       clc
        lda TAMPON,x
        adc sum
        sta sum
        bcc +
        inc sum+1
+       inx
        bne -
        inc bloc
        lda bloc
        cmp #128
        bne page
        lda #'G'
        jsr put
        lda sum+1
        jsr hex8
        lda sum
        jsr hex8
        jsr cr

        jsr lire4             ; le fichier ouvert par le programme précédent
        stz bloc
        lda API_ERROR
        beq +
        inc bloc
+       ldx #3                ; octets 4 à 7 du fichier : 28, 35, 42, 49
-       lda TAMPON,x
        cmp attendus,x
        beq +
        inc bloc
+       dex
        bpl -
        lda #'C'
        jsr put
        lda bloc
        jsr hex8
        jsr cr
        lda #'F'
        jsr put
        lda #'I'
        jsr put
        lda #'N'
        jsr put

        lda ETAT+4
        sta report_name+7     ; « CHAINEn.TXT »
        lda #<report_name     ; 3,3
        sta P
        lda #>report_name
        sta P+1
        lda #<TEXT
        sta P+2
        lda #>TEXT
        sta P+3
        lda len
        sta P+4
        stz P+5
        lda #3
        ldx #3
        jsr api
        ldy #0
-       lda TEXT,y
        sta LOG,y
        iny
        cpy len
        bne -
        sty LOG_LEN
        lda #>LOG
        sta LOG_LEN+1
.if NEO
        jmp $FFFF
.endif
        rts

cr:     lda #13
        bra put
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
put:                          ; ajoute au rapport et affiche (2,6)
        ldy len
        sta TEXT,y
        inc len
        sta P
        lda #6
        ldx #2
        jmp api

attendus    .byte 28, 35, 42, 49
report_name .ptext "CHAINE1.TXT"
len         .byte 0
duree       .word 0
.endif

lire4:                        ; 3,8 : 4 octets du canal 1
        lda #1
        sta P
        lda #<TAMPON
        sta P+1
        lda #>TAMPON
        sta P+2
        lda #4
        sta P+3
        stz P+4
        lda #8
        ldx #3
api:
        sta API_FUNCTION
        stx API_COMMAND
-       lda API_COMMAND
        bne -
        rts
