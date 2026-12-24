"""Suggestions réversibles dans les champs déjà validés par atelier.normaliser."""
from __future__ import annotations

from copy import deepcopy
from collections.abc import Mapping
import re

from .indices import contient, mots, simple
from .lecture import analyser
from .palette import LECTURES


def _libre(ligne, cle):
    if cle in ("lier", "pilotage_vox"):
        return cle not in ligne or ligne[cle] is None
    return ligne.get(cle) in (None, "", "auto") if cle in ("ton", "rythme") else not ligne.get(cle)


def protegee(ligne, fiche):
    return fiche.libre or fiche.intention == "ecouter" or any(
        ligne.get(k) for k in ("ecoute", "modele_jeu", "contraste", "pilotage_vox"))


def amorce(fiche, texte):
    # Phrases closes et courtes. Éviter de répéter les mêmes mots de part
    # et d'autre de la coupe et de changer de registre tu/vous.
    depart = fiche.jeu_debut if fiche.jeu_debut != "dire" and fiche.intention != "declic" else fiche.intention
    a = LECTURES[depart].amorce
    if fiche.jeu_debut == "dire" and fiche.jeu_fin != "dire":
        a = "Bon, voilà."
    if (fiche.ecrit.allure or fiche.rythme != LECTURES[fiche.intention].rythme) and fiche.rythme in ("coulé", "vif") and "…" in a:
        return ""
    if fiche.relation in {"professionnel", "vouvoiement"} and contient(simple(a), r"tu|toi|te|attends|approche"):
        a = {"avouer": "Je voulais vous le dire.", "taquiner": "Vous me connaissez.",
             "surprise": "Un instant, pardon ?", "protester": "Mais attendez !",
             "tendre": "Oh, vous savez…"}.get(depart, "")
    cle = lambda s: " ".join(mots(simple(s)))
    if not a or len(a) > 48 or len(texte) + len(a) + 1 > 218:
        return ""
    if f" {cle(a)} " in f" {cle(texte)} " or f" {cle(texte)} " in f" {cle(a)} ":
        return ""
    return a


def _liens(lignes, fiches):
    """Retenir des paires disjointes, y compris autour d'un signe intercalaire.

    Une reprise qui change de sens a priorité sur deux phrases simplement
    voisines. Les liaisons déjà décidées réservent d'abord leurs deux lignes.
    """
    occupe, choix = set(), []
    for l, f in zip(lignes, fiches):
        if l.get("lier"):
            occupe.update((f.i, f.precedente))
    for l, f in zip(lignes, fiches):
        if not f.precedente or not _libre(l, "lier") or f.i in occupe or f.precedente in occupe:
            continue
        a, g = lignes[f.precedente - 1], fiches[f.precedente - 1]
        if (f.p != g.p or f.partenaire != g.partenaire or
                protegee(a, g) or protegee(l, f) or a.get("amorce") or l.get("amorce") or
                a.get("canal", "direct") != l.get("canal", "direct") or
                len(l["text"]) + len(a["text"]) > 201 or
                l.get("entree") in ("attente", "interruption", "suspendu") or
                any(x.get("geste") in ("decroche", "fin", "porte") for x in (a, l))):
            continue
        if "appel" in (f.ton, g.ton) or ("confidence" in (f.ton, g.ton) and f.ton != g.ton):
            continue
        suite = simple(l["text"]).strip()
        courants = {"conversation", "retenue", "doute", "tendre", "sourire", "ironique", "professionnel"}
        valeur = (4 if f.intention == "rectifier" else
                  3 if f.i - g.i > 1 or a["text"].rstrip().endswith(("…", "...", ",")) else
                  2 if re.match(r"^(?:et|mais|enfin|donc|parce que|puis|alors|pourtant|ou plutot|en fait)\b", suite) else
                  1 if g.ton == f.ton or {g.ton, f.ton} <= courants else 0)
        if valeur:
            choix.append((-valeur, f.precedente, f.i))
    retenus = set()
    for _, premier, dernier in sorted(choix):
        if not occupe.intersection((premier, dernier)):
            occupe.update((premier, dernier))
            retenus.add(dernier)
    return retenus


