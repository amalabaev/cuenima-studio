"""Seconde lecture facultative. Ne modifie aucune décision de la méthode principale."""
from __future__ import annotations

import math

import numpy as np

from . import analyser, _ced
from ._evenements import _BRUIT, _RIRES
from ._profils import abstention
from ._signal import HOP, _enveloppe, _hauteur, _zones, extraire, lire


def _arr(x):
    return round(float(x), 5) if x is not None else None


def _dt(a, b):
    if a and b:
        return _arr(12 * math.log2(b / a))


def _zone(m, a, b):
    return [_arr(m["debut_s"] + i / 100) for i in (a, b)]


def _bloc(t, a, b):
    # Le niveau est relatif au même signal dans les deux blocs. Une normalisation
    # indépendante des blocs éliminerait justement l'écart qu'on cherche à mesurer.
    x = t.onde[a * HOP:b * HOP]
    niveaux = _enveloppe(x)
    actives = t.actifs[a:b]
    v, hz, _ = _hauteur(x, actives)
    n = int(v.sum())
    voix = n / max(1, int(actives.sum()))
    f0 = np.median(hz[v]) if n >= 14 and voix >= .30 else None
    return dict(zone_s=_zone(t.mesures, a, b),
                actif_s=round(.01 * int(actives.sum()), 2),
                niveau_relatif_db=_arr(np.percentile(niveaux[actives], 75)),
                part_voisee=_arr(voix), f0_hz=_arr(f0))


def _fin(t):
    # Se limiter à la fin réellement entendue. Écarter les queues sans hauteur
    # exploitable et les intervalles sans phonation trop longs.
    k = max(0, len(t.actifs) - 85)
    v, hz, _ = _hauteur(t.onde[k * HOP:], t.actifs[k:])
    tps = np.flatnonzero(v)
    if len(tps) < 20 or tps[-1] < len(v) - 21 or np.diff(tps[-20:]).max() > 18:
        return None
    avant, fin = tps[-20:-8], tps[-8:]
    return _dt(np.median(hz[avant]), np.median(hz[fin]))


def _pause(t):
    eligibles = []
    cum = np.cumsum(t.actifs)
    for a, b in _zones(~t.actifs):
        if b - a < 8 or min(cum[a], cum[-1] - cum[a]) < max(23, .22 * cum[-1]):
            continue
        eligibles.append((b - a, int(a), int(b)))
    if eligibles:
        _, a, b = max(eligibles)
        return _zone(t.mesures, a, b)


def _rupture(t):
    a = np.flatnonzero(t.actifs)
    if len(a) < 60:
        return dict(etat="incertain", motifs=["Moins de 600 ms de son actif."])
    # Deux blocs disjoints, de part et d'autre de la réplique, ni texte ni
    # minutage fourni. Le centre et les longues pauses n'entrent pas dans le niveau.
    n = min(85, max(30, round(len(a) / 3)))
    debut = _bloc(t, int(a[0]), int(a[n - 1] + 1))
    fin = _bloc(t, int(a[-n]), int(a[-1] + 1))
    niveau = _arr(fin["niveau_relatif_db"] - debut["niveau_relatif_db"])
    hauteur = _dt(debut["f0_hz"], fin["f0_hz"])
    voix = _arr(fin["part_voisee"] - debut["part_voisee"])
    pente = _fin(t)
    if niveau >= 3.:
        etat = "hausse"
    elif niveau <= -3.:
        etat = "baisse"
    else:
        etat = "moderee"
    motifs = [f"Niveau de fin {niveau:+.1f} dB par rapport au début."]
    if hauteur is not None:
        motifs.append(f"Registre de fin {hauteur:+.1f} demi-tons.")
    else:
        motifs.append("Hauteur insuffisamment établie sur au moins un bloc.")
    if pente is not None and abs(pente) >= 2.:
        motifs.append(f"Dernière inflexion {pente:+.1f} demi-tons.")
    if abs(voix) > .30:
        motifs.append("Fort changement de la part voisée. Examiner le souffle et l’articulation.")
    return dict(etat=etat, debut=debut, fin=fin, niveau_db=niveau, hauteur_dt=hauteur,
                voisement=voix, derniere_inflexion_dt=pente, pause_s=_pause(t), motifs=motifs)


