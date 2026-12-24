"""Préparer les ressources privées de l’esquisse. Aucun téléchargement au démarrage."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from urllib.request import urlopen

from .catalogue import DEPOT, FICHIERS, LOCAL, REVISION, diagnostic, dossiers, emplacements, empreinte, valide

# Les deux distributions privées sont bornées à l'environnement Windows de ce studio.
# L'empreinte de répertoire omet les traces du programme d'installation et les .pyc.
PAQUETS = (
    (("pocket_tts", "pocket_tts-4.0.1.dist-info"),
     "b095e4d4e50e3e5df1a6c520634772cd9a50adc3608bb5dec7669895f9caf758",
     "https://files.pythonhosted.org/packages/6c/33/e95df6d67fac720836b8240cb2512a253c0e64da85b9c485df31aad0ce71/pocket_tts-4.0.1-py3-none-any.whl",
     100708, "a6baf5fd9195399a632d7ef1cb75d4ee772b8d3534c85b90164b39c687a69961"),
    (("numpy", "numpy.libs", "numpy-2.2.6.dist-info"),
     "b3fccdd893104c7b9fa7ec04eff3de308aa3de0b2547d4a877779028868f9385",
     "https://files.pythonhosted.org/packages/31/0a/f354fb7176b81747d870f7991dc763e157a934c717b67b58456bc63da3df/numpy-2.2.6-cp311-cp311-win_amd64.whl",
     12907455, "e8213002e427c69c45a52bbd94163084025f533a55a59d6f9c5b820774ef3303"),
)


def _contenu(lib, repertoires):
    chemins = []
    for dossier in repertoires:
        racine = lib / dossier
        if not racine.is_dir() or racine.is_symlink():
            raise ValueError(f"Dossier privé absent ou non conforme — {dossier}.")
        for f in racine.rglob("*"):
            if f.is_symlink():
                raise ValueError(f"Lien symbolique inattendu — {f}.")
            if not f.is_file() or "__pycache__" in f.parts or f.suffix == ".pyc":
                continue
            if f.name in {"INSTALLER", "REQUESTED", "direct_url.json", "RECORD"}:
                continue
            chemins.append(f.relative_to(lib).as_posix())
    return sorted(chemins)


def controler_lib(lib: Path):
    """Contrôler les sources, les bibliothèques binaires et les notices de licence."""
    for dossiers, attendu, *_ in PAQUETS:
        h = hashlib.sha256()
        for nom in _contenu(lib, dossiers):
            h.update(nom.encode("utf8") + b"\0")
            h.update(bytes.fromhex(empreinte(lib / nom)))
        if h.hexdigest() != attendu:
            raise ValueError(f"Paquet privé modifié ou incomplet — {dossiers[0]}.")


def _recevoir(url, cible, taille, attendu):
    with urlopen(url, timeout=60) as flux, cible.open("xb") as f:
        if not flux.url.startswith("https://"):
            raise ValueError("La source ne fournit pas de connexion HTTPS.")
        restant = taille
        while restant:
            bloc = flux.read(min(restant, 1024 * 1024))
            if not bloc:
                raise ValueError(f"Transfert incomplet — {cible.name}.")
            f.write(bloc)
            restant -= len(bloc)
        if flux.read(1):
            raise ValueError(f"Taille du transfert incorrecte — {cible.name}.")
    if empreinte(cible) != attendu:
        raise ValueError(f"Le contrôle du fichier a échoué — {cible.name}.")


def _paquets(tmp, source):
    lib = tmp / "lib"
    if source:
        for dossiers, *_ in PAQUETS:
            for dossier in dossiers:
                shutil.copytree(source / dossier, lib / dossier, symlinks=True,
                                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    else:
        for dossiers, _, url, taille, digest in PAQUETS:
            fichier = tmp / url.rsplit("/", 1)[1]
            _recevoir(url, fichier, taille, digest)
            with zipfile.ZipFile(fichier) as archive:
                for membre in archive.infolist():
                    path = PurePosixPath(membre.filename)
                    if path.is_absolute() or ".." in path.parts or "\\" in membre.filename:
                        raise ValueError("Chemin de paquet non conforme.")
                    if path.parts[0] in dossiers:
                        archive.extract(membre, lib)
    controler_lib(lib)
    return lib


def _url(nom):
    sous = "" if nom in ("model.safetensors", "tokenizer.json") else "embeddings/"
    return f"{DEPOT}/resolve/{REVISION}/languages/french/{sous}{nom}"


def preparer(destination=None, depuis=None, telecharger=False, simuler=False):
    if bool(depuis) == bool(telecharger):
        raise ValueError("Sélectionner une seule source, locale ou en ligne.")
    if not (sys.platform == "win32" and sys.version_info[:2] == (3, 11)
            and sys.maxsize > 2**32 and sys.implementation.name == "cpython"):
        raise ValueError("Cet installateur privé cible Python 3.11 64 bits sous Windows.")
    cible = dossiers(destination)[0]
    # Les ressources sont toujours prises dans la cible de cette installation.
    actuels, _ = emplacements(cible)
    source = Path(depuis).resolve() if depuis else None
    a_faire, disponibles = {}, []
    for nom in FICHIERS:
        fichier = actuels[nom]
        if fichier.exists():
            if not valide(fichier, nom):
                raise ValueError(f"Fichier existant différent de la version attendue — {fichier}. "
                                 "Choisir un nouveau dossier de destination.")
            disponibles.append(nom)
            continue
        origine = None
        if source is not None:
            origine = source / nom
            if not valide(origine, nom):
                raise ValueError(f"Source locale absente ou incomplète — {nom}.")
        a_faire[nom] = origine

    lib = cible / "lib"
    installer_lib = not lib.exists()
    if not installer_lib:
        controler_lib(lib)
    elif source:
        controler_lib(source / "lib")
    taille = sum(FICHIERS[nom][0] for nom in a_faire)
    octets = taille + (sum(p[3] for p in PAQUETS) if installer_lib else 0)
    plan = dict(destination=str(cible), source="en ligne" if telecharger else "locale",
                presents=disponibles, manquants=list(a_faire), paquets=installer_lib,
                telechargement_octets=octets if telecharger else 0, simulation=simuler)
    if simuler:
        return plan
    if a_faire or installer_lib:
        cible.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(cible).free < taille + (65_000_000 if installer_lib else 1_000_000):
            raise RuntimeError("Espace libre insuffisant sur le disque de destination.")
        with tempfile.TemporaryDirectory(dir=cible, prefix=".preparation-") as temp:
            tmp = Path(temp)
            for nom, origine in a_faire.items():
                print(f"Préparation de {nom}…", file=sys.stderr, flush=True)
                if origine is not None:
                    shutil.copyfile(origine, tmp / nom)
                    if not valide(tmp / nom, nom):
                        raise ValueError(f"Copie incomplète — {nom}.")
                else:
                    _recevoir(_url(nom), tmp / nom, *FICHIERS[nom])
            if installer_lib:
                print("Préparation de Pocket TTS et NumPy…", file=sys.stderr, flush=True)
                _paquets(tmp, source / "lib" if source else None)
            # Tout le lot est vérifié avant publication. Sous Windows rename
            # refuse d'écraser un fichier apparu pendant le transfert.
            for nom in a_faire:
                (tmp / nom).rename(cible / nom)
            if installer_lib:
                (tmp / "lib").rename(cible / "lib")
    plan["diagnostic"] = diagnostic(destination, complet=True)
    return plan


def main():
    for canal in (sys.stdout, sys.stderr):
        if hasattr(canal, "reconfigure"):
            canal.reconfigure(encoding="utf8")
    p = argparse.ArgumentParser(description="Préparer le complément français du studio.")
    choix = p.add_mutually_exclusive_group(required=True)
    choix.add_argument("--depuis", type=Path, help="Dossier local des fichiers Pocket et du sous-dossier lib")
    choix.add_argument("--telecharger", action="store_true", help="Obtenir les seuls fichiers manquants")
    p.add_argument("--destination", type=Path, help="Créer un dossier indépendant ici")
    p.add_argument("--simuler", action="store_true", help="Vérifier le plan sans connexion ni écriture")
    plan = preparer(**vars(p.parse_args()))
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    return 0 if plan.get("diagnostic", {}).get("pret", True) else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, zipfile.BadZipFile) as e:
        print(f"Préparation interrompue. {e}", file=sys.stderr)
        raise SystemExit(1)
