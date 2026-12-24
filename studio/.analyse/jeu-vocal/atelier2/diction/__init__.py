"""Relecture prudente des ajouts parlés dans les prises Qwen déjà calées.

Aucun import du studio, aucun accès au moteur. Le texte reconnu est une
hypothèse. Le calage sert de second indice, jamais de preuve à lui seul.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

X = Path(__file__).resolve().parents[2]
_ID = re.compile(r"[A-Za-z0-9_-]{1,100}(?:/[A-Za-z0-9_-]{1,100})?")
_FAIBLES = set("a e eh ah ha hein oh ho bah ben euh ouh hum mh hmmm heu hm oui non "
               "je te me se ce il ils tu on la le les un une de du des que ne est et y "
               "en pas au aie as va bon c cest j l d s".split())


def _mots(texte):
    return re.findall(r"[^\W_]+", (texte or "").casefold(), flags=re.UNICODE)


def _plat(texte):
    texte = unicodedata.normalize("NFD", (texte or "").casefold().replace("œ", "oe"))
    return re.sub("[^a-z0-9]", "", texte)


def _lire(dossier, nom):
    if not isinstance(nom, str) or not _ID.fullmatch(nom):
        return {}
    try:
        data = json.loads((dossier / (nom + ".json")).read_text("utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except (OSError, UnicodeError, ValueError):
        return {}


def _sources(prise, racine):
    # Dans Qwen, avec un guide, le portrait ne fournit que l’identité vocale.
    guide = prise.get("guide")
    if guide or not (prise.get("speaker_only") or prise.get("xseul")):
        nom = guide or prise.get("ref")
        if isinstance(nom, str) and "/" in nom:
            dossier = racine / "takes"
            texte = _lire(dossier, nom).get("text")
            if texte:
                yield "guide" if guide else "référence", texte
    if prise.get("amorce") and prise.get("origin"):
        yield "amorce", prise["amorce"]


def _reprises(ajout, sources):
    """Mots entiers aux extrémités de la source, y compris les élisions."""
    surplus = "".join(ajout)
    meilleur = (0, "", "", "")
    for origine, texte in sources:
        bruts = _mots(texte)
        mots = [_plat(x) for x in bruts]
        # Un « j'sais » du guide peut être transcrit « je sais ».
        mots = ["je" if x == "j" else x for x in mots]
        for n in range(1, min(len(mots), 12) + 1):
            for cote, bloc in (("fin", mots[-n:]), ("début", mots[:n])):
                cle = "".join(bloc)
                # Les blancs CTC fluctuent. Conserver deux limites de mot.
                if len(cle) < 3 or not any(x not in _FAIBLES for x in bloc):
                    continue
                # Un « bon » ou un « c'est » commun à deux longues phrases ne
                # suffit pas pour incriminer le guide. « Toi » seul, si.
                if (len(cle) < 5 and cle != surplus) or len(cle) * 3 < len(surplus):
                    continue
                if cle not in surplus:
                    continue
                if len(cle) > meilleur[0] and any(
                    cle == "".join(ajout[i:j]) for i in range(len(ajout))
                    for j in range(i + 1, len(ajout) + 1)
                ):
                    citation = bruts[-n:] if cote == "fin" else bruts[:n]
                    citation = " ".join("je" if x == "j" else x for x in citation)
                    meilleur = len(cle), origine, cote if n < len(mots) else "intégralité", citation
    return meilleur


def _distance(a, b, limite):
    """Distance entre la réplique et ce qui reste après retrait d'un seul ajout."""
    if abs(len(a) - len(b)) > limite:
        return limite + 1
    if not limite or a == b:
        return int(a != b)
    while a and b and a[-1] == b[-1]:
        a, b = a[:-1], b[:-1]
    while a and b and a[0] == b[0]:
        a, b = a[1:], b[1:]
    if not a or not b:
        return len(a) + len(b)
    d = list(range(len(a) + 1))
    for i, y in enumerate(b, 1):
        suite = [i]
        for j, x in enumerate(a, 1):
            suite.append(min(d[j] + 1, suite[-1] + 1, d[j-1] + (x != y)))
        if min(suite) > limite:
            return limite + 1
        d = suite
    return d[-1]


def _ecarts(q):
    """Secondes hors pauses entre les pics CTC, bords inclus."""
    try:
        marques = [float(t) for c, t in q.get("marks", ()) if _plat(c)]
        if len(marques) < 2:
            return []
        bornes = [float(q["start"]), *marques, float(q["end"])]
        pauses = [(float(a), float(b)) for a, b in q.get("pauses", ())]
        return [max(0., b - a - sum(max(0., min(z, b) - max(y, a)) for y, z in pauses))
                for a, b in zip(bornes, bornes[1:])]
    except (KeyError, TypeError, ValueError):
        return []


