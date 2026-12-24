"""Maquette française de Cuenima Studio. CPython 3.11 x64, environnement privé CPU."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import stat
import subprocess
import sys
import sysconfig
import tempfile
import venv
import zipfile

ICI = Path(__file__).resolve().parent
X = ICI.parents[1]
sys.path.insert(0, str(X))

from distribution_base.preparer import Refus, digest, inside, manifest, need
from atelier2.esquisse import catalogue, installer as pocket

CPU = ICI / "cpu"
PAQUETS = "Lib/site-packages"
# Roues de distribution_base/paquets.json, résolution figée de ses dépendances.
# Torch CPU remplace CUDA. NumPy 2.2.6 vient du même lot que Pocket TTS.
MODULES = (
    "annotated-types certifi cffi charset-normalizer colorama einops filelock fsspec "
    "huggingface-hub idna jinja2 markupsafe mpmath networkx packaging pycparser pydantic "
    "pydantic-core pyyaml requests safetensors scipy sentencepiece soundfile sympy "
    "tokenizers torch tqdm typing-extensions typing-inspection urllib3"
).split()

TORCH_CPU = {
    "url": "https://download-r2.pytorch.org/whl/cpu/torch-2.7.1%2Bcpu-cp311-cp311-win_amd64.whl",
    "filename": "torch-2.7.1+cpu-cp311-cp311-win_amd64.whl",
    "bytes": 216_031_210,
    "sha256": "7b977eccbc85ae2bd19d6998de7b1f1f4bd3c04eaffd3015deb7934389783399",
}
# Somme sur tous les fichiers après extraction des 31 roues ci-dessus, y compris
# les notices, métadonnées et la ligne de recherche locale de la bibliothèque.
ARBRE = "7488e5649349b7b07b75ad174dcd49afe71d1633b505e16ddecc48e6f89f10ef"


def plateforme():
    need(sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 11)
         and sysconfig.get_platform() == "win-amd64", "Utiliser CPython 3.11 Windows x64 avec le lanceur py.")


def roues():
    index = manifest("paquets.json")["distributions"]
    result = {}
    for nom in MODULES:
        r = TORCH_CPU if nom == "torch" else index[nom]["archive"]
        need(r["filename"].endswith(".whl") and "/" not in r["filename"] and "\\" not in r["filename"]
             and (r["url"].startswith("https://files.pythonhosted.org/") or r == TORCH_CPU)
             and re.fullmatch("[0-9a-f]{64}", r["sha256"]), "Roue non reconnue — " + nom)
        result[nom] = r
    return result


def estimation():
    logiciels = sum(r["bytes"] for r in roues().values())
    stock = sum(r[0] for r in catalogue.FICHIERS.values())
    moteur = sum(r[3] for r in pocket.PAQUETS)
    return dict(roues_octets=logiciels, pocket_octets=stock + moteur,
                total_octets=logiciels + stock + moteur, distributions=len(MODULES) + len(pocket.PAQUETS))


def _sans_lien(path):
    s = path.lstat()
    need(not stat.S_ISLNK(s.st_mode) and not (getattr(s, "st_file_attributes", 0) & 1024),
         "Lien ou jonction inattendu — " + path.name)
    return s


def _membres(z):
    """Extraction positive. Les bibliothèques de développement C++ sont inutiles ici."""
    for m in z.infolist():
        if m.is_dir():
            continue
        cle = m.filename
        path = PurePosixPath(cle)
        need(m.orig_filename == cle == str(path) and not path.is_absolute() and ".." not in path.parts
             and path.parts and not any(PureWindowsPath(k).is_reserved() or k.rstrip(" .") != k for k in path.parts)
             and not re.search(r'[\x00-\x1f:*?"<>|\\]', cle)
             and not stat.S_ISLNK(m.external_attr >> 16), "Chemin non conforme dans une roue.")
        if cle.startswith(("torch/include/", "torch/bin/")) or (cle.startswith("torch/lib/") and cle.endswith(".lib")):
            continue
        if cle == "sympy-1.14.0.data/data/share/man/man1/isympy.1":
            # Page de manuel Unix, hors du répertoire des imports Windows.
            continue
        need(not path.parts[0].endswith(".data") and path.name.casefold() not in ("sitecustomize.py", "usercustomize.py")
             and path.suffix.lower() not in (".pth", ".pyc", ".pyo"), "Entrée de roue non prise en charge.")
        yield m


def _extraire(roue, cfg, lib):
    _sans_lien(roue)
    with roue.open("rb") as f:
        need(roue.stat().st_size == cfg["bytes"] and hashlib.file_digest(f, "sha256").hexdigest() == cfg["sha256"],
             "Empreinte incorrecte — " + roue.name)
        f.seek(0)
        with zipfile.ZipFile(f) as z:
            for m in _membres(z):
                dst = lib / m.filename
                dst.parent.mkdir(exist_ok=True, parents=True)
                with z.open(m) as src, dst.open("xb") as out:
                    shutil.copyfileobj(src, out, 256 * 1024)


def _preparer_roues(lib, tmp, depot):
    for i, (nom, r) in enumerate(roues().items(), 1):
        print(f"{i:02}/{len(MODULES)} · {nom}", flush=True)
        if depot:
            fichier = inside(depot, r["filename"])
        else:
            fichier = tmp / r["filename"]
            pocket._recevoir(r["url"], fichier, r["bytes"], r["sha256"])
        _extraire(fichier, r, lib)
        if not depot:
            fichier.unlink()
    # Un chemin relatif au venv. Ce fichier ne contient aucune instruction Python.
    (lib / "maquette.pth").write_bytes(b"../../fr/lib\n")


def empreinte(lib):
    """Inclure les ajouts imprévus. Aucune roue ni bibliothèque n'est importée."""
    h = hashlib.sha256()
    _sans_lien(lib)

    def parcourir(p):
        for f in sorted(p.iterdir(), key=lambda item: item.name):
            st = _sans_lien(f)
            if stat.S_ISDIR(st.st_mode):
                parcourir(f)
            else:
                need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1,
                     "Fichier inadmissible — " + f.name)
                cle = f.relative_to(lib).as_posix()
                h.update(cle.encode("utf8") + b"\0" + bytes.fromhex(digest(f)))
    parcourir(lib)
    return h.hexdigest()


