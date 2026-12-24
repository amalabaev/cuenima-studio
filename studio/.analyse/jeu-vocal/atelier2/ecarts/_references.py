"""Vérifier la provenance des seules fiches publiques du kit."""
from __future__ import annotations

from hashlib import sha256
import json

from ._table import REFERENCES

_CHAMPS = frozenset({"id", "p", "scene", "text", "model", "ref", "sr", "duration"})


def _empreinte(d):
    texte = json.dumps(d, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(texte.encode("utf-8")).hexdigest()


def _ancienne(cle, d, reduite):
    """Empreinte de la fiche distribuée, y compris le rôle et la durée."""
    if cle not in REFERENCES:
        return None
    pin, fiche = REFERENCES[cle]
    if reduite:
        return pin if _empreinte(d) == fiche else None
    # Le fichier d'atelier comporte des informations de synthèse supplémentaires.
    compact = {champ: d.get(champ) for champ in _CHAMPS}
    compact["ref"] = d.get("ref") or ""
    if compact["ref"]:
        adapt = d.get("adapter", {})
        compact["adapter"] = {k: adapt.get(k) for k in ("run", "checkpoint")}
    return pin if _empreinte(compact) == fiche else None


def _jeu(nom, d):
    """Guide Qwen exclusivement, sans inférer de direction à partir du titre."""
    from ..expression.souvenirs import PORTRAITS

    if (nom not in PORTRAITS or set(d) != _CHAMPS or d["model"] != "qwen"
            or not nom.endswith("_" + d["p"]) or d["sr"] != 24000):
        return None
    pin, texte, parent = PORTRAITS[nom]
    return pin if d["ref"] == parent and d["text"] == texte else None


def valide(cle, d, reduite, chemin, etat):
    jeu = d["scene"] == "jeu2"
    pin = _jeu(d["id"], d) if jeu and reduite else _ancienne(cle, d, reduite)
    if not pin or d.get("guide") or d.get("origin") or d.get("continuation"):
        return False
    signature = etat(chemin)
    if not 44 < signature[2] <= 3_000_000:
        return False
    h = sha256()
    with chemin.open("rb") as f:
        for bloc in iter(lambda: f.read(65536), b""):
            h.update(bloc)
    if h.hexdigest() != pin or etat(chemin) != signature:
        return False
    if jeu:
        # La table officielle donne le texte et la référence parente. La durée
        # est contrôlée sur l'en-tête du fichier déjà vérifié par son empreinte.
        import soundfile as sf
        info = sf.info(chemin)
        if (info.channels != 1 or d["sr"] != info.samplerate
                or d["duration"] != round(info.frames / info.samplerate, 5)):
            return False
    return etat(chemin) == signature
