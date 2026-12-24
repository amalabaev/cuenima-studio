"""Deux écoutes complémentaires parmi les prises utilisables d'une réplique."""
from __future__ import annotations

from itertools import combinations
import math

from .contraintes import changements, remplacements
from .mesures import nombre


def _axes(a, b):
    """Écarts perceptibles à vérifier par l'écoute, mesurés sur les sons secs."""
    ds = b.duree - a.duree
    if min(a.duree, b.duree) > 0:
        delta = abs(math.log(b.duree / a.duree)) / .19
        yield delta * min(1., abs(ds) / .075), f"{round(1000 * abs(ds))} ms de " + ("plus" if ds > 0 else "moins")
    if min(a.duree, b.duree) > .45:
        for cle, echelle, plus, moins in (
                ("pause_max_ms", 205, "Pause intérieure plus longue", "Pause intérieure plus courte"),
                ("contraste_accents_db", 5., "Accents plus marqués", "Accents plus discrets")):
            x, y = nombre(a.z.get(cle)), nombre(b.z.get(cle))
            if x is not None and y is not None:
                texte = plus if y > x else moins
                if cle == "pause_max_ms":
                    texte += f" de {round(abs(y - x))} ms"
                yield abs(y - x) / echelle, texte
    if (min(a.hz, b.hz) >= 50 and max(a.hz, b.hz) <= 500
            and min(nombre(x.z.get("part_voisee"), 1.) for x in (a, b)) >= .28):
        ecart = 12 * math.log2(b.hz / a.hz)
        registre = "Registre plus aigu" if ecart > 0 else "Registre plus grave"
        quantite = f"{abs(ecart):.1f}".replace(".", ",")
        yield abs(ecart) / 2.8, f"{registre} de {quantite} demi-ton" + ("s" if abs(ecart) >= 1.95 else "")
        if min(a.duree, b.duree) >= .35 and a.fin is not None and b.fin is not None:
            if b.fin > a.fin:
                libelle = "Finale plus montante" if b.fin > .6 else "Finale moins descendante"
            else:
                libelle = "Finale plus descendante" if b.fin < -.6 else "Finale moins montante"
            yield abs(b.fin - a.fin) / 4., libelle
        x, y = (nombre(r.z.get("ambitus_demi_tons")) for r in (a, b))
        if min(a.duree, b.duree) > .45 and x is not None and y is not None:
            yield abs(y - x) / 4., "Mélodie plus ample" if y > x else "Mélodie plus resserrée"


def distance(a, b):
    # Saturer plutôt que récompenser sans limite un écart de jeu extrême.
    axes = sorted((min(1.6, v) for v, _ in _axes(a, b)), reverse=True)
    return sum(v * w for v, w in zip(axes, (.62, .25, .13)))


def raison(a, b, deja=()):
    if a.diction and not b.diction and b.cer < a.cer:
        return "Transcription plus proche du texte"
    gain = (b.pairs is not None and a.pairs is not None and b.pairs > a.pairs + .095
            and b.portrait is not None and a.portrait is not None and b.portrait > a.portrait)
    if a.timbre and not b.timbre and gain and not deja:
        return "Timbre plus proche de celui du rôle"
    if a.registre and not b.registre and b.fiable:
        return "Registre plus proche des autres répliques"
    if gain and not deja:
        return "Timbre plus proche des autres répliques"
    axes = sorted(_axes(a, b), key=lambda x: x[0], reverse=True)
    ecart, texte = next(((v, t) for v, t in axes if v >= .40 and t not in deja),
                         axes[0] if axes else (0., ""))
    return texte if ecart >= .28 else "Lecture proche de la prise actuelle"


def _retenir(a, candidats, prioritaire):
    if not candidats:
        return []
    compatibles = [r for r in candidats if not r.timbre]
    if not compatibles:
        return []
    minimum = min(candidats[r] for r in compatibles)
    pool = [r for r in compatibles if candidats[r] <= minimum + 23]
    sans_alerte = [r for r in pool if not r.alertes and (not r.avertissements or (
        r.cer == 0 and r.avertissements == {"articulation à vérifier"}))]
    if len(sans_alerte) >= 2:
        pool = sans_alerte
    elif len(sans_alerte) == 1 and prioritaire is None:
        prioritaire = sans_alerte[0]
    if prioritaire in candidats and prioritaire not in pool:
        pool.append(prioritaire)
    ecarts = {r: distance(a, r) for r in pool}
    couts = {r: .26 * math.log1p((candidats[r] - minimum) / 4.) for r in pool}
    # La distance minimale du trio évite deux alternatives presque identiques
    # entre elles, même si elles s'écartent de la prise de départ.
    def utilite(pair):
        b, c = pair
        ds = [ecarts[b], ecarts[c], distance(b, c)]
        return .61 * min(ds) + .13 * sum(ds) - couts[b] - couts[c]

    if len(pool) <= 1:
        return pool
    paires = (p for p in combinations(pool, 2) if prioritaire not in pool or prioritaire in p)
    duo = max(paires, key=utilite)
    return sorted(duo, key=lambda r: (r is not prioritaire, candidats[r]))


def variantes(bloc, j, proposition):
    l = bloc.lignes[j]
    options = remplacements(bloc, j)
    couts = {}
    prioritaire = None
    for r, etat in options.items():
        autres = [u for k, u in enumerate(etat) if k != j and u is not bloc.etats[0][k]]
        if any(x.timbre for x in autres):
            continue
        couts[r] = r.risque + sum(.45 * x.risque for x in autres)
        if proposition.get(l.i) == r.nom:
            prioritaire = r
    resultat = []
    for r in _retenir(l.actuelle, couts, prioritaire):
        etat = options[r]
        choix = changements(bloc, etat)
        explication = raison(l.actuelle, r, [v["raison"] for v in resultat])
        alertes = r.alertes
        for k, ligne in enumerate(bloc.lignes):
            if k != j and ligne.i in choix:
                explication += f" · avec la réplique {ligne.i}"
                alertes.extend(f"Réplique {ligne.i} — {s}" for s in etat[k].alertes)
        resultat.append(dict(key=r.nom, raison=explication, alertes=alertes, choix=choix))
    return resultat
