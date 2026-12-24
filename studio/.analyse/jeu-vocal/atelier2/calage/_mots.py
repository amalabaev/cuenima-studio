"""Les pics des lettres ne suffisent pas à retrouver les bords audibles des mots."""
from __future__ import annotations

import math
import numpy as np

from . import _plages, _dans


def _plages_vraies(mask):
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False]))
    return zip(edges[::2], edges[1::2])


def _fenetre(son, sr, t, sens):
    """Fenêtres de 10 ms à 5 ms d'intervalle, orientées vers le son isolé."""
    hop = round(sr * .005)
    point = round(t * sr)
    # Positions négatives dans le mot, positives vers l'extérieur du mot.
    grille = np.arange(-28, 89)
    centres = point + sens * grille * hop
    ok = (centres >= hop) & (centres+hop <= len(son))
    centres = centres[ok]
    if len(centres) < 36:
        return None
    x = son[centres[:, None] + np.arange(-hop, hop)]
    x = x - x.mean(axis=1, keepdims=True)
    rms = np.sqrt(np.mean(x*x, axis=1))
    if not np.isfinite(rms).all() or np.max(rms) < 1.e-5:
        return None
    hz = np.fft.rfftfreq(2*hop, 1./sr)
    p = np.abs(np.fft.rfft(x * np.hanning(2*hop)))**2
    total = p.sum(axis=1) + 1.e-14
    bas = p[:, hz < 1600].sum(axis=1) / total
    haut = p[:, hz >= 3200].sum(axis=1) / total
    pos = grille[ok]*hop/sr
    return pos, rms, bas, haut


def _chaine(positions, masque, minimum, pont, recul, avance):
    """Plage la plus proche de l'ancre. Une trame faible ne coupe pas une voyelle."""
    plages = []
    for i, j in _plages_vraies(masque):
        if plages and i - plages[-1][1] <= pont:
            plages[-1][1] = j
        else:
            plages.append([i, j])
    possibles = []
    for i, j in plages:
        a, b = float(positions[i]), float(positions[j-1])
        if b-a >= minimum and a <= avance and b >= -recul:
            possibles.append((max(a, -b, 0.), a, b))
    return min(possibles)[2] if possibles else None


def _borne(son, sr, t, sens, mot, *, interieur=False):
    """Limite acoustique proche de la lettre, ou abstention.

    Les sibilantes débutent souvent avant leur pic CTC, et restent audibles
    sous le seuil de niveau des voyelles. Une voyelle tenue a priorité sur la
    proximité temporelle. Si elle traverse le bord d'analyse, on s'abstient.
    """
    fenetre = _fenetre(son, sr, t, sens)
    if fenetre is None:
        return None
    pos, rms, bas, haut = fenetre
    avant = sens < 0
    ref = max(float(np.percentile(rms[np.abs(pos) <= .135], 92)), 1.e-4)
    mot = mot.casefold()
    sifflante = (mot.startswith(("s", "ç", "ce", "ci", "c'", "cè", "ch", "z", "j")) if avant
                 else mot.endswith(("se", "ce", "sse", "che", "ze", "ge")))
    if sifflante:
        bruit = (haut > .60) & (rms > ref * .012)
        bord = _chaine(pos, bruit, .020, 2, .055, .060)
        if bord is not None:
            if bord > .305:
                return None
            return t + sens * max(.025, bord+.006)

    if interieur and avant:
        return None  # Ne pas anticiper les M, P, B sur une inspiration.

    # Un noyau de voyelle au contact du CTC permet de garder une attaque
    # douce, la tenue d'une note et son relâchement.
    noyau = (bas > (.80 if interieur else .59)) & (haut < .28) & (rms > .042*ref)
    bord = _chaine(pos, noyau, .025, 3, .048, .035)
    if bord is not None and bord >= .305:
        return None
    if bord is not None and bord >= .020:
        # Le passage du son harmonique à l'air ou au silence est audible.
        # Une hésitation très courte ne suffit pas à clore le mot.
        longueur = .010 if interieur else .018 if avant else .024
        return t + sens * max(.042, bord + longueur)

    if interieur:
        return None
    # Attaque sèche ou consonne finale. On privilégie une rupture de niveau
    # proche de l'ancre à une durée fixe attribuée à tout le vocabulaire.
    for i, j in _plages_vraies(rms < .050*ref):
        if j-i >= 4 and pos[j-1] >= .035 and pos[i] <= .275:
            return t + sens * max(.035, float(pos[i])+.010)
    return None


