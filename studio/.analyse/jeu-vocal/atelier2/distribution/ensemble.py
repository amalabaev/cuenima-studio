"""Deuxième montage facultatif, limité aux gains de continuité acoustique."""
from __future__ import annotations

from collections import defaultdict
import math
import statistics as st


def _gain(l, r):
    a = l.actuelle
    if r is a:
        return 0.
    if (l.bloquee or l.archive or l.dependante or l.source.get("modele_jeu")
            or not a.fiable or not r.fiable or r.alertes or r.avertissements
            or r.ref != a.ref or not r.ref or r.partie != a.partie
            or a.pairs is None or r.pairs is None or a.portrait is None or r.portrait is None
            or r.cer > a.cer or r.cout > a.cout + 4 or abs(math.log(r.duree / a.duree)) > .25):
        return None
    # Ne pas rapprocher artificiellement un cri, un rire ou une voix fragile
    # d'un portrait parlé, ni déplacer la tessiture du rôle.
    if (l.ton in ("appel", "surprise", "sourire", "fragile", "agacement") and not a.timbre
            or abs(12 * math.log2(r.hz / a.hz)) > 3.5 and not a.registre):
        return None
    dp, da = r.pairs - a.pairs, r.portrait - a.portrait
    if dp < .035 or da < .025 or dp + da < .14:
        return None
    return .60 * dp + .40 * da - .012 * max(0., r.cout - a.cout) - .05


def _raccord(a, b):
    if (not a.fiable or not b.fiable or not a.ref or a.ref != b.ref
            or a.code is None or b.code is None or a.code.shape != b.code.shape):
        return 0.
    return float(a.code @ b.code)


def _chemin(blocs):
    # Programmation dynamique exacte sur les états admissibles de chaque rôle.
    # Les deux moitiés d'une prise liée forment un seul état.
    precedent = [(0., ())]
    for bloc in blocs:
        courant = []
        for etat in bloc.etats:
            gains = [_gain(l, r) for l, r in zip(bloc.lignes, etat)]
            if None in gains:
                continue
            montant = sum(gains) + .25 * sum(_raccord(a, b) for a, b in zip(etat, etat[1:]))
            meilleur, chemin = max(
                ((score + (.25 * _raccord(p[-1], etat[0]) if p else 0.), p) for score, p in precedent),
                key=lambda x: x[0])
            courant.append((meilleur + montant, chemin + etat))
        precedent = courant
    return max(precedent, key=lambda x: x[0])[1]


def _coherence(prises):
    ecarts = [_raccord(a, b) for i, a in enumerate(prises) for b in prises[i+1:]
              if (a.fiable and b.fiable and a.ref == b.ref and a.ref and a.code is not None
                  and b.code is not None and a.code.shape == b.code.shape)]
    return st.mean(ecarts) if ecarts else 0.


def proposer(blocs):
    roles = defaultdict(list)
    for bloc in blocs:
        roles[bloc.lignes[0].role].append(bloc)
    choix = {}
    for chaine in roles.values():
        lignes = [l for b in chaine for l in b.lignes]
        initial = [l.actuelle for l in lignes]
        final = _chemin(chaine)
        corriges = [(l, r) for l, r in zip(lignes, final) if l.actuelle is not r]
        if not corriges:
            continue
        # Contrôle du chemin complet, y compris les répliques éloignées.
        if (_coherence(final) <= _coherence(initial) + .002
                or st.mean(r.cout - l.actuelle.cout for l, r in corriges) > 2.5):
            continue
        choix.update({l.i: r.nom for l, r in corriges})
    if not choix:
        return None
    return dict(choix=choix, raisons=[
        "Les timbres se rapprochent du portrait et des autres répliques du même rôle.",
        "La transcription reste au moins aussi proche du texte sur chaque prise proposée.",
    ])
