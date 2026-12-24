"""Suggestion de coût facultative, sans changer les prises ni le classement."""
from __future__ import annotations

import math

from ._decisions import DISCRET, RIRES
from ._origine import option_possible

PENALITE = 2.5


def intention(ligne, option):
    direction = ligne.get("direction", {})
    ton = direction.get("ton") if isinstance(direction, dict) else None
    return str(ton or option.get("ton") or "").strip().casefold()


def _nombre(x):
    return type(x) in (int, float) and math.isfinite(x)


def suggestion(ctrl, ligne, classement):
    if (not isinstance(ligne, dict) or not isinstance(classement, (list, tuple))
            or any(ligne.get(k) for k in ("choix", "force", "archive", "continuite"))
            or not 2 <= len(classement) <= 32 or not ctrl.scene
            or not ctrl.timbre or not ctrl.evenements):
        return {}
    if any(not option_possible(ligne, u) or u.get("continuite") or u.get("contraste")
           or not _nombre(u.get("cer")) or not 0 <= u["cer"] <= 1
           or not _nombre(u.get("cout")) for u in classement):
        return {}
    if len({u["name"] for u in classement}) != len(classement):
        return {}
    ref, hz = ctrl.voix[ligne["p"]]
    avant = min(classement, key=lambda u: u["cout"])
    ton = intention(ligne, avant)
    # Vérification rapide sur les valeurs du classement. Elles ne constituent
    # jamais la preuve acoustique qui déclenche la suggestion.
    if (not ton or ton in DISCRET | RIRES or avant["ref"] != ref
            or not _nombre(avant.get("pitch")) or avant["pitch"] < hz * 1.65):
        return {}
    recours = [u for u in classement if u is not avant and u["modele"] == avant["modele"]
               and u["ref"] == ref and intention(ligne, u) == ton
               and u["cout"] < avant["cout"] + PENALITE
               and u["cer"] <= min(.08, avant["cer"]) and u.get("revoir") == []
               and u.get("parasite", {}).get("niveau", 0) == 0]
    if not recours or not ctrl._courante(ligne, avant) or not ctrl.evaluer(ligne, avant)["garde"]:
        return {}
    for autre in recours:
        if not ctrl._courante(ligne, autre):
            continue
        v = ctrl.evaluer(ligne, autre)
        if v["etat"] == "coherent" and v["rire"] == "absent" and not v["alertes"]:
            return {avant["name"]: PENALITE}
    return {}
