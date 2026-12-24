"""Proposer un appui quand un personnage en corrige un autre. Lecture seule."""
from __future__ import annotations

import re
import unicodedata

__all__ = ["proposer"]
_MOTS = re.compile(r"\w+(?:['’‑-]\w+)*")
_NEUTRES = frozenset("""
    je j'ai j'avais j'etais tu t'as t'es vous nous il elle ils elles on ca ce c'est
    c'etait est sont suis ai as etes avez avons ont etait faut peux peut dois doit vais
    moi toi lui eux me te se y en le la les un une des du au aux de a chez pour par
    mon ma mes ton ta tes son sa ses notre nos votre vos leur leurs cet cette ces
    mien mienne tien tienne celui celle qui quoi que quel quelle quand comment pourquoi
    ou et donc ni car si oui non ouais ah eh oh ben bon euh bah merci pardon desole
    desolee deja encore aussi alors mais juste bien tres trop vraiment plutot seulement
    jamais rien sans aucun pas ne plus moins ici voila tout tous meme autre toujours
    souvent peut-etre surement volontiers ensemble dommage impossible d'accord
""".split())
_SERIES = tuple(frozenset(s.split()) for s in (
    "hier demain aujourd'hui lundi mardi mercredi jeudi vendredi samedi dimanche",
    "janvier fevrier mars avril mai juin juillet aout septembre octobre novembre decembre",
    "matin midi soir minuit", "gauche droite", "haut bas",
    "zero deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze "
    "seize vingt trente quarante cinquante soixante cent mille",
))


def _cle(s):
    s = s.lower().replace("’", "'").replace("œ", "oe")
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


def _utile(m):
    cle = _cle(m)
    nom = cle[2:] if cle[:2] in ("l'", "d'") else cle
    return (2 <= len(m) <= 25 and cle not in _NEUTRES and nom not in _NEUTRES and
            bool(re.fullmatch(r"(?:[ld]')?[a-z]+(?:-[a-z]+)*|aujourd'hui", cle)))


def _reperable(texte, mot):
    # Même marge avant le mot que dans expression.appui.candidat. Le calage
    # du mix compte aussi les formes « haut-parleur » et « haut parleur ».
    cible = re.search(r"(?<!\w)" + re.escape(mot) + r"(?!\w)", texte)
    if not cible or len(re.sub(r"\W", "", texte[:cible.start()])) < 2:
        return False
    tx = re.sub(r"\W+", " ", _cle(texte))
    terme = re.sub(r"\W+", " ", _cle(mot))
    return len(re.findall(r"(?<!\w)" + re.escape(terme) + r"(?!\w)", tx)) == 1


def _accords(*personnes):
    articles = (("la", "le"), ("sa", "son"), ("une", "un"), ("ce cet", "cet cette"))
    paires = {(x, y) for a, b in articles + personnes for x in a.split() for y in b.split()}
    return paires | {(y, x) for x, y in paires}


# « Ton frère ? / Ma sœur. » et « Pas mon frère, ma sœur. » ne changent
# pas de point de vue au même endroit.
_INTERNE = _accords(("ta", "ton"), ("ma", "mon"))
_EQUIV = _accords(
    ("tu vous", "je"), ("vous", "nous"), ("t'as", "j'ai"), ("m'as", "t'ai"), ("as avez", "ai"),
    ("ta ton votre", "ma mon"), ("tes vos", "mes"), ("toi", "moi"), ("te", "me"),
)
_PERSONNELS = set("je j'ai tu t'as t'es vous nous ma mon mes ta ton tes votre vos moi toi".split())


def _preparer(mots):
    """Rapprocher les débuts de groupe sans transformer le mot à proposer."""
    if _cle(" ".join(mots[:2])) in ("tu as", "vous avez"):
        mots = ["t'as", *mots[2:]]
    groupes = []
    for mot in mots:
        # Aligner « la robe » et « l’écharpe », garder l’article élidé à l’écran.
        if mot[:2].lower() in ("l'", "l’") and _utile(mot):
            groupes.append("le")
        groupes.append(mot)
    return groupes


