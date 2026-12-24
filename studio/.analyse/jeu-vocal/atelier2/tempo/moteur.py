"""Conseil de montage, sans écriture ni modification des lignes.

Entrées temporelles en secondes comme mixage.timeline. Sorties en ms entières
pour l'atelier. Un delta nul laisse intacte la précision originale du montage.
"""
from __future__ import annotations

from collections.abc import Mapping
from math import ceil, isfinite
import re
from statistics import median

from .indices import contexte, direction, lire, simple


# Quantiles et bornes de mixage.gap. Les bornes d'une entrée choisie par
# l'auteur restent impératives, même si une didascalie suggère un autre jeu.
_CADRES = {
    "interruption": (.20, -117, 21),
    "enchaîné": (.47, 37, 310),
    "attente": (.635, 218, 530),
    "suspendu": (.92, 820, 1360),
}


def _conseil(mode):
    if mode not in ("prudent", "conseil"):
        raise ValueError("Mode de tempo inconnu.")
    return mode == "conseil"


def _valide(n):
    return isinstance(n, (int, float)) and not isinstance(n, bool) and isfinite(n)


def _secondes(n):
    if not _valide(n) or abs(n) > 3600:
        raise ValueError("Délai attendu en secondes finies.")
    return n


def _duree(l):
    debut = l.get("start", 0.)
    if _valide(debut) and _valide(l.get("end")) and l["end"] > debut:
        return l["end"] - debut
    for v in (l.get("duree"), l.get("duration"), (l.get("choix") or {}).get("duree")):
        if _valide(v) and 0 < v <= 3600:
            return v
    return None


def _estimer(ligne):
    from prosodie.debit_fr import estimer

    texte = ligne["text"]
    d = estimer(texte)
    if d["mediane_s"] and d["mots"] >= 2:
        return d["mediane_s"]
    # Le modèle de débit a été ajusté sur des groupes d'au moins deux mots.
    voyelles = len(re.findall(r"[aeiouy]+", simple(texte)))
    return max(.22, .16 + .112 * voyelles)


def _base(a, b, historique):
    """Même proposition brute que mixage.gap pour deux durées connues."""
    from timing import rythme

    meme = a["p"] == b["p"]
    _, cadence, kind = direction(b)
    q, mini, maxi = _CADRES.get(kind, _CADRES["enchaîné"])
    if kind == "enchaîné":
        q = .56 if meme else .37 if cadence == "vif" else .47
    if meme:
        mini, maxi = max(130, mini), max(190, maxi)
    da, db = _duree(a), _duree(b)
    source = "prise" if da and db else "texte"
    da, db = da or _estimer(a), db or _estimer(b)
    if rythme.tokens(a["text"]) and rythme.tokens(b["text"]):
        valeur = rythme.quantile(a["text"], b["text"], da, db, p=q,
                                 same_speaker=meme, history=historique[-6:])
    else:
        valeur = .18
    mini = max(mini, 70 - 1000 * min(da, db))
    if mini < 0:
        bord = _dernier_mot(a)
        if bord:
            mini = max(mini, -370 * bord)
            if len(a["words"]) < 2:
                mini = max(mini, -45)
    return round(max(mini, min(maxi, 1000 * valeur)) / 1000, 4), source


def _dernier_mot(ligne):
    mots = ligne.get("words")
    if not isinstance(mots, (list, tuple)) or not mots:
        return None
    if not isinstance(mots[-1], (list, tuple)) or len(mots[-1]) != 3:
        return None
    _, a, b = mots[-1]
    return b - a if _valide(a) and _valide(b) and b > a else None


def _pause_initiale(ligne):
    start = ligne.get("start", 0.)
    if not _valide(start):
        return False
    for borne in ligne.get("pauses") or ():
        if isinstance(borne, (list, tuple)) and len(borne) == 2:
            a, b = borne
            if (_valide(a) and _valide(b) and 0 <= a - start <= .68 and b - a >= .145
                    and b <= start + (_duree(ligne) or 0) + .02):
                return True
    return False


