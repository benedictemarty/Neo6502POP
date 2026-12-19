; Mesure du temps de lecture de la LOCI (US-084) : à lancer sur une vraie LOCI (ou sous Phosphoric).
; Lit DONNEES.BIN (32 768 octets, oric/donnees.py) : OPEN, READ de 256 octets, READ de 16 384 octets, CLOSE, puis copie de
; XRAM en RAM. Six instants sont pris avec le temps du VIA (compteur T1 à 100 Hz de la ROM) et affichés en hexadécimal.
; Le temps écoulé se calcule ainsi : cycles = ticks * 10002 + (T1 début - T1 fin), 1 cycle = 1 us.
; Sortie : lignes S0 à S5 (ticks sur 6 chiffres, T1 sur 4), N1 N2 (octets lus, X puis A), E (errno), SUM (somme des octets
; copiés), puis « FIN ». Le programme ne touche ni au clavier ni à BASIC.
        .cpu "6502"
MIA_RW0    = $03A4
MIA_STEP0  = $03A5
MIA_ADDR0  = $03A6
MIA_XSTACK = $03AC
MIA_ERRNO  = $03AD
MIA_OP     = $03AF
MIA_SPIN   = $03B0
MIA_A      = $03B4
OP_OPEN      = $14
OP_CLOSE     = $15
OP_READ_XRAM = $17
O_RDONLY     = $01
T1CL       = $0304
T1CH       = $0305
IFR        = $030D
TA         = $0100          ; première lecture
TB         = $4000          ; seconde lecture, copiée ensuite en RAM
DEST       = $2000
ECRAN      = $BB80
ptr        = $F0
scr        = $F2
tmp        = $F4
somme      = $F5            ; 2 octets

        * = $0500
debut:  sei
        cld
        ldx #$FF
        txs
        lda #<ECRAN         ; efface l'écran de texte
        sta scr
        lda #>ECRAN
        sta scr+1
        ldx #4
        ldy #0
-       lda #' '
        sta (scr),y
        iny
        bne -
        inc scr+1
        dex
        bne -
        lda #0
        sta ticks
        sta ticks+1
        sta ticks+2
        lda $0245           ; la ROM saute par $0244 (JMP $EE22) à chaque interruption : on s'y intercale
        sta orig
        lda $0246
        sta orig+1
        lda #<irq
        sta $0245
        lda #>irq
        sta $0246
        cli
        ldx #0
        jsr capture         ; S0
        ldx #nom_fin-nom-1
-       lda nom,x
        sta MIA_XSTACK
        dex
        bpl -
        lda #O_RDONLY
        sta MIA_A
        lda #OP_OPEN
        jsr op
        cpx #$FF
        bne +
        jmp erreur
+       sta fd
        ldx #5
        jsr capture         ; S1 : après l'ouverture
        lda #>0             ; XRAM $0000
        sta MIA_XSTACK
        lda #<0
        sta MIA_XSTACK
        lda #>TA
        sta MIA_XSTACK
        lda #<TA
        sta MIA_XSTACK
        lda fd
        sta MIA_A
        lda #OP_READ_XRAM
        jsr op
        sta n1
        stx n1+1
        cpx #$FF
        bne +
        jmp erreur
+       ldx #10
        jsr capture         ; S2 : après la lecture de TA octets
        lda #>$0100         ; XRAM $0100
        sta MIA_XSTACK
        lda #<$0100
        sta MIA_XSTACK
        lda #>TB
        sta MIA_XSTACK
        lda #<TB
        sta MIA_XSTACK
        lda fd
        sta MIA_A
        lda #OP_READ_XRAM
        jsr op
        sta n2
        stx n2+1
        cpx #$FF
        bne +
        jmp erreur
+       ldx #15
        jsr capture         ; S3 : après la lecture de TB octets
        lda fd
        sta MIA_A
        lda #OP_CLOSE
        jsr op
        ldx #20
        jsr capture         ; S4 : après la fermeture
        lda #1
        sta MIA_STEP0
        lda #<$0100
        sta MIA_ADDR0
        lda #>$0100
        sta MIA_ADDR0+1
        lda #0
        sta ptr
        sta somme
        sta somme+1
        lda #>DEST
        sta ptr+1
        ldx #>TB
        ldy #0
