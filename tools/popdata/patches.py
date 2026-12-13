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
