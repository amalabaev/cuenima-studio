"""Part de souffle dans une voyelle, pour les trois voix Qwen du studio.

L'unique variable à prédire concerne le son. Une voix de poitrine tremblée
ou criée devient elle aussi bruitée. Le partenaire vérifie donc séparément
la tessiture, ne nomme aucune émotion et garde une option d'abstention.
Les coefficients apprennent la transformation acoustique des 228 paires
fictives de laboratoire/entendre_air.py, pas la personne qui parle.
"""
from __future__ import annotations
import numpy as np
from scipy.fft import rfft
from ..indices._signal import _hauteur,HOP,FS

def parametres(s):
    if s.onde is None or s.actifs is None or np.count_nonzero(s.actifs)<8:return {}
    m=s.mesures
    q=('part_voisee','periodicite','aigus_graves_db','projection_db','grave_db','largeur_spectrale')
    a={k:float(m.get(k)or 0) for k in q}
    v,f,r=_hauteur(s.onde,s.actifs)
    blocs=np.lib.stride_tricks.sliding_window_view(np.pad(s.onde,(360,360)),720)[HOP//2::HOP][:len(v)]
    spec=np.abs(rfft(blocs*np.hanning(720).astype('f'),1024,axis=1,workers=1))**2
    h=np.fft.rfftfreq(1024,1./FS).astype('f')
    pwr=spec[:,5:106].sum(1)+1e-12
    ok=s.actifs&(pwr>.07*np.quantile(pwr[s.actifs],.85))
    if ok.sum()<8:return {}
    # Pour ne pas pondérer la phrase avec les sifflements des consonnes.
    a.update(period_25=np.quantile(r[ok],.25),period_80=np.quantile(r[ok],.8))
    for nom,b,j in (('ligne',ok&v,True),('cretes',ok&(pwr>=np.median(pwr[ok])),False)):
        if not j:
            b&=(spec[:,5:106].sum(1)>=spec[:,196:355].sum(1)*.8)
        if b.sum()<6:b=ok
        t=spec[b]+1e-13
        cs=np.cos((2.*np.pi*h)/f[b,None].astype('f'))
        for n,(u,w) in enumerate(((70,635),(635,1725),(1725,3325),(3325,6025),(6025,7400))):
            z=t[:,(h>=u)&(h<w)]
            harmon=(z*cs[:,(h>=u)&(h<w)]).sum(1)/z.sum(1)
            plat=np.log(z).mean(1)-np.log(z.mean(1))
            st=np.log(z.sum(1)/pwr[b])
            largeur=np.sqrt(z).sum(1)**2/(z.sum(1)*z.shape[1])
            for e,g in (('par',harmon),('plat',plat),('db',st),('larg',largeur)):
                for num,res in enumerate(np.quantile(g,(.25,.5,.75))):
                    a[nom+str(n)+'_'+e+str(num)]=res
    return a



def indice(s):
    """Indice borné à 0…1. La calibration n'est valable que pour notre rendu."""
    d=parametres(s)
    if not d:return 0.
    x=np.array([d[k]for k in _NOMS])
    y=np.clip((x-_CENTRES)/_ECARTS,-3.,3.)@_POIDS+_CONSTANTE
    return float(1./(1.+np.exp(-np.clip(y,-36.,36.)))) if np.isfinite(y) else 0.


# CALIBRAGE
_NOMS=(
    'ligne3_db0','ligne1_db0','cretes3_par2','cretes2_par2','ligne2_larg2',
    'cretes2_larg0','cretes1_plat0','grave_db','ligne3_par2','ligne2_larg1',
    'ligne2_plat2','cretes1_db0','cretes3_db0','ligne3_db1','ligne2_larg0',
    'cretes3_larg0','ligne1_plat0','ligne2_par2','cretes3_db1','period_80',
    'ligne1_par2','ligne2_db0','ligne0_par1','cretes2_plat2','ligne3_plat1',
)
_CENTRES=np.array((
    -5.773951311,-4.927553026,0.2953738575,0.4440987303,0.6707814276,
    0.5032081075,-2.409045643,0.07583089912,0.2548212588,0.5958984342,
    -0.9396394759,-4.427290191,-5.854586355,-4.925567456,0.5177135044,
    0.4437327829,-2.166967215,0.4011800592,-5.111658737,0.8976587039,
    0.6417697917,-5.038176463,0.845569375,-1.058249901,-1.382181434,
))
_ECARTS=np.array((
    1.688665745,1.266349641,0.2670776882,0.2866134389,0.08220308719,
    0.14272402,1.229232878,6.589009233,0.239214405,0.106861706,
    0.2945656027,1.516354806,1.655796523,1.433305388,0.1270983226,
    0.1130070377,1.101800403,0.2734379891,1.448933471,0.05273156484,
    0.2277557826,1.529624021,0.09624866908,0.4288819754,0.4145813246,
))
_POIDS=np.array((
    0.7750672776,0.4679408773,-0.5771484207,-0.5026875377,0.4120761383,
    0.3448988381,0.5675878787,-0.2496015338,-0.42490529,0.4080606873,
    0.3627276827,0.2513142246,0.6033284847,0.6606583961,0.397804184,
    0.2838830627,0.5578344219,-0.3789830098,0.4796301268,0.2611893342,
    -0.2996983146,0.5257154883,0.3088398795,0.2556205328,-0.02694310465,
))
_CONSTANTE=-0.5478165954
