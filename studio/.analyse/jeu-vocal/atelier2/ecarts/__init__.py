"""Écarts de registre et de timbre sur les voix fictives générées par le studio.

API du module : rapport(selection), Controle(plan).evaluer(ligne, option)
et Controle(plan).garde(ligne, classement). Les imports audio sont exclus.
"""
from __future__ import annotations

from threading import Lock

from . import _memoire
from ._catalogue import distribution
from ._choix import intention, suggestion
from ._decisions import conclure, neutre, repere
from ._mesure import mesurer
from ._origine import candidate, option_possible, portrait, stable

__all__ = ["Controle", "rapport"]

_LOCK = Lock()
_MEMOIRE = "Mesure interrompue pour laisser assez de mémoire au système."
_MODELE = "Contrôle de timbre facultatif indisponible."
_ABSENT = "Aucune piste de synthèse vérifiable."


class Controle:
    """Un contrôle par distribution. Aucune lecture de son à la création."""

    def __init__(self, plan, *, timbre=True, evenements=True):
        self.voix = distribution(plan)
        self.scene = plan.get("id") if isinstance(plan, dict) else None
        self.timbre = timbre is True
        self.evenements = evenements is True
        self.limites = []
        self._profils = {}
        self._ancres = {}
        self._externe = None
        self._initialise = False
        self._arrete = False

    def _note(self, texte):
        if texte not in self.limites:
            self.limites.append(texte)

    def _reserve(self, mio):
        if self._arrete or not _memoire.permet(mio):
            self._arrete = True
            self._note(_MEMOIRE)
            return False
        return True

    def _piste(self, ligne, option):
        if not option_possible(ligne, option) or ligne["p"] not in self.voix:
            return None
        nom, _ = self.voix[ligne["p"]]
        son = candidate(ligne, option, nom, self.scene)
        if not son:
            return None
        ancre = portrait(nom)
        return (son, ancre) if ancre else None

    def _courante(self, ligne, option):
        if not self._reserve(32):
            return False
        try:
            paire = self._piste(ligne, option)
        except (OSError, ValueError, KeyError, TypeError, ImportError):
            return False
        return bool(paire and paire[0].source == self.scene and paire[0].ligne == ligne.get("i"))

    def _timbres(self, son, ton, gestes):
        if not self.timbre:
            return None
        try:
            if not self._initialise:
                self._initialise = True
                if not _memoire.permet(100):
                    self._note(_MODELE)
                    return None
                ancres = {p: portrait(nom) for p, (nom, _) in self.voix.items()}
                if any(not s for s in ancres.values()) or len(set(ancres.values())) < len(ancres):
                    self._note("Portraits incomplets ou identiques.")
                    return None
                from ..timbre_externe import Controle as Timbres
                for a in ancres.values():
                    stable(a)
                self._externe = Timbres({p: a.chemin for p, a in ancres.items()})
                self._ancres = ancres
            if self._externe is None or not self._reserve(38):
                return None
            for a in self._ancres.values():
                stable(a)
            stable(son)
            v = self._externe.evaluer(son.chemin, son.role, ton=ton, indices=gestes)
            stable(son)
            return v
        except Exception:
            self._note(_MODELE)
            self._externe = None
            return None

    def _analyse(self, ligne, option):
        """Renvoyer None pour toute entrée hors périmètre ou non vérifiable."""
        try:
            if not option_possible(ligne, option):
                return None
            if not self._reserve(32):
                return None
            paire = self._piste(ligne, option)
        except Exception:
            return None
        if paire is None:
            return None
        if not _LOCK.acquire(blocking=False):
            return neutre("Contrôle déjà en cours.")
        try:
            son, ancre = paire
            role = son.role
            ton = intention(ligne, option)
            if not self._reserve(120 if not self._profils else 48):
                return neutre(_MEMOIRE)
            if ancre not in self._profils:
                m = mesurer(ancre, False).get("m", {})
                self._profils[ancre] = repere(m, self.voix[role][1])
            if not self._reserve(48):
                return neutre(_MEMOIRE)
            d = mesurer(son, self.evenements)
            if not d:
                return neutre("Signal trop bref ou peu exploitable.")
            if self.evenements and not d["gestes"]:
                self._note("Détection de sons vocaux indisponible pour certaines prises.")
            if not self._reserve(38):
                return neutre(_MEMOIRE)
            ext = self._timbres(son, ton, d["gestes"]) if d["gestes"] else None
            stable(son)
            stable(ancre)
            if not self._reserve(16):
                return neutre(_MEMOIRE)
            resultat = conclure(d, base=self._profils[ancre], ton=ton, role=role, externe=ext)
            if d.get("perception"):
                resultat["perception"] = d["perception"]
            return resultat
        except Exception:
            self._note("Certaines mesures n’ont pas pu être effectuées.")
            return neutre("Mesure indisponible.")
        finally:
            _LOCK.release()

    def evaluer(self, ligne, option):
        """Avis sérialisable sur une option de sélection. Abstention si doute."""
        return self._analyse(ligne, option) or neutre(_ABSENT)

    def garde(self, ligne, classement, *, impose=False, archive=False):
        """Suggérer une faible pénalité hors choix forcé, archive ou continuité."""
        if impose or archive or self._arrete:
            return {}
        try:
            return suggestion(self, ligne, classement)
        except Exception:
            return {}


def _options(selection):
    """Examiner d'abord les prises choisies si le temps de calcul est borné."""
    lignes = selection.get("lines", [])
    if not isinstance(lignes, (list, tuple)):
        return
    for ligne in lignes:
        if isinstance(ligne, dict) and isinstance(ligne.get("choix"), dict):
            yield ligne, ligne["choix"]
    for ligne in lignes:
        if isinstance(ligne, dict) and isinstance(ligne.get("options"), (list, tuple)):
            for u in ligne["options"]:
                yield ligne, u


def rapport(selection, *, timbre=True, evenements=True, limite=120):
    """Réponse compacte pour Ecoute.json. Les imports ne figurent pas dans prises."""
    prises = {}
    ctrl = Controle(selection, timbre=timbre, evenements=evenements)
    try:
        if ctrl.voix:
            for ligne, opt in _options(selection):
                if not option_possible(ligne, opt) or opt["name"] in prises:
                    continue
                if len(prises) >= limite:
                    ctrl._note("Nombre maximal de prises examinées atteint.")
                    break
                v = ctrl._analyse(ligne, opt)
                if v is not None:
                    prises[opt["name"]] = v
                if ctrl._arrete:
                    break
    except Exception:
        ctrl._note("Contrôle incomplet.")
    return dict(version=1, prises=prises, limites=ctrl.limites)