def _pilote(ligne, f):
    """b7 dose UNE couleur depuis/vers le portrait, jamais deux émotions.

    Seule la position de la charnière dans la prise brute est estimée. Les
    points d'entrée des personnages relèvent du montage et ne sont pas lus.
    """
    if (not f.charniere or f.debut == f.fin or "conversation" not in (f.debut, f.fin)
            or f.ton == "conversation" or f.ton not in (f.debut, f.fin)
            or not _libre(ligne, "pilotage_vox") or ligne.get("lier") or ligne.get("amorce")
            or len(ligne["text"]) > 110):
        return None
    prefixe, reste = ligne["text"][:f.charniere], ligne["text"][f.charniere:]
    if len(mots(prefixe)) < 2 or len(mots(reste)) < 2:
        return None
    try:
        from prosodie.debit_fr import estimer
    except ImportError:
        return None
    estimation = estimer(prefixe)
    centre = estimation.get("mediane_s")
    if not centre or estimation.get("limites") or not .32 <= centre <= 4.8:
        return None
    depart = f.debut == "conversation"
    return dict(debut=0. if depart else .8, fin=.8 if depart else 0.,
                centre=round(centre, 2), largeur=.56, methode="flux", france=False)


def _options(l, f, lier):
    if protegee(l, f):
        return [dict(id="garder", titre="Garder la direction", regles={})]
    base = {}
    if _libre(l, "ton") and (not l.get("jeu") or f.ecrit.intention or f.priorite):
        base["ton"] = f.ton
    if _libre(l, "rythme") and (not l.get("jeu") or f.ecrit.allure or
                                f.intention in ("declic", "embarras", "esquiver", "sanglot", "rectifier")):
        base["rythme"] = f.rythme
    titre = LECTURES[f.intention].titre
    suggestions = [dict(id=f.intention, titre=titre, regles=base)]
    reglage = _pilote(l, f)
    preparer = f.priorite or f.intention in {"appeler", "secret", "rassurer", "esquiver", "rectifier"}
    preparation = amorce(f, l["text"]) if _libre(l, "amorce") and preparer else ""
    if reglage:
        suggestions.append(dict(id=f.intention + "_courbe", titre="Faire évoluer la voix · Vox",
                                regles=dict(base, pilotage_vox=reglage)))
    elif lier:
        suggestions.append(dict(id=f.intention + "_souffle", titre="Jouer les deux phrases ensemble",
                                regles=dict(base, lier=True)))
    elif preparation:
        suggestions.append(dict(id=f.intention + "_amorce", titre="Avec amorce de jeu",
                                regles=dict(base, amorce=preparation)))
    return suggestions


def proposer(scene):
    """Produire des fiches sérialisables, une par réplique, sans modifier la scène."""
    fiches = analyser(scene)
    liens = _liens(scene["lines"], fiches)
    return {"version": 1, "lines": [
        dict(f.public(), suggestions=_options(l, f, f.i in liens))
        for l, f in zip(scene["lines"], fiches)]}


def _indice(cle, nombre):
    if isinstance(cle, str) and re.fullmatch(r"[1-9][0-9]{0,3}", cle):
        cle = int(cle)
    if type(cle) is not int or not 1 <= cle <= nombre:
        raise ValueError("Indice de réplique invalide.")
    return cle


def appliquer(scene, choix=None):
    """Copier la scène et appliquer la première option ou les seuls choix indiqués.

    Les entrées sont des identifiants de suggestion. Les réglages sont toujours
    recalculés sur la scène, jamais repris d'un dictionnaire fourni par le client.
    """
    lignes = proposer(scene)["lines"]
    if choix is None:
        choix = {r["i"]: r["suggestions"][0]["id"] for r in lignes}
    if not isinstance(choix, Mapping):
        raise ValueError("Un dictionnaire de choix est attendu.")
    copie = deepcopy(scene)
    faits = set()
    for cle, valeur in choix.items():
        i = _indice(cle, len(lignes))
        options = {o["id"]: o["regles"] for o in lignes[i - 1]["suggestions"]}
        if i in faits or not isinstance(valeur, str) or valeur not in options:
            raise ValueError(f"Choix inconnu ou périmé à la réplique {i}.")
        faits.add(i)
        ligne = copie["lines"][i - 1]
        for champ, reglage in options[valeur].items():
            if not _libre(ligne, champ):
                raise ValueError(f"Indication déjà fixée à la réplique {i}.")
            ligne[champ] = reglage
            if champ in ("ton", "rythme") and isinstance(ligne.get("direction"), dict):
                ligne["direction"][champ] = reglage
    return copie