def _marge(a, b, interruption):
    """Limite basse en ms, arrondie vers la sécurité. Évite de recouvrir
    une fin non calée, une voix incertaine ou une prise trop courte."""
    da, db = _duree(a), _duree(b)
    mini = max([70 - d * 1000 for d in (da, db) if d] or [-117])
    fin, debut, sec = a.get("end"), b.get("start", 0.), b.get("dry_start")
    if all(_valide(n) for n in (fin, debut, sec)):
        mini = max(mini, 1000 * (debut - sec - fin))
    if a["p"] == b["p"]:
        return max(130, ceil(mini))
    if b.get("_retour") is not None:
        mini = max(mini, b["_retour"])
    if b.get("_apres_ecoute") is not None:
        # Un signe placé dans la phrase peut avoir été décalé vers sa fin.
        # Le même acteur ne doit pas se recouvrir à la réplique suivante.
        mini = max(mini, b["_apres_ecoute"])
    bord = _dernier_mot(a)
    if not (interruption and da and db and bord and .035 <= bord <= min(1.5, da + .02)):
        return max(0, ceil(mini))
    for ligne in (a, b):
        choix = ligne.get("choix") or {}
        cer = choix.get("cer")
        if choix.get("revoir") or (cer is not None and (not _valide(cer) or cer > .20)):
            return max(0, ceil(mini))
    if not _valide(fin):
        if not _valide(a.get("start", 0.)):
            return max(0, ceil(mini))
        fin = a.get("start", 0.) + da
    if not -.07 <= fin - a["words"][-1][2] <= .14:
        return max(0, ceil(mini))
    mots = b.get("words")
    if mots:
        if not isinstance(mots, (list, tuple)) or not isinstance(mots[0], (list, tuple)) or len(mots[0]) != 3:
            return max(0, ceil(mini))
        _, i, j = mots[0]
        if not (_valide(i) and _valide(j) and _valide(debut) and -.09 <= i - debut <= .14 and j - i >= .024):
            return max(0, ceil(mini))
    # Une réplique d'un mot peut contenir l'information décisive.
    if len(a["words"]) == 1 or a.get("accent"):
        mini = max(mini, -45)
    return ceil(max(mini, -117, -370 * bord))


def _rythme(l):
    info = l.get("rythme")
    return info if isinstance(info, Mapping) else {}


def _manuel(ligne):
    info = _rythme(ligne)
    connu = info.get("mode") == "modèle et direction" or info.get("type") in ("départ", "écoute", "fixe")
    return (ligne.get("gap") is not None and not connu) or info.get("mode") == "choix au montage"


def _verrou(avant, ligne, params, auteur, horloge):
    if not avant:
        return "depart", "Garder le repère de départ."
    if ligne.get("ecoute") or params.get("ecoute") or horloge.get("type") == "écoute":
        return "ecoute", "Le signe d’écoute garde son repère."
    if horloge.get("type") == "fixe":
        return "fixe", "Garder le délai uniforme du témoin."
    if auteur or params.get("gap") is not None:
        return "manuel", "Conserver le délai fixé au montage."
    continuite = (ligne.get("choix") or {}).get("continuite") or {}
    if ligne.get("lier") or ligne.get("continu") or continuite.get("partie") == 2:
        return "liaison", "Préserver le souffle de la prise liée."
    if avant.get("ecoute") or horloge.get("recalage_s") or horloge.get("limite"):
        return "marge", "Conserver la marge du recalage acoustique."
    return None


def _nuance(a, history):
    # Le rythme récent infléchit légèrement une proposition. Un seul grand
    # blanc ne doit pas entraîner le reste de la scène.
    recents = [v for v in history[-6:] if _valide(v) and -.25 <= v <= 1.36]
    effet = 0 if len(recents) < 3 else max(-25, min(25, (median(recents) - .18) * 150))
    debit = (a.get("choix") or {}).get("debit_fr") or {}
    ratio = debit.get("ratio_duree")
    if _valide(ratio) and not debit.get("limites"):
        effet += max(-20, min(20, (ratio - 1) * 62))
    return round(effet)


