"""Indices acoustiques à l'échelle d'une réplique. Aucun accès réseau."""
from __future__ import annotations

from ._evenements import evenements as _evenements
from ._profils import VERSION, abstention, ecarts, profiler, relatifs
from ._signal import extraire

__all__ = ["analyser", "profiler"]


def analyser(audio, reference=None, *, evenements=True):
    """Analyse locale d’un fichier ou d’une paire (signal, fréquence).

    reference est un profil produit par profiler(). Sans profil, les écarts et
    les décisions relatives à cette voix restent indéterminés. Les scores sont
    des indices descriptifs. Seul etat == "present" indique un constat positif.
    evenements=False évite le réseau neuronal et son chargement.
    """
    t = extraire(audio)
    m = t.mesures
    d = ecarts(m, reference)
    motif = None
    if t.onde is None:
        motif = t.alertes[0]
    elif m["saturation"] > .005:
        motif = "Écrêtage possible."
    elif m["dynamique_db"] < 1.6 or m["largeur_spectrale"] < .19:
        motif = "Son quasi stationnaire ou tonal."
    elif m["actif_s"] < .23:
        motif = "Moins de 230 ms de signal actif."
    if motif:
        indices = {k: abstention(motif) for k in ("chuchotement", "rire", "aigu",
                                                  "activation", "retenue")}
        modele = {}
    else:
        indices, modele, erreur = _evenements(t, actif=evenements)
        if erreur:
            t.alertes.append(erreur)
        if modele.get("musique", 0.) >= .75:
            motif = "Musique possible. Préférer une voix isolée."
        elif indices["rire"]["etat"] == "present":
            motif = "Rire susceptible de fausser la comparaison de la parole."
        elif indices["chuchotement"]["etat"] == "present":
            motif = "Impossible d’établir le registre du chuchotement."
        elif modele and modele["parole"] < .08 and modele["cri"] < .08:
            motif = "Parole mal établie."
        indices.update(relatifs(m, reference, d, exclure=motif))
    return dict(version=VERSION, methode="indices-2", mesures=m, ecarts=d, indices=indices, modele=modele,
                alertes=t.alertes)