-       lda MIA_RW0
        sta (ptr),y
        clc
        adc somme
        sta somme
        bcc +
        inc somme+1
+       iny
        bne -
        inc ptr+1
        dex
        bne -
        ldx #25
        jsr capture         ; S5 : après la copie en RAM
        jmp afficher

erreur: lda MIA_ERRNO
        sta errno
        lda #1
        sta erreur_vue
        jmp afficher

op:     sta MIA_OP
        jmp MIA_SPIN        ; retour : A, X

; interruption : compte un tick de plus puis laisse la ROM faire son travail
irq:    pha
        inc ticks
        bne +
        inc ticks+1
        bne +
        inc ticks+2
+       pla
        jmp (orig)

; prend l'instant : X = décalage dans ech (5 octets : ticks sur 3, T1 sur 2)
capture: sei
        lda IFR
        and #$40
        beq +
        inc ticks           ; un tick est en attente : on le compte, la lecture de T1CL l'efface
        bne +
        inc ticks+1
        bne +
        inc ticks+2
+       lda T1CH
        sta tmp
        lda T1CL
        pha
        lda T1CH
        cmp tmp
        beq +
        pla                 ; T1 a changé d'octet haut entre les deux lectures : on recommence
        jmp capture_suite
+       pla
        sta ech+3,x
        lda T1CH
        sta ech+4,x
        lda ticks
        sta ech,x
        lda ticks+1
        sta ech+1,x
        lda ticks+2
        sta ech+2,x
        cli
        rts
capture_suite:
        lda T1CL
        sta ech+3,x
        lda T1CH
        sta ech+4,x
        lda ticks
        sta ech,x
        lda ticks+1
        sta ech+1,x
        lda ticks+2
        sta ech+2,x
        cli
        rts

; ---- affichage (texte, 40 colonnes) ----
afficher:
        sei
        lda orig            ; remet l'interruption de la ROM
        sta $0245
        lda orig+1
        sta $0246
        lda #<(ECRAN+40)
        sta scr
        lda #>(ECRAN+40)
        sta scr+1
        ldx #0              ; décalage dans ech
        stx idx
boucle: ldy #0
        lda #'S'
        jsr ecrire
        lda idx
        ora #'0'
        jsr ecrire
        iny
        lda ech+2,x
        jsr hex
        lda ech+1,x
        jsr hex
        lda ech,x
        jsr hex
        iny
        lda ech+4,x
        jsr hex
        lda ech+3,x
        jsr hex
        jsr ligne_suivante
        inc idx
        txa
        clc
        adc #5
        tax
        cpx #30
        bne boucle
        ldy #0
        lda #'N'
        jsr ecrire
        iny
        lda n1+1
        jsr hex
        lda n1
        jsr hex
        iny
        lda n2+1
        jsr hex
        lda n2
        jsr hex
        jsr ligne_suivante
        ldy #0
        lda #'E'
        jsr ecrire
        iny
        lda erreur_vue
        jsr hex
        lda errno
        jsr hex
        jsr ligne_suivante
        ldy #0
        lda #'M'
        jsr ecrire
        iny
        lda somme+1
        jsr hex
        lda somme
        jsr hex
        jsr ligne_suivante
        ldy #0
        lda #'F'
        jsr ecrire
        lda #'I'
        jsr ecrire
        lda #'N'
        jsr ecrire
fin:    jmp fin

ecrire: sta (scr),y
        iny
        rts

hex:    pha                 ; A en deux chiffres hexadécimaux, à (scr),y
        lsr
        lsr
        lsr
        lsr
        stx tmp
        tax
        lda hexd,x
        ldx tmp
        jsr ecrire
        pla
        and #$0F
        stx tmp
        tax
        lda hexd,x
        ldx tmp
        jmp ecrire

ligne_suivante:
        clc
        lda scr
        adc #40
        sta scr
        bcc +
        inc scr+1
+       rts

hexd:   .text "0123456789ABCDEF"
ticks:  .byte 0, 0, 0
orig:   .word 0
fd:     .byte 0
n1:     .word 0
n2:     .word 0
errno:  .byte 0
erreur_vue: .byte 0
idx:    .byte 0
ech:    .fill 30, 0
nom:    .text "1:/DONNEES.BIN"
nom_fin:
