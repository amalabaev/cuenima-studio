"""Préparer la prononciation française en conservant le texte livré tel quel."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass

from .catalogue import DEFAUT, VOIX

TONS = ("conversation", "confidence", "tendre", "ironique", "sourire", "doute",
        "agacement", "appel", "fragile", "retenue", "professionnel", "surprise")
CADENCES = ("coulé", "vif", "posé", "hésitant")
PETITS = ("zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit",
          "neuf", "dix", "onze", "douze", "treize", "quatorze", "quinze", "seize")
DIZAINES = ("", "", "vingt", "trente", "quarante", "cinquante", "soixante")
MOTS = re.compile(r"[^\W_]+(?:['-][^\W_]+)*")
MURMURE = re.compile(r"\b(?:mm+h*|hm+h*|mhm+|mh+)\b", re.I)
CHIFFRES = re.compile(r"(?<!\w)([0-9]{1,9})(?:[,.]([0-9]{1,3}))?"
                      r"(?:\s*(€|%|°[Cc]?|(?:eur|euros?|min|sec|km|kg|cm|mm|m|g|ml)\b))?(?!\w)", re.I)
UNITES = {"€": "euro", "euro": "euro", "euros": "euro", "km": "kilomètre",
          "min": "minute", "kg": "kilo", "eur": "euro", "sec": "seconde",
          "cm": "centimètre", "mm": "millimètre", "m": "mètre", "g": "gramme",
          "ml": "millilitre", "°": "degré", "°c": "degré"}
HEURE = re.compile(r"(?<!\w)([0-9]|[01][0-9]|2[0-3])\s*(?:h\s*([0-5][0-9])?|:([0-5][0-9]))(?!\w)", re.I)
PONCTUATION = str.maketrans({"’": "'", "‘": "'", "ʼ": "'", "‑": "-", "‐": "-",
                             "«": "", "»": "", "“": "", "”": "", '"': "",
                             "—": ",", "–": ",", ";": ",", ":": ",", "&": " et "})


def nombre(n: int, feminin=False, suivi=False) -> str:
    if n == 1 and feminin:
        return "une"
    if n <= 16:
        return PETITS[n]
    if n < 20:
        return "dix-" + PETITS[n - 10]
    if n < 80:
        d = min(6, n // 10)
        reste = n - 10 * d
        lien = " et " if reste in (1, 11) else "-"
        return DIZAINES[d] + (lien + nombre(reste, feminin) if reste else "")
    if n < 100:
        return "quatre-vingt" + (("-" + nombre(n - 80, feminin)) if n != 80 else ("" if suivi else "s"))
    if n >= 1_000_000:
        compte, reste = divmod(n, 1_000_000)
        tete = nombre(compte) + (" million" if compte == 1 else " millions")
        return tete + (" " + nombre(reste, feminin) if reste else "")
    base = 1000 if n >= 1000 else 100
    compte, reste = divmod(n, base)
    tete = "" if compte == 1 else nombre(compte, suivi=True) + " "
    unite = "mille" if base == 1000 else ("cents" if compte > 1 and not reste and not suivi else "cent")
    return tete + unite + (" " + nombre(reste, feminin, suivi) if reste else "")


def _heure(m):
    h = int(m[1])
    minutes = int(m[2] or m[3] or "0")
    mot = "minuit" if not h else nombre(h, True) + (" heure" if h == 1 else " heures")
    return mot + (" " + nombre(minutes, True) if minutes else "")


def _valeur(m):
    chiffres, dec, suffixe = m.groups()
    uni = UNITES.get((suffixe or "").lower())
    n = int(chiffres)
    fem = uni in ("minute", "seconde") or bool(re.match(
        r"\s+(?:minutes?|secondes?|heures?|fois|semaines?|années?|personnes?)\b",
        m.string[m.end():], re.I))
    if len(chiffres) > 1 and chiffres.startswith("0") and not dec and not suffixe:
        return " ".join(PETITS[int(i)] for i in chiffres)
    debut = nombre(n, fem)
    if dec and uni == "euro" and len(dec) <= 2:
        cents = int(dec.ljust(2, "0"))
        return (debut + (" euros" if n > 1 else " euro") +
                ((" " + nombre(cents) + (" centimes" if cents > 1 else " centime")) if cents else ""))
    if dec:
        debut += " virgule " + " ".join(PETITS[int(i)] for i in dec)
    if uni:
        liaison = " d’" if n and not n % 1_000_000 and not dec and uni == "euro" else " "
        return debut + liaison + uni + ("s" if n > 1 else "")
    return debut + (" pour cent" if suffixe == "%" else "")


def graphie(texte):
    """Les apostrophes typographiques, chiffres et trois points perturbent le modèle français."""
    t = unicodedata.normalize("NFC", texte)
    t = re.sub(r"(?<!\w)[0-9]{1,3}(?:[ \u00a0\u202f][0-9]{3}){1,2}(?!\w)",
               lambda m: "".join(m[0].split()), t)
    t = " ".join(t.split())
    t = re.sub(r"(?<!\w)[−-](?=\d)", "moins ", t)
    t = re.sub(r"(?<!\w)\+(?=\d)", "plus ", t)
    t = HEURE.sub(_heure, t)
    t = CHIFFRES.sub(_valeur, t)
    t = t.translate(PONCTUATION)
    t = re.sub(r"\.{2,}", "…", t)
    t = re.sub(r"…\s*(?=[?!])", "", t)
    t = re.sub(r"[?!.]*\?[?!.]*", " ?", t)
    t = re.sub(r"!+", " !", t)
    t = re.sub(r"\s*([,.])\s*", r"\1 ", t)
    t = re.sub(r"[, ]+(?=[.!?])", " ", t)
    t = re.sub(r"\bM\.\s+(?=[A-ZÀ-Ö])", "Monsieur ", t)
    t = re.sub(r"\bMme\.?\s+", "Madame ", t)
    t = re.sub(r"\b(?:euh+|heu+)\b", "euh", t, flags=re.I)
    # « Ben » isolé était lu comme un prénom anglais. Enchaîner « bon ben »
    # évite également de doubler la seconde syllabe.
    t = re.sub(r"^ben(?=\s*[.?!…]*$)", "bain", t, flags=re.I)
    t = re.sub(r"^bon,\s*ben(?=\s*[.?!…]*$)", "bon ben", t, flags=re.I)
    return " ".join(t.split()).strip(" ,")


def _terminer(t):
    t = t.strip(" ,…")
    if not t:
        return ""
    t = t[0].upper() + t[1:]
    return t if t.endswith((".", "?", "!")) else t + "."


def _axe(ligne, cle, options, defaut):
    for d in (ligne, ligne.get("direction") or {}):
        if not isinstance(d, dict):
            raise ValueError("Indications de jeu illisibles.")
        v = d.get(cle)
        if v in (None, "", "auto"):
            continue
        if v not in options:
            raise ValueError(f"Indication de {cle} inconnue.")
        return v
    return defaut


@dataclass(frozen=True)
class Replique:
    p: str
    texte: str
    voix: str
    variante: int
    ton: str
    rythme: str
    garder_pauses: bool
    parties: tuple[str, ...]
    hum: bool

    @property
    def prononce(self):
        return " ".join(self.parties)

    @property
    def mots(self):
        return len(MOTS.findall(self.prononce))

    def seed(self, k=0, reprise=0):
        if self.hum:
            # Prises courtes écoutées en français. Les points et les questions ont
            # des départs différents. L’intonation de la question reste montante.
            banque = {
                "paul": ((33724, 3223, 491, 38715), (3223, 33724, 44389, 991)),
                "estelle": ((38715, 44389, 3223, 33724), (33724, 44389, 38715, 491)),
                "caro_davy": ((2188, 44389, 33724, 3223), (2188, 38715, 33724, 3223)),
                "anna": ((38715, 491, 991, 3223), (38715, 991, 3223, 44389)),
                "marius": ((991, 2188, 44389, 3223), (3223, 38715, 991, 44389)),
            }
            rang = (self.variante + reprise) % 4
            return banque[self.voix][int("?" in self.prononce)][rang]
        # Ces interjections peuvent continuer jusqu'à la fin du bloc de parole.
        # Un départ déjà écouté évite les longues voyelles sur la première prise.
        court = self.parties[k].lower().strip(" .!?")
        if self.variante == 0 and not reprise and court in ("ah", "oh", "euh", "bain", "bon ben"):
            if court == "euh" or (court == "ah" and self.voix in ("marius", "caro_davy")):
                return 33724
            if court == "oh" and self.voix == "estelle":
                return 38715
            return 3223
        cle = f"{self.voix}|{self.prononce}|{self.ton}|{self.variante}|{k}|{reprise}"
        return int.from_bytes(hashlib.sha256(cle.encode("utf8")).digest()[:4], "little")


def preparer(ligne, voix=None, variante=0):
    if (not isinstance(ligne, dict) or not isinstance(ligne.get("p"), str)
            or ligne.get("p") not in DEFAUT):
        raise ValueError("Préciser le personnage I, L ou M dans le champ p.")
    texte = ligne.get("text")
    if (not isinstance(texte, str) or not 1 <= len(texte) <= 210
            or not any(c.isalpha() or c.isdigit() for c in texte)):
        raise ValueError("Prévoir une réplique lisible de 1 à 210 caractères.")
    if any(c in texte for c in ("\0", "<", ">", "{", "}", "\u202e")) or texte.strip().startswith(("(", "[")):
        raise ValueError("Réserver le champ de texte aux paroles.")
    p = ligne["p"]
    voix = DEFAUT[p] if voix is None else voix
    if voix not in VOIX:
        raise ValueError("Choisir une voix du catalogue local.")
    if type(variante) is not int or not 0 <= variante < 2**31:
        raise ValueError("La variante doit être un nombre entier positif ou nul.")
    t = graphie(texte)
    hum = bool(MURMURE.fullmatch(t.strip(" .!?…,")))
    t = MURMURE.sub("hum", t)
    parties = [_terminer(b) for b in t.split("…") if MOTS.search(b)]
    if hum:
        parties = ["Hum ?" if "?" in t else "Hum."]
    if not parties or len(parties) > 8 or len(t) > 480:
        raise ValueError("Réplique trop fragmentée ou trop longue une fois prononcée.")
    ton = _axe(ligne, "ton", TONS, "conversation")
    rythme = _axe(ligne, "rythme", CADENCES, "hésitant" if "…" in t else "coulé")
    return Replique(p, texte, voix, variante, ton, rythme,
                    ligne.get("garder_pauses") is True, tuple(parties), hum)
