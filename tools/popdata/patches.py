"""Corrections binaires des modules d'origine traduits, pour brancher la HAL Neo6502.

Chaque correction est vérifiée : on n'écrit que si l'octet d'origine est celui attendu.
"""

JMP = 0x4C


def redirect_jump(module, entry, target):
    """Remplace la cible du « jmp » de la table de sauts à l'étiquette ENTRY par TARGET.

    Renvoie les données modifiées (bytes) ; le module (asmbin.Module) n'est pas modifié.
    """
    addr = module.addr(entry)
    old = module.bytes_at(addr, 3)
    if old[0] != JMP:
        raise ValueError(f"{module.name}.{entry} (${addr:04X}) n'est pas un jmp : {old.hex()}")
    data = bytearray(module.data)
    off = addr - module.start
    data[off + 1] = target & 0xFF
    data[off + 2] = target >> 8
    return bytes(data)


def patch_grafix_hires(grafix, data, hal_dimchar, hal_nohires):
    """GRAFIX : le module HIRES n'est pas chargé, et MOVER occupe ses adresses. « dimchar »
    saute vers la HAL ; tout autre appel à HIRES (« jsr u_... » en $EExx) vers une erreur.

    DATA : octets du module, déjà corrigés ; renvoie les nouveaux."""
    targets = {a for n, a in grafix.symbols.items() if n.startswith("u_") and 0xEE00 <= a < 0xEE30}
    if not targets:
        raise ValueError("GRAFIX : aucun appel à HIRES trouvé")
    out = bytearray(data)
    found = set()
    for i in range(len(out) - 2):
        addr = out[i + 1] | out[i + 2] << 8
        if out[i] in (0x20, JMP) and addr in targets:
            out[i + 1:i + 3] = hal_nohires & 0xFF, hal_nohires >> 8
            found.add(addr)
    if grafix.symbols["u_getwidth"] not in found:     # certaines entrées ne sont pas appelées
        raise ValueError("GRAFIX : appel à u_getwidth introuvable")
    entry = grafix.addr("dimchar") - grafix.start
    if out[entry] != JMP:
        raise ValueError("GRAFIX.dimchar n'est pas un jmp")
    out[entry + 1:entry + 3] = hal_dimchar & 0xFF, hal_dimchar >> 8
    return bytes(out)


def patch_grafix_drawall(grafix, hal_drawall):
    """GRAFIX : « drawall » ($403) saute vers la HAL au lieu de DRAWALL (HIRES Apple)."""
    return redirect_jump(grafix, "drawall", hal_drawall)


def patch_topctrl_restart(topctrl, target):
    """TOPCTRL : « RESTART » (rechargement du niveau depuis la disquette) saute vers TARGET.

    RESTART commence par « sta ALTZPon » (8D 09 C0), remplacé par « jmp TARGET ».
    """
    addr = topctrl.addr("RESTART")
    old = topctrl.bytes_at(addr, 3)
    if old != bytes([0x8D, 0x09, 0xC0]):
        raise ValueError(f"TOPCTRL.RESTART (${addr:04X}) inattendu : {old.hex()}")
    data = bytearray(topctrl.data)
    off = addr - topctrl.start
    data[off:off + 3] = bytes([JMP, target & 0xFF, target >> 8])
    return bytes(data)
