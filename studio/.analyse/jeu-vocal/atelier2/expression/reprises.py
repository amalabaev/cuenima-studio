"""Réécoute facultative des départs redoublés sur les répliques Qwen.

Le chemin texte ne requiert que la bibliothèque standard. La sonde optionnelle
emploie NumPy sur moins de 0,9 s. Aucune lecture de fichier par ce module,
aucune modification du texte, du rapport de calage ou des notes.
"""
from __future__ import annotations

import math
import re
import unicodedata

__all__ = ["signal", "indice_texte"]
_MOT = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
_PARTICULES = frozenset("""
    ah ha oh ho eh he bah ben euh heu ouh oui ouais non bon hein hum mmh mh
    chut allez allo hop alors enfin oula oups aie
""".split())
_GESTES = frozenset("hesitant hesitation peur panique rire sanglot fragile".split())
_DUREE = .88


def _plat(t):
    s = unicodedata.normalize("NFD", t.casefold().replace("œ", "oe"))
    return re.sub("[^a-z0-9]", "", s)


def _jeu(ligne, prise, row):
    for element in (ligne, prise, row):
        direction = element.get("direction") or {}
        expression = element.get("expression") or {}
        geste = element.get("geste") or {}
        if not all(isinstance(e, dict) for e in (direction, expression, geste)):
            return True
        if (element.get("rire_debut") or element.get("rire_source") or
                element.get("ecoute") or geste.get("rire") or geste.get("sanglot")):
            return True
        for elt in (direction.get("rythme"), direction.get("ton"), element.get("ton"),
                    expression.get("debut"), element.get("rythme")):
            if isinstance(elt, str) and _plat(elt) in _GESTES:
                return True
        jeu = element.get("jeu")
        if isinstance(jeu, str) and re.search(
            r"\b(h[ée]sit\w*|b[ée]gai\w*|b[ée]gay\w*|balbuti\w*|recommenc\w*|"
            r"reprend|reprise|se reprend|rire|rit|riant|r[ée]p[èeé]t\w*|sanglot\w*)\b", jeu, re.I
        ):
            return True
    return False


def _calage(q, attendu):
    """Écarts entre lettres imposées, sans les espaces ni les apostrophes CTC."""
    def nombre(t):
        if type(t) not in (int, float) or not math.isfinite(t) or not 0 <= t <= 31:
            raise ValueError
        return float(t)

    debut, fin = nombre(q["start"]), nombre(q["end"])
    if not .4 <= fin - debut <= 30 or fin > nombre(q.get("d", fin)) + .01:
        return None
    marques = q["marks"]
    pauses = q.get("pauses") or []
    if (not isinstance(marques, (tuple, list)) or not 1 <= len(marques) <= 1024
            or not isinstance(pauses, (tuple, list)) or len(pauses) > 100):
        return None
    # Si une pause transcrite coupe cette zone, le départ est trop incertain.
    precedent = 0.
    for a, b in pauses:
        a, b = nombre(a), nombre(b)
        if a < precedent or b <= a or b > fin + .01 or (a < debut + .65 and b > debut):
            return None
        precedent = b

    lettres, temps = [], [debut]
    precedent = 0.
    for c, t in marques:
        t = nombre(t)
        if not isinstance(c, str) or len(c) != 1 or t < precedent or t > fin + .12:
            return None
        precedent = t
        cle = _plat(c)
        if cle:
            lettres.append(cle)
            temps.extend([max(debut, t)] * len(cle))
    if "".join(lettres) != attendu:
        return None
    ecarts = [round(b - a, 4) if b - debut <= .65 else 0.
              for a, b in zip(temps, temps[1:])]
    return debut, fin, ecarts


def _copies(mots, dit):
    """Une copie courte, parfois mal segmentée, devant la même suite intacte."""
    total = "".join(mots)
    delta = len(dit) - len(total)
    if not 3 <= delta <= 12:
        return
    for i, j in ((0, 1), (0, 2), (1, 2)):
        avant = "".join(mots[:i])
        bloc = "".join(mots[i:j])
        suite = "".join(mots[j:])
        if (len(mots) - j < 2 or len(suite) < 6 or not 3 <= len(bloc) <= 12
                or not dit.startswith(avant) or not dit.endswith(bloc + suite)):
            continue
        ajout = dit[len(avant):len(avant) + delta]
        # Ex. « bon bonjour », « ils ont yont », « ils nt yont ». La dernière
        # lecture doit conserver le groupe entier et la suite de la réplique.
        mot = ajout == bloc
        syllabe = j == i+1 and bloc.startswith(ajout) and bool(re.search("[aeiouy]", ajout))
        decoupe = (j == i+1 and ajout[-1] in "iylznts"
                   and ajout[:-1] in (bloc, bloc[1:]))
        if not (mot or syllabe or decoupe):
            continue
        yield len(avant), len(avant)+len(bloc)


