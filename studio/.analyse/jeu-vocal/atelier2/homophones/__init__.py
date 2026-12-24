"""Indice de choix français sur deux textes, sans modification du CER enregistré.

Une seule substitution locale répertoriée est admise. Tous les mots en dehors
de ce groupe doivent correspondre. Les décisions sur le signal restent séparées.
"""
from __future__ import annotations

import math
import re
import unicodedata

__all__ = ["avis"]

_VETO = frozenset(("parole tronquée", "calage impossible", "ajout possible",
                   "fragment après la fin", "mot non reconnu", "parole ajoutée possible"))
_SAYE = (("ça", "y", "est"), ("ca", "y", "est"), ("sa", "y", "est"),
         ("ça", "y", "ait"), ("ça", "yer"), ("ça", "yé"), ("ca", "yer"),
         ("sayez",), ("sayer",), ("sayet",), ("sayest",), ("çayest",), ("cayest",))
_ARTICLES = frozenset("la le les un une des".split())
_PLURIELS = frozenset("les des tes ses mes ces nos vos leurs".split())


def _mots(texte):
    # Conserver les accents qui distinguent « pense » de « pensé ». Le CTC
    # omet souvent les apostrophes mais conserve « n » dans les négations.
    s = unicodedata.normalize("NFC", texte.casefold()).replace("’", "'")
    s = s.replace("à", "a").replace("ù", "u")
    return tuple(x.replace("'", "") for x in re.findall(r"[^\W_]+(?:'[^\W_]+)*", s))


def _taille(mots):
    s = unicodedata.normalize("NFD", "".join(mots).replace("œ", "oe"))
    return len(re.sub("[^a-z0-9]", "", s))


def _regles(mots):
    """Fenêtre dans le script, variantes reconnues, catégorie, explication."""
    # Contexte étroit. « je » et « j'ai » ne sont pas homophones. Un participe
    # ou un infinitif à la place de l'imparfait rend toute remise impossible.
    if len(mots) >= 5 and mots[:3] == ("je", "pensais", "que"):
        yield 0, 1, (("jai",), ("j", "ai")), "contexte", "« Je » possiblement transcrit « j’ai » devant « pensais que »"
        if mots[3:5] == ("tu", "savais"):
            yield 3, 5, (("tus", "avaies"),), "graphie", "Découpage possible de « tu savais »"

    for i, mot in enumerate(mots):
        if mots[i:i+3] in (("ça", "y", "est"), ("ca", "y", "est")):
            yield i, i+3, _SAYE, "graphie", "Graphie possible de « ça y est »"
            # Pas d'équivalence générale entre les voyelles nasales de on et en.
            # Il faut « ça y est, on a » suivi d'un article et de son complément.
            if (len(mots) >= i+7 and mots[i+3:i+5] == ("on", "a")
                    and mots[i+5] in _ARTICLES):
                yield i, i+4, tuple(v + ("en",) for v in _SAYE), "contexte", (
                    "Confusion possible entre « on » et « en » dans « ça y est, on a »")
        if mot == "léo":
            yield i, i+1, (("les", "haut"), ("les", "hau")), "graphie", "Découpage possible du prénom Léo"
        if mot == "inès":
            yield i, i+1, (("inesse",), ("inesce",), ("innesse",)), "graphie", "Graphie possible du prénom Inès"
        if mots[i:i+2] == ("haut", "parleur"):
            yield i, i+2, (("au", "parleur"), ("eaux", "par", "leur")), "graphie", (
                "Découpage possible de « haut-parleur »")
        if mots[i:i+4] == ("toi", "qui", "as", "fait") and mots[i+4:i+5] == ("ça",):
            variantes = tuple((a, b) for a in ("as", "a") for b in ("fait", "fais", "fai"))
            yield i+2, i+4, variantes, "graphie", "Lettres finales muettes dans « toi qui as fait ça »"
        # Liaison exclue par la consonne du pronom et la fin de réplique.
        if mot in ("il", "elle") and mots[i+1:] == ("me", "rappelle"):
            yield i, i+3, ((mot+"s", "me", "rappellent"),), "accord", (
                "Accord inaudible dans « me rappelle »")
        if mot == "signé":
            yield i, i+1, (("signez",),), "graphie", "Finale homophone de « signé »"
        # Pluriel régulier d'un nom terminé par e, sans liaison possible.
        if (i == len(mots)-1 and i > 0 and mots[i-1] in _PLURIELS
                and len(mot) >= 6 and mot.endswith("es")):
            yield i, i+1, ((mot[:-1],),), "accord", "Marque du pluriel muette en fin de réplique"


def avis(ligne, row):
    """Accepte une ligne ou son texte et une option, un rapport q, ou une ligne de charger.

    cer_choix est un indice de classement, pas une nouvelle mesure. S’il manque
    le CER, la fonction s’abstient avec un indice conservateur de 1.0.
    """
    q = row.get("q") or row
    cer = q.get("cer")
    if type(cer) not in (int, float) or not math.isfinite(cer) or cer < 0:
        return dict(admissible=False, cer_choix=1., raison="", nature="")
    non = dict(admissible=False, cer_choix=cer, raison="", nature="")
    if cer == 0 or (row.get("parasite") or {}).get("niveau", 0) or _VETO.intersection(row.get("revoir") or ()):
        return non
    if "marks" in q and not q["marks"]:
        return non
    texte = ligne if isinstance(ligne, str) else ligne.get("text")
    entendu = q.get("heard", row.get("entendu"))
    if not all(isinstance(s, str) and 0 < len(s) <= 1000 for s in (texte, entendu)):
        return non
    attendu, reconnu = _mots(texte), _mots(entendu)
    if q.get("text") is not None and (not isinstance(q["text"], str) or _mots(q["text"]) != attendu):
        return non
    n = _taille(attendu)
    if not 9 <= n <= 500 or len(attendu) < 3 or attendu == reconnu:
        return non

    for i, j, variantes, nature, raison in _regles(attendu):
        # Aucune recherche floue. Même les petits mots en dehors du groupe
        # sont obligatoires et tout ajout avant ou après annule la remise.
        fin = j + len(reconnu) - len(attendu)
        if (fin <= i or reconnu[:i] != attendu[:i] or reconnu[fin:] != attendu[j:]
                or reconnu[i:fin] not in variantes):
            continue
        # Deux mots d'appui conservés. « me » en est un dans l'accord lié.
        appuis = len(attendu) - (j-i) + int(nature == "accord" and j-i == 3)
        if appuis < 2:
            continue
        residu = 1. if nature == "contexte" else .5
        return dict(admissible=True, cer_choix=min(cer, round(residu/n, 4)),
                    raison=raison, nature=nature)
    return non
