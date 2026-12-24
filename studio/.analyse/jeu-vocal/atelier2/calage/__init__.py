"""Calage prudent des passages où les sons se poursuivent hors des mots.

Aucune modification du WAV, du texte ou des repères de lettres CTC.
Les intervalles sont temporels. Seule une écoute peut identifier le son.
"""
from __future__ import annotations

import math
from typing import NamedTuple

__all__ = ("intervalles", "ajuster", "animer")


class _Plage(NamedTuple):
    zone: str
    gauche: int | None       # index du dernier mot à gauche
    droite: int | None       # index du premier mot à droite
    a: float                 # bord acoustique ou dernière lettre à gauche
    b: float                 # bord acoustique ou première lettre à droite


def _plages(q):
    """Un grand intervalle entre deux mots, jamais entre deux lettres d'un mot."""
    mots, lettres = q.get("words"), q.get("marks")
    if not mots or not lettres:
        return []
    debut, fin = float(q["start"]), float(q["end"])
    if not (math.isfinite(debut) and math.isfinite(fin) and fin > debut):
        return []
    groupes = []
    buf = []
    dernier = -math.inf
    for signe, t in lettres:
        t = float(t)
        if t < dernier or not math.isfinite(t):
            return []
        dernier = t
        if signe == "|":
            if buf:
                groupes.append(buf)
                buf = []
        else:
            buf.append((signe, t))
    if buf:
        groupes.append(buf)
    if len(groupes) != len(mots):
        return []
    if len(mots) == 1 and sum(c.isalpha() for c, _ in groupes[0]) < 4:
        return []  # « Oh… », « Mmh », « Oui » peuvent occuper toute la prise.
    dernier = debut
    for (mot, a, b), g in zip(mots, groupes):
        if not (isinstance(mot, str) and mot == "".join(c for c, _ in g)
                and any(c.isalpha() for c in mot)
                and dernier - .001 <= a < b <= fin + .001):
            return []
        dernier = b
    out = []
    if groupes[0][0][1] - debut >= .340:
        out.append(_Plage("avant", None, 0, debut, groupes[0][0][1]))
    for i, (g, h) in enumerate(zip(groupes, groupes[1:])):
        a, b = g[-1][1], h[0][1]
        if b - a >= .64:
            out.append(_Plage("entre", i, i+1, a, b))
    if fin - groupes[-1][-1][1] >= .360:
        out.append(_Plage("apres", len(mots)-1, None, groupes[-1][-1][1], fin))
    return [x for x in out if debut <= x.a < x.b <= fin]


def _sons(a, b, pauses):
    """Ôter les silences, y compris si leurs intervalles se chevauchent."""
    for lo, hi in sorted(pauses):
        if hi <= a or lo >= b or hi <= lo:
            continue
        if a < lo:
            yield a, lo
        a = hi
    if a < b:
        yield a, b


def _dans(plage, q):
    mots = q["words"]
    a, b = plage.a, plage.b
    if plage.gauche is not None:
        # La fin d'une voyelle peut dépasser sa dernière lettre. Une marge
        # plus large est prévue si aucun calage acoustique n'a encore été fait.
        fin = mots[plage.gauche][2]
        if fin >= q["end"] - .001:
            a += .160
        else:
            a = max(a + (.175 if plage.zone == "entre" else .035), fin)
    if plage.droite is not None:
        debut = mots[plage.droite][1]
        if debut <= q["start"] + .001:
            b -= .150
        else:
            b = min(b - (.120 if plage.zone == "entre" else .030), debut)
    if b <= a:
        return
    morceaux = [(lo, hi) for lo, hi in _sons(a, b, q.get("pauses") or []) if hi-lo >= .098]
    if sum(hi-lo for lo, hi in morceaux) >= (.25 if plage.zone == "entre" else .17):
        for lo, hi in morceaux:
            yield plage.zone, round(lo, 6), round(hi, 6)


def intervalles(q):
    """Retourne [(zone, début, fin), ...] en secondes, silences explicites exclus.

    Sur le résultat brut du CTC, les marges sont prudentes et approximatives.
    Sur le résultat de ajuster(), les bords tiennent compte du signal. Les
    zones « avant », « entre » et « apres » peuvent contenir une respiration,
    un rire, une syllabe prolongée ou même des mots supplémentaires. Ne pas
    en déduire qu'une alerte de diction doit être levée.
    """
    try:
        return [e for p in _plages(q) for e in _dans(p, q)]
    except (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError):
        return []


def ajuster(q, y, sr):
    """Renvoie les repères révisés. Le dictionnaire d'origine reste intact."""
    from ._mots import ajuster as calcul
    return calcul(q, y, sr)


def animer(ph, line, clock, normalized, paused, fps):
    """Ajuste les poses du solveur en dehors des mots, avant le calcul des ouvertures."""
    from ._poses import animer as calcul
    return calcul(ph, line, clock, normalized, paused, fps)
