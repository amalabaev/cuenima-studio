"""Données de sélection et mesures locales. Aucun calcul de voix ni accès réseau."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import re
import unicodedata
from zipfile import BadZipFile

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
_NOM = re.compile(r"[a-zA-Z][\w-]{0,59}/[a-zA-Z][\w-]{0,59}")


def lettres(texte):
    s = unicodedata.normalize("NFD", str(texte).casefold().replace("œ", "oe"))
    return "".join(x for x in s if x.isalnum())


def nombre(x, sinon=None):
    return float(x) if isinstance(x, (int, float)) and math.isfinite(x) else sinon


def unite(x):
    if x is None:
        return None
    try:
        v = np.asarray(x, dtype=np.float32)
    except (TypeError, ValueError, OverflowError):
        return None
    if v.ndim != 1 or not 2 <= v.size <= 32768 or not np.isfinite(v).all():
        return None
    norme = float(np.linalg.norm(v))
    return v / norme if math.isfinite(norme) and norme > 1e-7 else None


def _local(nom):
    # Une clé de prise est un couple de noms de production, jamais un chemin libre.
    return (isinstance(nom, str) and _NOM.fullmatch(nom) and
            all(not Path(x).is_reserved() for x in nom.split("/")))


def _json(dossier, nom):
    if not _local(nom):
        return {}
    try:
        d = json.loads((RACINE / dossier / (nom + ".json")).read_bytes())
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def empreintes(noms):
    """Même ordre que l'index de identite.enregistrer, en lecture seule."""
    lots = {}
    for nom in noms:
        if _local(nom):
            lot, cle = nom.split("/")
            lots.setdefault(lot, set()).add(cle)
    resultat = {}
    for lot, cles in lots.items():
        try:
            with np.load(RACINE / "empreintes" / (lot + ".npz"), allow_pickle=False) as d:
                index = json.loads(str(d["index"]))
                x = d["x"]
                if (not isinstance(index, dict) or x.ndim != 2 or len(x) != len(index)
                        or x.dtype.kind != "f"):
                    continue
                for k, v in zip(index, x):
                    if k in cles and (code := unite(v)) is not None:
                        resultat[lot + "/" + k] = code
        except (OSError, KeyError, TypeError, ValueError, BadZipFile, EOFError):
            continue
    return resultat


def centrer(brut, voix):
    """Reproduire la base utilisée par identite.banque sans importer les moteurs."""
    ancres = {p: brut[k] for p, k in voix.items() if k in brut}
    if len({voix[p] for p in ancres}) < 2 or len({len(v) for v in ancres.values()}) != 1:
        return {}, {}
    centre = np.mean(list(ancres.values()), axis=0)
    codes = {}
    for k, v in brut.items():
        if v.shape == centre.shape and (x := unite(v - centre)) is not None:
            codes[k] = x
    return codes, {p: codes[voix[p]] for p in ancres if voix[p] in codes}


@dataclass(eq=False, slots=True)
class Prise:
    nom: str
    ref: str
    duree: float
    hz: float
    fin: float | None
    cout: float
    cer: float
    avertissements: set
    motifs: dict
    q: dict
    z: dict
    code: np.ndarray | None
    portrait: float | None
    marge: float | None
    signature: str = ""
    groupe: str = ""
    partie: int = 0
    speciale: bool = False
    incompatible: bool = False
    importee: bool = False
    diction: list = field(default_factory=list)
    timbre: list = field(default_factory=list)
    registre: list = field(default_factory=list)
    pairs: float | None = None
    fiable: bool = False
    risque: float = 0.0

    @property
    def alertes(self):
        return self.diction + self.timbre + self.registre


@dataclass(eq=False, slots=True)
class Ligne:
    source: dict
    i: str
    role: str
    ton: str
    taille: int
    reference: str
    bloquee: bool
    archive: bool
    dependante: bool
    prises: list = field(default_factory=list)
    actuelle: Prise | None = None


