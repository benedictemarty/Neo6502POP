; chargeur.asm — chargeur résident piloté par sonde SWD (tools/carte.py)
;
; À lancer une fois depuis la clé USB (CHARGEUR.NEO). Il reste en $F000 et
; surveille une boîte aux lettres en $EFF0 ; l'hôte écrit le programme en RAM
; par SWD (cpuMemory du firmware), puis demande son exécution.
;
; Boîte aux lettres :
;   $EFF0-$EFF3  signature "POPL" (preuve que l'adresse cpuMemory est la bonne)
;   $EFF4        commande : 0 attente, 1 lancer (écrit par l'hôte),
;                2 en cours, 3 terminé (écrits par le chargeur)
;   $EFF5-$EFF6  adresse de lancement (le programme finit par rts)
;   $EFF7        battement : incrémenté à chaque tour de boucle
; Le programme lancé ne doit écraser ni $EFF0-$EFFF ni $F000-$FBFF.

NEO = 0                       ; 1 (émulateur) : sortie par jmp $FFFF après un lancement

MB       = $EFF0
MB_CMD   = MB+4
MB_ADDR  = MB+5
MB_BEAT  = MB+7

        * = $F000

start:
        lda #'P'
        sta MB
        lda #'O'
        sta MB+1
        lda #'P'
        sta MB+2
        lda #'L'
        sta MB+3
.if !NEO
        stz MB_CMD            ; sur la carte : on attend l'hôte
.endif
wait:
        inc MB_BEAT
        lda MB_CMD
        cmp #1
        bne wait
        lda #2
        sta MB_CMD
        jsr launch
        lda #3
        sta MB_CMD
.if NEO
        jmp $FFFF             ; émulateur : fin du test (memory.dump)
.endif
        bra wait

launch:
        jmp (MB_ADDR)
