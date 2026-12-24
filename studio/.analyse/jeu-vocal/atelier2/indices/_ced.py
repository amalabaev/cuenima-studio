"""Lecture des poids ONNX officiels de CED-Tiny, exclusivement sur CPU."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import sys
from threading import Lock

import numpy as np

FICHIER = Path(__file__).resolve().parent / "modele" / "ced-tiny.onnx"
EMPREINTE = "3890f227660be71886ff48633d11a731993e0206db8a486781412c28a0873435"
_VERROU = Lock()


def _runtime():
    # En environnement autonome l'extension vient de l'installation Python.
    # Dans le studio, l'installation existante peut se trouver à côté du moteur.
    try:
        import onnxruntime as ort
        return ort
    except ModuleNotFoundError as e:
        if e.name != "onnxruntime":
            raise
    ici = Path(__file__).resolve()
    if (len(ici.parents) < 4 or ici.parents[2].name != "jeu-vocal"
            or ici.parents[3].name != ".analyse"):
        raise ImportError("Le paquet onnxruntime est absent.")
    lib = ici.parents[3] / "qwen-tts/lib"
    if not (lib / "onnxruntime/__init__.py").is_file():
        raise ImportError("Le paquet onnxruntime est absent.")
    chemin = str(lib)
    sys.path.append(chemin)
    try:
        import onnxruntime as ort
    finally:
        sys.path.remove(chemin)
    return ort


@lru_cache(maxsize=1)
def _session():
    if FICHIER.stat().st_size != 6_681_767:
        raise ValueError("Taille des poids CED-Tiny incorrecte.")
    poids = FICHIER.read_bytes()
    if sha256(poids).hexdigest() != EMPREINTE:
        raise ValueError("Empreinte des poids CED-Tiny incorrecte.")
    ort = _runtime()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    options.enable_mem_pattern = False
    options.enable_cpu_mem_arena = False
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    options.log_severity_level = 3
    # Modèle intégré dans un seul graphe. Aucun fournisseur GPU ni code externe.
    net = ort.InferenceSession(poids, options, providers=["CPUExecutionProvider"])
    if net.get_inputs()[0].name != "waveform" or net.get_outputs()[0].name != "logits":
        raise ValueError("Interface CED-Tiny inattendue.")
    return net


@dataclass(slots=True)
class Zone:
    debut: int
    fin: int
    ensemble: bool
    valeurs: np.ndarray


def _plages(n, largeur, avance):
    if n <= largeur:
        yield 0, n
        return
    positions = list(range(0, n - largeur + 1, avance))
    if n - largeur - positions[-1] >= avance // 3:
        positions.append(n - largeur)
    else:
        positions[-1] = n - largeur if len(positions) > 1 else 0
    for i, a in enumerate(positions):
        yield a, n if i == len(positions) - 1 else a + largeur


def evaluer(t):
    """Parcours de la prise sur deux durées. Pas de 10 ms pour les bornes."""
    with _VERROU:
        net = _session()
    n = len(t.actifs)
    zones = []
    for groupe, largeur, avance in ((True, 480, 320), (False, 176, 96)):
        if not groupe and n < largeur + 28:
            break
        for a, b in _plages(n, largeur, avance):
            if np.count_nonzero(t.actifs[a:b]) < 20:
                continue
            signal = t.onde[a * 160:b * 160] * .54
            # Un patch dure 160 ms. Conserver les attaques et compléter la
            # dernière fenêtre sans répéter les sons ni le contenu phonétique.
            entree = np.pad(signal, (2560, 2560)).reshape(1, -1)
            valeurs = net.run(["logits"], {"waveform": entree})[0][0]
            if (valeurs.shape != (527,) or not np.isfinite(valeurs).all()
                    or valeurs.min() < 0. or valeurs.max() > 1.):
                raise ValueError("Sortie CED-Tiny inattendue.")
            zones.append(Zone(a, b, groupe, valeurs))
    return zones