class Environnement(venv.EnvBuilder):
    """Les scripts d'activation ne sont jamais utilisés."""

    def setup_scripts(self, context):
        pass


def creer(cible):
    Environnement(clear=False, system_site_packages=False, symlinks=False, with_pip=False).create(cible)


def _environnement(cible):
    """Le seul exécutable employé est le lanceur du CPython de cet ordinateur."""
    base = Path(sys.base_prefix)
    config = inside(cible, "pyvenv.cfg")
    valeurs = dict(kv.split(" = ", 1) for kv in config.read_text("utf8").splitlines() if " = " in kv)
    need(Path(valeurs.get("home", "")) == base and valeurs.get("include-system-site-packages") == "false",
         "CPython ou isolation de la maquette incorrecte.")
    for enfant in cible.iterdir():
        _sans_lien(enfant)
        need(enfant.name in ("Include", "Lib", "Scripts", "fr", "pyvenv.cfg"),
             "Contenu imprévu dans le dossier CPU — " + enfant.name)
    scripts = inside(cible, "Scripts")
    need({f.name for f in scripts.iterdir()} == {"python.exe", "pythonw.exe"},
         "Dossier des exécutables inattendu.")
    for nom in ("python.exe", "pythonw.exe"):
        attendu = base / "Lib/venv/scripts/nt" / nom
        need(digest(inside(scripts, nom)) == digest(attendu),
             "Lanceur différent de celui de CPython — " + nom)
    return scripts / "python.exe"


def _verifier_prive(lib):
    attendus = {dossier for groupe in pocket.PAQUETS for dossier in groupe[0]}
    need({p.name for p in lib.iterdir()} == attendus, "Contenu imprévu dans les paquets privés.")
    for racine, dossiers, fichiers in os.walk(lib, followlinks=False):
        for nom in dossiers + fichiers:
            f = Path(racine) / nom
            _sans_lien(f)
            need(nom.lower() != "__pycache__" and f.suffix.lower() not in (".pyc", ".pyo", ".pth"),
                 "Fichier ajouté dans un paquet privé — " + nom)
    pocket.controler_lib(lib)


def verifier(cible):
    _sans_lien(cible)
    executable = _environnement(cible)
    lib = inside(cible, PAQUETS)
    need(empreinte(lib) == ARBRE, "Paquets CPU incomplets ou modifiés.")
    fr = inside(cible, "fr")
    _verifier_prive(inside(fr, "lib"))
    for nom in catalogue.FICHIERS:
        need(catalogue.valide(inside(fr, nom), nom), "Ressource française incorrecte — " + nom)
    return executable


def _nettoyer_distribution(racine):
    # La roue Windows NumPy 2.2.6 embarque un cache distutils. Il est absent
    # d'une installation par copie et n'est pas requis par la maquette.
    pyc = inside(racine, "fr/lib/numpy/distutils/__pycache__/conv_template.cpython-311.pyc")
    if pyc.exists():
        need(digest(pyc) == "12dbe28344f29951b68463ac1f63f9785401f6a1ce36e572b0a0e1f0a31b5561",
             "Cache NumPy non reconnu.")
        pyc.unlink()
        pyc.parent.rmdir()


