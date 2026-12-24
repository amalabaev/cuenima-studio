"""Mise en relief d'un terme pendant la génération et repère sur le mix final.

Le volume de la voix est géré séparément. Les deux matrices sont issues
de phrases de synthèse des trois personnages, sans extrait d'un tiers.
"""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
import re,hashlib,contextlib,math
from .suivi import Lecture
from regie import plain

FICHIER=Path(__file__).with_name('relief.npz')
SHA='c6237f8c37d5a304ba5f0f2d1744cdd1525222d578c6b94cdef1fb29db5ab71a'
def disponible():
    return FICHIER.is_file() and FICHIER.stat().st_size<150000 and hashlib.sha256(FICHIER.read_bytes()).hexdigest()==SHA

@lru_cache(maxsize=1)
def matrice():
    import numpy as np
    if not disponible():raise ValueError("Restaurer les réglages d'appui du studio.")
    with np.load(FICHIER,allow_pickle=False) as z:v=z['axes']
    if v.shape!=(2,5,2048) or v.dtype!=np.float32 or not np.isfinite(v).all():
        raise ValueError("Dimensions de l'appui incorrectes.")
    return v

def candidat(l):
    """Un seul mot repérable, avec un peu de parole avant l'attaque."""
    mot=l.get('accent')
    if not mot or l.get('modele_jeu') or l.get('ecoute'):return ''
    if not re.fullmatch(r"[\w’'-]{2,25}",mot):return ''
    tx=plain(l['text'])
    a=list(re.finditer(r'(?<!\w)'+re.escape(plain(mot))+r'(?!\w)',tx))
    if len(a)!=1 or len(re.sub(r'\W','',tx[:a[0].start()]))<2:return ''
    return mot if disponible() else ''

def repere(ligne):
    """Le moment du mot vient du mix. L'annotation n'infère aucun sentiment."""
    from signe_ecoute import mots
    ref=ligne.get('accent') or {}
    mot=ref if isinstance(ref,str) else ref.get('mot')
    if not mot:return None
    termes=mots(mot)
    if not termes:return None
    s=[];dates=[]
    for w,a,b in ligne.get('words',()):
        for i in mots(w):s.append(i);dates.append((a,b))
    k=[n for n in range(len(s)) if s[n:n+len(termes)]==termes]
    if len(k)!=1:return None
    a,b=dates[k[0]][0],dates[k[0]+len(termes)-1][1]
    if not ligne['start']-.005<=a<b<=ligne['end']+.005:return None
    return dict(t=round(a,6),fin=round(b,6),mot=mot,source='mot')

class Signal(Lecture):
    """Une impulsion anticipée, puis une détente avant la fin syllabique."""
    def __init__(self,api,rows,portraits,axes):
        import torch
        from voix import clean
        self.originaux=rows
        trace=[]
        for r in rows:
            mot=r.get('appui_vocal')
            # La lecture sert d'horloge commune. Ses deux composantes
            # expressives sont remplacées par les axes de l'appui ci-dessous.
            trace.append(dict(r,suivi_mot=1 if mot else 0,
                 expression=dict(debut='conversation',fin='appel',pivot=mot,dose=60)))
        super().__init__(api,trace,portraits,axes)
        if not self.reperes:return
        vec=torch.as_tensor(matrice(),device=axes.device)
        self.axe,self.repos=vec[0],vec[1]
        self.finmot=self.cible.clone()
        self.largeur=self.cible.clone()
        self.renfort=torch.zeros_like(self.cible)
        self.force=torch.zeros_like(self.cible)
        for j in self.reperes:
            r=rows[j];mot=clean(r['appui_vocal']);tx=clean(r['text'])
            idx=re.search(r'(?<!\w)'+re.escape(plain(mot))+r'(?!\w)',plain(tx))
            pos=api.processor.tokenizer(tx,add_special_tokens=False,return_offsets_mapping=True)['offset_mapping']
            self.finmot[j]=sum(int(u<idx.end()) for u,v in pos)-.57
            self.largeur[j]=max(2.25,min(5.7,len(mot)*.49+1.01))
            self.renfort[j]=1.35 if r.get('ref')=='portraits/essai_L_d1' else 1.
            exp=r.get('expression') or {}
            # La mise en relief se fait plus légère avec une émotion très dirigée.
            dose=exp.get('dose',0) if exp.get('debut')!='conversation' or exp.get('fin')!='conversation' else 0
            self.force[j]=max(.57,1.-.47*dose/100)
    def observer(self,*args):
        import torch
        super().observer(*args)
        z=self.ancien[0][:,0]+self.cible
        age=self.age
        apres=age.float()+self.avant*.28-.2
        cr=(self.largeur*.39).clamp(1.1,2.1)+.34
        limite=(z-self.finmot+.7).clamp(0.,1.)
        a=(self.avant*1.96).clamp_max(1.)*self.force
        b=torch.maximum((apres-cr+.12).clamp(0.,1.),limite*(age>=2.).float())
        attaque=a*(1.-b)*self.renfort
        relache=a*b*((cr+2.4-apres)*.82).clamp(0.,1.)*1.12
        self.actif=(self.axe[None]*attaque[:,None,None]+self.repos[None]*relache[:,None,None]).transpose(0,1).to(self.tt.dtype)
    def ajouter(self,step,ordres):
        if self.actif is None or self.stamp!=step:return ordres
        return ordres+self.actif
    @contextlib.contextmanager
    def conduire(self):
        with super().conduire():yield
        for j in self.reperes:
            p=self.rows[j].get('passage')
            if p and p.get('seconde') is not None:
                self.originaux[j]['passage_appui']=dict(p,mot=self.originaux[j]['appui_vocal'])
