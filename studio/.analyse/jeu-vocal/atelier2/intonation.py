"""Repérer à l'oreille une inflexion dans une prise. Aucune identification."""
from __future__ import annotations
import math
import numpy as np
from prosodie.mesures_fr import DT, MAX_D, trace
from .extrait import VERROU, preparer_passage


def contours(y, sr):
    """L'énergie est relative au maximum de la prise. Pas de F0 extrapolée."""
    y = np.asarray(y, dtype=np.float32)
    if y.ndim == 2:
        y = y.mean(axis=1)
    if y.ndim != 1 or not np.isfinite(y).all():
        raise ValueError('Signal audio non valide.')
    taille = max(1, round(sr * DT))
    frames = max(1, math.ceil(len(y) / taille))
    x = np.pad(y, (0, frames * taille - len(y))).reshape((-1, taille))
    p = np.mean(x.astype(np.float64) ** 2, axis=1)
    niveau = np.clip(10 * np.log10(np.maximum(1e-9, p / max(1e-10, p.max()))), -35, 0)
    # Un signal trop bref, soufflé ou non périodique reste lisible par son niveau.
    hz = None
    hauteur = [None] * frames
    s = trace((y, sr)) if len(y) <= MAX_D * sr else None
    if s is not None and s['hz'] > 0:
        premier = round(s['offset'] / DT)
        garder = np.flatnonzero(s['mask'] & np.isfinite(s['semi']))
        garder = garder[garder + premier < frames]
        if len(garder) >= max(8, math.ceil(.18 * len(s['mask']))):
            milieu = float(np.median(s['semi'][garder]))
            hz = round(float(s['hz']) * 2 ** (milieu / 12), 1)
            for k in garder:
                hauteur[k + premier] = round(float(s['semi'][k]) - milieu, 2)
    return dict(pas=DT, offset=0, niveau=niveau.round(1).tolist(), hz=hz, hauteur=hauteur)


def decrire(sel, ligne, son, sr):
    a = ligne['start']
    duree = round(max(0., ligne['end'] - a), 5)
    gauche = max(0, round((a - ligne['dry_start']) * sr))
    fin = max(gauche, round((ligne['end'] - ligne['dry_start']) * sr))
    mesures = contours(son[gauche:fin], sr)

    def relatif(t):
        return round(min(duree, max(0., t - a)), 5)

    mots = []
    for mot, debut, fin in ligne.get('words') or []:
        if relatif(fin) > relatif(debut):
            mots.append([mot, relatif(debut), relatif(fin)])
    reperes = []
    for cle, type_repere in (('repere_jeu', 'bascule'), ('repere_appui', 'appui')):
        r = ligne.get(cle)
        if r and r.get('t') is not None:
            reperes.append(dict(type=type_repere, t=relatif(r['t']), mot=r.get('mot') or ''))
    nom = (sel.get('personnages') or {}).get(ligne['p']) or ligne['name']
    return dict(i=ligne['i'], texte=ligne['text'], nom=nom, duree=duree,
                mots=mots, reperes=reperes, **mesures)


def lire(doc):
    # Même version, mêmes prises et mêmes coupes que l'aperçu A/B.
    with VERROU:
        sel, _, _, tl, events = preparer_passage(doc)
        i = doc['i'] - 1
        return decrire(sel, tl['lines'][i], events[i]['audio'], tl['sr'])
