"""Indices de diction et de continuité. Le signal peut motiver une réécoute."""
from __future__ import annotations

import math
import statistics as st

import numpy as np

from .mesures import lettres, nombre, unite


def _diction(l, r, mediane):
    n = l.taille
    q = r.q
    avertissements = r.avertissements | {k for k in r.motifs if "lecture de la consigne" in k}
    bref = n <= 5
    entendu = lettres(q.get("heard") or "")
    duree = r.duree
    marqueurs = q.get("marks")
    # Le score d'alignement est divisé par le nombre de signes. Un coût fixe
    # de bord pèse donc davantage sur une interjection que sur une phrase.
    cout = -nombre(q.get("logp"), 0.) * len(marqueurs or ())
    doute = cout > 11 + 2.5 * n or "articulation à vérifier" in avertissements
    if "risque de lecture de la consigne" in avertissements:
        r.diction.append("La consigne de jeu peut avoir été lue.")
        r.incompatible = True
    if (duree <= .12 or duree < .016 * n or "parole tronquée" in avertissements
            or (bref and duree < .18 and duree < .52 * mediane and r.cer > .3)):
        r.diction.append(f"Seulement {round(duree * 1000)} ms. Le mot est-il entier ?")
        r.incompatible = True
    elif {"fin brusque", "début brusque"} & avertissements:
        r.diction.append("La fin peut être coupée." if "fin brusque" in avertissements
                         else "L’attaque peut être coupée.")
        r.incompatible = True
    if marqueurs == [] or "calage impossible" in avertissements:
        r.diction.append("Le calage des mots a échoué.")
        r.incompatible = True
    elif ({"fragment après la fin", "préambule inattendu", "ajout possible"} & avertissements
          or (bref and len(entendu) >= n + 3 and duree > max(.45, mediane * 1.45))):
        r.diction.append("Un son supplémentaire est possible. Vérifier les deux extrémités.")
        r.incompatible = True
    elif bref:
        # L'orthographe libre d'un son bref et le seul logp ne suffisent pas.
        if "heard" in q and not entendu:
            r.diction.append("Ce son bref n’a pas été reconnu.")
        elif r.cer > .33 and (doute or "écart au texte" in avertissements):
            r.diction.append("Reconnaissance incertaine sur ce son bref.")
    elif r.cer > .25 or "écart au texte" in avertissements or "mot non reconnu" in avertissements:
        r.diction.append("La transcription s’écarte du texte. Vérifier la diction.")
        if r.cer > .36 or not entendu:
            r.incompatible = True
    elif "queue inattendue" in avertissements:
        r.diction.append("Un son suit peut-être le dernier mot.")


def _consensus(pairs):
    if not pairs:
        return None
    centre = unite(np.mean([x.actuelle.code for x in pairs], axis=0))
    if centre is None or len(pairs) < 3:
        return centre
    gardes = [x.actuelle.code for x in pairs if float(x.actuelle.code @ centre) >= .35]
    return unite(np.mean(gardes, axis=0)) if len(gardes) >= 2 else centre


def _timbre(r, centre, nombre_pairs):
    if not r.fiable or r.code is None:
        return
    if centre is not None and centre.shape == r.code.shape:
        r.pairs = float(r.code @ centre)
    if r.marge is not None and r.marge < -.14:
        r.timbre.append("Le timbre se rapproche davantage du portrait d’un autre rôle.")
    elif (nombre_pairs >= 2 and r.pairs is not None and r.pairs < .31
          and (r.portrait is None or r.portrait < .31)):
        r.timbre.append("Le timbre s’écarte des autres répliques de ce rôle.")


