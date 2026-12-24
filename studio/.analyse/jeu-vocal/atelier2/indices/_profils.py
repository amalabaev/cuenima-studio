"""Repères robustes à l'échelle d'une voix, sans réidentification."""
from __future__ import annotations

import math
from statistics import median

from ._signal import extraire

CLEFS = (
    "f0_hz", "f0_q90_hz", "ambitus_dt", "mouvement_dt", "energie_db",
    "contraste_db", "noyaux_s", "projection_db", "aigus_graves_db", "part_voisee",
)
VERSION = 1


def _nom(cle):
    return cle.replace("_hz", "_dt")


def _valeur(cle, x):
    if x is None:
        return None
    if not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x):
        raise ValueError("Valeur de référence non finie.")
    if cle.endswith("_hz"):
        if not 40 <= x <= 800:
            raise ValueError("Hauteur de référence hors limite.")
        return 12. * math.log2(x)
    return x


def _retenir(m):
    return (m["f0_hz"] is not None and m["voise_s"] >= .26
            and m["part_voisee"] >= .43 and m["actif_s"] >= .45
            and m["saturation"] <= .005 and m["largeur_spectrale"] >= .19
            and m["dynamique_db"] >= 1.6)


def profiler(audios):
    """Médiane et dispersion par prise. Entrées audio ou résultats de analyser.

    Donner plusieurs phrases ordinaires, distinctes, d’une même voix sèche.
    Les références trop courtes ou peu voisées sont écartées. L’ordre n’importe pas.
    """
    mesures = []
    recus = 0
    for audio in audios:
        recus += 1
        if isinstance(audio, dict):
            if audio.get("version") != VERSION or not isinstance(audio.get("mesures"), dict):
                raise ValueError("Résultat d’analyse attendu pour le profil.")
            m = audio["mesures"]
        else:
            m = extraire(audio).mesures
        if _retenir(m):
            mesures.append(m)
    centre, dispersion, n = {}, {}, {}
    for cle in CLEFS:
        v = [_valeur(cle, m[cle]) for m in mesures if m[cle] is not None]
        n[cle] = len(v)
        c = median(v) if v else None
        centre[cle] = (None if c is None else
                       round(2. ** (c / 12.) if cle.endswith("_hz") else c, 5))
        # Dispersion robuste exprimée dans l'unité des écarts, y compris la F0.
        dispersion[_nom(cle)] = (round(1.4826 * median(abs(x - c) for x in v), 5)
                                 if len(v) >= 2 else None)
    alertes = []
    if not mesures:
        alertes.append("Aucune référence parlée exploitable.")
    elif len(mesures) < 3:
        alertes.append("Moins de trois références exploitables.")
    if (dispersion["f0_dt"] or 0.) > 4.5:
        alertes.append("Registres très dispersés dans le profil.")
    return dict(version=VERSION, recus=recus, retenus=len(mesures),
                centre=centre, dispersion=dispersion, n=n, alertes=alertes)


def ecarts(m, ref):
    if ref is not None and (not isinstance(ref, dict) or ref.get("version") != VERSION
                            or not {"centre", "dispersion", "n", "retenus"} <= ref.keys()):
        raise ValueError("Référence invalide. Fournir la sortie de profiler().")
    d = {}
    for cle in CLEFS:
        v = _valeur(cle, m[cle])
        c = _valeur(cle, ref["centre"][cle]) if ref is not None else None
        d[_nom(cle)] = round(v - c, 5) if v is not None and c is not None else None
    rythme = ref["centre"]["noyaux_s"] if ref else None
    d["debit_pct"] = (round(100. * d["noyaux_s"] / rythme, 4)
                      if rythme and d["noyaux_s"] is not None else None)
    return d


def indice(etat, score, *motifs, **detail):
    if score is not None:
        score = round(max(0., min(1., float(score))), 5)
    return dict(etat=etat, score=score, motifs=list(motifs), **detail)


def abstention(*motifs):
    return indice("incertain", None, *motifs)


