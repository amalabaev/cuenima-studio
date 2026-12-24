"""Réactions courtes, explicitement demandées, des trois voix synthétiques.

Elles ne changent jamais la vitesse d'une réplique. Le montage garde les
mots d'origine. L'alignement du texte et l'enveloppe du geste sont distincts.
"""
from __future__ import annotations
import hashlib,json,math,stat
from pathlib import Path

RACINE=Path(__file__).resolve().parent/'expressions_courtes'
MANIFESTE='cae8baaf252bc9897adc080f1c50f9111fd06950be0b535afcfa7d0d6feef2cb'
NIVEAUX={'bref':-12.5,'inspire':-9.6,'souffle':-11.0,'retenu':-7.4,'rire':-4.8}
SORTIES=('avant','pause','apres')
REFERENCES={'portraits/essai_I_v1':'I','portraits/essai_L_d1':'L','age/mamie_07_v':'M'}

def normaliser(x):
    if not isinstance(x,dict) or set(x)-{'nature','position','niveau'}:
        raise ValueError('Choisir un souffle ou un rire dans la liste.')
    n=x.get('nature');p=x.get('position','avant');g=x.get('niveau',0.)
    if not isinstance(n,str) or n not in NIVEAUX or p not in SORTIES:
        raise ValueError('Choisir le son et son emplacement.')
    if type(g)not in (float,int) or not math.isfinite(g) or not -9<=g<=5:
        raise ValueError('Régler le niveau du souffle ou du rire entre −9 et +5 dB.')
    return dict(nature=n,position=p,niveau=round(g,2))

def _lire(n,sig):
    f=RACINE/n
    if f.parent!=RACINE or RACINE.resolve()!=RACINE or f.resolve()!=f:raise ValueError('Répertoire de réactions déplacé.')
    t=f.lstat()
    if not stat.S_ISREG(t.st_mode) or t.st_nlink!=1 or not 50<t.st_size<=50000 or getattr(t,'st_file_attributes',0)&0x400:
        raise ValueError('Ressource de jeu invalide.')
    u=f.read_bytes()
    if hashlib.sha256(u).hexdigest()!=sig:raise ValueError('Réactions vocales différentes de celles du studio.')
    return u
def ressources():
    table=json.loads(_lire('banque.json',MANIFESTE))
    if set(table)!={p+'_'+k+'.wav'for p in REFERENCES.values()for k in NIVEAUX}:raise ValueError('Réaction manquante.')
    return table

def lire(role,nature):
    nom=role+'_'+nature+'.wav'
    return _lire(nom,ressources()[nom])