def _ecart_relatif(l, pairs):
    """Écart plus discret, doublement confirmé et résoluble sur le même texte."""
    if len(pairs) < 3 or any(x.actuelle.portrait is None for x in pairs):
        return
    somme = np.sum([x.actuelle.code for x in pairs], axis=0)
    proximites = []
    for x in pairs:
        autre = unite(somme - x.actuelle.code)
        if autre is None:
            return
        proximites.append(float(x.actuelle.code @ autre))

    def seuil(valeurs, plancher, facteur):
        milieu = st.median(valeurs)
        dispersion = st.median(abs(v - milieu) for v in valeurs)
        return milieu - max(plancher, facteur * dispersion)

    entre_repliques = seuil(proximites, .20, 3.)
    vers_portrait = seuil([x.actuelle.portrait for x in pairs], .15, 2.5)
    for r in l.prises:
        if (r.timbre or r.pairs is None or r.portrait is None or r.duree < 1.
                or r.pairs >= entre_repliques or r.portrait >= vers_portrait):
            continue
        # Si toutes les lectures de la phrase ont le même écart, les sons du
        # texte en sont peut-être la cause. Ne pas conclure à un changement.
        if any(a.pairs is not None and a.portrait is not None and not a.avertissements
               and a.pairs > r.pairs + .10 and a.portrait > r.portrait + .10
               and a.cout <= r.cout + 10 for a in l.prises):
            r.timbre.append("Le timbre s’écarte du portrait et du reste du rôle. Comparer les lectures.")


def _registre(l, r, normaux):
    # Un appel, une surprise ou un murmure peuvent changer le registre à dessein.
    if (not r.fiable or len(normaux) < 3
            or l.ton not in ("conversation", "professionnel", "doute", "ironique", "retenue", "tendre")):
        return
    niveaux = [12 * math.log2(v) for v in normaux]
    mediane = st.median(niveaux)
    dispersion = st.median(abs(v - mediane) for v in niveaux)
    ecart = 12 * math.log2(r.hz) - mediane
    if abs(ecart) > max(5.5, 3.5 * dispersion):
        sens = "aigu" if ecart > 0 else "grave"
        r.registre.append(f"Registre plus {sens} d’environ {round(abs(ecart))} demi-tons que d’habitude.")


def diagnostiquer(lignes):
    reperes = {}
    for l in lignes:
        mediane = st.median([a.duree for a in l.prises if not (a.speciale or a.incompatible)]
                            or [l.actuelle.duree])
        for r in l.prises:
            _diction(l, r, mediane)
            if l.reference and r.ref and r.ref != l.reference and not (r.speciale or r.importee):
                r.timbre.append("Cette prise utilise un autre portrait que celui choisi pour le rôle.")
            r.fiable = (not r.incompatible and not r.speciale and not r.importee and l.ton != "confidence"
                        and not l.source.get("ecoute") and l.taille >= 6 and r.duree >= .8
                        and 50 <= r.hz <= 500 and nombre(r.z.get("part_voisee"), 1.) >= .28)
    for l in lignes:
        autres = [x for x in lignes if x is not l and x.role == l.role
                  and x.reference == l.reference and x.actuelle.fiable
                  and not (l.actuelle.groupe and x.actuelle.groupe == l.actuelle.groupe)]
        normaux = [x.actuelle.hz for x in autres
                   if x.ton in ("conversation", "professionnel", "doute", "ironique", "retenue", "tendre")]
        pairs = [x for x in autres if x.actuelle.code is not None]
        if len({x.actuelle.code.shape for x in pairs}) > 1:
            pairs = []
        centre = _consensus(pairs)
        reperes[l.i] = None
        if centre is not None and l.ton != "confidence":
            # Deux vecteurs unitaires sont équidistants de leur moyenne. À
            # l'arrondi près, départager par le portrait puis la durée.
            ref = max(pairs, key=lambda x: (round(float(x.actuelle.code @ centre), 4),
                                             round(nombre(x.actuelle.portrait, 0.), 4),
                                             x.actuelle.duree))
            reperes[l.i] = ref.i
        for r in l.prises:
            _timbre(r, centre, len(pairs))
            _registre(l, r, normaux)
        _ecart_relatif(l, pairs)
        for r in l.prises:
            technique = r.cout
            if l.taille <= 5:
                # Neutraliser uniquement le coût d'articulation isolé. Le coût
                # de production conservé dans la sélection ne change pas.
                technique -= nombre(r.motifs.get("articulation à vérifier"), 0.)
            r.risque = (max(0., technique) + 9 * bool(r.diction)
                        + 16 * bool(r.timbre) + 6 * bool(r.registre))
    return reperes
