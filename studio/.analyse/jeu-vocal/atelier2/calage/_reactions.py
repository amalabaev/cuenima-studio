"""Synchroniser un geste sans mots, à partir de l'énergie du son monté.

L'articulation française a déjà été calculée sur les mots seuls. Les gestes
de parole et les fermetures de lèvres gardent leurs poses et leurs dates.
"""
from __future__ import annotations

def lire(x,debut,fin,duree,pauses):
    if not x or (isinstance(x,dict) and x.get('place') is False):return None
    if not isinstance(x,dict) or x.get('place') is not True:raise ValueError('Réaction incomplète.')
    from ..respirer import NIVEAUX
    nom=x.get('nature');a,b=x.get('debut'),x.get('fin')
    if nom not in tuple(NIVEAUX) or any(type(v)not in(int,float)for v in (a,b)) or not (0<=a<b<=duree+.00005 and .09<=b-a<=1.2):
        raise ValueError('Réaction hors des bornes de la scène.')
    ok={'avant':b<=debut+.00005 and debut-a<=2.,
        'apres':a>=fin-.00005 and b-fin<=2.,
        'pause':any(t-.00005<=a and b<=u+.00005 for t,u in pauses)}
    if not isinstance(x.get('position'),str)or not ok.get(x['position']):raise ValueError('Réaction placée sur les mots.')
    bruit=x.get('enveloppe')
    if (not isinstance(bruit,list) or abs(len(bruit)-100*(b-a))>1.1
        or not all(type(q)in(int,float) and 0<=q<=1.01 for q in bruit) or max(bruit)<=.000001):
        raise ValueError('Enveloppe de réaction incorrecte.')
    return {k:x[k]for k in ('nature','position','debut','fin','enveloppe')}

def poser(lip,r,fps,n):
    """Transcrire l'enveloppe à la cadence réelle. La piste de texte reste intacte."""
    import numpy as np
    from calage_blender.francais import atlas_index
    from calage_blender.mouvement import interval
    s=r['debut'];t=r['fin'];nature=r['nature']
    premier,dernier=interval(s,t,fps,n)
    debut,fin=min(premier,lip.a),max(dernier,lip.z)
    g=lip.a-debut;d=fin-lip.z
    ph=list('x'*g+lip.ph+'x'*d)
    amp=[0.]*g+lip.opening+[0.]*d
    rms=[0.]*g+lip.rms+[0.]*d
    neutre=atlas_index('x',0.)
    atlas=[neutre]*g+lip.atlas+[neutre]*d
    z=np.asarray(r['enveloppe'],dtype='float64')
    # Énergie moyenne sur l'exposition de l'image et un peu d'anticipation.
    bords=s+np.arange(len(z)+1)*.01;bords[-1]=t
    puis=np.r_[0.,np.cumsum(np.diff(bords)*z*z)]
    tps=np.arange(premier,dernier+1)/fps
    energie=np.sqrt(np.maximum(0.,fps*np.diff(np.interp(tps,bords,puis))))
    e=np.sqrt(np.clip(energie/max(.00001,np.percentile(energie,90)),0.,1.))
    if len(e)>2:
        e=np.convolve(e,[.31,.53,.16],'full')[1:-1]
        e[0]*=.65;e[-1]*=.57
    rire=nature in ('rire','retenu')
    facteur={'rire':.84,'retenu':.54,'bref':.21,'inspire':.36,'souffle':.26}[nature]
    sourire=.62 if rire else .075
    for j,(niveau,courbe)in enumerate(zip(energie,e)):
        k=premier+j-debut
        if ph[k] not in ('x','h'):continue
        rms[k]=round(float(niveau),6)
        ouverture=round(float(courbe)*facteur,5)
        if courbe<.11:continue
        if rire:
            signe='a' if ouverture>.58 else 'e' if ouverture>.21 else 'h'
        else:
            signe='o' if nature=='inspire' and ouverture>.235 else 'h'
        ph[k]=signe;amp[k]=ouverture
        atlas[k]=atlas_index(signe,ouverture,sourire)
    # La pause CTC demeure un intervalle sans mots dans le script, mais son
    # centre animé ne doit pas apparaître comme une pause labiale dans la piste.
    sil=[]
    for a,b in lip.pauses:
        if b<=premier or a>=dernier:sil.append((a,b));continue
        if a<premier:sil.append((a,premier))
        if b>dernier:sil.append((dernier,b))
    lip.pauses=sil
    lip.a=debut;lip.z=fin;lip.ph=''.join(ph)
    lip.rms=rms;lip.opening=amp;lip.atlas=atlas
    return lip