def indice_texte(texte, entendu):
    """Cherche un motif graphique pour l’étude. À lui seul, il n'alerte pas."""
    if not all(isinstance(s, str) and 0 < len(s) <= 1000 for s in (texte, entendu)):
        return False
    mots = [_plat(t.group()) for t in _MOT.finditer(texte)]
    return bool(3 <= len(mots) <= 120 and "".join(mots) == _plat(texte)
                and next(_copies(mots, _plat(entendu)), None))


def _echo(mots, dit, ecarts):
    for debut, fin in _copies(mots, dit):
        ecart = max(ecarts[debut:fin+1], default=0.)
        if .24 <= ecart <= .56:
            return ecart
    return None


def _trames(np, son):
    """Spectre par plages de fréquences. Fenêtre de 20 ms, pas de 5 ms à 24 kHz."""
    trames = np.lib.stride_tricks.sliding_window_view(son, 480)[::120]
    p = abs(np.fft.rfft(trames * np.hanning(480))) ** 2
    # Un coefficient FFT couvre 50 Hz. Bande utile de 100 à 11 800 Hz.
    bornes = (2, 5, 9, 13, 18, 25, 33, 42, 54, 70, 90, 114, 152, 198, 236)
    e = np.stack([p[:, a:b].sum(axis=1) for a, b in zip(bornes, bornes[1:])], axis=1)
    p = e.sum(axis=1)
    db = 10 * np.log10((p + 1e-12) / (p.max() + 1e-12))
    z = (e + 1e-15) ** .35
    z /= np.linalg.norm(z, axis=1, keepdims=True)
    return db, z


def _avant(np, db, z, retard):
    """Essai désactivé par défaut, réglé après une erreur du lot de réserve."""
    if not .30 <= retard <= .56:
        return None
    # Part d'énergie sous 650 Hz. Une aspiration est généralement plus diffuse.
    e = z ** (1 / .35)
    grave = e[:, :3].sum(axis=1) > .8 * e.sum(axis=1)
    masque = (db > -18) & grave
    # Les centres des fenêtres de 20 ms sont décalés de deux pas.
    marque = round(retard / .005) - 2
    fronts = np.diff(np.r_[0, db < -30, 0])
    for a, b in zip(np.flatnonzero(fronts == 1), np.flatnonzero(fronts == -1)):
        if (b-a < 10 or not marque-22 <= b <= marque+6
                or b >= len(db) or db[b:b+40].max() <= -15):
            continue
        m = np.diff(np.r_[0, masque[:a], 0])
        n = max(np.flatnonzero(m == -1) - np.flatnonzero(m == 1), default=0)
        if n >= 20:
            return dict(avant_s=round(float(n)*.005, 3), blanc_s=round(float(b-a)*.005, 3))
    return None


def _mesure(np, son, separation, retard):
    db, z = _trames(np, son)
    fronts = np.diff(np.r_[0, db < -31, 0])
    meilleur = None
    for a, b in zip(np.flatnonzero(fronts == 1), np.flatnonzero(fronts == -1)):
        if not (16 <= a <= 56 and 36 <= b <= 106 and 4 <= b-a <= 38):
            continue
        if db[:a].max() < -16:
            continue
        u = np.flatnonzero(db[:a] > -21)
        if len(u) < 12 or u[0] > 8 or u[-1] - u[0] < 12:
            continue
        if separation:
            # « Y a » lu avec deux attaques vocaliques séparées par un blanc.
            if b-a >= 14 and b < len(db) and db[b:b+14].max() > -16:
                return {"blanc_s": round(float(b-a)*.005, 3)}
            continue
        i = int(u[0])
        m = np.arange(i, u[-1]+1)
        x = z[m]
        # Une voyelle stable ou un rire très régulier donne des spectres
        # semblables à tous les instants. Demander une forme qui évolue.
        moyenne = x.mean(axis=0)
        if 1. - moyenne @ moyenne < .06:
            continue
        for v in range(max(a+1, b-2), b+8):
            for ratio in (.72, .82, .91, 1., 1.10, 1.21):
                n = np.rint(v + (m-i)*ratio).astype(int)
                if (n[-1] >= len(db) or db[n].max() < -14
                        or np.mean(db[n] < -24) > .15):
                    continue
                y = z[n]
                similitude = float((x*y).sum(axis=1).mean())
                # Différence entre la comparaison alignée et la moyenne de
                # toutes les comparaisons possibles de trames des deux sons.
                gain = similitude - float(moyenne @ y.mean(axis=0))
                if similitude < .84 or gain < .07:
                    continue
                rang = similitude + gain
                if meilleur is None or rang > meilleur[0]:
                    meilleur = rang, dict(decalage_s=round((v-i)*.005, 3),
                                            similitude=round(similitude, 3),
                                            contraste=round(gain, 3))
    if meilleur:
        return meilleur[1]
    if retard and not separation:
        return _avant(np, db, z, retard)
    return None


