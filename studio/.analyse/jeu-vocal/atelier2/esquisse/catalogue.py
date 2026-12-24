"""Catalogue fermé des voix françaises fournies par Kyutai. Aucun exemple vocal à importer."""
from __future__ import annotations

import hashlib
import importlib.metadata
from importlib import import_module
from importlib.machinery import EXTENSION_SUFFIXES, PathFinder
import os
import re
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
STUDIO = ICI.parents[1]
LOCAL = ICI / "ressources"
REVISION = "0fc18535ef60b43603130f82832a2b6dbbe6b04b"
DEPOT = "https://huggingface.co/kyutai/pocket-tts-without-voice-cloning"
MOTEUR = "Pocket TTS 4.0.1"
SR = 24_000

DEFAUT = {"I": "estelle", "L": "paul", "M": "caro_davy"}
PROFILS = {
    "estelle": {"nom": "Estelle", "profil": "Claire et vive", "source": "Unmute", "licence_source": "CC0"},
    "paul": {"nom": "Paul", "profil": "Posé, timbre rond", "source": "VCTK p259", "licence_source": "CC BY 4.0"},
    "caro_davy": {"nom": "Caro", "profil": "Voix mûre, accent québécois perceptible", "source": "Voice-Zero", "licence_source": "CC0"},
    "anna": {"nom": "Anna", "profil": "Souple et claire, accent parfois perceptible", "source": "VCTK p228", "licence_source": "CC BY 4.0"},
    "marius": {"nom": "Marius", "profil": "Grave et rugueux, diction plus variable", "source": "Unmute Voice Donation", "licence_source": "CC0"},
}
VOIX = tuple(PROFILS)
# Empreintes du modèle public français, sans clonage, et de ses profils précalculés.
FICHIERS = {
    "model.safetensors": (219029196, "56366cfed6c25bfcd3bf4c61e66e06efaf52e78a5d06e1dcade1c588495bc699"),
    "tokenizer.json": (246403, "6211acffe9cb95172f71f0051f18e26ea305b2b32ea00b331ee976551c70887f"),
    "estelle.safetensors": (7571256, "d9efd55657f74ba9483caec23f9fd1d155e121b058feef86af3760d54ea8aa15"),
    "paul.safetensors": (6833976, "85d2f623d5de93dbc33b56f7cbdb90bfaf100c1a7a0958848326223bc7cda5ed"),
    "caro_davy.safetensors": (5064504, "40db2cb5e47bb98f151d7a3591ae269fd437682c08e4762a231009ac516bb66d"),
    "anna.safetensors": (7620408, "7a7fae31e4b0e16102cb2514f96189cdb57c8403f5f7aba2b37aa942e2d03488"),
    "marius.safetensors": (6244152, "f2b741148f2bc01f617e0aedfc5767f477b150b36f98490fa49f8ed0a39556fd"),
}
PRIVES = {"pocket_tts": "4.0.1", "numpy": "2.2.6"}
PAQUETS = ("torch", "huggingface_hub", "scipy", "safetensors", "pydantic", "einops", "cffi",
           "requests", "tokenizers", "sentencepiece", "typing_extensions", "yaml", "soundfile")
MINIMUMS = {"torch": (2, 5), "huggingface_hub": (0, 13), "numpy": (2,), "scipy": (1, 5),
            "safetensors": (0, 4), "pydantic": (2,), "requests": (2, 20),
            "tokenizers": (0, 21), "sentencepiece": (0, 2, 1), "typing_extensions": (4, 10),
            "einops": (0, 4), "soundfile": (0, 12)}
CONFIG = "pocket_tts/config/french.yaml"
EMPREINTE_CONFIG = "d7c7ed10ebeb43151dd129bdbf4a90fb64d151e38acc11a4254fe785ad9aaf7d"


