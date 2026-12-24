"""N'ouvrir que les pistes sèches produites par le studio pour ses voix fictives."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
import stat

from . import _references

X = Path(__file__).resolve().parents[2]
RACINE = X / "takes"
ROLES = ("I", "L", "M")
MOTEURS = ("vox", "qwen")
_SCENE = r"s\d{6}_\d{6}_[0-9a-f]{4}"
_LOT = re.compile(rf"({_SCENE})_([qv])p?")
_ATELIER = re.compile(r"em[0-9]{2,3}[a-z]{1,3}|nuances|murmure|dictionJeu|contreJeu")
_ANCRE = re.compile(rf"portraits/essai_[ILM]_[dv][0-9]{{1,2}}|age/mamie_[0-9]{{2}}_[dv]|partenaire_{_SCENE}/essai_[1-4]")
_CLE = re.compile(r"([A-Za-z][a-zA-Z0-9_-]{0,59})/([a-zA-Z0-9_-]{1,105})")
_PRIVE = {"import", "imports", "importee", "import_audio", "source_audio", "audio_prive",
          "depot", "fichier_importe", "microphone", "enregistrement", "wav", "_wav",
          "audiopath", "fichier_audio", "path", "private", "prive"}
_INTERDIT = re.compile(r"con|aux|nul|prn|com[0-9]|lpt[0-9]", re.I)


@dataclass(frozen=True, slots=True)
class Piste:
    cle: str
    chemin: Path
    frequence: int
    duree: float
    source: str
    ligne: int
    role: str
    moteur: str
    empreinte: tuple


def _etat(p, dossier=False):
    s = p.lstat()
    if (stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 0x400
            or (not stat.S_ISDIR(s.st_mode) if dossier else not stat.S_ISREG(s.st_mode))
            or (not dossier and s.st_nlink != 1)):
        raise ValueError("Lien, redirection ou nature de fichier inattendue.")
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns


def _prive(d):
    if not isinstance(d, dict) or _PRIVE.intersection(d):
        return True
    # Toute origine explicite inconnue est exclue, même si un nom de synthèse
    # a aussi été fourni. Les modèles autorisés sont vérifiés sur la fiche.
    if any(d.get(k) not in (None, "", "studio", "synthese", "vox", "qwen", "design")
           for k in ("origine", "source")):
        return True
    return any(str(d.get(k, "")).strip().lower() in ("import", "wav", "prive", "privé")
               for k in ("modele", "model"))


def _fiche(cle, portrait=False, chaine=()):
    if not isinstance(cle, str) or not (parties := _CLE.fullmatch(cle)):
        return None
    lot, nom = parties.groups()
    if _INTERDIT.fullmatch(nom):
        return None
    production = _LOT.fullmatch(lot)
    if portrait:
        if not _ANCRE.fullmatch(cle):
            return None
    elif not production and not _ATELIER.fullmatch(lot) and not (lot == "jeu2" and chaine):
        return None
    if lot == "jeu2":
        from ..expression.souvenirs import PORTRAITS
        if nom not in PORTRAITS:
            return None
    _etat(RACINE, True)
    _etat(RACINE / lot, True)
    p = RACINE / lot / (nom + ".json")
    signature = _etat(p)
    if not 2 < signature[2] <= 131_072:
        return None
    d = json.loads(p.read_text("utf-8-sig"))
    if (_prive(d) or d.get("id") != nom or d.get("p") not in ROLES
            or d.get("sr") not in (16000, 22050, 24000, 32000, 44100, 48000)
            or type(d.get("duration")) not in (int, float) or not .12 < d["duration"] <= 12):
        return None
    reduite = not any(c in d for c in ("seed", "line", "batch"))
    if not reduite and (type(d.get("seed")) is not int or type(d.get("line")) is not int
                        or d["line"] < 1 or not isinstance(d.get("batch"), list)
                        or nom not in d["batch"]):
        return None
    if reduite and lot != "jeu2" and cle not in _references.REFERENCES:
        return None
    if portrait:
        if d.get("model") not in ("vox", "design") or d.get("ref") or d.get("guide") or d.get("origin"):
            return None
    elif chaine and d.get("model") == "design":
        if d.get("ref") or d.get("guide") or d.get("continuation"):
            return None
    elif d.get("model") not in MOTEURS or d.get("continuation"):
        return None
    if production:
        scene, code = production.groups()
        if d.get("scene") != scene or (d["model"] == "vox") != (code == "v"):
            return None
        if d.get("origin") and d["origin"] != scene + "_" + code:
            return None
        lettre = "b" if code == "v" else "a"
        if not re.fullmatch(rf"{scene}_{d['line']:02d}_{lettre}\d{{1,3}}", nom):
            return None
    elif d.get("scene") != lot or d.get("origin"):
        return None
    if reduite or cle in _references.REFERENCES or lot == "jeu2":
        if not _references.valide(cle, d, reduite, p.with_suffix(".wav"), _etat):
            return None
    # Certains personnages sont dirigés par une autre synthèse du même
    # catalogue. Pour les guides publics, contrôler aussi les empreintes audio.
    if d.get("guide"):
        if cle in chaine or len(chaine) >= 5:
            return None
        est_portrait = isinstance(d["guide"], str) and bool(_ANCRE.fullmatch(d["guide"]))
        guide = _fiche(d["guide"], portrait=est_portrait, chaine=chaine + (cle,))
        if not guide or (not est_portrait and guide[0]["model"] != "design"
                         and guide[0].get("ref") != d.get("ref")):
            return None
    return d, signature, p.with_suffix(".wav")


def _piste(cle, doc, signature, chemin):
    audio = _etat(chemin)
    if not 44 < audio[2] <= 3_000_000:
        return None
    return Piste(cle, chemin, doc["sr"], doc["duration"], doc["scene"], doc.get("line", 0),
                 doc["p"], doc["model"], (signature, audio))


def portrait(cle):
    v = _fiche(cle, portrait=True)
    return _piste(cle, *v) if v else None


def option_possible(ligne, option):
    if _prive(ligne) or _prive(option):
        return False
    role, nom = ligne.get("p"), option.get("name")
    if role not in ROLES or not isinstance(nom, str) or option.get("modele") not in MOTEURS:
        return False
    if "model" in option and option["model"] != option["modele"]:
        return False
    if _prive(option.get("take", {})) or option.get("continuation"):
        return False
    if option.get("guide") and (not isinstance(option["guide"], str) or not _CLE.fullmatch(option["guide"])):
        return False
    morceaux = _CLE.fullmatch(nom)
    if not morceaux or not (_LOT.fullmatch(morceaux[1]) or _ATELIER.fullmatch(morceaux[1])):
        return False
    ref = option.get("ref")
    return isinstance(ref, str) and bool(_ANCRE.fullmatch(ref))


def candidate(ligne, option, ancre, scene=None):
    if not option_possible(ligne, option) or option["ref"] != ancre:
        return None
    v = _fiche(option["name"])
    if v is None:
        return None
    d, signature, p = v
    if d.get("ref") != ancre or d["model"] != option["modele"] or d["p"] != ligne["p"]:
        return None
    if option.get("guide") and option["guide"] != d.get("guide"):
        return None
    # Une archive peut être replacée à un autre numéro, jamais à un autre timbre.
    if d["scene"] == scene and "line" in d and ligne.get("i") != d["line"]:
        return None
    return _piste(option["name"], d, signature, p)


def stable(son):
    p = son.chemin
    _etat(RACINE, True)
    _etat(p.parent, True)
    if (_etat(p.with_suffix(".json")), _etat(p)) != son.empreinte:
        raise ValueError("Fiche ou fichier modifié pendant la mesure.")


def lire(son):
    import soundfile as sf

    stable(son)
    with sf.SoundFile(son.chemin) as f:
        if (f.channels != 1 or f.format not in ("WAV", "WAVEX") or f.samplerate != son.frequence
                or not 0 < f.frames <= 12 * f.samplerate
                or abs(f.frames / f.samplerate - son.duree) > .02):
            raise ValueError("Signal incompatible avec la fiche de synthèse.")
        x = f.read(dtype="float32")
    stable(son)
    return x, son.frequence