def _decider(avant, ligne, dt, params, conseil, repere, history, source, auteur, horloge):
    base = None if dt is None else round(1000 * _secondes(dt))

    def resultat(motif, raison, cible=base, confiance=0., protege=False):
        return dict(i=ligne["i"], base_ms=base, gap_ms=cible,
                    delta_ms=0 if base is None else cible - base,
                    confiance=confiance, raison=raison, motif=motif, protege=protege, source=source)

    verrou = _verrou(avant, ligne, params, auteur, horloge)
    if verrou:
        return resultat(*verrou, protege=True)
    if base is None:
        raise ValueError("Délai absent pour une entrée libre.")
    indice = lire(avant, ligne, repere, conseil, _pause_initiale(ligne))
    coupe = bool(indice and indice.motif == "interruption")
    mini = _marge(avant, ligne, coupe)
    maxi = 1360
    impose = ligne.get("entree")
    if impose in _CADRES:
        _, lo, maxi = _CADRES[impose]
        mini = max(mini, lo)
        if avant["p"] == ligne["p"] and impose == "interruption":
            maxi = max(190, mini)
    # Un chevauchement automatique n'est proposé qu'avec une intention
    # d'interrompre et un bord fiable. Les valeurs manuelles sortent plus haut.
    manque = base < mini or (impose in _CADRES and base > maxi)
    borne = max(mini, min(maxi, base))
    # Une hésitation sonore peut coexister avec une attente délibérée. De
    # même, l'auteur peut demander de chuchoter dès le dernier mot du partenaire.
    if indice and ((impose == "attente" and indice.avancer) or
                   (impose == "enchaîné" and not indice.avancer)):
        return resultat("entree", "Respecter l’entrée choisie pour cette réplique.", borne, .90 if manque else 0.)
    if not indice:
        if manque:
            return resultat("marge", "Respecter la marge de cette entrée.", borne, .90)
        return resultat("neutre", "Garder le rythme de l’échange.")
    cible = indice.cible
    if not indice.avancer:
        cible += _nuance(avant, history)
    if coupe and mini >= 0:
        cible = 0
    # Projection sur un seuil, jamais une durée ajoutée à chaque écoute.
    if not coupe:
        cible = min(base, cible) if indice.avancer else max(base, cible)
    cible = max(mini, min(maxi, cible))
    if not manque and (abs(cible - base) < 18 or (not indice.avancer and cible < base)):
        cible = base
    raison = indice.raison
    confiance = indice.confiance
    if coupe and cible > base:
        raison = "Réduire le chevauchement pour dégager le dernier mot."
    if coupe and mini >= 0:
        raison = "Viser la fin du mot sans le couvrir."
        confiance = min(.64, confiance)
    if cible == base:
        raison = "Ce délai convient déjà au jeu indiqué."
    return resultat(indice.motif, raison, cible, confiance)


def ajuster(previous, line, dt, *, params=None, mode="prudent", scene=None, history=()):
    """Conseil sur un seul délai en secondes, après mixage.gap, avant recalage.

    previous est la réplique porteuse, line associe ligne originale et métadonnées
    locales de la prise. Un appel sans scène n'exploite pas le contexte libre.
    """
    ligne = dict(line)
    ligne.setdefault("i", (previous or {}).get("i", 0) + 1)
    history = list(history or ())
    if scene:
        recent = []
        for i, passe in enumerate(scene["lines"], 1):
            if passe.get("i", i) == ligne["i"]:
                break
            if not passe.get("ecoute"):
                recent.append(passe["p"])
            if passe["p"] == ligne["p"]:
                if passe.get("ecoute"):
                    ligne["_apres_ecoute"] = _borne_ecoute(previous, passe)
                else:
                    ligne["_dernier_ton"] = direction(passe)[0]
            if passe["p"] != ligne["p"] or not passe.get("ecoute"):
                ligne.pop("_apres_ecoute", None)
        if (previous and len(recent) >= 2 and recent[-2:] == [ligne["p"], previous["p"]]
                and history and _valide(history[-1]) and _duree(previous)):
            ligne["_retour"] = 85 - 1000 * (_duree(previous) + history[-1])
    return _decider(previous, ligne, dt, params or {}, _conseil(mode),
                    contexte(scene) if scene else None, history, "mixage",
                    _manuel(ligne), _rythme(ligne))


def _index(mesures, lignes):
    if mesures is None:
        return {}
    if isinstance(mesures, Mapping):
        mesures = mesures.get("lines", mesures.get("prises", mesures))
    if isinstance(mesures, Mapping):
        paires = mesures.items()
    elif isinstance(mesures, (tuple, list)):
        paires = enumerate(mesures, 1)
    else:
        raise ValueError("Fournir une liste de prises ou une chronologie.")
    ids = {l["i"] for l in lignes}
    resultat = {}
    for cle, objet in paires:
        if objet is None:
            continue
        if _valide(objet):
            objet = {"duree": objet}
        if not isinstance(objet, Mapping):
            raise ValueError("Mesure de tempo illisible.")
        i = objet.get("i", cle)
        if isinstance(i, str) and i.isdecimal():
            i = int(i)
        if type(i) is not int:
            raise ValueError("L’indice d’une prise doit être entier.")
        if i not in ids or i in resultat:
            raise ValueError("Indice de prise inconnu ou en double.")
        for k in ("duree", "duration"):
            v = objet.get(k)
            if v is not None and (not _valide(v) or not 0 < v <= 3600):
                raise ValueError("Durée de parole attendue en secondes positives.")
        resultat[i] = objet
    return resultat


