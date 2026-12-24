"""Rire ponctuel et chuchotement dominant. Aucun texte d'accompagnement."""
from __future__ import annotations

import numpy as np

from . import _ced
from ._profils import abstention, indice

_BRUIT = [26, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50]
_RIRES = [16, 18, 19, 20, 21]


def _fenetre(m, zone):
    return [round(m["debut_s"] + i * .01, 3) for i in (zone.debut, zone.fin)]


def _borne(x):
    return min(1., max(0., float(x)))


def _chuchotement(m, detail):
    if m["actif_s"] < .37 or m["noyaux"] < 2:
        return abstention("Trop peu d’articulations pour trancher le chuchotement.")
    v, g, h = m["part_voisee"], m["grave_db"], m["periodicite"]
    motif = f"{100 * v:.0f} % du signal actif voisé."
    concordance = (.55 * _borne((.50 - v) / .36)
                    + .20 * _borne((3. - g) / 14.)
                    + .25 * _borne((.70 - h) / .28))
    if not detail:
        if v >= .55 and h >= .7:
            return indice("absent", .10 * concordance, motif, "Vibration soutenue.")
        return abstention(motif, "Modèle d’événements indisponible.")
    pic = detail["chuchotement"]
    moyen = detail["chuchotement_moyen"]
    parole = detail["parole"]
    continu = (v <= .17 and h <= .53 and g <= 3.5 and m["largeur_spectrale"] >= .46
               and parole >= .40 and m["actif_s"] >= .65 and m["noyaux"] >= 4)
    # Les scores de réseau dépendent du domaine. Une parole articulée, riche
    # en souffle et presque sans vibration peut être probante à elle seule
    # dès lors que la présence de parole est établie indépendamment.
    preuve = max(.62 if continu else 0.,
                 .50 * _borne(pic / .35) + .50 * _borne(moyen / .20))
    score = .52 * concordance + .48 * preuve
    if detail["rire"] > .20 or detail["parasite"] > .42:
        return abstention(motif, "Rire, souffle ou autre bruit vocal en concurrence.")
    if parole < .18 and pic < .04:
        return abstention(motif, "Parole ou souffle articulé mal établi.")
    if v >= .46 and pic < .12 and h >= .58:
        return indice("absent", score, motif, "Phonation majoritairement périodique.")
    confirme = (v <= .30 and h <= .59 and m["largeur_spectrale"] >= .42
                and pic >= .14 and moyen >= .04 and m["actif_s"] >= .48)
    if continu or confirme:
        raison = ("Peu de vibration sur une parole articulée."
                  if continu else "Voisement faible et souffle reconnu.")
        zone = detail["zone_chuchotement_s"] if pic >= .10 else [
            m["debut_s"], round(m["debut_s"] + m["duree_s"], 3)]
        return indice("present", score, motif, raison, zone_s=zone)
    if v >= .30 and h >= .57 and g >= -5. and pic < .03 and parole > .50:
        return indice("absent", score, motif, "Pas de souffle articulé dominant.")
    return indice("incertain", score, motif, "Indices mixtes ou trop faibles.")


def _salves(t, zone):
    selection = (t.pics >= zone.debut) & (t.pics < zone.fin) & (t.saillances >= 6.)
    d = np.diff(t.pics[selection])
    # Une diction cadencée peut imiter les pulsations. Ne jamais déclencher
    # sur cette mesure seule, même avec plusieurs motifs réguliers.
    for n in (3, 2):
        for i in range(len(d) - n + 1):
            part = d[i:i + n]
            if (10 <= part.min() and part.max() <= 33 and
                    np.std(part) / np.mean(part) <= (.27 if n == 3 else .19)):
                return True
    return False


def _rire(t, zone, detail):
    if t.mesures["actif_s"] < .25:
        return abstention("Rire trop bref pour une décision.")
    if zone is None:
        return abstention("Modèle d’événements indisponible.")
    pic = detail["rire"]
    general = float(zone.valeurs[16])
    concurrence = max(float(max(zone.valeurs[_BRUIT])), float(max(zone.valeurs[8:15])))
    pulsations = _salves(t, zone)
    score = (.60 * _borne(pic / .125) + .25 * _borne(general / .055)
             + .15 * pulsations * _borne(pic / .05))
    opposition = concurrence >= max(.045, .30 * pic)
    solide = pic >= .25 and general >= .022
    concordant = (pic >= .10 and general >= .01 and
                   (pulsations or detail["rire_ensemble"] >= .09))
    # Les voyelles soutenues très régulières d'une lecture peuvent ressembler
    # à un gloussement pour le modèle. Se méfier des interjections isolées.
    tres_voise = t.mesures["part_voisee"] >= .80 and t.mesures["periodicite"] >= .83
    motif = "Pulsations répétées." if pulsations else "Pas de salve nette."
    if (solide or (concordant and not tres_voise)) and not opposition:
        return indice("present", score, motif, "Rire repéré dans une fenêtre.",
                      zone_s=detail["zone_rire_s"])
    if pic < .005 and max(detail["parole"], detail["chuchotement"], detail["parasite"]) >= .34:
        return indice("absent", score, "Aucun rire nettement repéré.")
    if pic < .005:
        return abstention("Nature du son incertaine.")
    suite = ("Confusion possible avec un cri, une toux ou un souffle." if opposition else
             "Indice de rire à vérifier à l’écoute.")
    zone = {"zone_s": detail["zone_rire_s"]} if pic >= .025 else {}
    return indice("incertain", score, motif, suite, **zone)


def _resumer(m, zones):
    if not zones:
        return {}, None
    y = np.vstack([zone.valeurs for zone in zones])
    large = np.asarray([zone.ensemble for zone in zones])
    rires = np.max(y[:, _RIRES], axis=1)
    i = int(np.argmax(rires))
    j = int(np.argmax(y[:, 15]))
    detail = dict(
        nom="CED-Tiny", fenetres=len(y),
        parole=float(y[:, 0].max()),
        chuchotement=float(y[j, 15]),
        chuchotement_moyen=float(np.mean(y[large, 15])) if large.any() else 0.,
        rire=float(rires[i]), rire_ensemble=float(np.max(rires[large])) if large.any() else 0.,
        parasite=float(y[:, _BRUIT].max()),
        cri=float(y[:, 8:15].max()),
        musique=float(y[:, 137].max()),
        zone_chuchotement_s=_fenetre(m, zones[j]),
        zone_rire_s=_fenetre(m, zones[i]))
    return ({k: round(v, 6) if isinstance(v, float) else v for k, v in detail.items()},
            zones[i])


def evenements(t, actif=True):
    m = t.mesures
    detail, zone = {}, None
    erreur = None
    if actif:
        try:
            detail, zone = _resumer(m, _ced.evaluer(t))
        except ImportError:
            erreur = "ONNX Runtime indisponible, mesures acoustiques seules."
        except (OSError, ValueError, RuntimeError):
            erreur = "CED-Tiny indisponible, vérifier le modèle et ONNX Runtime."
    if detail.get("musique", 0.) >= .75:
        c = abstention("Musique possible. Préférer une voix isolée.")
        r = abstention("Musique possible. Préférer une voix isolée.")
    else:
        c = _chuchotement(m, detail)
        r = _rire(t, zone, detail)
    return dict(chuchotement=c, rire=r), detail, erreur
