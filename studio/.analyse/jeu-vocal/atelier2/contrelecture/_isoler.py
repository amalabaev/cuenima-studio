"""Un seul lecteur secondaire CPU pour la sélection. Aucun appel réseau."""
from __future__ import annotations
import os
import sys
import base64
import subprocess
import json
from pathlib import Path
from threading import Thread
from queue import Queue,Empty

from ._memoire import reserve

D=Path(__file__).resolve().parent

def echange(p,pcm,tube):
    try:
        p.stdin.write(base64.b64encode(pcm)+b"\n")
        p.stdin.flush()
        data=p.stdout.readline(8193)
        if not (0<len(data)<=8192 and data.endswith(b"\n")):
            raise ValueError("lecture interrompue")
        tube.put(json.loads(data))
    except Exception:
        tube.put({"erreur":"lecture interrompue"})

def demarrer():
    reserve(prevoir=500,limiter=False)
    env=dict(os.environ)
    for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS",
              "VECLIB_MAXIMUM_THREADS","HF_HUB_OFFLINE","HF_HUB_DISABLE_TELEMETRY",
              "TRANSFORMERS_OFFLINE"):
        env[k]="1"
    t=D/"temp"
    if t.resolve()!=t or t.is_symlink():
        raise ValueError("Répertoire temporaire non conforme")
    t.mkdir(exist_ok=True)
    env.update(TEMP=str(t),TMP=str(t),TMPDIR=str(t),TOKENIZERS_PARALLELISM="false",
               CUDA_VISIBLE_DEVICES="",HF_HOME=str(t/"hf"),PIP_CACHE_DIR=str(t/"pip"),
               TORCH_HOME=str(t/"torch"),USE_TORCH="0",USE_TF="0",USE_FLAX="0")
    fl=getattr(subprocess,"CREATE_NO_WINDOW",0)|getattr(subprocess,"BELOW_NORMAL_PRIORITY_CLASS",0)
    return subprocess.Popen([sys.executable,"-IBX","utf8",str(D/"_session.py")],
             cwd=str(D),env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
             stderr=subprocess.DEVNULL,creationflags=fl)

class Session:
    def __init__(self):
        self.p=None
        self.pic=0
        self.libre=None

    def transcrire(self,pcm):
        if self.p is None:
            self.p=demarrer()
        reserve(prevoir=100,limiter=False)
        tube=Queue(maxsize=1)
        tâche=Thread(target=echange,args=(self.p,pcm,tube),daemon=True)
        tâche.start()
        try:
            doc=tube.get(timeout=16.)
        except Empty:
            self.fermer(force=True)
            raise TimeoutError("Temps de transcription dépassé")
        if doc.get("erreur"):
            self.fermer(force=True)
            if doc["erreur"]=="mémoire":
                raise MemoryError
            raise ValueError("Écoute interrompue")
        self.pic=max(self.pic,doc["pic"])
        self.libre=min(self.libre or 10**8,doc["libre"])
        return doc["lecture"]

    def fermer(self,force=False):
        p,self.p=self.p,None
        if not p:
            return
        if force and p.poll() is None:
            p.kill()
        try:
            p.stdin.close()
        except (BrokenPipeError,OSError):
            pass
        try:
            p.wait(timeout=1.)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(timeout=2.)
        finally:
            p.stdout.close()
