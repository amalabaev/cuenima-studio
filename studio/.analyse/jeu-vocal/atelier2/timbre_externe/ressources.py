"""Ressource ONNX facultative. Aucune requête réseau lors de l'import ni de l'analyse."""
from __future__ import annotations

import hashlib
from pathlib import Path
from importlib.machinery import PathFinder
import sys

ICI = Path(__file__).resolve().parent
X = ICI.parents[1]
LIB = X.parent / 'qwen-tts/lib'
NOM = "WeSpeaker · ResNet34 VoxCeleb"
FICHIER = "voxceleb_resnet34.onnx"
POIDS = ICI / 'modele' / FICHIER
OCTETS = 26534127
SHA256 = "9fea6516d7ad6bf0a76c7689f5a49b65d330fad6dde96c91bb4435ffbfe056a1"
REVISION = "ff1ac5bca8ef11e90662b879aa923979e0bd277b"
URL = f"https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34/resolve/{REVISION}/{FICHIER}"


def verifier(fichier=POIDS):
    """Vérifie aussi la somme avant le passage à ONNX Runtime."""
    f = Path(fichier)
    if f.stat().st_size != OCTETS or f.is_symlink():
        raise ValueError("Fichier du modèle WeSpeaker inattendu.")
    h = hashlib.sha256()
    with f.open("rb") as src:
        for bloc in iter(lambda: src.read(262144), b''):
            h.update(bloc)
    if h.hexdigest() != SHA256:
        raise ValueError("Empreinte SHA-256 du modèle WeSpeaker incorrecte.")


def diagnostic():
    erreurs = []
    try:
        verifier()
    except FileNotFoundError:
        erreurs.append("Poids facultatifs absents. Consulter le guide du contrôle de timbre.")
    except (OSError, ValueError) as exc:
        erreurs.append(str(exc))
    for nom in ("numpy", "scipy", "soundfile", "onnxruntime"):
        if not (PathFinder.find_spec(nom) or nom == 'onnxruntime' and PathFinder.find_spec(nom, [str(LIB)])):
            erreurs.append(f"Bibliothèque {nom} absente.")
    return {"pret": not erreurs, "moteur": NOM, "execution": "processeur, un fil",
            "erreurs": erreurs, "poids": OCTETS, "sha256": SHA256}


def moteur():
    # L'environnement du studio possède une seconde bibliothèque de dépendances.
    # Le modèle et le calcul sont indépendants du générateur.
    verifier()
    if PathFinder.find_spec("onnxruntime"):
        import onnxruntime as ort
    else:
        sys.path.append(str(LIB))
        try:
            import onnxruntime as ort
        finally:
            sys.path.remove(str(LIB))
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    options.add_session_config_entry("session.inter_op.allow_spinning", "0")
    session = ort.InferenceSession(str(POIDS), sess_options=options, providers=["CPUExecutionProvider"])
    if session.get_providers() != ["CPUExecutionProvider"]:
        raise RuntimeError("Exécution CPU indisponible.")
    return session


def telecharger():
    """Réseau uniquement sur appel explicite du programme d'installation."""
    import tempfile
    import urllib.request
    if POIDS.exists():
        verifier()
        return
    if POIDS.parent.is_symlink() or POIDS.parent.resolve().parent != ICI:
        raise ValueError("Le dossier du modèle doit rester dans ce module.")
    POIDS.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=POIDS.parent, prefix='telechargement-') as temp:
        cible = Path(temp) / FICHIER
        requete = urllib.request.Request(URL, headers={"User-Agent": "Cuenima-ControleTimbre/1"})
        with urllib.request.urlopen(requete, timeout=45) as reponse, cible.open("xb") as sortie:
            if not reponse.geturl().startswith("https://"):
                raise ValueError("Redirection non sécurisée.")
            restant = OCTETS
            while restant > 0:
                bloc = reponse.read(min(262144, restant))
                if not bloc:
                    raise ValueError("Téléchargement incomplet.")
                sortie.write(bloc)
                restant -= len(bloc)
            if reponse.read(1):
                raise ValueError("Ressource de taille inattendue.")
        verifier(cible)
        cible.rename(POIDS)


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description="Téléchargement facultatif des poids WeSpeaker.")
    p.add_argument("--installer", action="store_true", help="télécharger les 26,5 Mo officiels vérifiés")
    if p.parse_args().installer:
        telecharger()
    print(diagnostic())