def _prise(role,nature,sr):
    import io
    import numpy as np,soundfile as sf
    from scipy.signal import resample_poly, butter,sosfilt
    x,source=sf.read(io.BytesIO(lire(role,nature)),dtype='float32')
    if source!=24000 or x.ndim!=1 or sr not in (24000,48000):raise ValueError('Réaction non compatible.')
    if source!=sr:x=resample_poly(x,sr//source,1)
    # Même passe-haut que la prise principale. Fondus courts jusqu'à zéro.
    x=sosfilt(butter(2,58,btype='highpass',fs=sr,output='sos'),x).astype('float32')
    rampe=np.sin(np.linspace(0.,math.pi/2,round(sr*.014),dtype='float32'))**2
    x[:len(rampe)]*=rampe;x[-len(rampe):]*=rampe[::-1]
    return x

def _pause(d,z,sr):
    """Choisir un vrai silence entre deux mots. Garder au moins 40 ms de part et d'autre."""
    import numpy as np
    candidats=[]
    origine=round(d['dry_start']*sr)
    rayon=round(sr*.013)
    mots=d.get('words',())
    cible=None
    if any((d.get(k)or{}).get('pivot')for k in ('expression','demande_jeu')):
        from .expression import repere_jeu
        t=repere_jeu(dict(d,expression=d.get('demande_jeu')or d.get('expression')))
        if t and t.get('mot'):cible=t['t']
    for a,b in d['pauses']:
        if b-a<.098 or a<.075 or b>d['end']-.065:continue
        for j in range(1,len(mots)):
            # CTC peut prolonger la borne d'un mot jusqu'au milieu du silence.
            gauche=mots[j-1];droite=mots[j]
            if gauche[1]>=a or droite[1]<a+.024:continue
            if abs(droite[1]-b)>.165:continue
            if cible is not None and abs(droite[1]-cible)>.21:continue
            limit=max(a+.044,gauche[1]+.060)
            fin=min(b-.044,droite[1]-.014)
            if fin<limit:continue
            for t in (max(limit,min(fin,(a+b)*.5)),limit,fin):
                k=round(t*sr)-origine
                if k<rayon or k>len(z)-rayon:continue
                niveau=float(np.sqrt(np.mean(z[k-rayon:k+rayon]**2)))
                if niveau>.0026:continue
                if any(abs(x-t)<.021 for _,x in d.get('marks',())):continue
                candidats.append((min(.38,b-a)-niveau*17.-abs(t-.5*(a+b)),k,j,a,b))
    return max(candidats,default=None)

def _silence(d,z,sr,endroit,taille):
    """Trouver du temps libre de part et d'autre du point validé.

    Le détecteur de pauses donne une fourchette. Deux consonnes sourdes à
    ses bords ne sont pas nécessairement du silence. Seuls des blocs
    consécutifs très faibles, entièrement entre deux mots, sont réutilisés.
    À défaut, l'insertion de départ reste possible sans retirer de son.
    """
    import numpy as np
    _,k,j,u,v=endroit
    origine=round(d['dry_start']*sr)
    t=(origine+k)/sr
    debut=max(u+.045,d['words'][j-1][2]+.012)
    fin=min(v-.045,d['words'][j][1]-.020)
    for _,q in d.get('marks',()):
        if q<t:debut=max(debut,q+.031)
        else:fin=min(fin,q-.031)
    a=max(round(sr*debut)-origine,round(.01*sr))
    b=min(round(sr*fin)-origine,len(z)-round(.01*sr))
    if not a<k<b:return k,k
    pas=round(.008*sr)
    def calme(x):
        return np.max(np.abs(x))<.009 and np.mean(x*x)<.0026**2
    g=h=k
    while g>a and k-g<taille:
        w=max(a,g-pas)
        if not calme(z[w:g]):break
        g=w
    while h<b and h-k<taille:
        w=min(b,h+pas)
        if not calme(z[h:w]):break
        h=w
    n=min(taille,h-g)
    gauche=max(g,min(k-n//2,h-n))
    droite=gauche+n
    # Les fondus de bord doivent eux aussi rester dans une zone calme.
    m=round(.009*sr)
    while gauche<droite and not calme(z[gauche-m:gauche]):gauche+=pas
    while gauche<droite and not calme(z[droite:droite+m]):droite-=pas
    if droite<=gauche:return k,k
    return gauche,droite

def _dessin(x,sr):
    import numpy as np
    pas=max(1,round(sr/100))
    arr=np.pad(x,(0,(-len(x))%pas))
    return [round(float(n),6)for n in np.sqrt(np.mean(arr.reshape((-1,pas))**2,axis=1))]

def ajouter(d,z,l,opt,sr):
    import numpy as np
    from mixage import active
    reg=normaliser(opt)
    c=l.get('choix')or{}
    p=REFERENCES.get(c.get('ref'))
    def abandon(raison):
        d['respiration_jeu']=dict(**reg,place=False,raison=raison)
        return z
    if not p or c.get('modele')!='qwen':
        return abandon('Ce geste est réservé aux trois voix Qwen de référence.')
    if l.get('ecoute'):return abandon('Cette intervention est déjà placée sur les mots du partenaire.')
    nature=reg['nature'];pose=reg['position']
    x=_prise(p,nature,sr)
    gain=10**((active(z)+NIVEAUX[nature]+reg['niveau']-active(x))/20.)
    x*=min(float(gain),.81/max(.001,float(np.max(np.abs(x)))))
    orig=round(d['dry_start']*sr)
    occupe=0
    brut=len(z)
    if pose=='pause':
        endroit=_pause(d,z,sr)
        if not endroit:
            return abandon('Pas de silence assez net entre deux mots. Essaie avant ou après la réplique.')
        _,_,j,u,v=endroit
        k,lend=_silence(d,z,sr,endroit,len(x))
        occupe=lend-k
        t=orig+k;z=z.copy()
        # Les sons voisins restent intacts, hors les 9 ms du bord silencieux.
        ramp=np.linspace(0.,1.,round(.009*sr),dtype='float32')
        z[k-len(ramp):k]*=ramp[::-1];z[lend:lend+len(ramp)]*=ramp
        y=np.concatenate((z[:k],x,z[lend:]))
        def place(q):return round((round(q*sr)+(len(x)-occupe if round(q*sr)>=t else 0))/sr,6)
        d['marks']=[[c,place(q)]for c,q in d['marks']]
        d['words']=[[c,place(a),place(b)]if i>=j else [c,a,min(b,t/sr)]for i,(c,a,b)in enumerate(d['words'])]
        d['pauses']=[[place(a),place(b)] for a,b in d['pauses']]
        d['end']=place(d['end'])
    else:
        garde=np.zeros(round(.012*sr),dtype='float32')
        if pose=='avant':
            t=orig-len(x)-len(garde)
            y=np.concatenate((x,garde,z))
            d['dry_start']=round(t/sr,6)
        else:
            t=orig+len(z)+len(garde)
            y=np.concatenate((z,garde,x))
    d['dry_duration']=round(len(y)/sr,6)
    d['respiration_jeu']=dict(**reg,role=p,place=True,debut=round(t/sr,6),fin=round((t+len(x))/sr,6),
                              silence_repris=round(occupe/sr,6),duree_ajoutee=round((len(y)-brut)/sr,6),
                              enveloppe=_dessin(x,sr))
    return y

def bord(d,avant=False):
    r=d.get('respiration_jeu') or {}
    position='avant' if avant else 'apres'
    if not r.get('place')or r.get('position')!=position:return None
    return r['debut' if avant else 'fin']

def caler(d,t0,precedente,dt,lignes,info):
    """Laisser le geste entrer dans le silence. Si nécessaire, décaler le mot, jamais le couper."""
    avant=bord(d,True);apres=bord(precedente)if precedente else None
    if avant is None and apres is None:return t0,dt
    marge=.048
    mini=marge
    if precedente:
        ancre=apres if apres is not None else precedente['end']
        # Une entrée anticipée peut chevaucher le texte d'un autre rôle.
        mini=ancre+max(-.25,min(.065,dt))
    meme=max((bord(l)or l['end']for l in lignes if l['p']==d['p']),default=-1.)
    mini=max(mini,meme+.085)
    nouveau=max(t0,mini-(avant or 0.))
    if nouveau>t0+.000001:
        info['espace_reaction']=round(nouveau-t0,6)
        dt=round(nouveau-(precedente['end'] if precedente else 0.),6)
    return nouveau,dt

def decalage(d,offset,sr):
    r=d.get('respiration_jeu')
    if r and r.get('place'):
        for k in ('debut','fin'):r[k]=round((round(r[k]*sr)+round(offset*sr))/sr,6)
def court(r):
    if not r:return None
    return {k:v for k,v in r.items() if k!='enveloppe'}