def installer(depot=None, profils=None):
    """Préparer l'ensemble à part. Publier au dernier instant, sans écrasement."""
    need(not CPU.exists() and not CPU.is_symlink(), "Le dossier CPU existe déjà.")
    exemple = ICI / ".cpu-12345678/cpu/fr/.preparation-12345678/lib/numpy/distutils/__pycache__/conv_template.cpython-311.pyc"
    if len(str(exemple)) >= 250:
        print("Attention, certains chemins risquent de dépasser la limite Windows. "
              "En cas d’erreur 206, extraire le kit plus près de la racine du disque.", flush=True)
    need(shutil.disk_usage(ICI).free >= 3 * 1024**3, "Laisser au moins 3 Gio libres pour la maquette.")
    local = bool(depot or profils)
    need(not local or (depot and profils), "Les deux sources locales sont requises.")
    with tempfile.TemporaryDirectory(dir=ICI, prefix=".cpu-") as tmp:
        dossier = Path(tmp)
        cible = dossier / "cpu"
        creer(cible)
        lib = inside(cible, PAQUETS)
        _preparer_roues(lib, dossier, depot)
        pocket.preparer(destination=cible / "fr", depuis=profils, telecharger=not local)
        if not local:
            _nettoyer_distribution(cible)
        print("Contrôle des paquets et des profils…", flush=True)
        verifier(cible)
        cible.rename(CPU)  # Windows refuse un nom déjà occupé.


def env():
    e = dict(os.environ)
    for k in ("PYTHONHOME", "PYTHONPATH", "PYTHONUSERBASE", "CUENIMA_POCKET_FR", "VIRTUAL_ENV"):
        e.pop(k, None)
    e.update(CUENIMA_LEGER="1", CUENIMA_POCKET_FR=str(CPU / "fr"),
             PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1",
             OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
             CUDA_VISIBLE_DEVICES="", HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    return e


def main():
    p = argparse.ArgumentParser(description="Studio léger pour maquettes audio sous Windows.")
    choix = p.add_mutually_exclusive_group()
    choix.add_argument("--plan", action="store_true", help="Afficher les volumes, sans téléchargement.")
    choix.add_argument("--verifier", action="store_true", help="Contrôler le dossier CPU hors ligne.")
    choix.add_argument("--installer", action="store_true", help="Préparer avec Internet si nécessaire, puis ouvrir.")
    p.add_argument("--sans-lancer", action="store_true", help="Après l’installation, ne pas ouvrir de fenêtre.")
    p.add_argument("--roues", type=Path, help="Répertoire hors ligne contenant les 31 roues contrôlées.")
    p.add_argument("--pocket", type=Path, help="Avec --roues, dossier Pocket local, avec les profils et lib.")
    p.add_argument("--test", action="store_true", help=argparse.SUPPRESS)
    args = p.parse_args()
    plateforme()
    if args.plan:
        print(json.dumps(estimation(), indent=2))
        return 0
    if bool(args.roues) != bool(args.pocket):
        p.error("Fournir --roues et --pocket ensemble.")
    if bool(args.roues or args.pocket) and not args.installer:
        p.error("Les sources locales s’utilisent avec --installer.")
    if args.installer and not CPU.exists():
        if not (args.roues or args.pocket):
            print("Premier lancement. Téléchargement de %.1f Mo." % (estimation()["total_octets"] / 1e6), flush=True)
        installer(args.roues, args.pocket)
    need(CPU.is_dir(), "Maquette à installer. Lancer avec --installer.")
    print("Vérification locale de la maquette (environ 801 Mo à relire)…", flush=True)
    python = verifier(CPU)
    print("Fichiers CPU et cinq profils français vérifiés.", flush=True)
    if args.verifier or args.sans_lancer:
        return 0
    cmd = [str(python), "-E", "-s", "-B", "-X", "utf8", str(X / "serveur.py")]
    if args.test:
        cmd.append("--test")
    return subprocess.call(cmd, cwd=X, env=env())


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (Refus, OSError, RuntimeError, ValueError, KeyError, zipfile.BadZipFile) as erreur:
        print("Maquette interrompue —", erreur, file=sys.stderr)
        if getattr(erreur, "winerror", None) == 206:
            print("Extrais le ZIP de départ dans un dossier plus court, puis reprends l’installation.", file=sys.stderr)
        raise SystemExit(1)
