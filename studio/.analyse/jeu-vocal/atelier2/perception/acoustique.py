"""Observations vocales par prise, indépendantes du texte et de la consigne.
Les rôles récurrents ont chacun une hauteur de référence en voix parlée.
"""
from __future__ import annotations
import numpy as np
from scipy.fft import rfft,dct
from scipy.ndimage import median_filter
from ..indices._signal import _hauteur,_zones
from functools import lru_cache
import math

@lru_cache(maxsize=1)
def filtres():
    freq=np.fft.rfftfreq(512,1./16000.)
    log=lambda hz:1127.*np.log(1.+hz/700.)
    inv=lambda z:700.*np.expm1(z/1127.)
    inter=inv(np.linspace(log(60.),log(7590.),36))
    tri=np.minimum((freq-inter[:-2,None])/np.diff(inter)[:-1,None],(inter[2:,None]-freq)/np.diff(inter)[1:,None])
    return np.maximum(tri,0).astype('f4'),freq

def dessiner(prise,zones,role):
    if prise.onde is None or role not in ('I','L','M'):return None
    sortie={};m=prise.mesures
    actif=prise.actifs;x=prise.onde;total=len(actif)
    voix,f,clarte=_hauteur(x,actif)
    reference={'I':210.,'L':109.,'M':217.}[role]
    def poser(k,d):
        d=np.nan_to_num(np.ravel(d),nan=0.,posinf=0.,neginf=0.)
        sortie[k]=d.astype('f4')
    def base(k,default=0):
        return default if m.get(k) is None else m[k]
    def mel(k):return 12.*math.log2(base(k,reference)/reference)
    db=10.*np.log10(np.maximum(1.e-9,np.mean(np.square(x.reshape(-1,160)),axis=1)))
    trames=np.lib.stride_tricks.sliding_window_view(np.pad(x,(200,200)),400)[80::160][:total]
    fft=rfft((trames*np.hanning(400)).astype('f4'),512,axis=1,workers=1)
    p=fft.real**2 + fft.imag**2
    tri,freq=filtres()
    p/=np.maximum(1.e-7,p.sum(1,keepdims=True))
    centre=(p@freq)
    centre=np.log2(1.+centre/200.)
    aigus=np.log(np.maximum(1.e-7,p[:,67:200].sum(1)))
    sonores=p@tri.T
    mf=dct(np.log(sonores+1.e-7),norm="ortho",axis=1)[:,1:16]
    def stats(v,masque,nb=4):
        a=v[masque]
        if len(a)<nb:return [0.]*4
        return [*np.percentile(a,[20.,50.,85.]),np.std(a)]
    def mouv(v,masque,n=4):
        delta=v[n:]-v[:-n]
        ok=masque[n:]&masque[:-n]
        return stats(np.abs(delta),ok)
    def moy(a,b):return np.median(a[b]) if np.count_nonzero(b)>=3 else 0
    pause=[b-a for a,b in _zones(~actif) if b-a>=6]
    nb=np.sum(actif)
    ton=median_filter(12.*np.log2(f/reference),size=3,mode='nearest')
    demi=np.arange(total)>=total//2
    # Prosodie de base et relief par rapport à la hauteur du personnage.
    poser('ac',[mel('f0_hz'),mel('f0_q25_hz'),mel('f0_q90_hz'),
        *[base(k) for k in ('periodicite','part_voisee','fin_dt','mouvement_dt','ambitus_dt',
        'dynamique_db','grave_db','aigus_graves_db','projection_db','largeur_spectrale')],
        nb/total,base('noyaux_s',5.),base('contraste_db',6.),base('variabilite_rythme_pct',34.),
        base('variation_energie_db'),base('pauses_s')/max(.1,base('duree_s')),
        len(pause)*100/total,max(pause,default=0)/total])
    poser('mel',[*mouv(ton,voix,3),*mouv(ton,voix,8),*stats(clarte,actif),*mouv(clarte,actif),
        *stats(ton,voix & (db>np.percentile(db[actif],60.))),*mouv(db,actif),*stats(db,voix),
        moy(ton,voix & demi)-moy(ton,voix & ~demi),
        moy(clarte,actif & demi)-moy(clarte,actif & ~demi),
        moy(db,actif & demi)-moy(db,actif & ~demi)])
    poser('sp',[*stats(centre,actif),*stats(centre,voix),*stats(aigus,actif),*stats(aigus,voix),
        *mouv(centre,actif),*mouv(aigus,actif),
        moy(centre,actif & demi)-moy(centre,actif & ~demi),
        moy(aigus,actif & demi)-moy(aigus,actif & ~demi)])
    val=mf[actif]
    poser('mf',np.r_[np.mean(val,0),np.std(val,0),np.mean(np.abs(np.diff(val,axis=0)),0)])
    if zones:
        u=np.stack([z.valeurs for z in zones])
        cr=np.max(u,0)
        groups=[(0,1),(2,4),(8,13),(12,15),(15,16),(16,22),(22,26),(26,28),(31,34),(41,47),(47,51)]
        h=np.array([cr[a:b].max() for a,b in groups])
        poser('gest',np.r_[h**.5,np.log(h+.00015)])
        poser('ced',np.log(cr[:61]+.00012))
        poser('tout',np.log(cr+.00012))
    return sortie
