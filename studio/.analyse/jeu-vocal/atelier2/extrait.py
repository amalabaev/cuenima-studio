"""Préparer un échange sur le vrai moteur de montage, sans écrire de prise.

Le cache local est éphémère. Il ne conserve pas de fichier audio déposé.
Les repères se calculent dans le même contexte que la scène complète, même
quand le lecteur ne joue que les trois tours autour de la réponse choisie.
"""
from __future__ import annotations
import copy,io,json,threading,hashlib,math
from functools import lru_cache
from regie import read,X,safe
from atelier import verifier,controle_id,OUT

VERROU=threading.Lock()

def revision(n):
    controle_id(n)
    h=hashlib.sha256()
    for p in (OUT/n/'Choix.json',OUT/n/'Scene.json',OUT/n/'Reperes.json'):
        h.update(p.read_bytes())
    return h.hexdigest()[:24]
def verifier_version(doc):
    n=controle_id(doc.get('id',''))
    if doc.get('version') is not None:
        verifier(doc['version']==revision(n),'Ce montage a changé. Rouvre-le pour repartir de sa dernière version.')
    return n

def plan(doc):
    from continuite import recaler
    from atelier import options
    from atelier2.imports import reglages
    n=verifier_version(doc)
    sel=read(X/'selection'/n/(n+'.json'))
    lignes=sel['lines']
    i=doc.get('i')
    verifier(type(i)==int and 1<=i<=len(lignes),'Numéro de réponse incorrect.')
    changes=doc.get('changes',{})
    picks=doc.get('picks',{})
    disponibles={str(l['i']) for l in lignes}
    for z in (picks,changes):
        verifier(isinstance(z,dict) and set(z)<=disponibles,'Répliques inconnues.')
    for l in lignes:
        k=str(l['i'])
        l.pop('continu',None)
        if k in picks:
            val=next((t for t in l['options'] if t['name']==picks[k]),None)
            verifier(val is not None,'Cette prise ne fait pas partie de la réplique.')
            l['choix']=val
        reg=changes.get(k,{})
        verifier(isinstance(reg,dict) and set(reg)<={'gap','gain','jeu_air'},'Ajustement incorrect.')
        for p,v in reg.items():
            if v is None:l.pop(p,None);continue
            if p=='jeu_air':
                from .respirer import normaliser as air
                verifier(not l.get('ecoute'),'Ce signe d’écoute a déjà sa propre place.')
                l[p]=air(v)
                continue
            lo,hi=(-.25,3.) if p=='gap' else (-6.,6.)
            verifier(type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi,'Délai ou gain hors limites.')
            if p=='gap':
                verifier(not l.get('ecoute') and l['i']>1,'Ce départ est déjà placé.')
                ancien=lignes[l['i']-2]
                if ancien.get('ecoute'):ancien=lignes[l['i']-3]
                verifier(ancien['p']!=l['p'] or v>=.085,'Laisser 85 ms à la même voix.')
            l[p]=v
        l.pop('options',None)
    recaler(lignes)
    if 'lieu' in doc:
        from atelier import LIEUX
        verifier(isinstance(doc['lieu'],str) and doc['lieu'] in LIEUX,'Lieu inconnu.')
        sel['scene']=doc['lieu']
    from .regie_son import parametres
    parametres(doc,sel)
    params=reglages(sel,options(sel))[n]
    return sel,params

@lru_cache(maxsize=50)
def _ouvrir(serie,version):
    from mixage import prepare
    line,params=json.loads(serie)
    return prepare(line,params)

def _preparer(line,params,mode):
    from mixage import prepare
    lot,key=line['choix']['name'].split('/')
    lot=safe(lot);key=safe(key)
    if line['choix'].get('modele')=='import':
        return prepare(line,params)
    # Reconstruire si les entrées, les fichiers ou le code de la prise changent.
    src=[X/'takes'/lot/(key+'.wav'),X/'qualite'/lot/(key+'.json')]
    version=tuple(f.stat().st_mtime_ns for f in src)
    s=json.dumps([line,params],ensure_ascii=False,sort_keys=True)
    meta,y=_ouvrir(s,version)
    return copy.deepcopy(meta),y