def _difference(a, b, explicite=False, *, interne=False):
    """Chercher une seule substitution, en conservant les deux graphies."""
    a, b = _preparer(a), _preparer(b)
    # « Tu as ... à Paul ? » / « Je lui ai ... ».
    if not interne and a and _cle(a[0]) == "t'as" and _cle(" ".join(b[:3])) == "je lui ai":
        b = ["j'ai", *b[3:]]
        if len(a) > 3 and a[-2].lower() == "à" and a[-1][0].isupper():
            a = a[:-2]
    if not a or len(a) != len(b):
        return
    paire, commun = None, False
    for i, (avant, apres) in enumerate(zip(a, b)):
        x, y = _cle(avant), _cle(apres)
        verbe = i == 1 and (_cle(a[0]), _cle(b[0])) == ("tu", "je") and x == y + "s"
        if x == y or verbe:
            if not interne and x in _PERSONNELS:
                return
            commun |= _utile(avant)
        elif (x, y) not in (_INTERNE if interne else _EQUIV):
            if paire or not (_utile(avant) and _utile(apres)):
                return
            paire = avant, apres
    if not paire:
        return
    x, y = map(_cle, paire)
    # « Il part lundi ? / Il part seul. » n'oppose pas deux dates.
    for groupe in _SERIES:
        if x in groupe or y in groupe:
            return paire if x in groupe and y in groupe else None
    # Une demande et une contre-proposition ne constituent pas forcément
    # une correction. Garder un refus explicite ou deux valeurs comparables.
    if not explicite and len(a) > 1 and _cle(a[1]) in {"peux", "veux", "pourrais", "voudrais"}:
        return
    designe = len(a) >= 3 and _cle(a[0]) == "c'est" and _cle(a[1]) in ("le", "la", "un", "une")
    if explicite or designe or (commun and len(a) >= 3):
        return paire


_REFUS = re.compile(r"^(?:ce n['’]est |c['’]est )?pas\s+|^(?:je n['’]ai|j['’]ai) pas dit\s+", re.I)
_AFFIRME = re.compile(r"^(?:c['’]est|j['’]ai dit|on a dit)\s+", re.I)


def _negation(avant, texte):
    """Le terme refusé doit avoir été prononcé par l'autre personnage."""
    blocs = re.split(r"\s*(?:[,.;!…]+(?:\s*mais\b)?|\s+mais\b)\s*", texte, flags=re.I)
    if len(blocs) != 2:
        return
    for refus, reponse in (blocs, blocs[::-1]):
        debut = _REFUS.match(refus)
        if not debut:
            continue
        anciens = _MOTS.findall(refus[debut.end():])
        nouveaux = _MOTS.findall(_AFFIRME.sub("", reponse))
        paire = _difference(anciens, nouveaux, True, interne=True)
        if not paire and len(nouveaux) > len(anciens):
            paire = _difference(avant, _MOTS.findall(reponse), True)
        if paire and _cle(paire[0]) in map(_cle, anciens):
            return paire


