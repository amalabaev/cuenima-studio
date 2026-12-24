"""Paires de répliques jouées dans la même génération. Alignement et contrôle indépendants des deux moitiés."""
from pathlib import Path
import math
def partenaires(lines):
    """Associer les indices de production. Une réaction intercalaire ne déplace pas le texte."""
    result={}
    for i,d in enumerate(lines):
        if not d.get('lier'):continue
        j=i-1
        if j>=0 and lines[j].get('ecoute'):j-=1
        if j<0 or d.get('ecoute') or d['p']!=lines[j]['p']:
            raise ValueError(f"Réplique {i+1} — la prise continue requiert la même personne avant et après.")
        if j+1 in result:
            raise ValueError("Une réplique appartient à une seule prise continue de deux phrases.")
        if len(lines[j]['text'])+len(d['text'])>201:
            raise ValueError("La prise continue est limitée à 201 caractères entre les deux répliques.")
        result[j+1]=i+1;result[i+1]=j+1
    return result
def synchroniser_reprises(avant,nouvelles,sauve):
    ancien=partenaires(avant);courant=partenaires(nouvelles)
    keep={}
    for k,v in sauve.items():
        q=courant.get(int(k));c=ancien.get(v['old'])
        if q or c:
            if not q or not c or str(q) not in sauve or sauve[str(q)]['old']!=c:continue
            if (int(k)<q)!=(v['old']<c):continue
        keep[k]=v
    return keep
def double(doc,last,engine,lot):
    from distribution import acteur
    from composer import seed
    n=last['i'];first=doc['lines'][partenaires(doc['lines'])[n]-1]
    p=first['p'];ref=acteur(doc,p)[1]
    text=first['text'].strip()
    if not text.endswith(('.',',','?','!','…',':','—','-')):text+='.'
    text+=' '+last['text'].strip()
    tag=f"{doc['id']}_{n:02d}_{engine}9"
    opts=dict(model='qwen',temperature=.88,stream=False) if engine=='a' else dict(model='vox',strength=1.,steps=12,cfg=2.07)
    couples=[{k:l[k] for k in ('i','text','direction')} for l in (first,last)]
    return dict(id=tag,scene=doc['id'],line=n,p=p,variant=9,ref=ref,direction=last['direction'],
                seed=seed(tag+'_'+lot),amorce='',texte_final=text,original=text,text=text,phrases=couples,**opts)

def seuil(y,sr,align,prem):
    """Découpe au niveau d'un creux entre deux caractères, hors de leur voisinage immédiat."""
    from aligner import core
    import numpy as np
    times=[t for c,t in align['marks'] if core(c)]
    n=len(core(prem))
    if len(times)<=n or n<1 or align['cer']>.31:return None
    a,b=times[n-1],times[n]
    if not (0<a<b<len(y)/sr):return None
    r=round(.012*sr)
    pos=np.arange(round((a+.014)*sr),round((b-.035)*sr),max(1,round(.0025*sr)),dtype=int)
    if not len(pos):return None
    db=np.cumsum(np.r_[0.,y.astype(np.float64)**2])
    z=np.sqrt(np.maximum(0,db[np.minimum(pos+r,len(y))]-db[np.maximum(pos-r,0)])/(2*r))
    db=20*np.log10(np.maximum(z/max(1e-8,np.quantile(abs(y),.92)),1.e-8))
    k=int(np.argmin(np.maximum(db,-52)+np.abs(pos/sr-.5*(a+b))*35))
    if db[k]>-24.5 or min(pos[k],len(y)-pos[k])<sr*.155:return None
    return int(pos[k]),round(float(db[k]),2)
def decouper(doc,y,sr,q,out,lot):
    """Deux fichiers reconnus et recalés de nouveau comme toutes les prises du projet."""
    import numpy as np,soundfile as sf
    from regie import save,read
    first,last=doc['phrases'];uid=doc['id']
    trouve=seuil(y,sr,q,first['text'])
    if trouve is None:
        return [dict(id=uid,rejet='aucune séparation sûre pour la prise continue')]
    cut,db=trouve
    result=[]
    for i,(l,snd) in enumerate(zip((first,last),(y[:cut].copy(),y[cut:].copy()))):
        n=max(1,min(round(.006*sr),len(snd)))
        fondu=np.sin(np.linspace(0,np.pi*.5,num=n,dtype=np.float32))**2
        if i==0:snd[-n:]*=fondu[::-1]
        else:snd[:n]*=fondu
        code=f"{doc['scene']}_{l['i']:02d}_{uid[-2:]}"
        dst=out/(code+'.wav')
        ref=dict(groupe=lot+'/'+uid,partie=i+1,secondes=round(cut/sr,6),creux_db=db)
        texte=l['text']
        item=dict(doc,id=code,origin=lot,origin_sig=q['sig'],texte_final=texte,text=texte,original=texte,
                  direction=l['direction'],line=l['i'],continuite=ref,cut=cut/sr if i else 0.,
                  duration=len(snd)/sr,peak=float(abs(snd).max()))
        if dst.exists() and dst.with_suffix('.json').exists():
            if read(dst.with_suffix('.json'))!=item:raise ValueError('La liaison a changé dans le lot '+lot)
        else:
            part=dst.with_suffix('.pcm.part')
            sf.write(part,snd,sr,subtype='FLOAT',format='WAV')
            save(dst.with_suffix('.json'),item);part.replace(dst)
        result.append(dict(id=code,action='réplique issue de la prise continue',**ref))
    return result
def recaler(sequence):
    """Le silence issu de la génération a priorité sur le calcul si aucun délai n'est écrit."""
    from regie import X,read
    pairs=partenaires(sequence)
    for idx,one in enumerate(sequence,1):
        two=one['choix'];marker=two.get('continuite',{})
        if marker.get('partie')!=2:continue
        j=pairs.get(idx)
        if not j:continue
        avant=sequence[j-1]['choix'];t=avant.get('continuite') or {}
        if marker.get('groupe')!=t.get('groupe') or t.get('partie')!=1:continue
        a,b=[read(X/'qualite'/(pick['name']+'.json')) for pick in (avant,two)]
        gap=round(max(.085,min(2.2,a['d']-a['end']+b['start'])),4)
        one['continu']=dict(origine=marker['groupe'],pause=gap,precedente=j)
def paire_coherente(r,now):
    """La paire reste solidaire au premier montage. Une reprise manuelle peut la délier."""
    a=r.get('continuite') or {};b=now.get('continuite') or {}
    if a.get('partie')==1 or b.get('partie')==2:
        if a.get('partie')!=1 or b.get('partie')!=2 or a['groupe']!=b['groupe']:return 1000.
        # Petit bonus seulement si la prononciation et le profil restent acceptables.
        return -5.0 if max(r['cer'],now['cer'])<=.16 and not (r['revoir'] or now['revoir']) else 0.
    return 0.
