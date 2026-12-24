"""Comparateur de prises du studio. Conseils uniquement, sans changer le montage."""
from __future__ import annotations

from .contraintes import blocs
from .diagnostic import diagnostiquer
from .ensemble import proposer
from .mesures import preparer
from .variantes import variantes

__all__ = ["conseiller"]


def conseiller(sel, groups=None, *, voix=None, force=None, archives=None):
    """Décrire le résultat de selection.resoudre après les derniers ajustements.

    groups peut contenir les mesures déjà en mémoire après identite.installer.
    voix associe chaque rôle à la clé de son portrait. Les choix forcés sont
    intouchables. Les reprises restent comparables à la main. Aucun argument
    n'est modifié. Le résultat ne contient ni vecteur ni chemin de fichier.
    """
    lignes = preparer(sel, groups, voix=voix, force=force, archives=archives)
    reperes = diagnostiquer(lignes)
    groupes = list(blocs(lignes))
    proposition = proposer(groupes)
    changements = proposition["choix"] if proposition else {}
    resultats = {}
    for bloc in groupes:
        for j, l in enumerate(bloc.lignes):
            resultats[l.i] = dict(actuelle=l.actuelle.nom, repere=reperes[l.i],
                                  verrouillee=l.bloquee, alertes=l.actuelle.alertes,
                                  variantes=variantes(bloc, j, changements))
    limites = []
    parlantes = [l for l in lignes if l.actuelle.fiable]
    if any(l.actuelle.code is None for l in parlantes):
        limites.append("Empreintes ou portraits incomplets. La comparaison du timbre est limitée.")
    if any(l.actuelle.importee for l in lignes):
        limites.append("Les WAV importés sont comparés entre eux, sans contrôle de timbre.")
    if len(parlantes) < sum(not l.actuelle.importee for l in lignes):
        limites.append("Le timbre n’est comparé que sur les voix parlées suffisamment longues.")
    return dict(version=1, lignes={l.i: resultats[l.i] for l in lignes},
                proposition=proposition, limites=limites)
