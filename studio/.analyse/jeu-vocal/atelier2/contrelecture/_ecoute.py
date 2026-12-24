"""Écoute Whisper CPU autonome. Ne reçoit jamais le script attendu.

Les poids proviennent de Systran/faster-whisper-base. Le calcul
des bandes Mel est local, d'après les paramètres ouverts de Whisper.
"""
from __future__ import annotations
import os
import sys
import math
from pathlib import Path
from functools import lru_cache
from time import perf_counter
from _memoire import reserve
from installer import dossier

D=Path(__file__).resolve().parent

@lru_cache(maxsize=1)
def filtres():
    import numpy as np
    # 80 bandes de Slaney, normalisation par aire, trames de 25 ms à 16 kHz.
    a=math.log(6.4)/27
    bornes=np.linspace(0,15+math.log(8)/a,82)
    hz=np.where(bornes<15, (1000/15)*bornes, 1000*np.exp((bornes-15)*a))[:,None]
    f=np.arange(201)*40.
    p,c,d=hz[:-2],hz[1:-1],hz[2:]
    fbank=np.maximum(0,np.minimum((f-p)/(c-p),(d-f)/(d-c))) * (2/(d-p))
    return fbank.astype(np.float32),np.hanning(401)[:-1].astype(np.float32)

def echantillons(f):
    import numpy as np
    import soundfile as sf
    with sf.SoundFile(f) as w:
        sr=w.samplerate
        if w.channels!=1 or sr not in (16000,24000,48000) or w.format not in ('WAV','WAVEX'):
            raise ValueError('Format non analysé')
        if not .35*sr<=w.frames<=12*sr:
            raise ValueError("Réplique trop brève ou trop longue")
        y=w.read(dtype="float32")
    if not np.isfinite(y).all() or not .001<np.max(np.abs(y))<8.:
        raise ValueError("Signal inutilisable")
    if sr!=16000:
        # 24→16 et 48→16 passent par une grille de 48 kHz puis le même filtre.
        mult=48000//sr
        if mult>1:
            base=np.zeros(y.size*mult,dtype=y.dtype)
            base[::mult]=y
            y=base
        u=np.arange(-48,49)
        h=np.sinc(.314*u)*np.kaiser(len(u),8.)
        y=np.convolve(y,(h*(mult/h.sum())).astype('float32'),'same')[::3]
    return y

def signal(y,trames=3000,marge=0):
    import numpy as np
    if not 8<=trames<=3000 or len(y)+marge+400 > trames*160:
        raise ValueError('Fenêtre insuffisante')
    if marge:
        y=np.pad(y,(marge,0))
    y=np.pad(y,(200,0),mode='reflect')
    y=np.pad(y,(0,400))
    fenetres=np.lib.stride_tricks.sliding_window_view(y,400)[::160]
    fb,h=filtres()
    s=np.abs(np.fft.rfft(fenetres*h,axis=-1))**2
    bandes=np.full((80,trames),1e-10,np.float32)
    bandes[:,:len(s)] = fb@s.astype(np.float32).T
    np.maximum(bandes,1e-10,out=bandes)
    np.log10(bandes,out=bandes)
    np.maximum(bandes,bandes.max()-8.,out=bandes)
    bandes+=4.
    bandes*=.25
    return bandes[None]

class Moteur:
    def __init__(self,modele="base"):
        reserve(prevoir=538)
        root=dossier(modele)
        cible=D/"cible"
        from installer import moteur
        moteur()
        sys.path.insert(0,str(cible))
        import ctranslate2
        from tokenizers import Tokenizer
        if ctranslate2.__version__!="4.9.4":
            raise ValueError("Version CTranslate2 différente")
        self.ct=ctranslate2
        self.modele=modele
        self.net=ctranslate2.models.Whisper(str(root),device="cpu",compute_type="int8",
                         intra_threads=1,inter_threads=1)
        if self.net.device!="cpu" or self.net.n_mels!=80:
            raise ValueError("Modèle ou périphérique inattendu")
        reserve(prevoir=110)
        self.tok=Tokenizer.from_file(str(root/"tokenizer.json"))
        self.prompt=[self.tok.token_to_id("<|"+t+"|>") for t in ("startoftranscript","fr","transcribe","notimestamps")]
        if self.prompt!=[50258,50265,50359,50363]:
            raise ValueError("Vocabulaire inattendu")
        if "torch" in sys.modules:
            raise RuntimeError("Lancer dans un processus isolé")

    def lecture(self,f,trames=3000,largeur=3,marge=0):
        reserve(prevoir=135 if trames>1800 else 65)
        t=perf_counter()
        raw=echantillons(f)
        v=signal(raw,trames,marge)
        entrée=self.ct.StorageView.from_array(v)
        u=self.net.generate(entrée,[self.prompt],beam_size=largeur,
            max_length=min(110,26+round(len(raw)/1780)),return_scores=True,
            return_no_speech_prob=True)[0]
        ids=u.sequences_ids[0]
        txt=self.tok.decode(ids,skip_special_tokens=True).strip()
        return dict(entendu=txt,score=round(float(u.scores[0]),5),
                    vide=round(float(u.no_speech_prob),5),jetons=len(ids),
                    duree=round(len(raw)/16000,4),temps=round(perf_counter()-t,3))