def _profil_par_role(lignes, voix):
    profils = dict(voix or {})
    # Sans table de distribution, ne déduire un profil que si les variantes
    # ordinaires sont unanimes. Une ancienne scène peut mélanger plusieurs voix.
    for p in dict.fromkeys(l["p"] for l in lignes):
        if p in profils:
            continue
        refs = {o.get("ref") for l in lignes if l["p"] == p
                and l.get("direction", {}).get("ton") != "confidence"
                for o in l.get("options", []) if o.get("modele") != "import"
                and not o.get("contraste") and o.get("ref")
                and o.get("var") not in (10, 11)}
        if len(refs) == 1:
            profils[p] = refs.pop()
    return {p: r for p, r in profils.items() if isinstance(r, str) and r}


def bonus_jeu(o):
    """Une prise correcte peut coûter moins de zéro après les bonus de jeu.

    Vérifier la décomposition du coût sans modifier les valeurs de classement.
    Les notes historiques incomplètes ou incohérentes restent hors conseil.
    """
    montant = o.get("cout")
    m = o.get("motifs")
    if (o.get("modele") != "qwen" or o.get("var") not in (12, 13)
            or not isinstance(o.get("expression"), dict) or not o["expression"].get("debut")
            or type(montant) not in (float, int) or nombre(montant) is None or montant >= 0
            or not isinstance(m, dict)):
        return False
    permis = {"jeu demandé", "inflexion demandée", "jeu audible"}
    if any(type(n) not in (float, int) or nombre(n) is None or (n < 0 and k not in permis)
           for k, n in m.items()):
        return False
    # Les contributions sont enregistrées au millième près.
    return m.get("jeu demandé", 0) < 0 and abs(sum(m.values()) - montant) < .006


def _prise(l, o, entree, codes, ancres, profils, roles):
    nom = o["name"]
    duree = nombre(o.get("duree"), 0.0)
    importee = o.get("modele") == "import"
    # Les trois fichiers annexes ne sont pas nécessaires pour chaque prise.
    # On complète seulement les colonnes absentes des sélections du studio.
    if entree is None:
        m = _json("performance", nom)
        q = _json("qualite", nom) if l.dependante or l.taille <= 7 else {}
        special = (l.source.get("contraste") or l.source.get("pilotage_vox")
                   or l.source.get("lier") or nombre(o.get("var"), -1) >= 7)
        prise = _json("takes", nom) if special and not importee else {}
        t, fourni = {}, None
    else:
        m, q = entree.get("m") or {}, entree.get("q") or {}
        prise, t = entree.get("take") or {}, entree.get("t") or {}
        importee = importee or prise.get("model") == "import"
        fourni = None if importee else unite(entree.get("_code"))
    code = None if importee else (fourni if fourni is not None else codes.get(nom))
    similitudes = {}
    if fourni is not None and t.get("methode") == "portrait":
        similitudes = {p: nombre(a) for p, a in t.get("cos", {}).items() if nombre(a) is not None}
    elif code is not None:
        similitudes = {p: float(code @ x) for p, x in ancres.items() if x.shape == code.shape}
    portrait = similitudes.get(l.role)
    autres = [a for p, a in similitudes.items() if p in roles and p != l.role
              and (not profils.get(p) or profils[p] != profils.get(l.role))]
    marge = portrait - max(autres) if portrait is not None and autres else None
    lien = o.get("continuite") or prise.get("continuite") or {}
    # Un numéro de WAV importé n'est jamais un code de jeu ou de liaison.
    var = None if importee else o.get("var", prise.get("variant"))
    groupe, partie = lien.get("groupe", ""), lien.get("partie", 0)
    ref = o.get("ref", prise.get("ref", ""))
    cout = nombre(o.get("cout"))
    cer = nombre(o.get("cer", q.get("cer")))
    invalide = (
        cout is None or (cout < 0 and not bonus_jeu(o)) or cer is None or cer < 0 or duree <= 0
        or (importee != (l.source["choix"].get("modele") == "import"))
        or (not importee and l.reference and ref != l.reference)
        or (prise.get("p") and prise["p"] != l.role)
        or (prise.get("ref") and prise["ref"] != ref)
        or (o.get("ton") and o["ton"] != l.ton)
        or (q.get("text") and lettres(q["text"]) != lettres(l.source["text"]))
        or abs(nombre(m.get("duree"), duree) - duree) > .015
        or ((groupe or partie or var == 9) and not (groupe and partie in (1, 2)))
        or (prise.get("model") == "vox" and prise.get("style")
            and (prise.get("guide") or prise.get("continuation")))
    )
    # Les prises contrastées et le pilotage avancé restent dans la liste complète.
    # En leur absence dans un ancien export, réserver également les numéros dédiés.
    speciale = bool(o.get("contraste") or prise.get("contraste") or var in (10, 11)
                    or o.get("pilotage_vox") or prise.get("pilotage_vox")
                    or prise.get("pilotage_trace") or (var == 7 and o.get("modele") == "vox"))
    q = dict(q)
    if "entendu" in o:
        q.setdefault("heard", o["entendu"])
    z = dict(m.get("mesures") or {})
    if "blancs" in m:
        # Un segment non voisé peut encore contenir une consonne. Seuls les
        # creux détectés sur l'énergie du son sec comptent ici comme silences.
        z["pause_max_ms"] = max((1000 * (b - a) for a, b in m["blancs"]), default=0.)
    return Prise(nom, ref, duree, nombre(o.get("pitch"), 0.), nombre(o.get("fin")),
                 cout if cout is not None else 1.e5, cer if cer is not None else 1.,
                 set(o.get("revoir") or ()), o.get("motifs") or {}, q, z,
                 code, portrait, marge, m.get("sig") or q.get("sig") or "", groupe, partie,
                 speciale, bool(invalide), importee)


