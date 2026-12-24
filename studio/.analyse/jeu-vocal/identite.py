"""Comparer des portraits de fiction avec la scène et les autres prises. Une distance n’est pas un verdict."""
from pathlib import Path
import sys,os,json,math,re,argparse,hashlib
from garde import ROOT as X,env
env()
from regie import save,read,safe
from aligner import signature
import numpy as np
ROOT=X/'empreintes'
def normaliser(x):
    return x/np.maximum(1e-7,np.linalg.norm(x,axis=-1,keepdims=True))
def chemin(lot):
    return ROOT/(safe(lot)+'.npz')
def enregistrer(lots):
    from timbre import Voix
    from garde import checkpoint
    import time
    ROOT.mkdir(exist_ok=True)
    enc=None
    for lot in lots:
        donnees={};index={}
        path=chemin(lot)
        paths=sorted((X/'takes'/safe(lot)).glob('*.wav'))
        if not paths:raise ValueError('Prises absentes '+lot)
        for p in paths:
            if p.with_suffix('.json').exists():
                label=read(p.with_suffix('.json')).get('p')
                if label in ('I','L','M'):index[p.stem]=signature(p,'e2-'+label)
        if not index:raise ValueError('Aucune prise utilisable')
        if path.exists():
            with np.load(path,allow_pickle=False) as a:
                if json.loads(str(a['index']))==index:continue
        if not enc:enc=Voix()
        rows=[]
        for k,key in enumerate(index):
            checkpoint()
            y,sec=enc.one(X/'takes'/lot/(key+'.wav'))
            rows.append(y)
            if not k%9:time.sleep(.043)
        data=np.stack(rows)
        if not np.isfinite(data).all():raise ValueError('Empreinte invalide')
        with path.with_suffix('.part').open('wb') as target:
            np.savez(target,index=json.dumps(index,ensure_ascii=False),x=data.astype(np.float32))
        path.with_suffix('.part').replace(path)
        print(lot,len(rows),data.shape,flush=True)
def charger(lots):
    out={}
    for lot in dict.fromkeys(lots):
        f=chemin(lot)
        if not f.is_file():continue
        with np.load(f,allow_pickle=False) as d:
            index=json.loads(str(d['index']))
            for name,vector in zip(index,d['x']):out[lot+'/'+name]=vector
    return out
def banque(cast,lots):
    refs=[k.split('/')[0] for k in cast.values()]
    raw=charger(refs+list(lots))
    if not raw or not set(cast.values()).issubset(raw):return None
    anchors={k:raw[name] for k,name in cast.items()}
    center=np.stack(list(anchors.values())).mean(0)
    return {k:normaliser(v-center) for k,v in anchors.items()},{k:normaliser(v-center) for k,v in raw.items()}
def mesurer(cast,lots):
    data=banque(cast,lots)
    if not data:return None
    refs,values=data
    return {u:dict(cos={k:round(float(v@z),5) for k,z in refs.items()},embedding=v) for u,v in values.items()}
def installer(groups,cast,lots):
    """Attacher les comparaisons des acteurs du studio, hors chuchotements et enregistrements trop courts."""
    data=mesurer(cast,lots)
    if not data:return False
    for items in groups.values():
        for row in items:
            p=row['take']['p'];u=row['name'];v=data.get(u)
            if not v:continue
            margin=v['cos'][p]-max(b for k,b in v['cos'].items() if k!=p)
            row['t']={'methode':'portrait','cos':v['cos'],'margin':round(margin,4)}
            row['_code']=v['embedding']
    return True
def protocole(cast,lots):
    import statistics as st
    d=mesurer(cast,lots)
    stat={}
    for lot in lots:
        for f in (X/'takes'/lot).glob('*.json'):
            a=read(f);label=a['p']
            k=lot+'/'+f.stem
            if k not in d:continue
            if 'direction' not in a:continue
            if a['ref']!=cast[label] or a['direction']['ton']=='confidence':continue
            if a.get('guide') and a.get('style'):continue
            name=lot+'-'+('style' if a.get('guide') and a['guide']!=a['ref'] else 'seul')
            rec=d[k];score=rec['cos'][label];other=max(w for p,w in rec['cos'].items() if p!=label)
            stat.setdefault(name,[]).append([score,score-other,int(score>other),label,a['duration']])
    for k,items in sorted(stat.items()):
        print(k,len(items),round(st.mean(x[2] for x in items),3),round(st.median(x[0] for x in items),3),round(st.median(x[1] for x in items),3))
    save(ROOT/'controle.json',stat)
if __name__=='__main__':
    from jeu2 import ROLES,voice
    ap=argparse.ArgumentParser()
    ap.add_argument('lots',nargs='+');ap.add_argument('--bilan',action='store_true')
    args=ap.parse_args()
    if args.bilan:protocole({p:voice(v) for p,v in ROLES.items()},args.lots)
    else:enregistrer(args.lots)