def _sonder(lire, debut, separation, retard):
    try:
        import numpy as np
        extrait, frequence = lire(debut, _DUREE)
        if frequence != 24000 or not 9600 <= len(extrait) <= 21121:
            return None
        son = np.asarray(extrait)
        if (son.ndim != 1 or son.dtype.kind != "f" or not np.isfinite(son).all()
                or not 1.e-5 <= np.max(np.abs(son)) <= 2.):
            return None
        return _mesure(np, son, separation, retard)
    except (ImportError, OSError, ArithmeticError, TypeError, ValueError, RuntimeError):
        return None


def signal(ligne, row, *, prise=None, q=None, lire=None, avant=False):
    """Retourne 0 ou 1. Une suggestion de réécoute ne touche pas au classement.

    ligne est la réplique. row contient take et q, ou les fournir en arguments.
    lire(début_s, durée_s) est facultatif. Il fournit (mono flottant, 24000)
    pour la seule prise vérifiée et déjà autorisée par le studio. avant=True
    ajoute un essai, encore à valider sur des prises indépendantes.
    """
    rien = {"niveau": 0, "raison": ""}
    if not isinstance(ligne, dict) or not isinstance(row, dict):
        return rien
    prise = row.get("take", {}) if prise is None else prise
    q = row.get("q", {}) if q is None else q
    if not isinstance(prise, dict) or not isinstance(q, dict):
        return rien
    if (prise.get("model", row.get("modele")) != "qwen" or row.get("modele", "qwen") != "qwen"
            or prise.get("continuite") or prise.get("continuation")
            or row.get("import") or row.get("imports") or row.get("audio_prive")
            or ("p" in ligne and prise.get("p", ligne["p"]) != ligne["p"])
            or ("i" in ligne and prise.get("line", ligne["i"]) != ligne["i"])
            or (prise.get("amorce") and not prise.get("origin"))):
        return rien
    texte, brut = ligne.get("text"), q.get("heard")
    if (not all(isinstance(x, str) and 0 < len(x) <= 1000 for x in (texte, brut))
            or texte != q.get("text") or prise.get("original", texte) != texte
            or row.get("entendu", brut) != brut or _jeu(ligne, prise, row)):
        return rien
    termes = list(_MOT.finditer(texte))
    if len(termes) < 3 or len(termes) > 120:
        return rien
    mots = [_plat(t.group()) for t in termes]
    attendu, dit = _plat(texte), _plat(brut)
    if not dit or not 9 <= len(attendu) <= 500 or "".join(mots) != attendu:
        return rien
    if (mots[0] in _PARTICULES or re.fullmatch("[haeoum]+", mots[0])
            or mots[1] in {"euh", "heu", "hum"} or mots[0] == mots[1]
            or mots[1] == mots[2] or mots[:2] == mots[2:4]
            or re.search(r"[,!?.:;…—–/-]", texte[:termes[2].start()])):
        return rien
    try:
        mesures = _calage(q, attendu)
    except (KeyError, TypeError, ValueError, OverflowError):
        return rien
    if not mesures:
        return rien
    debut, fin, ecarts = mesures
    repere = texte[termes[0].start():termes[1].end()]
    if len(repere) > 40:
        return rien
    repere = " ".join(repere.split())
    local = max(ecarts[:min(9, 1 + len(mots[0] + mots[1]))])
    ecart = _echo(mots, dit, ecarts)
    indice, detail = "texte", {}
    if ecart is None:
        if not callable(lire) or not .24 <= local <= .56:
            return rien
        # Dans les cas où la reconnaissance masque la reprise, exiger une
        # ressemblance forte du texte aussi. Un mot mal reconnu ne suffit pas.
        suite = attendu[len(mots[0]):]
        if (len(suite) < 6 or not dit.endswith(suite)
                or abs(len(attendu) - len(dit)) > 1):
            return rien
        separation = (mots[0] == "y" and mots[1].startswith("a") and dit == "i" + suite
                      and .24 <= ecarts[1] <= .48)
        detail = _sonder(lire, debut, separation, ecarts[0] if avant else 0.)
        if not detail:
            return rien
        ecart = ecarts[1] if separation else local
        indice = "voyelles" if separation else "acoustique"
    if "avant_s" in detail:
        indice, ecart = "avant", ecarts[0]
        raison = f"Réécouter ce qui précède « {repere} ». Un son distinct semble audible."
    elif indice == "voyelles":
        raison = f"Réécouter « {repere} » au début. Les deux voyelles semblent séparées."
    else:
        raison = f"Réécouter le début de « {repere} ». La voix semble repartir."
    return dict(niveau=1, raison=raison, position="début", extrait=repere,
                indice=indice, ecart_s=round(ecart, 3),
                fenetre_s=[round(max(0., debut-.05), 3), round(min(fin, debut+_DUREE), 3)],
                **detail)