def _hauteur(m, ref, d):
    decalage = d["f0_dt"]
    n = ref["n"]["f0_hz"]
    dispersion = ref["dispersion"]["f0_dt"] or 0.
    seuil = max(3.3 if n >= 3 else 4.5, 2.15 * dispersion)
    plancher = 12 * math.log2(m["f0_q25_hz"] / ref["centre"]["f0_hz"])
    score = 1. / (1. + math.exp(-(decalage - .73 * seuil) / .84))
    if decalage >= seuil and plancher >= 1. and m["voise_s"] >= .23:
        etat = "present"
    elif decalage <= .42 * seuil:
        etat = "absent"
    else:
        etat = "incertain"
    motifs = [f"Hauteur médiane {decalage:+.1f} demi-tons sur {n} référence(s).",
              f"Seuil de décalage soutenu {seuil:.1f} demi-tons."]
    if n < 3:
        motifs.append("Profil peu fourni.")
    if etat == "incertain":
        motifs.append("Écart intermédiaire ou peu soutenu.")
    return indice(etat, score, *motifs, seuil_dt=round(seuil, 3))


def _activation(m, ref, d):
    # Grandeurs de répartition différentes, bornées pour qu'un seul axe
    # (notamment le registre ou le microphone) ne dicte pas la conclusion.
    def axe(cle, minimum, nom=None):
        if d[cle] is None or ref["n"][nom or cle] < 3:
            return None
        unite = max(minimum, ref["dispersion"][cle] or 0.)
        return min(2., max(-2., d[cle] / unite))

    mouvement = [z for z in (axe("ambitus_dt", 2.4), axe("mouvement_dt", .80))
                 if z is not None]
    axes = {"registre": axe("f0_dt", 1.8, "f0_hz"),
            "melodie": median(mouvement) if mouvement else None,
            "projection": axe("projection_db", 4.),
            "cadence": axe("noyaux_s", .85)}
    valides = {k: round(z, 4) for k, z in axes.items() if z is not None}
    if len(valides) < 3 or m["actif_s"] < .58 or m["voise_s"] < .36:
        motif = "Au moins trois axes comparables et assez de parole sont nécessaires."
        return abstention(motif), abstention(motif)
    z = list(valides.values())
    note = .5 * median(z) + .5 * sum(z) / len(z)

    def direction(signe):
        vers = [k for k, v in valides.items() if v * signe >= .7]
        contre = [k for k, v in valides.items() if v * signe <= -.7]
        score = 1. / (1. + math.exp(-2.15 * note * signe))
        if len(vers) >= 2 and note * signe >= .63 and not contre:
            etat = "present"
            motif = "Indices concordants sur " + ", ".join(vers) + "."
        elif note * signe <= .16 and len(vers) < 2:
            etat = "absent"
            motif = "Pas de déplacement conjoint marqué dans ce sens."
        else:
            etat = "incertain"
            motif = "Déplacements trop faibles ou divergents."
        return indice(etat, score, motif, axes=valides)

    return direction(1), direction(-1)


def relatifs(m, ref, d, exclure=None):
    def indisponibles(raison):
        return {k: abstention(raison) for k in ("aigu", "activation", "retenue")}

    if not ref or not ref["retenus"]:
        return indisponibles("Fournir un profil parlé de cette voix.")
    if (ref["dispersion"]["f0_dt"] or 0.) > 4.5:
        return indisponibles("Registres de référence trop dispersés.")
    if exclure:
        return indisponibles(exclure)
    if d["f0_dt"] is None or m["voise_s"] < .17 or m["part_voisee"] < .40:
        return indisponibles("Hauteur de la prise insuffisamment établie.")
    aigu = _hauteur(m, ref, d)
    if ref["retenus"] < 3:
        a = abstention("Trois références parlées au minimum pour comparer l’activation.")
        b = abstention("Trois références parlées au minimum pour comparer la retenue.")
    else:
        a, b = _activation(m, ref, d)
    return dict(aigu=aigu, activation=a, retenue=b)
