"""Sous-processus facultatif de transcription sans instruction textuelle."""
import sys
import io
import os
import json
import math
import base64
from pathlib import Path

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D))

def envoyer(v):
    sys.stdout.buffer.write(json.dumps(v,ensure_ascii=True,allow_nan=False).encode("ascii")+b"\n")
    sys.stdout.buffer.flush()

def travailler():
    from _memoire import reserve
    from _ecoute import Moteur
    import soundfile as sf
    lecteur=None
    for _ in range(160):
        ligne=sys.stdin.buffer.readline(4_000_006)
        if not ligne:
            break
        if len(ligne)>4_000_001 or not ligne.endswith(b"\n"):
            return
        buf=io.BytesIO(base64.b64decode(ligne[:-1],validate=True))
        details=sf.info(buf)
        if (details.channels!=1 or details.samplerate not in (24000,48000)
            or not .35<=details.duration<=10.1):
            envoyer(dict(erreur="format"))
            continue
        if lecteur is None:
            lecteur=Moteur("base")
        buf.seek(0)
        longueur=max(400,math.ceil(details.duration*100+5))
        lecture=lecteur.lecture(buf,trames=longueur,largeur=3)
        libre,maintenant,pic=reserve()
        envoyer(dict(lecture=lecture,pic=pic,libre=libre))

if __name__=="__main__":
    try:
        travailler()
    except MemoryError:
        envoyer(dict(erreur="mémoire"))
    except Exception:
        envoyer(dict(erreur="module ou fichier indisponible"))