def _lire(avant, apres, reprise):
    question = re.sub(r"^(?:(?:ah|bon|alors|est-ce que)\b[\s,.!…]+)*", "", avant.strip(), flags=re.I)
    # Éviter de corriger une phrase déjà terminée ou de tronquer un accent
    # écrit séparément de sa lettre, incompatible avec le champ de l'appui.
    if re.search(r"[.!?…;]", question.rstrip(" .!?…")) or any(map(unicodedata.combining, avant + apres)):
        return
    reponse = apres.strip().rstrip(" .!…")
    refus = re.match(r"^(?:(?:ah|mais|ben)\s+)?non\b[\s,.!…]+", reponse, re.I)
    if refus:
        reponse = reponse[refus.end():]
    a, b = _MOTS.findall(question), _MOTS.findall(reponse)
    ancien, nouveau = list(map(_cle, a)), list(map(_cle, b))
    if (not a or not b or "?" in apres or
            set(ancien) & {"pas", "jamais", "ne", "ni", "ou", "pourquoi", "comment", "quoi", "plus", "rien"} or
            set(nouveau) & {"oui", "ouais", "aussi", "jamais", "ni", "sans", "seulement", "plus", "rien"}):
        return
    if "pas" in nouveau:
        if nouveau.count("pas") == 1:
            return _negation(a, reponse)
        return
    if not (refus or question.endswith("?")) or re.search(r"[,.;!…]", reponse):
        return
    if "et" in nouveau or "ne" in nouveau or "mais" in nouveau:
        return
    # « Tu viens jeudi ? / Non, vendredi. » Une seule date possible.
    if refus and (len(b) == 1 or (len(b) == 2 and nouveau[0] in {"a", "en", "le", "pour"})):
        for groupe in _SERIES:
            if nouveau[-1] in groupe:
                sources = [m for m in a if _cle(m) in groupe]
                return _difference(sources, b[-1:])
    # La même phrase revient immédiatement après « Et ta ... aussi ? ».
    if reprise and ancien[0] == "et" and ancien[-1] == "aussi" and len(ancien) == 4:
        if (len(b) >= 3 and ancien[1] in {"ton", "ta", "tes", "son", "sa", "votre", "vos"}
                and (ancien[1], nouveau[-2]) in _EQUIV):
            return _difference(a[1:-1], b[-2:], True)
        return
    return _difference(a, b, bool(refus and len(b) >= 3))


def _proche(avant, apres):
    return (avant.get("p") and apres.get("p") and avant["p"] != apres["p"]
            and not (avant.get("ecoute") or apres.get("ecoute"))
            and apres.get("entree") != "suspendu" and (apres.get("gap") or 0) <= 1.5
            and avant.get("geste") != "fin" and apres.get("geste") != "decroche")


def _laisser(jeu):
    """Une consigne peut exclure un appui même quand le champ est libre."""
    jeu = _cle(jeu or "").replace("'", " ")
    geste = r"(?:insist|appu|accent|soulign|corrig|rectifi|effet)\w*"
    return re.search(
        r"\b(?:confirme|acquiesce|a l identique|repetition voulue|se contente de repeter|(?:recite|complete|continue|poursuit) "
        r"(?:la|sa) liste|(?:appuie|insiste) sur [«\"“]|"
        rf"(?:sans|aucune?|pas|evite de|refuse de)\s+(?:\w+\s+){{0,4}}{geste}\b|"
        rf"ne?\s+(?:\w+\s+){{0,2}}{geste}\s+pas\b)", jeu)


def proposer(scene, *, candidat=None):
    """Renvoyer des {i, mot, raison}, à partir de 1. Aucun choix automatique.

    Pour tenir compte de l'installation locale, le studio peut passer
    candidat=atelier2.expression.appui.candidat. Par défaut, analyse du texte seul.
    """
    if re.search(r"\b(?:essais|lectures|repliques) independant", _cle(scene.get("context") or "")):
        return []
    lignes, resultat = scene["lines"], []
    for n in range(1, len(lignes)):
        a, b = lignes[n-1:n+1]
        if not _proche(a, b) or any(b.get(k) for k in
                ("accent", "modele_jeu", "contraste", "pilotage_vox", "lier", "appui_vocal")):
            continue
        if _laisser(b.get("jeu")):
            continue
        precedent = lignes[n-2] if n >= 2 else None
        reprise = bool(precedent and precedent["p"] == b["p"] and _proche(precedent, a)
                       and "?" not in precedent["text"]
                       and _MOTS.findall(_cle(precedent["text"])) == _MOTS.findall(_cle(b["text"])))
        paire = _lire(a["text"], b["text"], reprise)
        if not paire:
            continue
        source, mot = paire
        termes = _MOTS.findall(a["text"])
        avant = list(map(_cle, termes))
        if avant.count(_cle(source)) != 1 or _cle(mot) in avant or not _reperable(b["text"], mot):
            continue
        if candidat is not None and not candidat(dict(b, accent=mot)):
            continue
        source = termes[avant.index(_cle(source))]
        lien = "répond cette fois à" if reprise else "répond à"
        resultat.append(dict(i=n+1, mot=mot, raison=f"« {mot} » {lien} « {source} »."))
    return resultat
