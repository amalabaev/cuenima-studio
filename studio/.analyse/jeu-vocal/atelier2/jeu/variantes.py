"""Une autre lecture ciblée dans un lot de repetition.trials, avant synthèse."""
from __future__ import annotations

from copy import deepcopy

from .indices import mots, simple
from .lecture import analyser, nuance
from .palette import LECTURES
from .propositions import _indice, _liens, amorce, protegee


def _candidats(plan, fiches, indices, disponibles):
    n = len(fiches)
    if isinstance(indices, (int, str)):
        indices = (indices,)
    limites = None if indices is None else {_indice(i, n) for i in indices}
    lies = {x for l, f in zip(plan["lines"], fiches) if l.get("lier") for x in (f.i, f.precedente)}
    vus, resultat = set(), {}
    # Le même arbitrage dans les deux lots garantit une seule prise en plus.
    for f in sorted(fiches, key=lambda r: (-r.priorite, r.i)):
        l = plan["lines"][f.i - 1]
        if f.i not in disponibles or (limites is not None and f.i not in limites):
            continue
        if (not f.priorite or f.i in lies or protegee(l, f) or l.get("amorce") or
                not LECTURES[f.intention].couleur):
            continue
        if f.priorite < 3 and len(mots(l["text"])) < 3:
            continue
        key = (f.p, f.intention)
        if limites is None and key in vus:
            continue
        resultat[f.i] = f
        vus.add(key)
        if limites is None and len(resultat) >= (len(disponibles) + 3) // 4:
            break
    return resultat


def _prelude(plan, f, eligibles):
    """Réutiliser le début réel d'une pensée, uniquement dans la même voix.

    Une phrase du partenaire ne peut jamais servir d'amorce. Un changement
    d'adresse ou de canal exclut la liaison au même titre que la prise a9.
    """
    texte = plan["lines"][f.i - 1]["text"]
    if f.i in eligibles:
        avant = plan["lines"][f.precedente - 1]["text"].strip()
        if not avant.endswith((".", "?", "!", "…")):
            avant = avant.rstrip(",;:—- ") + "."
        a, b = mots(simple(avant)), mots(simple(texte))
        if 2 <= len(a) <= 10 and len(avant) <= 48 and len(avant) + 1 + len(texte) <= 218 and a != b:
            return avant, f.precedente
    return amorce(f, texte), None


def _moteur(f, l, moteurs, preparation):
    if not preparation:
        return "vox" if "vox" in moteurs else None
    if len(moteurs) == 1:
        return next(iter(moteurs))
    if f.intention in {"declic", "embarras", "avouer"} and len(mots(l["text"])) <= 4:
        return "qwen"
    if (f.jeu_debut != f.jeu_fin or f.intention in
            {"ironie", "contenir", "donner_change", "preuve", "retenir_rire", "soulagement", "deception", "taquiner"}):
        return "vox"
    return "qwen"


def _couleur(f, l):
    couleur = LECTURES[f.intention].couleur
    if f.jeu_debut != f.jeu_fin:
        couleur = f"d’abord {nuance(f.jeu_debut)}, puis {nuance(f.jeu_fin)}"
    elif f.rythme != LECTURES[f.intention].rythme:
        couleur = nuance(f.intention)
    cadence = {"vif": "débit vif", "posé": "débit posé", "hésitant": "petite hésitation",
               "coulé": "mots liés"}.get(l.get("rythme") or f.ecrit.allure)
    return "en français, " + couleur + (", " + cadence if cadence else "")


def _derivee(base, fiche, ligne, preparation, origine):
    """a6 conserve le portrait de a1, b6 celui de b1. Aucun changement de guide."""
    moteur = base["model"]
    suffixe = "_a1" if moteur == "qwen" else "_b1"
    texte = ligne["text"]
    if (not base["id"].endswith(suffixe) or not base.get("ref") or base["p"] != fiche.p or
            base.get("texte_final") != texte or base.get("original") != texte or
            base.get("direction") != ligne.get("direction") or
            any(base.get(k) for k in ("amorce", "guide", "continuation", "pilotage_vox", "contraste", "phrases"))):
        return None
    ajout = deepcopy(base)
    ajout.update(id=base["id"][:-1] + "6", variant=6)
    if moteur == "qwen":
        # Isoler attend le texte intégral dans original et la cible dans
        # texte_final. Le fichier est rejeté si la coupe ne peut être validée.
        a = preparation
        if not a or base.get("style"):
            return None
        # Groupe séparé de a1/a2/a3 dans voix.make pour préserver leurs tirages.
        ensemble = a + " " + texte
        ajout.update(amorce=a, original=ensemble, text=ensemble, temperature=.881)
        moyen = "amorce"
    else:
        if base["text"] != texte:
            return None
        # La consigne est fermée, indépendante des mots du rôle. Ne jamais
        # la combiner avec une continuation audio ou un guide.
        ajout["style"] = _couleur(fiche, ligne)
        # Le moteur refuse les suites de plus de 240 jetons. Plafond
        # conservateur en octets pour la variante facultative sans guide.
        if len((texte + ajout["style"]).encode("utf-8")) + 2 > 240:
            return None
        moyen = "style"
    ajout["jeu_fr"] = dict(version=1, intention=fiche.intention, moyen=moyen,
                           titre=LECTURES[fiche.intention].titre)
    if origine is not None and moteur == "qwen":
        ajout["jeu_fr"]["reprise"] = origine
    return ajout


def enrichir(plan, lot, *, moteurs=("qwen", "vox"), indices=None):
    """Renvoyer une copie du lot avec au plus une alternative par réplique.

    Indiquer les moteurs de la séance entière, même pour deux lots distincts.
    Le mode automatique retient au plus un quart des répliques à refaire, arrondi au
    supérieur. Une liste explicite d'indices lève ce quota pour ces seules
    lignes, en gardant les exclusions de jeu et de compatibilité.
    """
    if isinstance(moteurs, str):
        moteurs = (moteurs,)
    moteurs = frozenset(moteurs)
    if not moteurs or not moteurs <= {"qwen", "vox"}:
        raise ValueError("Moteur de jeu inconnu.")
    if not isinstance(lot, dict) or not isinstance(lot.get("takes"), list):
        raise ValueError("Un lot de répétition est attendu.")
    sortie = deepcopy(lot)
    if not plan.get("casting") or not plan.get("id"):
        return sortie
    prises = [t for t in lot["takes"] if t.get("scene") == plan["id"]]
    disponibles = {t["line"] for t in prises if t.get("variant") == 1}
    fiches = analyser(plan)
    retenues = _candidats(plan, fiches, indices, disponibles)
    eligibles = _liens(plan["lines"], fiches)
    deja = {t["line"] for t in prises if t.get("variant") == 6 or t.get("jeu_fr")}
    noms = {t["id"] for t in lot["takes"]}
    for base in prises:
        i = base.get("line")
        if base.get("variant") != 1 or i not in retenues or i in deja:
            continue
        f, l = retenues[i], plan["lines"][i - 1]
        preparation, origine = _prelude(plan, f, eligibles)
        if base.get("model") != _moteur(f, l, moteurs, preparation):
            continue
        ajout = _derivee(base, f, l, preparation, origine)
        if ajout is None or ajout["id"] in noms:
            continue
        if any(t.get("line") == i and t.get("model") == ajout["model"] and
               t.get("text") == ajout["text"] and t.get("style") == ajout.get("style")
               and not t.get("guide") for t in prises):
            continue
        sortie["takes"].append(ajout)
        deja.add(i)
        noms.add(ajout["id"])
    return sortie