def _candidats(attendu, mots, sources, q):
    entendu = [_plat(m) for m in mots]
    tolerance = min(3, len(attendu) // 8)
    # Une fin de référence reconnaissable autorise quelques erreurs ailleurs
    # dans la phrase, même si deux mots sont accolés dans le CTC.
    plafond = max(tolerance, min(6, len(attendu) // 5)) if sources else tolerance
    ecarts = _ecarts(q)
    delta = sum(map(len, entendu)) - len(attendu)
    for i in range(len(mots)):
        avant = "".join(entendu[:i])
        for j in range(i + 1, len(mots) + 1):
            ajout = entendu[i:j]
            bloc = "".join(ajout)
            if len(bloc) > delta + plafond:
                break
            if len(bloc) < max(3, delta - plafond):
                continue
            distinct = any(len(x) >= 3 and x not in _FAIBLES and
                           not re.fullmatch(r"[aheoumi]+", x) for x in ajout)
            # Une réplique peut repartir sur une suite de mots très courts.
            reprise = (len(ajout) >= 4 and len(bloc) >= 9 and
                       sum(not re.fullmatch(r"[aheoumi]+", x) for x in ajout) >= 2)
            if not (distinct or reprise):
                continue
            reste = avant + "".join(entendu[j:])
            cout = _distance(attendu, reste, plafond)
            if cout > plafond or len(bloc) - cout < 3:
                continue
            taille, source, cote, ancre = _reprises(ajout, sources)
            if cout > tolerance and taille < 6:
                continue
            repetition = len(bloc) >= 5 and bloc in attendu
            if cout > 1 and not (source or repetition):
                continue  # Un nom mal orthographié peut se décomposer en plusieurs mots.
            long = len(bloc) >= 6 and len(ajout) >= 2
            position = "début" if i == 0 else "fin" if j == len(mots) else "milieu"

            # Deux alignements sont possibles lorsqu'une phrase redémarre.
            # L'alignement forcé peut rester accroché à la première occurrence.
            k = len(avant)
            zone = ecarts[max(0, k - 2):k + 3]
            if repetition or taille >= 5 or long:
                zone = ecarts[max(0, k - len(bloc)):k + len(bloc) + 1]
            duree = max(zone, default=0.)
            fort = bool(source or repetition or long)
            seuil = .33 if position == "milieu" else .23
            if not fort and (duree < seuil or cout):
                continue
            if not ecarts and not (taille >= 5 or (long and not cout)):
                continue
            if ecarts and duree < .16 and not (taille >= 5 and not cout):
                continue
            niveau = 2 if fort and duree >= .22 and (not cout or taille >= 5 or repetition) else 1
            extrait = " ".join(mots[i:j])
            ou = {"début": "le début", "milieu": "le milieu", "fin": "la fin"}[position]
            if source:
                lien = {"guide": "du guide", "référence": "de la référence", "amorce": "de l’amorce"}[source]
                provenance = {"début": "du début", "fin": "de la fin", "intégralité": "de l’intégralité"}[cote]
                detail = f"reprise possible {provenance} {lien} (« {ancre} »)"
            elif repetition:
                detail = f"répétition possible de « {extrait} »"
            elif len(ajout) == 1:
                detail = f"le mot « {extrait} » semble en trop"
            else:
                detail = "plusieurs mots reconnus en trop"
            raison = f"Vérifier {ou}, {detail}"
            ordre = niveau, taille, repetition and cout <= 1, -cout, duree
            yield ordre, dict(niveau=niveau, raison=raison, extrait=extrait, position=position,
                              source=source, cote=cote, ecart_s=round(duree, 3) if ecarts else None)


def _amorce(attendu, mots, prise, q):
    """Si toute l’amorce reste audible, la reconnaissance peut perdre la réplique courte."""
    amorce = _plat(prise.get("amorce"))
    if not prise.get("origin") or len(amorce) < 7 or amorce in attendu or attendu in amorce:
        return None
    ecarts = _ecarts(q)
    if not ecarts or ecarts[0] < .40:
        return None
    for n in range(2, min(12, len(mots)) + 1):
        extrait = " ".join(mots[:n])
        if _plat(extrait) == amorce:
            return dict(niveau=1, raison=f"Vérifier le début, amorce encore reconnue (« {extrait} »)",
                        extrait=extrait, position="début", source="amorce", cote="intégralité",
                        ecart_s=round(ecarts[0], 3))
    return None


def signal(ligne, row, *, prise=None, q=None, racine=X):
    """Niveaux 0 sans signal, 1 réécoute facultative, 2 réécoute prioritaire.

    Accepte une prise de selection.charger ou une option de selection.note.
    Dans le second cas, fournir prise=meta si disponible. Le rapport de calage
    est relu à la demande. Ne modifie ni la ligne, ni la prise, ni le classement.
    """
    rien = dict(niveau=0, raison="")
    prise = prise or row.get("take") or {}
    if (prise.get("model") or row.get("modele")) != "qwen":
        return rien
    q = q or row.get("q") or {}
    attendu = _plat(ligne.get("text", ""))
    brut = q.get("heard", row.get("entendu", ""))
    if not attendu or len(_plat(brut)) - len(attendu) < 3:
        return rien
    mots = _mots(brut)
    if len(mots) > 120 or len(attendu) > 500:
        return rien
    racine = Path(racine)
    nom = row.get("name")
    q = q or _lire(racine / "qualite", nom)
    if _plat(q.get("text", ligne["text"])) != attendu:
        return rien  # Ne jamais comparer une amorce brute à sa réplique découpée.
    if _plat(q.get("heard", brut)) != _plat(brut):
        return rien  # Archive dont le calage a été remplacé.
    prise = prise or _lire(racine / "takes", nom) or row
    sources = tuple(_sources(prise, racine))
    choix = max(_candidats(attendu, mots, sources, q), key=lambda p: p[0], default=((), None))[1]
    return choix or _amorce(attendu, mots, prise, q) or rien
