"""Catalogue déjà ouvert par le studio ou repères de base pour un test autonome."""
from __future__ import annotations

import sys

from ._origine import ROLES

# Ne pas importer distribution ici. Cela lancerait le démarrage du studio lors
# d'une simple vérification. Le test d'intégration compare les deux tables.
_BASE = {
    "jour": ("portraits/essai_I_v1", 210.),
    "rire": ("portraits/essai_I_v4", 264.),
    "nuit": ("portraits/essai_I_d6", 168.),
    "proche": ("portraits/essai_L_d1", 109.),
    "malin": ("portraits/essai_M_d4", 109.),
    "rond": ("portraits/essai_L_v6", 115.),
    "malice": ("age/mamie_07_v", 231.),
    "douceur": ("portraits/essai_M_d1", 204.),
    "projection": ("age/mamie_14_d", 254.),
    "braise": ("age/mamie_08_d", 189.),
}
_DEFAUT = {"I": "jour", "L": "proche", "M": "malice"}


def distribution(plan):
    """Ne jamais emprunter de référence à une option ou à un fichier importé."""
    if not isinstance(plan, dict):
        return {}
    choix = plan.get("casting", {})
    if not isinstance(choix, dict) or set(choix).difference(ROLES):
        return {}
    studio = sys.modules.get("distribution")
    try:
        voix = {}
        for role in ROLES:
            if studio is None:
                nom, hz = _BASE[choix.get(role, _DEFAUT[role])]
            else:
                code = choix.get(role, studio.DEFAUT[role])
                _, nom, _, hz = studio.CATALOGUE[code]
            if not isinstance(nom, str) or not 65 <= float(hz) <= 425:
                return {}
            voix[role] = (nom, float(hz))
        return voix
    except (KeyError, AttributeError, ValueError, TypeError, OverflowError):
        return {}
