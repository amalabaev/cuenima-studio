"""Préécoute française de Cuenima Studio. Import et cache sans PyTorch."""
from __future__ import annotations

import hashlib
import io
import json
import os
import secrets
import time
import wave
from pathlib import Path

from .calcul import Calcul
from .catalogue import DEFAUT, MOTEUR, PROFILS, REVISION, SR, VOIX, diagnostic
from .parole import preparer

__all__ = ["Esquisse", "DEFAUT", "PROFILS", "VOIX", "diagnostic"]
VERSION = "fr-2"


def _json(objet):
    return json.dumps(objet, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf8")


def _empreinte(bloc):
    return hashlib.sha256(bloc).hexdigest()


def _ecrire(path, donnees):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{secrets.token_hex(5)}.part")
    try:
        with tmp.open("xb") as flux:
            flux.write(donnees)
        for essai in range(5):
            try:
                tmp.replace(path)
                return
            except PermissionError:
                if essai == 4:
                    raise
                time.sleep(.025 * (essai + 1))
    finally:
        tmp.unlink(missing_ok=True)


def _parametres(r):
    return dict(version=VERSION, revision=REVISION, moteur=MOTEUR,
                voix=r.voix, prononce=r.prononce, variante=r.variante, ton=r.ton,
                rythme=r.rythme, garder_pauses=r.garder_pauses, hum=r.hum,
                parties=list(r.parties))


def _lire_cache(fichier, cle):
    fiche = fichier.with_suffix(".json")
    try:
        if fiche.stat().st_size > 32_768 or fichier.stat().st_size > 8_000_000:
            return None
        data = json.loads(fiche.read_text("utf8"))
        meta = data["meta"]
        if data["cle"] != cle or data["empreinte"] != _empreinte(_json(meta)):
            return None
        son = fichier.read_bytes()
        if _empreinte(son) != meta["sha256"]:
            return None
        with wave.open(io.BytesIO(son), "rb") as f:
            if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (1, 2, SR):
                return None
            if abs(meta["duration"] - f.getnframes()/SR) > 1/SR:
                return None
        return son, meta
    except (OSError, KeyError, ValueError, TypeError, EOFError, wave.Error):
        return None


class Esquisse:
    """Une instance pour la scène entière, dans un processus réservé à la préécoute."""

    def __init__(self, cache=None, *, ressources=None, temporaire=None):
        self.cache = Path(cache).resolve() if cache is not None else None
        self._calcul = Calcul(ressources, temporaire)

    @property
    def chargement_s(self):
        return self._calcul.chargement_s

    def prise(self, ligne, chemin_wav, voix=None, variante=0):
        """Écrire un WAV et sa fiche JSON. Les durées sont exprimées en secondes."""
        debut = time.perf_counter()
        sortie = Path(chemin_wav)
        if sortie.suffix.lower() != ".wav":
            raise ValueError("La prise doit porter l’extension .wav.")
        r = preparer(ligne, voix, variante)
        options = _parametres(r)
        cle = _empreinte(_json(options))
        charge = self.chargement_s
        trace = None
        if self.cache is not None:
            trace = self.cache / cle[:2] / (cle + ".wav")
            if sortie.resolve() == trace:
                raise ValueError("Choisir une sortie distincte du fichier de cache.")
        deja = _lire_cache(trace, cle) if trace else None
        if deja:
            wav, meta = deja
        else:
            wav, meta = self._calcul.synthetiser(r)
            meta["sha256"] = _empreinte(wav)
            if trace:
                _ecrire(trace, wav)
                _ecrire(trace.with_suffix(".json"),
                        _json(dict(cle=cle, empreinte=_empreinte(_json(meta)), meta=meta)))
        _ecrire(sortie, wav)
        fiche = dict(meta, **options, file=sortie.name, i=ligne.get("i", 1), p=r.p, text=r.texte,
                     cle=cle, cache=bool(deja), chargement_s=round(self.chargement_s-charge, 6),
                     calcul_s=round(time.perf_counter() - debut, 6))
        if deja:
            fiche.update(premier_bloc_s=0., synthese_s=0., essais=0)
        _ecrire(sortie.with_suffix(".json"), _json(fiche))
        return fiche

    def scene(self, scene, dossier, voix=None, variante=0):
        """Produire chaque réplique dans l'ordre et la signaler dès qu'elle est écoutable."""
        lignes = scene.get("lines") if isinstance(scene, dict) else None
        if not isinstance(lignes, list) or not 1 <= len(lignes) <= 50:
            raise ValueError("Prévoir entre 1 et 50 répliques dans lines.")
        if voix is None:
            voix = {}
        if not isinstance(voix, dict) or any(p not in DEFAUT or v not in VOIX for p, v in voix.items()):
            raise ValueError("Distribution de préécoute inconnue.")
        distribution = {**DEFAUT, **voix}
        programme = []
        for i, ligne in enumerate(lignes, 1):
            if not isinstance(ligne, dict):
                raise ValueError(f"Réplique {i} illisible.")
            l = {**ligne, "i": i}
            try:
                role = preparer(l, variante=variante).p
            except ValueError as e:
                raise ValueError(f"Réplique {i} — {e}") from e
            programme.append((l, Path(dossier) / f"{i:03d}.wav", distribution[role]))
        for l, fichier, v in programme:
            yield self.prise(l, fichier, v, variante)
