"""Cache local, non partagé, des seuls portraits fictifs de la distribution.
Aucun WAV importé ne passe par cette fonction. Les tenseurs se reconstruisent à
l'identique depuis les formes sérialisées du modèle Base, sans objet exécutable.
"""
from __future__ import annotations
import hashlib,json,os,secrets
from pathlib import Path

def empreinte(root,path):
    meta=root.parent/'qwen-tts'/'modele'
    f=hashlib.sha256()
    f.update(b'base-qwen3-tts-1.7b-12hz/v1')
    for p in [path,path.with_suffix('.json'),meta/'config.json',meta/'model.safetensors',meta/'speech_tokenizer/model.safetensors']:
        f.update(p.name.encode())
        if p.suffix=='.safetensors':
            stat=p.stat()
            f.update(str((stat.st_size,stat.st_mtime_ns)).encode())
        else:f.update(p.read_bytes())
    return f.hexdigest()
def integrite(ident,x,y):
    return hashlib.sha256(ident.encode()+x.tobytes()+y.tobytes()).hexdigest()
def ancre(q,ref):
    import numpy as np,torch
    from distribution import BASE_ACTEURS
    from garde import ROOT as X,checkpoint
    from voix import timbre
    if ref not in [v[1] for v in BASE_ACTEURS.values()]:return q.prompt(ref,False)
    if (ref,False) in q.prompts:return q.prompt(ref,False)
    path,txt=timbre(ref)
    ident=empreinte(X,path)
    dossier=X/'temp'/'portraits-qwen'
    f=dossier/(ident+'.npz')
    if f.is_file() and f.stat().st_size<131072:
        try:
            with np.load(f,allow_pickle=False) as data:
                x=data['x'];y=data['y']
                if (x.dtype!=np.float32 or x.shape!=(2048,) or y.dtype!=np.int16 or
                    y.ndim!=2 or y.shape[1]!=16 or not 1<=len(y)<=300 or not np.isfinite(x).all() or
                    not .001<np.linalg.norm(x)<3000 or y.min()<0 or y.max()>=2048 or
                    str(data['sig'])!=integrite(ident,x,y)):raise ValueError('Données à régénérer.')
            from qwen_tts.inference.qwen3_tts_model import VoiceClonePromptItem
            tt=q.model.model.talker
            z=VoiceClonePromptItem(ref_code=torch.as_tensor(y,dtype=torch.long,device=tt.device),
                ref_spk_embedding=torch.as_tensor(x,device=tt.device,dtype=tt.dtype),
                x_vector_only_mode=False,icl_mode=True,ref_text=txt)
            q.prompts[ref,False]=z
            return z
        except (ValueError,KeyError,OSError,EOFError):pass
    checkpoint()
    ans=q.prompt(ref,False)
    x=ans.ref_spk_embedding.detach().float().cpu().numpy()
    y=ans.ref_code.detach().cpu().numpy().astype('int16')
    dossier.mkdir(exist_ok=True,parents=True)
    t=f.with_suffix('.'+secrets.token_hex(5)+'.tmp')
    with t.open('wb') as h:np.savez(h,x=x,y=y,sig=integrite(ident,x,y))
    t.replace(f)
    return ans
def charger(q,refs):
    for ref in dict.fromkeys(refs):ancre(q,ref)