def empreinte(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as flux:
        for bloc in iter(lambda: flux.read(1024 * 1024), b""):
            h.update(bloc)
    return h.hexdigest()


def valide(path: Path, nom: str, complet: bool = True) -> bool:
    taille, code = FICHIERS[nom]
    try:
        return path.is_file() and path.stat().st_size == taille and (
            not complet or empreinte(path) == code)
    except OSError:
        return False


def dossiers(ressources=None) -> tuple[Path, ...]:
    """Avec un chemin explicite, ne rien compléter en utilisant le poste d'origine."""
    cible = ressources if ressources is not None else os.getenv("CUENIMA_POCKET_FR")
    if cible:
        return (Path(cible).expanduser().resolve(),)
    return (LOCAL,)


def emplacements(ressources=None):
    racines = dossiers(ressources)
    fichiers = {nom: next((p / nom for p in racines if (p / nom).is_file()), racines[0] / nom)
                for nom in FICHIERS}
    # Un dossier fourni explicitement est autonome. Ne jamais masquer une copie
    # incomplète par les paquets d'une autre installation sur le poste.
    lib = next((p / "lib" for p in racines if (p / "lib").exists()), None)
    return fichiers, lib


def _controler_lib(lib, complet):
    if lib is None or not lib.is_dir() or lib.is_symlink():
        raise ValueError("Le dossier privé de Pocket TTS et NumPy est absent ou redirigé.")
    for paquet, version in PRIVES.items():
        if not ((lib / paquet / "__init__.py").is_file()
                and (lib / f"{paquet}-{version}.dist-info" / "METADATA").is_file()):
            raise ValueError(f"Le paquet privé {paquet} {version} est incomplet.")
    if not any((lib / "numpy/_core" / ("_multiarray_umath" + ext)).is_file()
               for ext in EXTENSION_SUFFIXES):
        raise ValueError("NumPy privé incompatible avec ce Python. Utiliser Python 3.11 x64 du studio.")
    if not (lib / CONFIG).is_file() or (complet and empreinte(lib / CONFIG) != EMPREINTE_CONFIG):
        raise ValueError("La configuration française de Pocket TTS manque ou a changé.")
    if complet:
        from .installer import controler_lib
        controler_lib(lib)


def _paquet(nom, lib, complet):
    # Observer la résolution du futur processus de calcul sans changer le serveur.
    chemins = [str(lib), *sys.path] if lib else sys.path
    spec = PathFinder.find_spec(nom, chemins)
    if spec is None or not spec.origin:
        raise ValueError(f"Bibliothèque Python absente — {nom}.")
    source = Path(spec.origin)
    if nom in PRIVES and (lib is None or source != lib / nom / "__init__.py"):
        raise ValueError(f"Le module {nom} doit provenir de la bibliothèque privée de la préécoute.")
    if not complet:
        return
    # Les métadonnées doivent être celles du module résolu. Une autre version peut
    # rester visible ailleurs dans sys.path, notamment NumPy 1.26 du studio.
    racine = source.parent.parent if spec.submodule_search_locations is not None else source.parent
    distribution = "PyYAML" if nom == "yaml" else nom
    versions = [d.version for d in importlib.metadata.distributions(name=distribution, path=[str(racine)])]
    if len(versions) != 1 or not versions[0]:
        raise ValueError(f"Version de {nom} non vérifiable.")
    version = versions[0]
    chiffres = tuple(int(z) for z in re.findall(r"\d+", version.split("+")[0])[:3])
    if nom in PRIVES and version != PRIVES[nom]:
        raise ValueError(f"Le paquet privé {nom} doit être en version {PRIVES[nom]}.")
    if nom in MINIMUMS and chiffres < MINIMUMS[nom]:
        raise ValueError(f"Version insuffisante pour {nom} ({version}).")
    if nom in sys.modules:
        # Une bibliothèque native déjà chargée ne se remplace pas en modifiant
        # sys.path. En particulier, ne jamais décharger NumPy pour le réimporter.
        module = getattr(sys.modules[nom], "__dict__", {})
        origine, active = module.get("__file__"), module.get("__version__")
        incompatible = (nom == "numpy" or active is not None) and str(active) != version
        if not origine or Path(origine).resolve() != source.resolve() or incompatible:
            libelle = f"{nom} {active}" if active else nom
            raise ValueError(f"{libelle} déjà chargé depuis un autre environnement. "
                             "Relancer la préécoute dans un processus neuf.")
    if nom in PRIVES:
        # Une extension native peut rester en mémoire même si l'entrée racine
        # a disparu du dictionnaire des modules.
        for cle, sous_module in tuple(sys.modules.items()):
            if cle.startswith(nom + "."):
                fichier = getattr(sous_module, "__dict__", {}).get("__file__")
                if fichier and not Path(fichier).is_relative_to(source.parent):
                    raise ValueError(f"{cle} actif hors du dossier privé. Relancer la préécoute.")


def activer_lib(lib):
    """Réserver la première place au dossier vérifié, même s'il figure déjà en fin de liste."""
    for nom in PRIVES:
        _paquet(nom, lib, True)
    chemin = str(lib)
    sys.path[:] = [chemin, *(p for p in sys.path if p != chemin)]
    import_module("numpy")
    _paquet("numpy", lib, True)


def preparer_audio_mixte(ressources=None):
    """Avant l'import de l'aligneur. Aucun chargement de modèle ni de poids."""
    _, lib = emplacements(ressources)
    _controler_lib(lib, True)
    activer_lib(lib)


def diagnostic(ressources=None, complet: bool = False) -> dict:
    """Inventaire hors ligne, sans import natif. En mode complet, vérifier aussi le processus actif."""
    erreurs, avertissements, voix = [], [], []
    fichiers, lib = emplacements(ressources)
    if not (3, 10) <= sys.version_info[:2] <= (3, 14) or sys.maxsize <= 2**32:
        erreurs.append("Choisir Python 64 bits, de 3.10 à 3.14. Le studio utilise 3.11.")
    try:
        _controler_lib(lib, complet)
    except (OSError, ValueError) as exc:
        erreurs.append(str(exc))
    else:
        for nom in PRIVES:
            try:
                _paquet(nom, lib, complet)
            except (OSError, ValueError) as exc:
                erreurs.append(str(exc))
    for nom in PAQUETS:
        try:
            _paquet(nom, lib, complet)
        except (OSError, ValueError) as exc:
            erreurs.append(str(exc))
    for nom, path in fichiers.items():
        profil = Path(nom).stem
        if valide(path, nom, complet):
            if profil in PROFILS:
                voix.append(profil)
        else:
            liste = avertissements if profil in PROFILS and profil not in DEFAUT.values() else erreurs
            liste.append(f"Fichier français absent ou incomplet — {nom}.")
    return {
        "pret": not erreurs, "voix": voix, "defaut": dict(DEFAUT),
        "profils": {v: dict(PROFILS[v]) for v in voix},
        "erreurs": erreurs, "avertissements": avertissements, "moteur": MOTEUR,
        "revision": REVISION, "sr": SR, "calcul": "cpu", "clonage": False,
        "ressources": str(fichiers["model.safetensors"].parent),
        "dossiers": [str(x) for x in dossiers(ressources)],
        "lib": str(lib) if lib else None, "complet": bool(complet),
        "integrite": (not erreurs and len(voix) == len(VOIX)) if complet else None,
    }