def _fusion(l, m):
    if any(k in m and m[k] != l[k] for k in ("p", "text")):
        raise ValueError(f"Réplique {l['i']} associée à une autre prise.")
    if m.get("prise") and (l.get("choix") or {}).get("name") not in (None, m["prise"]):
        raise ValueError(f"Réplique {l['i']} mesurée sur une autre sélection.")
    fusion = dict(l)
    # Une esquisse indique la durée totale du fichier et les deux bords de
    # parole. Le nombre de mots n'est pas un alignement des mots.
    if _valide(m.get("debut")) and _valide(m.get("fin")) and m["fin"] > m["debut"] >= 0:
        fusion.update(start=m["debut"], end=m["fin"])
    for cle in ("start", "end", "dry_start", "words", "pauses", "duree", "duration", "ecoute"):
        if cle in m:
            fusion[cle] = m[cle]
    if m.get("accent"):
        fusion["accent"] = m["accent"]
    axes = {k: m[k] for k in ("ton", "rythme", "entree") if isinstance(m.get(k), str)}
    fusion["direction"] = {**axes, **(l.get("direction") or {}), **(m.get("direction") or {})}
    fusion["choix"] = {**(l.get("choix") or {}), **(m.get("choix") or {})}
    if _rythme(m):
        fusion.setdefault("rythme", m["rythme"])
    return fusion


def _borne_ecoute(avant, ecoute):
    fin = (avant or {}).get("end")
    reaction = ecoute.get("end")
    if (_valide(fin) and _valide(reaction) and _valide(avant.get("start"))
            and _valide(ecoute.get("start")) and avant["start"] < ecoute["start"] < reaction <= fin):
        return ceil(1000 * (reaction + .085 - fin))
    # Sans repères globaux, seule la régie peut vérifier la place disponible.
    return 0


def proposer(scene, *, mesures=None, mode="prudent"):
    """Retourner une liste de conseils dans l'ordre du scénario normalisé.

    mesures peut être la timeline du montage, des lignes de mixage.prepare,
    une esquisse ou des durées (s). Aucun intervalle forcé n'est réécrit.
    """
    conseil = _conseil(mode)
    lignes = [{**l, "i": l.get("i", i)} for i, l in enumerate(scene["lines"], 1)]
    if len({l["i"] for l in lignes}) != len(lignes):
        raise ValueError("Indices de répliques en double.")
    index = _index(mesures, lignes)
    fusion = [_fusion(l, index.get(l["i"], {})) for l in lignes]
    repere = contexte({**scene, "lines": fusion})
    sortie, history, avant = [], [], None
    tons, ecoute, ecoules = {}, None, {}
    for l, ligne in zip(lignes, fusion):
        m = index.get(l["i"], {})
        horloge = _rythme(m) or _rythme(l)
        auteur = _manuel(l) or horloge.get("mode") == "choix au montage"
        dt = m.get("gap", l.get("gap"))
        source = "mesure" if dt is not None else "texte"
        if _manuel(l) and not _rythme(l):
            # Une latence modifiée dans l'éditeur peut être plus récente que
            # l'ancienne chronologie. Elle est prioritaire pour la préécoute.
            dt, source = l["gap"], "auteur"
        elif dt is None and ligne.get("continu"):
            dt, source = ligne["continu"]["pause"], "liaison"
        elif dt is None and avant and not ligne.get("ecoute") and not ligne.get("lier"):
            dt, source = _base(avant, ligne, history)
        ligne["_dernier_ton"] = tons.get(ligne["p"])
        if ligne["p"] in ecoules:
            ligne["_retour"] = 85 - 1000 * ecoules[ligne["p"]]
        if ecoute and ecoute["p"] == ligne["p"]:
            ligne["_apres_ecoute"] = _borne_ecoute(avant, ecoute)
        doc = _decider(avant, ligne, dt, {}, conseil, repere, history, source, auteur, horloge)
        sortie.append(doc)
        # Une écoute insérée n'est pas un nouveau tour. Une écoute dont le
        # calage a échoué est effectivement devenue la réplique précédente.
        note = ligne.get("ecoute")
        if note and (not isinstance(note, Mapping) or note.get("place", True)):
            ecoute = ligne
            continue
        if dt is not None and avant and avant["p"] != ligne["p"]:
            history.append(dt)
        # Temps écoulé depuis la fin de chaque voix, sans dépendre d'une date
        # absolue. Une interjection courte ne doit pas faire perdre les 85 ms
        # du mixeur avant le retour du même acteur.
        duree = _duree(ligne)
        if duree and dt is not None:
            ecoules = {p: duree + dt + delai for p, delai in ecoules.items()}
        else:
            ecoules = {}
        ecoules[ligne["p"]] = 0.
        tons[ligne["p"]] = direction(ligne)[0]
        avant, ecoute = ligne, None
    return sortie
