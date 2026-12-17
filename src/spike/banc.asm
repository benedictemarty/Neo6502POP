; banc.asm — temps de lecture de la clé USB sur la carte (US-061)
;
; Six mesures répétées, chronométrées au compteur à 100 Hz (1,1). Le rapport est affiché et
; enregistré dans BANC.TXT et dans le journal ($2000) : une ligne « Mn RRRR TTTTTTTT EE » (n : mesure, R : répétitions,
; T : durée totale en centièmes de seconde, E : erreurs), puis « FIN ». tools/banc.py prépare
; les fichiers et traduit le rapport en millisecondes.

NEO = 0                       ; 1 (émulateur) : sortie par jmp $FFFF

API_COMMAND  = $FF00
API_FUNCTION = $FF01
API_ERROR    = $FF02
P            = $FF04

BUFFER  = $4000               ; 4 Ko lus
TEXT    = $3000               ; rapport
LOG_LEN = $1FFE               ; journal relu par la sonde : longueur (fin)
LOG     = $2000

mptr    = $F0
count   = $F2                 ; 16 bits

        * = $0800

start:
        stz len
        ldx #0                ; numéro de mesure
next:
        stx num
        lda reps_lo,x
        sta count
        lda reps_hi,x
        sta count+1
        stz errors
        jsr timer
        ldx #3
-       lda P,x
        sta t0,x
        dex
        bpl -
loop:
        lda num
        asl a
        tax
        jsr call
        lda API_ERROR
        beq +
        inc errors
+       lda count
        bne +
        dec count+1
+       dec count
        lda count
        ora count+1
        bne loop
        jsr timer
        sec
        lda P
        sbc t0
        sta t0
        lda P+1
        sbc t0+1
        sta t0+1
        lda P+2
        sbc t0+2
        sta t0+2
        lda P+3
        sbc t0+3
        sta t0+3
        jsr report
        ldx num
        inx
        cpx #6
        bne next

        ldx #0
-       lda s_end,x
        beq +
        jsr put
        inx
        bra -
+       lda #<report_name     ; 3,3 : enregistre le rapport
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
        ldy #0                ; le rapport entier dans le journal, en une fois : la sonde
-       lda TEXT,y            ; attend que sa longueur ne bouge plus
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

call:   jmp (tests,x)
tests   .word load_gfx, load_4k, load_1k, read_1k, paged_4k, paged_1k

; M0 : 3,2, 32 Ko vers la mémoire graphique
load_gfx:
        lda #<name32
        ldy #>name32
        ldx #$FF
        stx P+2
        stx P+3
        bra load
; M1, M2 : 3,2, 4 Ko et 1 Ko en RAM
load_4k:
        lda #<name4
        ldy #>name4
        bra +
load_1k:
        lda #<name1
        ldy #>name1
+       stz P+2
        ldx #>BUFFER
        stx P+3
load:
        sta P
        sty P+1
        lda #2
        ldx #3
        jmp api

; M3 : 3,6 puis 3,8, 1 Ko, fichier ouvert
read_1k:
        jsr rewind
        lda #<BUFFER
        sta P+1
        lda #>BUFFER
        sta P+2
        stz P+3
        lda #>1024
        sta P+4
        lda #8
        ldx #3
        jmp api
; M4 : 3,27, 4 Ko vers la mémoire graphique ; M5 : 1 Ko vers la RAM
paged_4k:
        jsr rewind
        lda #$90
        sta P+1
        stz P+2
        stz P+3
        lda #>4096
        bra paged
paged_1k:
        jsr rewind
        stz P+1
        stz P+2
        lda #>BUFFER
        sta P+3
        lda #>1024
paged:
        stz P+4
        sta P+5
        lda #27
        ldx #3
        jmp api

; ouvre BANC32.BIN au premier appel, puis revient au début
rewind:
        lda opened
        bne +
        inc opened
        lda #1
        sta P
        lda #<name32
        sta P+1
        lda #>name32
        sta P+2
        stz P+3               ; lecture
        lda #4
        ldx #3
        jsr api
+       lda #1
        sta P
        stz P+1
        stz P+2
        stz P+3
        stz P+4
        lda #6
        ldx #3
        jsr api
        lda #1                ; canal
        sta P
        rts

timer:
        lda #1
        ldx #1
api:
        sta API_FUNCTION
        stx API_COMMAND
-       lda API_COMMAND
        bne -
        rts

report:
        lda #'M'
        jsr put
        lda num
        ora #'0'
        jsr put
        jsr space
        ldx num
        lda reps_hi,x
        jsr hex8
        ldx num
        lda reps_lo,x
        jsr hex8
        jsr space
        lda t0+3
        jsr hex8
        lda t0+2
        jsr hex8
        lda t0+1
        jsr hex8
        lda t0
        jsr hex8
        jsr space
        lda errors
        jsr hex8
        lda #13
        jmp put
space:
        lda #' '
        jmp put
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
        phx
        sta P
        lda #6
        ldx #2
        jsr api
        plx
        rts

reps_lo .byte <10, <50, <100, <100, <50, <100
reps_hi .byte >10, >50, >100, >100, >50, >100
num     .byte 0
len     .byte 0
errors  .byte 0
opened  .byte 0
t0      .fill 4, 0
s_end   .null "FIN"
name32      .ptext "BANC32.BIN"
name4       .ptext "BANC4.BIN"
name1       .ptext "BANC1.BIN"
report_name .ptext "BANC.TXT"