def preparer(sel, groups=None, *, voix=None, force=None, archives=None):
    lignes = sel["lines"]
    profils = _profil_par_role(lignes, voix)
    roles = {l["p"] for l in lignes}
    actifs = {str(k) for k in (force or {})}
    conserves = {str(k) for k in (archives or {})}
    entrees = {}
    for (scene, i), pool in (groups or {}).items():
        if scene == sel.get("id"):
            for r in pool:
                entrees[str(i), r["name"]] = r
    absents = {o["name"] for l in lignes for o in l.get("options", [])
               if o.get("modele") != "import"
               and entrees.get((str(l["i"]), o["name"]), {}).get("_code") is None}
    codes, ancres = ({}, {})
    if absents and len(set(profils.values())) >= 2:
        codes, ancres = centrer(empreintes(absents | set(profils.values())), profils)
    resultat = {}
    for j, d in enumerate(lignes):
        i, p = str(d["i"]), d["p"]
        if i in resultat:
            raise ValueError("Identifiant de réplique en double.")
        choix = d["choix"]
        ton = d.get("direction", {}).get("ton") or choix.get("ton", "")
        ref = profils.get(p) or choix.get("ref", "")
        # En murmure le studio peut autoriser un portrait de souffle distinct.
        if ton == "confidence":
            ref = choix.get("ref") or ref
        if choix.get("modele") == "import":
            ref = ""
        ecoute = bool(d.get("ecoute") or (j + 1 < len(lignes) and lignes[j + 1].get("ecoute")))
        l = Ligne(d, i, p, ton, len(lettres(d["text"])), ref, i in actifs, i in conserves, ecoute)
        vus = set()
        for o in [*d.get("options", []), choix]:
            nom = o["name"]
            if nom in vus:
                continue
            vus.add(nom)
            r = _prise(l, o, entrees.get((i, nom)), codes, ancres, profils, roles)
            l.prises.append(r)
            if nom == choix["name"]:
                l.actuelle = r
        resultat[i] = l
    return list(resultat.values())