def _a_retenir(q, p):
    # Bord automatique de aligner.words(). Préserver un repère manuel ou
    # déjà révisé. Seules les zones avec de l'activité hors pauses importent.
    if not any(_dans(p, q)):
        return False
    mots = q["words"]
    tol = .00011
    if p.zone == "avant":
        return abs(mots[0][1] - q["start"]) < tol
    if p.zone == "apres":
        return abs(mots[-1][2] - q["end"]) < tol
    return (abs(mots[p.gauche][2] - p.a - .070) < tol
            and abs(mots[p.droite][1] - p.b + .050) < tol)


def _effectif(son, sr, a, b, ref):
    """Un bord nouveau doit isoler autre chose que le bruit de fond."""
    if b-a < .165:
        return False
    n = max(1, round(sr*.010))
    x = son[round(a*sr):round(b*sr)]
    frames = x[:len(x)//n*n].reshape(-1, n)
    actives = np.mean(frames*frames, axis=1) > max(ref, .00008)**2
    return int(np.sum(actives)) >= 8


def ajuster(q, y, sr):
    """Analyse les bords CTC incertains, sans modifier le son ni les lettres."""
    try:
        if q.get("cer", 0.) > .40 or not 8000 <= sr <= 192000:
            return q
        plages = [p for p in _plages(q) if _a_retenir(q, p)]
        if not plages:
            return q
        x = np.asarray(y)
        if (x.ndim != 1 or x.dtype.kind != "f" or len(x)/sr < q["end"] - .001
                or q["start"] < 0 or not math.isfinite(sr)):
            return q
        mots = [list(w) for w in q["words"]]
        seuil = float(q.get("threshold") or .00008)
        for p in plages:
            if p.gauche is not None:
                g = mots[p.gauche]
                t = _borne(x, sr, p.a, 1, g[0], interieur=p.zone == "entre")
                if t is not None and p.zone == "apres":
                    for a, b in q.get("pauses", ()):
                        if p.a + .020 <= a < t:
                            t = a
                    if (g[1]+.055 <= t < g[2]-.160 and _effectif(x, sr, t+.02, p.b, seuil)):
                        g[2] = round(t, 4)
                elif t is not None and g[2]+.040 <= t <= p.b-.345:
                    # Ne prolonger le mot que si le son ne traverse aucune pause.
                    if not any(a < t and b > g[2] for a, b in q.get("pauses", ())):
                        g[2] = round(t, 4)
            if p.droite is not None:
                d = mots[p.droite]
                t = _borne(x, sr, p.b, -1, d[0], interieur=p.zone == "entre")
                if t is not None and p.zone == "avant":
                    for a, b in q.get("pauses", ()):
                        if t < b <= p.b - .020:
                            t = b
                    if (d[1]+.160 < t <= d[2]-.055 and _effectif(x, sr, p.a, t-.02, seuil)):
                        d[1] = round(t, 4)
                elif t is not None and p.a+.345 <= t <= d[1]-.040:
                    if not any(a < d[1] and b > t for a, b in q.get("pauses", ())):
                        d[1] = round(t, 4)
        if mots == q["words"] or any(g[2] > d[1] + 1.e-6 for g, d in zip(mots, mots[1:])):
            return q
        return dict(q, words=mots)
    except (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError):
        return q
