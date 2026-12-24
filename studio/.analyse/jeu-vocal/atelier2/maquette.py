"""Écoute française légère dans un processus CPU jetable. Aucune inférence CUDA."""
from __future__ import annotations
import contextlib,io,os,re,secrets,sys,time,shutil,json
from pathlib import Path
from garde import ROOT as X,available
from regie import save,read
TEMP=X/'temp'/'maquettes'
CACHE=X/'temp'/'esquisse'
DEPOT=X/'studio'/'imports'
NOM=r'e[0-9a-f]{20}'
def chemin(ident):
    if not isinstance(ident,str) or not re.fullmatch(NOM,ident):raise ValueError('Préécoute inconnue.')
    f=TEMP/ident
    if f.resolve().parent!=TEMP.resolve() or f.is_symlink():raise ValueError('Dossier de préécoute invalide.')
    return f

def depots(table,n,*,verifier=True):
    from atelier2.imports import consulter
    if not isinstance(table,dict) or set(table)-{str(i) for i in range(1,n+1)}:raise ValueError('Les numéros des répliques importées ont changé.')
    t={}
    for i,code in table.items():
        if not isinstance(code,str) or not re.fullmatch('[a-f0-9]{32}',code):raise ValueError('Référence de WAV invalide.')
        if verifier:consulter(DEPOT,code)
        t[i]=code
    return t

def _debut(ident):
    return dict(id=ident,fin=False,progress=0,detail='Préparation de la lecture',prises=[])

def _sauver_etat(f,state):
    # Le lecteur du serveur peut retenir brièvement le fichier sous Windows.
    for k in range(7):
        try:
            save(f/'etat.json',state)
            return
        except PermissionError:
            if k==6:raise
            time.sleep(.055)

def arret_inattendu(ident,message):
    """Uniquement si le processus suivi est terminé ou n'a pas pu démarrer."""
    f=chemin(ident)
    if not f.is_dir():return
    try:state=read(f/'etat.json')
    except (FileNotFoundError,ValueError):state=None
    if not isinstance(state,dict) or state.get('id')!=ident:state=_debut(ident)
    if state.get('fin'):return  # Préserver le diagnostic précis ou la lecture terminée.
    state.update(progress=0,detail='Préécoute arrêtée',fin=True,erreur=message)
    _sauver_etat(f,state)

def preparer(doc):
    from atelier import normaliser,verifier,identifiant
    from atelier2.esquisse import diagnostic
    scene=normaliser(doc.get('scene'),identifiant())
    # The French preview never generates Core variations. Keep seeds and
    # take choices in the scene for comparison against previously mixed lines.
    if any(l.get('language','fr') != 'fr' or l.get('core_takes') or 'core_retake' in l
           for l in scene['lines']):
        raise ValueError("Pour l’anglais et les auditions Core, utiliser le mode Core 0.2 du studio de production.")
    ajouts=depots(doc.get('imports',{}),len(scene['lines']))
    gardees={}
    if doc.get('reprendre'):
        from atelier import memoire,PRESETS
        mode=doc.get('mode')
        verifier(mode in PRESETS,'Mode inconnu')
        for k,fiche in memoire(scene,mode,doc['reprendre']).items():
            if k in ajouts:continue
            choix=next((c for c in fiche['options'] if c.get('name')==fiche['key']),None)
            if choix:gardees[k]=dict(choix=choix,direction=fiche['direction'],old=fiche['old'])
    cfg=diagnostic()
    if len(ajouts)+len(gardees)<len(scene['lines']) and not cfg['pret']:
        cause=next(iter(cfg.get('erreurs') or []),'Vérifier les fichiers de la préécoute.')
        raise ValueError(f'Voix rapides indisponibles. {cause} Installer la préécoute ou associer un WAV à chaque réplique.')
    v=doc.get('voix',{})
    verifier(isinstance(v,dict) and not set(v)-set('ILM') and all(z in cfg['voix'] for z in v.values()),'Voix rapide inconnue.')
    variante=doc.get('variante',0)
    verifier(type(variante)==int and variante in range(10),'Variante de 0 à 9 attendue.')
    verifier(shutil.disk_usage(X).free>2*1024**3,'Espace disque insuffisant pour la préécoute.')
    ident='e'+secrets.token_hex(10)
    f=chemin(ident);f.mkdir(parents=True)
    save(f/'demande.json',dict(scene=scene,imports=ajouts,gardees=gardees,voix={**cfg['defaut'],**v},variante=variante))
    _sauver_etat(f,_debut(ident))
    return ident