def preparer_passage(doc):
    """Calendrier et prises sèches, avant le mixage à la place d'écoute."""
    from mixage import timeline,SR
    sel,params=plan(doc)
    from atelier2.maquette import preparer_audio,depots,DEPOT
    from atelier2.imports import consulter
    imports=depots(doc.get('imports',{}),len(sel['lines']),verifier=False)
    def charger(l,regles,mode):
        token=imports.get(str(l['i']))
        if not token:return _preparer(l,regles,mode)
        from aligner import audio,bounds
        y=audio(io.BytesIO(consulter(DEPOT,token,audio=True)),SR)
        a,b,pauses,_=bounds(y,SR)
        d=dict(file='Enregistrement',voix='WAV',debut=a,fin=b,pauses=pauses)
        l['choix']={'modele':'import'}
        return preparer_audio(sel,l,d,y,regles,mode)
    tl,events=timeline(sel,'jeu',None,params,preparer=charger,sauver_directs=False)
    return sel,params,imports,tl,events

def fabriquer(doc):
    from mixage import samples,sec,SR,dry_bus
    from perspective import appliquer,objets
    import numpy as np,soundfile as sf
    from atelier2.lieux import stems
    sel,params,imports,tl,events=preparer_passage(doc)
    index=doc['i']-1
    premiere=max(0,index-1)
    derniere=min(len(events),index+2)
    if premiere and (tl['lines'][premiere].get('ecoute') or {}).get('place'):premiere-=1
    if derniere<len(events) and (tl['lines'][derniere].get('ecoute') or {}).get('place'):derniere+=1
    focus=tl['lines'][premiere:derniere]
    # Une marge pour les souffles des deux répliques voisines.
    a=min(samples(l['dry_start']) for l in focus)-samples(.13)
    b=max(samples(l['dry_start'])+len(e['audio']) for l,e in zip(focus,events[premiere:derniere]))
    lieu=doc.get('lieu','sec')
    from atelier import LIEUX
    verifier(lieu in LIEUX,'Lieu inconnu.')
    duree=sec(b-a+samples(.18 if lieu=='sec' else 1.15 if lieu=='hall' else .64))
    verifier(0<duree<=135.,'Extrait trop long.')
    bloc=[]
    for l,e in zip(focus,events[premiere:derniere]):
        start=sec(samples(e['start'])-a)
        bloc.append(dict(e,start=start))
        for item in ('start','end','dry_start'):l[item]=sec(samples(l[item])-a)
        if l.get('words'):
            l['words']=[[mot,sec(samples(da)-a),sec(samples(db)-a)] for mot,da,db in l['words']]
        if l.get('respiration_jeu'):
            from .respirer import decalage
            decalage(l,-sec(a),SR)
        for cle in ('repere_jeu','repere_demande','repere_appui'):
            if l.get(cle):
                rep=l[cle];rep['t']=sec(samples(rep['t'])-a)
                if cle=='repere_appui':rep['fin']=sec(samples(rep['fin'])-a)
    if lieu=='sec':y=dry_bus(bloc,duree)
    else:
        verifier(duree<=40.,'Au-delà de 40 secondes, essaie cet extrait en voix seules.')
        from .regie_son import separer
        fx,niveau=separer(params.get('acoustique'))
        bus=stems(appliquer(bloc,focus)+objets(focus,SR,niveau),duree,lieu,SR,**fx)
        y=sum(bus.values())
    # Même réserve pour A et B. Aucun traitement temporel ni normalisation par phrase.
    limite=max(1.,float(np.max(np.abs(y)))/.96)
    data=io.BytesIO();sf.write(data,y/limite,SR,format='WAV',subtype='PCM_16')
    from .respirer import court
    info=dict(provisoire=bool(imports),debut=sec(a),duree=duree,scene=tl['duration'],lieu=lieu,limite=round(limite,3),lignes=[
        dict(i=l['i'],debut=l['start'],fin=l['end'],air=court(l.get('respiration_jeu')),bascule=l.get('repere_jeu'),demande=l.get('repere_demande'),appui=l.get('repere_appui'),ecart=round(l['gap']*1000),place=bool((l.get('ecoute') or {}).get('place')),
             effet_air=round(1000*l['rythme'].get('espace_reaction',0)),
             ajuste=bool(l['rythme'].get('limite') or l['rythme'].get('recalage_s'))) for l in focus])
    return info,data.getvalue()
def entendre(doc):
    with VERROU:return fabriquer(doc)
