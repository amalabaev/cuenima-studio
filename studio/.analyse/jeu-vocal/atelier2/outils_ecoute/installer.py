"""Préparation facultative des contrôles d'écoute dans le kit studio Windows."""

from __future__ import annotations

import argparse
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
import importlib.util
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import sysconfig
import tempfile
import urllib.error

ICI = Path(__file__).absolute().parent
X = ICI.parents[1]
sys.path.insert(0, str(X))

from distribution_base import preparer as base
from distribution_base.preparer import Refus, inside, need
from atelier2.contrelecture import installer as whisper
from atelier2.timbre_externe import ressources as timbre

# Ne pas importer _ced.py ici. Le plan fonctionne avant installation de NumPy.
CED_REVISION = "ace276d29dd0bb3f3517b0fa8cf300738c409019"
CED_TAILLE = 6_681_767
CED_SHA = "3890f227660be71886ff48633d11a731993e0206db8a486781412c28a0873435"
CED_FICHIER = "indices/modele/ced-tiny.onnx"
# PyPI, ctranslate2-4.9.4-cp311-cp311-win_amd64.whl. Le SHA vient de l'installateur existant.
ROUE_TAILLE = 23_572_255
OUTILS = ("ced", "wespeaker", "whisper")
NOMS = {"ced": "CED-Tiny", "wespeaker": "WeSpeaker ResNet34", "whisper": "Whisper Base + CTranslate2"}


def local(rel):
    return inside(base.ROOT, ".analyse/jeu-vocal/atelier2/" + rel)


def emplacement():
    need(local("outils_ecoute") == ICI and local("contrelecture") == whisper.D
         and local("timbre_externe/modele/voxceleb_resnet34.onnx") == timbre.POIDS,
         "Les contrôles doivent rester dans le kit décompressé.")


def fichier(f):
    if not f.exists():
        return False
    s = f.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, "Fichier inattendu — " + f.name)
    return True


def proteger_moteur(cible):
    """Écarter les redirections, modules parasites et caches de code avant lecture."""
    need(cible.is_dir(), "Le dossier CTranslate2 est incomplet.")
    for enfant in cible.iterdir():
        need(enfant.name in ("ctranslate2", "ctranslate2-4.9.4.dist-info", "bin"),
             "Contenu inattendu à côté de CTranslate2 — " + enfant.name)

    def parcourir(rep):
        for enfant in rep.iterdir():
            f = inside(rep, enfant.name)
            need(f.name != "__pycache__" and f.suffix.lower() not in (".pyc", ".pyo", ".pth"),
                 "Fichier inattendu dans CTranslate2 — " + f.name)
            if f.is_dir():
                parcourir(f)
            else:
                need(fichier(f), "Fichier manquant dans CTranslate2.")
    parcourir(cible)


@dataclass(frozen=True)
class Etat:
    outil: str
    total: int
    manque: int
    moteur_absent: bool = False


def inventaire(outil):
    if outil == "ced":
        p = local(CED_FICHIER)
        manque = CED_TAILLE
        if fichier(p):
            need(whisper.complet(p, CED_TAILLE, CED_SHA), "Taille ou empreinte incorrecte — " + p.name)
            manque = 0
        return Etat(outil, CED_TAILLE, manque)
    if outil == "wespeaker":
        p = local("timbre_externe/modele/" + timbre.FICHIER)
        if fichier(p):
            timbre.verifier(p)
            return Etat(outil, timbre.OCTETS, 0)
        return Etat(outil, timbre.OCTETS, timbre.OCTETS)
    need(outil == "whisper", "Contrôle inconnu.")
    cible = local("contrelecture/cible")
    absent = not cible.exists()
    if not absent:
        proteger_moteur(cible)
        whisper.moteur()
    total, manque = ROUE_TAILLE, ROUE_TAILLE if absent else 0
    for nom, (taille, sha) in {**whisper.COMMUN, **whisper.SOURCES["base"][1]}.items():
        p = local("contrelecture/modeles/base/" + nom)
        total += taille
        if fichier(p):
            need(whisper.complet(p, taille, sha), "Taille ou empreinte incorrecte — " + p.name)
        else:
            manque += taille
    return Etat(outil, total, manque, absent)


def dependances(choix):
    """Contrôler le socle, sans charger de bibliothèque native ni installer de paquets."""
    need(sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 11)
         and sysconfig.get_platform() == "win-amd64", "Utiliser CPython 3.11 x64 pour Windows.")
    need(inside(base.ROOT, base.VENV + "/Scripts/python.exe").is_file(),
         "Préparer les paquets du studio Windows avant les contrôles d’écoute.")
    noms = {"numpy", "soundfile", "cffi"}
    if {"ced", "wespeaker"}.intersection(choix):
        noms.update(("onnxruntime", "scipy"))
    if "whisper" in choix:
        noms.update(("tokenizers", "pyyaml"))
    catalogue = base.manifest("paquets.json")["distributions"]
    for groupe, chemin in base.LIB.items():
        demandes = sorted(n for n in noms if catalogue[n]["group"] == groupe)
        if not demandes:
            continue
        rep = inside(base.ROOT, chemin)
        index = base.info_dirs(rep)
        for nom in demandes:
            entree = catalogue[nom]
            besoin = f"Vérifier les paquets du studio avant de continuer — {nom} {entree['version']}."
            need(nom in index and index[nom][1] == entree["version"], besoin)
            dossier = index[nom][0]
            need(base.digest(inside(dossier, "METADATA")) == entree["metadata_sha256"]
                 and base.fingerprint(rep, dossier, nom) == entree["installed"], besoin)