def echantillon_import(token,i,dossier):
    from atelier2.imports import consulter
    from aligner import bounds
    import soundfile as sf
    z,sr=sf.read(io.BytesIO(consulter(DEPOT,token,audio=True)),dtype='float32')
    debut,fin,pauses,_=bounds(z,sr)
    # La copie de travail reste intacte. Le fichier en 16 bits sert à la seule préécoute.
    f=dossier/f'{i:03d}.wav'
    sf.write(f,z/max(1.,float(abs(z).max())),sr,subtype='PCM_16')
    return dict(i=i,file=f.name,voix='WAV',cache=True,debut=debut,fin=fin,duration=round(len(z)/sr,6),pauses=pauses,calcul_s=0,importe=True)

def preparer_audio(scene,l,d,y,params,mode='jeu'):
    from mixage import active,placement,amp,SR,fader,samples,sec
    i=l['i']
    a,b=samples(d['debut']),samples(d['fin'])
    a=max(0,min(a,len(y)-1));b=min(len(y),max(a+1,b))
    left=max(0,a-samples(.078));right=min(len(y),b+samples(.11))
    z=y[left:right].astype('float32',copy=True)
    z=fader(z,min(samples(.004),len(z)//4))
    ton=l['direction']['ton']
    offset={'confidence':-3.1,'tendre':-1.,'fragile':-1.75,'retenue':-1.05,'agacement':.45,'appel':1.35,'sourire':.25}.get(ton,0.)
    z*=amp(-20.9+offset+params.get('gain',0.)-active(z))
    pauses=[[round(float(t)-a/SR,5),round(float(u)-a/SR,5)] for t,u in d.get('pauses',[]) if t>=a/SR and u<=b/SR]
    meta=dict(i=i,p=l['p'],name=scene.get('personnages',{}).get(l['p'],l['p']),text=l['text'],jeu=l.get('jeu',''),
        prise=d['file'],direction=l['direction'],start=0.,end=sec(b-a),dry_start=sec(left-a),dry_duration=sec(len(z)),
        marks=[],words=[],pauses=pauses,espace=placement(l,mode,params),choix={'modele':d['voix'],'cer':None})
    for k in ('canal','geste'):
        if l.get(k):meta[k]=l[k]
    return meta,z

def acquisition(l,fiche,dossier):
    from regie import safe
    from aligner import signature,audio
    import soundfile as sf
    import numpy as np
    name=fiche['choix']['name']
    lot,cle=[safe(v) for v in name.split('/')]
    son=X/'takes'/lot/(cle+'.wav')
    rep=read(X/'qualite'/lot/(cle+'.json'))
    if rep['sig']!=signature(son,l['text']):raise ValueError('Le son repris a changé après calage.')
    y=audio(son,24000)
    f=dossier/f"{l['i']:03d}.wav"
    sf.write(f,y/max(1.,float(abs(y).max())),24000,subtype='PCM_16')
    l['choix']=fiche['choix']
    direct=fiche['direction'].copy()
    if l['i']==1 or fiche['old']!=l['i'] or direct.get('entree')=='départ':
        direct['entree']=l['direction']['entree']
    l['direction']=direct
    return dict(i=l['i'],file=f.name,voix='Prise conservée',cache=False,debut=rep['start'],fin=rep['end'],
              duration=rep['d'],pauses=rep['pauses'],calcul_s=0,gardee=True)

def assembler(scene,dossier,prises,*,directs=None):
    import numpy as np
    from atelier import options
    from mixage import timeline,render,active,placement,amp,SR,fader,samples,sec
    from aligner import audio
    if any(l.get('choix') for l in scene['lines']):
        from continuite import recaler
        from atelier2.imports import reglages
        for l in scene['lines']:l.setdefault('choix',{})
        recaler(scene['lines'])
        opts=reglages(scene,options(scene))[scene['id']]
    else:opts=options(scene)[scene['id']]
    def direct(l,params,mode):
        i=l['i'];d=prises[i-1]
        if d.get('gardee'):
            from mixage import prepare
            return prepare(l,params,mode)
        y=audio(dossier/f'{i:03d}.wav')
        return preparer_audio(scene,l,d,y,params,mode)
    tl,events=timeline(scene,'jeu',directs or dossier,opts,preparer=direct,sauver_directs=directs is not None)
    return tl,events,opts

def monter(scene,dossier,prises):
    from mixage import render
    tl,events,opts=assembler(scene,dossier,prises)
    total=tl['duration']
    # Le mix de contrôle est plafonné pour tenir sur une petite machine.
    if total>300:raise ValueError('La préécoute dépasse cinq minutes. Diviser le texte en plusieurs scènes.')
    direct_seul=scene['scene']=='sec' or total>95 or available()<1250
    lieu='sec' if direct_seul else scene['scene']
    meta=render(tl,events,dossier/'Mix.wav',lieu,options=opts.get('acoustique'))
    tl['decor']=lieu;tl['master']=meta
    # Seule une préécoute complète peut servir à produire une maquette durable.
    from .sortie_maquette import signer
    tl['empreinte']=signer(dossier,len(prises))
    save(dossier/'reperes.json',tl)
    return tl

def calcul(ident):
    f=chemin(ident)
    if not f.is_dir():raise ValueError('Préécoute inconnue.')
    start=time.perf_counter();state=_debut(ident)
    def etat(x,t,**extra):
        state.update(extra,progress=int(x),detail=t,calcul_s=round(time.perf_counter()-start,3))
        _sauver_etat(f,state)
    def verifier_annulation():
        if (f/'annuler').is_file():raise InterruptedError('Lecture interrompue. Les prises en cache seront réutilisées.')
    def verifier():
        verifier_annulation()
        libre=available()
        if libre<780:
            raise RuntimeError(f'Mémoire insuffisante pour la préécoute ({libre} Mio disponibles). Fermer des applications et relancer la lecture.')
    try:
        if read(f/'etat.json').get('fin'):return  # La relance du studio crée un nouvel identifiant.
        verifier()
        from regie import plan
        from atelier2.esquisse import Esquisse
        from atelier2.tempo import proposer
        d=read(f/'demande.json')
        scene=plan(d['scene'])
        n=len(scene['lines'])
        m=None
        # Le premier WAV importé ou repris charge l'aligneur, donc NumPy.
        # Dans une scène mixte, Pocket doit choisir sa version avant ce premier
        # import, même si les premières voix de synthèse viennent du cache.
        directs=set(d['imports']) | set(d.get('gardees',{}))
        if 0<len(directs)<n:
            from atelier2.esquisse.catalogue import preparer_audio_mixte
            preparer_audio_mixte()
        for i,l in enumerate(scene['lines'],1):
            verifier()
            etat((i-1)*90/n,f'Lecture de la réplique {i} sur {n}')
            if str(i) in d.get('gardees',{}):
                item=acquisition(l,d['gardees'][str(i)],f)
            elif str(i) in d['imports']:
                item=echantillon_import(d['imports'][str(i)],i,f)
            else:
                if m is None:m=Esquisse(cache=CACHE)
                item=m.prise(l,f/f'{i:03d}.wav',d['voix'][l['p']],d['variante'])
            o={k:item[k] for k in ('i','file','voix','cache','debut','fin','duration','calcul_s','debit','pauses','importe','gardee') if k in item}
            o.update(p=l['p'],text=l['text'])
            state['prises'].append(o)
        verifier()
        etat(91,'Montage de la lecture')
        tl=monter(scene,f,state['prises'])
        infos=proposer(scene,mesures=state['prises'],mode='conseil')
        for seq,l in zip(state['prises'],tl['lines']):seq.update(start=l['start'],end=l['end'],gap=l['gap'])
        limites=[]
        if d.get('gardees'):
            k=len(d['gardees'])
            limites.append(f'{k} prise'+('s conservées.' if k>1 else ' conservée.'))
        if any(l.get('ecoute') and not l['ecoute'].get('place') for l in tl['lines']):
            limites.append('Réaction laissée après sa voisine. Le rendu final vérifie le calage sur les mots.')
        if tl['decor']!=scene['scene']:limites.append('Lecture sans décor pour limiter la mémoire.')
        verifier_annulation()
        etat(100,'Préécoute disponible',fin=True,duration=tl['duration'],decor=tl['decor'],tempo=infos,limites=limites,
             reutilisees=sum(bool(p.get('cache') and not p.get('importe')) for p in state['prises']))
    except Exception as exc:
        message=str(exc).strip() or 'Échec de la préécoute. Consulter calcul.log.'
        if isinstance(exc,MemoryError):
            message='Mémoire insuffisante pour la préécoute. Fermer des applications et relancer la lecture.'
        elif isinstance(exc,ImportError):
            module=f' ({exc.name})' if exc.name else ''
            message=f'Bibliothèque de préécoute indisponible{module}. Vérifier les paquets et consulter .analyse/jeu-vocal/temp/maquettes/{ident}/calcul.log.'
        elif isinstance(exc,(json.JSONDecodeError,UnicodeDecodeError)):
            message='Fichier de préécoute illisible. Relancer la lecture.'
        etat(0,'Préécoute arrêtée',fin=True,erreur=message[:300])
        raise

if __name__=='__main__':calcul(sys.argv[1])
