"""VoxCPM2. Contrôles locaux, chemins et préparation des données sans charger torch."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import sys
import time
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MODEL = ROOT / ".analyse/voix-locales/model"
RUNS = HERE / "runs"
VERSION = "jeu-vocal-vox-v1"
MIB = 1 << 20

def require(ok, message):
    if not ok:
        raise ValueError(message)

class Halt(Exception):
    pass

def poll(run):
    """Coopère avec garde.py entre chaque micro-lot, y compris durant la validation."""
    waiting = False
    while True:
        for p in (HERE.parent / "STOP", HERE / "STOP", run / "STOP"):
            if p.exists():
                raise Halt(f"Demande d’arrêt détectée dans {p}")
        if "torch" not in sys.modules or not (HERE.parent / "PAUSE_GPU").exists():
            if waiting:
                print("Signal de reprise du superviseur.")
            return
        if not waiting:
            print("Suspension demandée par le superviseur.")
            waiting = True
        time.sleep(.35)

def gpu(cap, run):
    """Limite l'allocateur PyTorch. Le pilote et le contexte CUDA ont une consommation distincte."""
    poll(run)
    require(2048 <= cap <= 6656, "Plafond VRAM autorisé entre 2048 et 6656 Mio.")
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA absent.")
    total = torch.cuda.get_device_properties(0).total_memory
    torch.cuda.set_per_process_memory_fraction(min(cap*MIB/total, .75), 0)
    if not torch.cuda.is_bf16_supported():
        raise RuntimeError("Cette configuration nécessite le type BF16 natif.")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.backends.cudnn.benchmark = False
    free, total = torch.cuda.mem_get_info(0)
    print(f"VRAM libre {free/MIB:.0f} Mio, plafond PyTorch {cap} Mio.")
    require(free >= (cap+512)*MIB, "Trop peu de VRAM libre pour préserver une marge de 512 Mio.")
    return torch

def run_path(name):
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,74}", name) and not name.endswith("."),
            "Nom de session simple attendu, p. ex. pilote-01.")
    result = (RUNS/name).resolve()
    require(result.parent == RUNS, "Session hors du dossier local.")
    return result

def read_reference(path,rate,block,padding):
    """Chemin WAV/FLAC de librosa.load sans JIT. Préserve le côté du remplissage."""
    import numpy as np
    import soundfile as sf
    import soxr
    require(padding in ("left","right") and block>0,"Remplissage non reconnu.")
    x,sr=sf.read(path,dtype="float32")
    if x.ndim==2:
        x=x.T.mean(axis=0)
    if sr!=rate:
        size=int(np.ceil(len(x)*(float(rate)/sr)))
        x=soxr.resample(x,sr,rate,quality="soxr_hq")[:size]
        if len(x)<size:
            x=np.pad(x,(0,size-len(x)))
    rest=(-len(x))%block
    if rest:
        x=np.pad(x,(rest,0) if padding=="left" else (0,rest))
    return np.ascontiguousarray(x,dtype=np.float32)