@contextmanager
def exclusif():
    """Une seule installation par kit. Le verrou Windows disparaît à la fermeture."""
    verrou = local("outils_ecoute/.installation")
    try:
        fd = os.open(verrou, os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_TEMPORARY)
    except (FileExistsError, PermissionError) as exc:
        raise Refus("Installation déjà en cours ou kit non accessible en écriture.") from exc
    try:
        yield
    finally:
        os.close(fd)


def installer_ced():
    p = local(CED_FICHIER)
    need(not p.exists(), "Graphe CED-Tiny déjà présent.")
    need(local("indices/modele/NOTICE.md").is_file() and local("indices/modele/Apache-2.0.txt").is_file(),
         "Notice ou licence de CED-Tiny absente.")
    with tempfile.TemporaryDirectory(dir=p.parent, prefix="preparation-") as tmp:
        f = Path(tmp) / "model.onnx"
        modele = {"repo": "mispeech/ced-tiny", "revision": CED_REVISION,
                  "folder": f.parent.relative_to(base.ROOT).as_posix()}
        info = {"path": f.name, "bytes": CED_TAILLE, "sha256": CED_SHA}
        base.fetch(modele, info, f, None)
        base.promote(f, local(CED_FICHIER))


def installer_moteur():
    # Utiliser le préparateur de Whisper sans toucher à son dossier définitif
    # pendant pip. Une interruption laisse la cible libre pour l'essai suivant.
    with tempfile.TemporaryDirectory(dir=whisper.D, prefix="preparation-") as tmp:
        spec = whisper.__spec__
        preparation = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(preparation)
        preparation.D = Path(tmp)
        preparation.installer_moteur(python=inside(base.ROOT, base.VENV + "/Scripts/python.exe"))
        rep = inside(preparation.D, "cible")
        proteger_moteur(rep)
        preparation.moteur()
        cible = local("contrelecture/cible")
        need(not cible.exists(), "Un dossier CTranslate2 est apparu entre-temps.")
        rep.rename(cible)  # Windows refuse le remplacement d'un dossier existant.


def installer(e):
    if not e.manque:
        return
    print("Préparation de", NOMS[e.outil], flush=True)
    if e.outil == "ced":
        installer_ced()
    elif e.outil == "wespeaker":
        timbre.telecharger()
    else:
        if e.moteur_absent:
            installer_moteur()
        whisper.dossier("base", recuperer=True)
    need(not inventaire(e.outil).manque, "Contrôle incomplet — " + NOMS[e.outil])


def afficher(etats):
    for e in etats:
        info = f"{e.manque:,} octets à récupérer" if e.manque else "fichiers vérifiés"
        print(f"{NOMS[e.outil]} — {info}".replace(",", " "))
    n = sum(e.manque for e in etats)
    volume = f"{n:,}".replace(",", " ")
    mo = f"{n / 1e6:.2f}".replace(".", ",")
    print(f"Reste à télécharger — {volume} octets ({mo} Mo).", flush=True)
    return n


def main(argv=None):
    p = argparse.ArgumentParser(description="Contrôles CPU facultatifs du studio Windows. Sans option, inventaire hors ligne.")
    action = p.add_mutually_exclusive_group()
    action.add_argument("--plan", action="store_true", help="Estimer les fichiers manquants, hors ligne.")
    action.add_argument("--verifier", action="store_true", help="Vérifier les modèles et leurs dépendances, hors ligne.")
    action.add_argument("--installer", action="store_true", help="Télécharger uniquement les fichiers manquants.")
    p.add_argument("outils", nargs="*", metavar="OUTIL", help="ced, wespeaker ou whisper. Par défaut, les trois.")
    args = p.parse_args(argv)
    if set(args.outils).difference(OUTILS):
        p.error("Choisir parmi ced, wespeaker et whisper.")
    choix = [k for k in OUTILS if not args.outils or k in args.outils]
    emplacement()
    if args.installer:
        need(os.name == "nt" and os.getenv("CUENIMA_LEGER") != "1",
             "L’installation de ces contrôles demande le studio Windows complet.")
    with exclusif() if args.installer else nullcontext():
        etats = [inventaire(nom) for nom in choix]
        reste = afficher(etats)
        if not (args.verifier or args.installer):
            return 0
        if args.verifier:
            need(reste == 0, "Compléments manquants. Utiliser --installer pour les récupérer.")
        print("Contrôle des dépendances du studio…", flush=True)
        dependances(choix)
        if args.installer and reste:
            if any(e.moteur_absent for e in etats):
                need(inside(base.ROOT, base.VENV + "/Lib/site-packages/pip/__main__.py").is_file(),
                     "Le Python du studio doit disposer de pip pour installer Whisper.")
            # Marge pour le moteur décompressé et les fichiers temporaires de pip.
            marge = 256 * 1024**2 if any(e.moteur_absent for e in etats) else 0
            need(shutil.disk_usage(ICI).free >= reste + marge, "Espace disque insuffisant.")
            for e in etats:
                installer(e)
        print("Fichiers et dépendances des contrôles choisis vérifiés.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (urllib.error.URLError, subprocess.CalledProcessError) as exc:
        # Les URL de redirection temporaires et arguments de pip n'ont pas à être journalisés.
        print("Téléchargement interrompu.", type(exc).__name__, getattr(exc, "code", ""), file=sys.stderr)
        raise SystemExit(2)
    except (Refus, OSError, ValueError, RuntimeError) as exc:
        print("Contrôle interrompu —", exc, file=sys.stderr)
        raise SystemExit(1)
