"""Seconde écoute instrumentale du timbre de personnages fictifs.

Les distances sont descriptives. Aucune prise n'est choisie, invalidée ou modifiée ici.
"""
from __future__ import annotations

from collections.abc import Mapping
import os
import re

import numpy as np

from .analyse import _lire, _mesure, _piste, _unite
from .ressources import moteur


def _fort(indices, cle):
    if not isinstance(indices, Mapping):
        return False
    data = indices.get("indices", indices)
    if not isinstance(data, Mapping):
        return False
    valeur = data.get(cle)
    return bool(valeur is True or valeur == "present" or
                isinstance(valeur, Mapping) and valeur.get("etat") == "present")


def _arrondi(v):
    return round(float(np.clip(v, -1, 1)), 5)


class Controle:
    """Contrôle d'un petit groupe de rôles, sans entraînement.

    ancres = { 'I': ['portraits/essai_I_v1'], 'L': ['portraits/essai_L_d1'] }
    Une ancre est un nom lot/prise ou un chemin absolu vers un WAV synthétique du studio.
    Une seule instance suffit pour toute une série de prises du même casting.
    """

    def __init__(self, ancres):
        if not isinstance(ancres, Mapping) or not 2 <= len(ancres) <= 6:
            raise ValueError("Deux à six rôles sont requis pour cette comparaison.")
        self._session = moteur()
        self._refs = {}
        self._samples = {}
        self._notes = {}
        self._fichiers = set()
        for code, liste in ancres.items():
            if not isinstance(code, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,32}", code):
                raise ValueError("Identifiant de rôle invalide.")
            if isinstance(liste, (str, os.PathLike)):
                liste = [liste]
            if not isinstance(liste, (tuple, list)) or not 1 <= len(liste) <= 6:
                raise ValueError("Une à six ancres par rôle sont nécessaires.")
            notes, donnees = [], []
            for prise in liste:
                p = _piste(prise)
                if p in self._fichiers:
                    raise ValueError("Chaque prise d'ancrage doit être distincte.")
                self._fichiers.add(p)
                m = _mesure(self._session, _lire(p))
                if m.vecteur is None:
                    raise ValueError(f"Ancrage de {code} trop court ou silencieux.")
                if m.voix_s < 1. or m.periodique < .4:
                    notes.append(f"Ancrage de {code} bref ou peu voisé.")
                donnees.append(m.vecteur)
            vs = np.stack(donnees)
            if len(vs)>1:
                d = (vs@vs.T)[np.triu_indices(len(vs), k=1)]
                if np.min(d)<.17:
                    notes.append(f"Ancrages de {code} trop disparates.")
                if np.max(d)>.999:
                    notes.append(f"Ancrages de {code} presque identiques.")
            self._samples[code] = vs
            self._refs[code] = _unite(vs.mean(axis=0))
            self._notes[code] = list(dict.fromkeys(notes))
        for c, v in self._refs.items():
            if any(float(v@w)>.49 for k,w in self._refs.items() if k != c):
                self._notes[c].append(f"Le rôle {c} ressemble à un autre ancrage.")

    def reperes(self):
        """Affiche les réserves sur les voix de référence, sans exposer les vecteurs."""
        return {c: {'nombre':len(self._samples[c]),'motifs':list(self._notes[c])} for c in self._refs}

    def evaluer(self, prise, role, *, ton=None, indices=None):
        """Compare la prise au rôle prévu. Aucun texte ni nom de lot n'est utilisé pour lui donner raison."""
        if role not in self._refs:
            raise ValueError("Rôle absent de ce groupe.")
        p = _piste(prise)
        m = _mesure(self._session, _lire(p))
        return self._comparer(m, role, ton, indices, p in self._fichiers)

    def _comparer(self, m, role, ton=None, indices=None, reprise=False):
        attendu = str(ton or '').strip().casefold()
        etat, proche, motif = 'incertain', None, []
        cos, marge = {c:None for c in self._refs}, None
        if m.voix_s < 1.:
            motif.append("Moins d'une seconde d'activité sonore utile.")
        if m.periodique < .4:
            motif.append("Peu de son voisé pour comparer le timbre.")
        if attendu in {'confidence','chuchotement','secret','murmure','chuchote'} or _fort(indices,'chuchotement'):
            motif.append("Chuchotement demandé ou détecté. La comparaison devient fragile.")
        if attendu in {'rire','ricanement','éclat de rire','fou rire'} or _fort(indices,'rire'):
            motif.append("Rire demandé ou détecté. La comparaison devient fragile.")
        x = m.vecteur
        if x is not None:
            scores = {k:float(x@v) for k,v in self._refs.items()}
            cos = {k:_arrondi(v) for k,v in scores.items()}
            suivant = max((k for k in self._refs if k!=role), key=scores.get)
            diff = scores[role]-scores[suivant]
            marge = round(diff,5)
            premier = role if diff>=0 else suivant
            accords = {k:v@x for k,v in self._samples.items()}
            if reprise or any(np.max(v)>.999 for v in accords.values()):
                motif.append("Une prise d'ancrage ne peut pas se valider elle-même.")
            for c in (role, suivant):
                motif.extend(self._notes[c])
            if scores[premier]<.36:
                motif.append("Aucun portrait nettement proche.")
            if abs(diff)<.15:
                motif.append("Écart trop faible entre les deux rôles.")
            if np.median(accords[premier])<.26:
                motif.append("Les prises de référence ne convergent pas.")
            if not motif:
                if diff>0:
                    etat, proche = 'coherent', role
                elif diff<=-.19 and scores[suivant]>=.4 and scores[role]<.24:
                    etat, proche = 'a_ecouter', suivant
                    motif.append("La voix de cette prise se rapproche d'un autre rôle. Vérifier en contexte.")
                else:
                    motif.append("Écart à confirmer par une écoute.")
        else:
            motif.append("Durée exploitable insuffisante pour le modèle.")
        return {'cos':cos, 'marge':marge, 'proche':proche, 'etat':etat, 'motifs':motif,
                'voix_s':round(m.voix_s, 3), 'secondes':round(m.secondes, 4),
                'part_periodique':round(m.periodique, 4)}
