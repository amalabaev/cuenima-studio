"""Mesure d’une piste déjà autorisée, sans analyser la consigne de jeu."""
from __future__ import annotations

from dataclasses import replace

from . import _memoire
from ._origine import lire


def _debut(t, rire):
    """Repérer un rire détaché que la parole masque sur les fenêtres longues."""
    from ..indices import _ced
    from ..indices._evenements import _resumer

    if len(t.actifs) < 120 or not _memoire.permet(30):
        return rire
    prefixe = replace(t, onde=t.onde[:12800], actifs=t.actifs[:80])
    info, z = _resumer(t.mesures, _ced.evaluer(prefixe))
    if not info:
        return rire
    r = info["rire"]
    concurrence = max(info["parasite"], info["cri"], float(max(z.valeurs[22:26])),
                      info["chuchotement"], info["musique"])
    # En désaccord franc avec les fenêtres longues, ne pas trancher.
    if (rire["etat"] != "absent" and r >= .10 and z.valeurs[16] >= .010 and info["parole"] <= .20
            and concurrence < max(.045, .30 * r)):
        return dict(etat="present", zone_s=info["zone_rire_s"])
    if r >= .025 and rire["etat"] == "absent":
        return dict(etat="incertain")
    return rire


def _gestes(t, actif):
    """Une passe CED commune aux critères de rire, de souffle et de parole."""
    if not actif or not _memoire.permet(76):
        return {}, {}, []
    try:
        from ..indices import _ced
        from ..indices._evenements import _chuchotement, _resumer, _rire
        zones = _ced.evaluer(t)
        d, z = _resumer(t.mesures, zones)
        if not d or d["musique"] >= .75:
            return {}, d, []
        rire = _debut(t, _rire(t, z, d))
        return dict(chuchotement=_chuchotement(t.mesures, d), rire=rire), d, zones
    except Exception:
        # Un changement de version du détecteur facultatif ne doit pas
        # interrompre le studio. Aucune décision sur un événement non mesuré.
        return {}, {}, []


def _fenetres(t, zones):
    fenetres = []
    for z in zones:
        x = z.valeurs
        fenetres.append(dict(
            a=z.debut, b=z.fin, groupe=z.ensemble,
            parole=float(x[0]), rire=float(max(x[16:22])),
            pleurs=float(max(x[22:26])),
            souffle=float(max(x[41], x[44], x[45])),
            halete=float(max(x[44], x[45])),
            concurrence=float(max(x[8:16].max(), x[22:26].max(), x[47:51].max())),
            noyaux=int(((t.pics >= z.debut) & (t.pics < z.fin)).sum())))
    return fenetres


def _fin(t):
    """Hauteur des 1,10 dernières secondes après retrait du silence de fin."""
    from ..indices._signal import _hauteur, _melodie
    n = len(t.actifs)
    if n <= 110:
        return t.mesures
    fin = t.actifs[n - 110:]
    if not fin.any():
        return {}
    v, hz, per = _hauteur(t.onde[(n - 110) * 160:], fin)
    return _melodie(v, hz, per, fin)


def mesurer(son, evenements):
    from ..indices._signal import extraire
    t = extraire(lire(son))
    if t.onde is None or t.alertes or t.mesures["actif_s"] < .3:
        return {}
    gestes, modele, zones = _gestes(t, evenements)
    ecoute={}
    if evenements and getattr(son,'moteur','')=='qwen':
        try:
            from ..perception import calculer
            ecoute=calculer(t,zones,son.role)
        except Exception:
            # Le contrôle de timbre et la sélection restent indépendants.
            pass
    return dict(m=t.mesures, fin=_fin(t), gestes=gestes, modele=modele, perception=ecoute,
                fenetres=_fenetres(t, zones))
