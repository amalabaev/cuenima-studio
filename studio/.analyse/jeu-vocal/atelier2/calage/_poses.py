"""Mouvements non lexicaux sur les seules images de son sans mot."""
from __future__ import annotations

import math
import numpy as np

from . import intervalles


def _groupes(mask):
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False]))
    return zip(edges[::2], edges[1::2])


def _rebonds(niveau, fps):
    """Deux appuis brefs séparés par un creux net dans l'espace entre mots."""
    dernier = None
    for i, j in _groupes(niveau >= .037):
        # À 12 images/s, deux attaques voisines peuvent fusionner en quatre
        # images. La deuxième impulsion doit encore être séparée par un creux.
        if j-i > max(4., .235*fps):
            dernier = None
            continue
        pic = i + int(np.argmax(niveau[i:j]))
        if dernier is not None and .070*fps <= pic-dernier <= .36*fps:
            creux = np.min(niveau[dernier:pic+1])
            borne = min(niveau[dernier], niveau[pic])
            if creux < min(.027, .45*borne):
                return True
        dernier = pic
    return False


def _dessiner(niveau, fps):
    """Limiter les changements de dessin en conservant les appuis du signal.

    Les trois poses sont le souffle, une ouverture moyenne et une ouverture
    franche. Leur durée minimale évite une alternance d'une image à la fois.
    """
    poses = np.asarray(tuple("hea"))
    largeur = max(2, math.ceil(.054 * fps))
    n = len(niveau)
    cible = .10 + .85 * np.minimum(1., niveau/.092)**.77
    hauteur = np.array([.22, .56, .90])
    perte = (cible[None, :] - hauteur[:, None])**2
    cumul = np.c_[np.zeros(3), np.cumsum(perte, axis=1)]
    # Préférer le dessin actuel à un aller-retour de faible amplitude.
    cout = np.full((3, n+1), np.inf)
    cout[:, 0] = 0.
    avant = np.zeros((3, n+1), dtype=np.int8)
    debut = np.zeros((3, n+1), dtype=np.int32)
    saut = .010 * (fps/24.) * np.arange(3)
    etats = np.arange(3)
    changements = saut[np.abs(etats[:, None] - etats[None, :])]
    meilleur, origine, pose = np.full(3, np.inf), np.zeros(3, np.int32), np.zeros(3, np.int8)
    for j in range(largeur, n+1):
        # Commencer une nouvelle pose maintenant, ou conserver l'appui
        # précédent. Temps et mémoire linéaires dans la longueur du geste.
        i = j - largeur
        scores = cout[:, i, None] + changements
        indices = np.argmin(scores, axis=0)
        candidats = scores[indices, etats] - cumul[:, i]
        garder = candidats < meilleur
        meilleur[garder] = candidats[garder]
        origine[garder] = i
        pose[garder] = indices[garder]
        cout[:, j] = meilleur + cumul[:, j]
        debut[:, j] = origine
        avant[:, j] = pose
    k, j = int(np.argmin(cout[:, n])), n
    dessin = np.empty(n, dtype="<U1")
    while j > 0:
        i = debut[k, j]
        dessin[i:j] = poses[k]
        k, j = avant[k, j], i
    return dessin


def animer(ph, line, clock, normalized, paused, fps):
    """Adapter un tableau de poses d'après le niveau normalisé par prise.

    Le solveur reste prioritaire dans les mots, les pauses, les fermetures et
    les prises sans lettres réelles. Utiliser après _realize et avant _closures.
    """
    if not (getattr(line, "method", None) in ("ctc", "appuis_cpu") and 1 <= fps <= 240):
        return ph
    q = dict(start=line.start, end=line.end, pauses=line.pauses,
             marks=line.marks, words=line.words)
    zones = intervalles(q)
    if not zones:
        return ph
    niveau = np.asarray(normalized)
    x = np.asarray(clock)
    repos = np.asarray(paused, dtype=bool)
    if (niveau.ndim != 1 or niveau.shape != x.shape or niveau.shape != repos.shape
            or niveau.shape != np.shape(ph) or not np.isfinite(niveau).all()):
        return ph
    resultat = np.asarray(ph).copy()
    if resultat.dtype.kind != "U":
        return ph
    reserve = repos | (resultat == "b") | (resultat == "x")
    demi = .5/fps - 1.e-7
    for position, a, b in zones:
        # Une voyelle tenue arrive parfois au bord de la prise. Sans séparation
        # acoustique dans les mots, ne jamais la réinterpréter comme un rire.
        if (position == "avant" and line.words[0][1] <= line.start + .001 or
                position == "apres" and line.words[-1][2] >= line.end - .001):
            continue
        choix = (a + demi <= x) & (x <= b - demi) & ~reserve
        if position == "entre":
            # Dans une hésitation, les postures déjà articulées permettent de
            # lire une voyelle tenue. Ne modifier que le souffle générique.
            choix &= resultat == "h"
        for i, j in _groupes(choix):
            if j-i < max(3, math.ceil(.10 * fps)):
                continue
            valeurs = np.maximum(0., niveau[i:j])
            if np.max(valeurs) < .034:
                continue
            if position == "entre":
                # Ne pas redessiner une interjection tenue ni sa simple descente.
                if not _rebonds(valeurs, fps):
                    continue
            # Un dessin remplacé peut laisser une seule image d'une
            # articulation voisine. Réduire le geste, jamais la syllabe.
            while j-i >= max(3, math.ceil(.10 * fps)):
                bloc = _dessiner(np.maximum(0., niveau[i:j]), fps)
                gauche = (i > 0 and resultat[i-1] == resultat[i] != bloc[0]
                          and (i == 1 or resultat[i-2] != resultat[i-1]))
                droite = (j < len(x) and resultat[j] == resultat[j-1] != bloc[-1]
                          and (j+1 == len(x) or resultat[j+1] != resultat[j]))
                if not gauche and not droite:
                    resultat[i:j] = bloc
                    break
                i += int(gauche)
                j -= int(droite)
    return ph if np.array_equal(ph, resultat) else resultat