def _confirmer_souffle(r):
    v = r["indices"]["chuchotement"]
    z, m = r["modele"], r["mesures"]
    if not z:
        return abstention("Modèle non consulté ou inutilisable.")
    if v["etat"] == "present" and z["chuchotement"] < .001:
        return abstention("Phonation peu voisée sans appui du modèle de chuchotement.",
                          "Vérifier un bruit de fond, un effet ou plusieurs voix.")
    # Un bruit grave peut masquer la largeur spectrale attendue. N'accepter
    # la concordance que sur une parole soutenue et une indication forte.
    if (v["etat"] == "incertain" and z["chuchotement"] >= .45
            and z["chuchotement_moyen"] >= .12 and z["parole"] >= .4
            and m["part_voisee"] <= .24 and m["periodicite"] <= .56
            and m["largeur_spectrale"] >= .35 and m["noyaux"] >= 4 and m["actif_s"] >= .65
            and max(z["rire"], z["cri"], z["parasite"], z["musique"]) < .20):
        return dict(etat="present", score=None, zone_s=z["zone_chuchotement_s"],
                    motifs=["Souffle fortement repéré sur une parole peu périodique.",
                            "Vérifier la présence possible de bruit grave."])
    return dict(v)


def _bornes(t):
    net = _ced._session()
    n = len(t.actifs)
    for cote in ("debut", "fin"):
        valeurs = []
        for largeur in (86, 124, 154):
            if n < largeur + 8:
                continue
            a, b = (0, largeur) if cote == "debut" else (n - largeur, n)
            son = t.onde[a * HOP:b * HOP]
            crete = np.max(np.abs(son))
            if crete < .015 or np.count_nonzero(t.actifs[a:b]) < 21:
                continue
            entree = np.pad(son * (.54 / crete), (2560, 2560)).reshape(1, -1)
            y = net.run(["logits"], {"waveform": entree})[0][0]
            if y.shape != (527,) or not np.isfinite(y).all():
                raise ValueError("Sortie CED-Tiny invalide.")
            rire = float(max(y[_RIRES]))
            opposition = float(max(max(y[_BRUIT]), max(y[8:15])))
            if (rire >= .05 and y[16] >= .022 and y[137] < .6
                    and opposition < max(.05, .3 * rire)):
                valeurs.append((rire, _zone(t.mesures, a, b)))
        if valeurs:
            yield cote, len(valeurs), max(valeurs)


def _confirmer_rire(t, r):
    v = r["indices"]["rire"]
    z = r["modele"]
    if (not z or v["etat"] != "incertain" or z["parole"] < .4 or z["rire"] < .01
            or z["chuchotement"] >= .24 or z["musique"] >= .40):
        return dict(v)
    for cote, nb, (pic, zone) in _bornes(t):
        if (nb >= 2 and pic >= .15) or (nb >= 3 and z["rire"] >= .055):
            lieu = "au début" if cote == "debut" else "à la fin"
            return dict(etat="present", score=None, zone_s=zone, fenetres=nb,
                        motifs=[f"Indice de rire {lieu} sur {nb} fenêtres recouvrantes.",
                                "Vérifier une respiration ou une exclamation à l’écoute."])
    return dict(v)


def approfondir(audio, reference=None, *, evenements=True):
    """Comme analyser(), avec une clé lecture pour les constats locaux et la seconde lecture.

    Le relevé lecture.rupture compare les deux extrémités de la même prise.
    Les secondes décisions de rire et chuchotement restent distinctes des indices
    principaux. Elles sont exploratoires, sans probabilité associée.
    """
    x, sr = lire(audio)
    r = analyser((x, sr), reference, evenements=evenements)
    t = extraire((x, sr))
    m, z = r["mesures"], r["modele"]
    mauvais = (t.onde is None or m["saturation"] > .005 or m["dynamique_db"] < 1.6
               or m["largeur_spectrale"] < .19 or z.get("musique", 0.) >= .75)
    if mauvais:
        raison = "Prise trop brève, dégradée ou inadaptée à une comparaison."
        rupture = dict(etat="incertain", motifs=[raison])
        souffle, rire = abstention(raison), abstention(raison)
    else:
        rupture = _rupture(t)
        souffle = _confirmer_souffle(r)
        rire = _confirmer_rire(t, r)
    r["lecture"] = dict(methode="lecture-1", rupture=rupture,
                        chuchotement=souffle, rire=rire)
    return r
