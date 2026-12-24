"""Atelier local. Valider une scène, lancer les moteurs protégés et écrire les fichiers de montage."""
from __future__ import annotations
import json,os,re,sys,subprocess as sp,datetime as dt,time,argparse,secrets,math,shutil
from pathlib import Path
from garde import ROOT as X,env,STOP
env()
from regie import read,save,safe,TAGS,CAD,TURNS,NAMES,script,plan,plain
from repetition import trials
OUT=X.parents[1]/'output/Jeu-vocal/Creations'
PRESETS={
  'core':(['core'],[],None,False),
  'rapide':(['a1'],[],None,False),
  'jeu':(['a1'],[],None,False),
  'qwen':(['a1','a2','a3','a0'],[],None,True),
  'voix':(['a1','a2','a3'],['b1','b2','b3'],'voix-fr',True),
  'complet':(['a0','a1','a2','a3','a4'],['b1','b2','b3','b4'],'voix-fr',True),
  'vox':([],['b1','b2','b3'],'voix-fr',True),
}
LIEUX=['cuisine','gare','wagon','bureau','cafe','sec','chambre','hall','jardin']
def verifier(ok,err):
    if not ok:raise ValueError(err)
def propre(v,n,field,needed=False):
    verifier(isinstance(v,str),field+' doit être du texte')
    s=' '.join(v.split());verifier(len(s)<=n and (not needed or len(s)),field+' vide ou trop long')
    verifier(not any(k in s for k in ('<|','|>','\x00','\u202e')) and not any(ord(x)<32 for x in s),field+' contient des caractères non pris en charge')
    return s
def nombre(x,lo,hi,name):
    verifier(isinstance(x,(float,int)) and not isinstance(x,bool) and math.isfinite(x) and lo<=x<=hi,f'{name} hors plage')
    return round(x,5)
def normaliser(raw,ident):
    verifier(isinstance(raw,dict),'Un objet JSON est attendu')
    place=raw.get('scene','cuisine');verifier(place in LIEUX,'Lieu inconnu')
    rows=raw.get('lines');verifier(isinstance(rows,list) and 1<=len(rows)<=50,'Entre 1 et 50 répliques par scène')
    title=propre(raw.get('title','Sans titre'),95,'Titre',True)
    out=dict(id=safe(ident),title=title,scene=place,context=propre(raw.get('context',''),650,'Situation'),lines=[])
    if raw.get('preset')=='core':out['preset']='core'
    from distribution import verifier as valider_distribution
    out.update(valider_distribution(raw))
    from atelier2.regie_son import parametres
    parametres(raw,out)
    for i,r in enumerate(rows,1):
        verifier(isinstance(r,dict),f'Réplique {i} illisible')
        p=r.get('p');verifier(p in NAMES,f'Intervenant {i} inconnu')
        tx=propre(r.get('text'),165,f'Texte {i}',True)
        verifier(any(ch.isalpha() for ch in tx),f'Il faut des mots pour la réplique {i}')
        verifier(not tx.startswith(('(','[','<')) and not re.search(r'\{[^}]+\}',tx),f'Réplique {i} — mettre les consignes dans le champ de jeu')
        obj=dict(i=i,p=p,text=tx,jeu=propre(r.get('jeu',''),240,f'Jeu {i}'))
        from core_studio import required, normalize
        if required(r):
            try:normalize(r,obj)
            except (TypeError,ValueError) as exc:
                raise ValueError(f"Réplique {i} · Core · {exc}") from exc
        elif r.get('expression') is not None:
            from atelier2.expression import normaliser as nuance
            obj['expression']=nuance(r['expression'],tx)
        if r.get('inflexions') is not None:
            from atelier2.expression.registre import normaliser as phraser
            inf=phraser(r['inflexions'])
            if inf:obj['inflexions']=inf
        if r.get('contraste'):
            from repetition import COULEURS
            verifier(isinstance(r['contraste'],str) and r['contraste'] in COULEURS,'Choisir un jeu contrasté proposé.')
            obj['contraste']=r['contraste']
        if r.get('pilotage_vox') is not None and r['pilotage_vox'] is not False:
            from pilotage_vox.pont import normaliser as regler_vox
            obj['pilotage_vox']=regler_vox(r['pilotage_vox'])
        if r.get('lier') is True:obj['lier']=True
        if r.get('ecoute'):
            from signe_ecoute import normaliser as note_ecoute
            obj['ecoute']=note_ecoute(r['ecoute'],out['lines'],obj)
        if r.get('canal') not in ('',None,'direct'):
            verifier(r['canal']=='telephone',f'Canal {i} inconnu')
            obj['canal']='telephone'
        if r.get('modele_jeu'):
            from distribution import guide
            guide(r['modele_jeu'],out['casting'][p])
            obj['modele_jeu']=r['modele_jeu']
        if r.get('jeu_air') is not None:
            from atelier2.respirer import normaliser as mouvement_air
            verifier(not obj.get('ecoute'),'Ce signe d’écoute a déjà sa propre place.')
            obj['jeu_air']=mouvement_air(r['jeu_air'])
        if r.get('geste'):
            verifier(r['geste'] in ('decroche','fin','vibre','tasse','porte','pas','clavier','virement','bol','cavalcade','papier','cles','couvert','chaise'),'Geste inconnu')
            obj['geste']=r['geste']
        if r.get('amorce'):obj['amorce']=propre(r['amorce'],48,f'Amorce {i}')
        for name,opts in [('ton',TAGS),('rythme',CAD),('entree',TURNS)]:
            if r.get(name) in ('auto','départ',None,''):continue
            verifier(r[name] in opts,f'Indication {name} inconnue à la ligne {i}');obj[name]=r[name]
        if r.get('accent'):
            mot=propre(r['accent'],30,f'Appui {i}')
            verifier(bool(re.search(r'(?<!\w)'+re.escape(plain(mot))+r'(?!\w)',plain(tx))),f'Le mot à accentuer est absent de la ligne {i}')
            obj['accent']=mot
        if r.get('garder_pauses') is True:obj['garder_pauses']=True
        if r.get('espace'):
            verifier(isinstance(r['espace'],dict),'Position incorrecte')
            opt={}
            bounds={'distance':(.45,3.4),'angle':(-110,110),'pan':(-.75,.75),'occlusion':(0,.8)}
            for k,v in r['espace'].items():
                name=k.removeprefix('end_');verifier(name in bounds,'Déplacement inconnu')
                opt[k]=nombre(v,*bounds[name],k)
            obj['espace']=opt
        if i>1 and r.get('gap') is not None and not obj.get('ecoute'):
            prev=out['lines'][-1]
            if prev.get('ecoute'):prev=out['lines'][-2]
            obj['gap']=nombre(r['gap'],-.25 if prev['p']!=p else .085,3.,f'Délai {i}')
        if r.get('gain') is not None:obj['gain']=nombre(r['gain'],-6,6,f'Niveau {i}')
        if obj.get('inflexions'):
            from distribution import acteur
            from atelier2.expression.registre import verifier as verifier_registre
            verifier_registre(acteur(out,p)[1],obj)
        out['lines'].append(obj)
    from continuite import partenaires
    partenaires(out['lines'])
    return out
def identifiant():
    return 's'+dt.datetime.now().strftime('%y%m%d_%H%M%S')+'_'+secrets.token_hex(2)
def controle_id(s):
    verifier(isinstance(s,str) and bool(re.fullmatch(r's\d{6}_\d{6}_[a-f0-9]{4}',s)),'Identifiant de travail invalide')
    return s
def memoire(scene,preset,source):
    """Copie des décisions éditoriales, réutilisation des prises immuables d'un projet local."""
    if not source:return {}
    verifier(isinstance(source,dict),'Réutilisation invalide')
    parent=controle_id(source.get('id',''))
    marks=source.get('lignes')
    verifier(isinstance(marks,list) and len(marks)==len(scene['lines']),'Correspondance des lignes incorrecte')
    cfg=read(X/'studio'/(parent+'-projet.json'))
    old=cfg['scene'];dest=OUT/parent
    if preset!=cfg['preset']:return {}
    choice=read(dest/'Choix.json')
    prev=read(X/'selection'/parent/(parent+'.json'))
    data={}
    for l,n in zip(scene['lines'],marks):
        if n is None:continue
        verifier(type(n)==int and 1<=n<=len(old['lines']),'Indice de reprise invalide.')
        a=old['lines'][n-1];p=l['p']
        if any(a.get(f)!=l.get(f) for f in ['p','text','jeu','ton','rythme','entree','amorce','modele_jeu','pilotage_vox','contraste','expression','inflexions']):continue
        if preset=='core':
            from core_studio import reuse_key
            if reuse_key(a)!=reuse_key(l):continue
        if preset=='jeu' and a.get('accent')!=l.get('accent'):continue
        from distribution import DEFAUT
        orig=old.get('casting',{'I':'jour','L':'proche','M':'douceur'})
        if orig.get(p)!=scene.get('casting',DEFAUT).get(p):continue
        kept=prev['lines'][n-1]
        key=choice[str(n)]
        if not any(x['name']==key for x in kept['options']):continue
        if preset=='core':
            from core_studio import verify_choices
            verify_choices(kept['options'])
        elif not all((X/'takes'/(x['name']+'.wav')).is_file() for x in kept['options']):continue
        data[str(l['i'])]=dict(parent=parent,old=n,key=key,direction=kept['direction'],options=kept['options'])
    from continuite import synchroniser_reprises
    return synchroniser_reprises(old['lines'],scene['lines'],data)
def preparer(raw,preset='voix',ident=None,source=None,params=None,*,verifier_moteurs=False):
    ident=controle_id(ident or identifiant())
    verifier(preset in PRESETS,'Mode inconnu')
    scene=normaliser(raw,ident)
    if preset=='core':scene['preset']='core'
    else:scene.pop('preset',None)
    from core_studio import validate
    validate(scene,preset,params or {})
    if preset=='vox' and any(l.get('expression') or l.get('inflexions') for l in scene['lines']):
        raise ValueError('Pour utiliser la palette de jeu, sélectionner un mode comprenant Qwen.')
    reused=memoire(scene,preset,source)
    from atelier2.seances import options_projet
    fiche=options_projet(scene,{} if params is None else params,reused)
    if verifier_moteurs:
        from atelier2.moteurs import verifier_nouveau
        verifier_nouveau(preset,scene,reused,fiche['imports'])
    base=X/'scenario'/(ident+'.json');dossier=OUT/ident
    verifier(not base.exists() and not dossier.exists(),'Cette création existe déjà')
    if fiche['imports']:
        from atelier2.seances import proteger_depot
        fiche['depot_initial']=proteger_depot(scene,fiche['imports'])
    dossier.mkdir(parents=True,exist_ok=False)
    save(base,scene);save(dossier/'Scene.json',scene)
    save(X/'studio'/(ident+'-projet.json'),dict(scene=scene,preset=preset,reprises=reused,**fiche))
    return ident
def etat(ident,n,desc,total=None,fin=False,erreur=None):
    memo=dict(id=ident,progress=round(float(n),3),detail=desc,fin=fin,erreur=erreur)
    path=X/'studio'/(ident+'-etat.json')
    for trial in range(6):
        try:save(path,memo);break
        except PermissionError:
            if trial==5:raise
            time.sleep(.08)
    print(f'[{n:.0f} %] '+desc,flush=True)
class Interruption(Exception):pass
def controle(ident):
    f=X/'studio'/(ident+'-pause.json')
    if f.exists() and read(f).get('pause'):raise Interruption()
def journal(ident):return X/'logs'/(ident+'-atelier.log')
def lancer(ident,tag,cmd,need=None,start=0,span=0,lot=None,total=None):
    controle(ident)
    if STOP.exists():raise RuntimeError('Arrêt du superviseur. Vérifier le fichier STOP et le journal avant de reprendre.')
    args=[sys.executable,'-B','-u']
    if need is not None:args+=['garde.py','--min',str(need),'--duree','80',ident+'-'+tag]
    args+=[str(x) for x in cmd]
    path=journal(ident)
    with path.open('a',encoding='utf8') as log:
        log.write('\n--- '+tag+' ---\n');log.flush()
        p=sp.Popen(args,cwd=X,stdin=sp.DEVNULL,stdout=log,stderr=sp.STDOUT,creationflags=getattr(sp,'CREATE_NO_WINDOW',0)|getattr(sp,'BELOW_NORMAL_PRIORITY_CLASS',0))
        last=-1
        while p.poll() is None:
            if lot and total:
                k=len(list((X/'takes'/lot).glob('*.wav')))
                if k!=last:
                    etat(ident,start+span*min(k/total,1.),('Qwen' if tag=='q' else 'VoxCPM2')+f' · prise {k} sur {total}')
                    last=k
            try:p.wait(timeout=1.4)
            except sp.TimeoutExpired:pass
        if not p.returncode:controle(ident)
        if p.returncode:
            if tag in ('core','reperes'):controle(ident)
            with path.open('rb') as f:
                f.seek(max(0,path.stat().st_size-3500));end=f.read().decode('utf8','replace')
            detail='Marge de mémoire insuffisante. Fermer les applications gourmandes puis reprendre.' if 'Marges insuffisantes' in end else 'Consulter le journal de la création.'
            raise RuntimeError(f'Étape {tag} interrompue. '+detail)
def selectionner(s,mode,lots,choix=None,reprises=None):
    from selection import charger,resoudre
    plan0=read(X/'scenario'/(s+'.plan.json'))
    reprises=reprises or {}
    groups=charger([s],lots)
    keep={}
    for l in plan0['lines']:
        memo=reprises.get(str(l['i']))
        if memo:
            # Le jeu appartient à la prise, alors que le départ dépend de sa place.
            ancien=memo['direction']
            entree=ancien['entree']
            if l['i']==1:entree='départ'
            elif entree=='départ' or memo.get('old',l['i'])!=l['i']:entree=l['direction']['entree']
            l['direction']=dict(ancien,entree=entree)
    for line in plan0['lines']:
        n=line['i']
        if str(n) in reprises:continue
        pool=groups[(s,n)]
        if not pool:raise RuntimeError('Aucune prise exploitable à la réplique '+str(n))
        for item in pool:
            # Le contrôle de timbre de la distribution du film ne doit pas tirer la sélection vers une autre voix.
            if '/' in item['take']['ref']:item['t']={}
        keep[(s,n)]=pool
    from identite import installer
    from distribution import portraits
    from jeu2 import ROLES,voice
    distribution=portraits(plan0) if 'casting' in plan0 else {p:voice(v) for p,v in ROLES.items()}
    installer(keep,distribution,lots)
    result=resoudre(plan0,keep,choix,reprises)
    from continuite import recaler
    recaler(result['lines'])
    save(X/'selection'/s/(s+'.json'),result)
    return result
def options(plan0):
    settings={}
    from atelier2.regie_son import regler
    niveaux=regler(plan0)
    if niveaux:settings['acoustique']=niveaux
    if plan0['scene']=='hall':settings['tail']=1.15
    for line in plan0['lines']:
        obj={k:line[k] for k in ('gap','gain') if k in line}
        if line.get('ecoute'):obj.setdefault('gain',-4.3)
        if line.get('continu'):obj.setdefault('gap',line['continu']['pause'])
        if line['direction']['ton']=='confidence':obj['respiration']={'intensite':.8}
        # Keep the timing, breath and emphasis of the selected original.
        if line.get('choix',{}).get('core'):
            obj.pop('respiration',None)
            obj.update(garder_pauses=True,appuis=0.)
        settings[str(line['i'])]=obj
    return {plan0['id']:settings}
def livrer(folder,dossier,selected,full=False,portable=False,prises_existantes=None):
    from calage_blender import exporter
    from mixage import read_events,render,SR,dry_bus,wav
    from master import master
    import numpy as np
    from audition import balancer
    tl=read(folder/'timeline.json');name=tl['id']
    dossier.mkdir(exist_ok=True,parents=True)
    scene=tl['scene']
    def emit(src,dest):
        dest.parent.mkdir(exist_ok=True,parents=True)
        if src.resolve()==dest.resolve():return
        part=dest.with_suffix('.livraison')
        shutil.copyfile(src,part);part.replace(dest)
    for src,dest in [(scene+'.wav','Mix.wav'),('sec.wav','Voix.wav'),('dialogue.srt','Dialogue.srt')]:
        emit(folder/src,dossier/dest)
    ev=read_events(tl)
    for p in {l['p'] for l in tl['lines']}:
        # Gain identique par piste. L'addition restitue la somme des directs avant master.
        dry=dry_bus(ev,tl['duration'],p)
        role=next(l.get('name',NAMES[p]) for l in tl['lines'] if l['p']==p)
        suffixe=re.sub(r"[^\w ’'.-]","_",role).strip('. ')[:26] or NAMES[p]
        stem=NAMES[p] if role==NAMES[p] else p+' - '+suffixe
        wav(dossier/'Pistes'/(stem+'.wav'),dry,False)
    clean={**tl,'lines':[{k:v for k,v in row.items() if k!='dry'} for row in tl['lines']]}
    save(dossier/'Reperes.json',clean)
    record=exporter(tl,dossier/'Bouches',fps=24)
    report={'id':name,'title':tl['title'],'duration':tl['duration'],'scene':scene,'versions':tl['masters'],'lines':[]}
    from partenaire import deposer
    report["partenaire"]=deposer(tl,dossier/'Bouches')
    if selected:
        for row in selected['lines']:
            options=[]
            for i,t in enumerate(row['options'],1):
                ident=t['name']
                item=dict(key=ident,model=t['modele'],duration=t['duree'],warnings=t['revoir'],
                          heard=t['entendu'],pick=(ident==row['choix']['name']),cer=t['cer'],variant=t['var'])
                if t.get('core'):item['core']=t['core']
                if t.get('inflexions'):item['inflexions']=t['inflexions']
                if t.get('entendu_second') and t['modele']=='qwen':
                    item.update(second=t['entendu_second'],lecture=t.get('lecture',''))
                if t.get('motifs',{}).get('jeu audible'):
                    item['appui_jeu']=True
                if full:
                    pair=ident.split('/');src=X/'takes'/safe(pair[0])/(safe(pair[1])+'.wav')
                    data=read(src.with_suffix('.json'))
                    item.update(warmup=data.get('amorce',''),reference=data.get('guide','').startswith('repertoire/'),adapter=data.get('adapter',{}).get('run',''))
                    if data.get('jeu_fr'):item['jeu_fr']=data['jeu_fr']
                    if data.get('expression'):item['expression']=data['expression']
                    if data.get('inflexions'):item['inflexions']=data['inflexions']
                    if data.get('methode_jeu') in ('double','ancre'):
                        item['jeu_double']=True
                        item['guidage']=data['methode_jeu']
                    if data.get('passage_appui') and data.get('appui_vocal'):
                        item['appui_vocal']=data['appui_vocal']
                    if data.get('continuite'):item['continuite']=data['continuite']
                    if data.get('contraste'):item['contraste']=data['contraste']
                    if data.get('pilotage_trace'):item['pilotage_vox']=data['pilotage_trace']
                    fn=f"{row['i']:02d}-{i:02d}.wav"
                    if prises_existantes is None or not (prises_existantes/fn).is_file():
                        data,level=balancer(src)
                        wav(dossier/'Prises'/fn,data)
                    item['file']=fn
                options.append(item)
            report['lines'].append(dict(i=row['i'],p=row['p'],gap=tl['lines'][row['i']-1]['gap'],text=row['text'],direction=row['direction'],jeu=row.get('jeu',''),options=options,continu=row.get('continu'),ecoute=tl['lines'][row['i']-1].get('ecoute')))
    save(dossier/'Distribution.json',report)
    return report
def montage_pret(dossier):
    """Choix.json est le dernier témoin écrit par une première production."""
    return all((dossier/n).is_file() for n in ('Choix.json','Distribution.json','Reperes.json','Scene.json','Mix.wav'))

def construire(ident,picks=None,remix=False):
    from atelier2 import revision
    ident=controle_id(ident)
    os.environ['JV_SESSION']=ident
    if revision.en_attente(ident):
        return revision.executer(ident)
    # La reprise d'une génération terminée reste sans effet, même en ligne de
    # commande. Seule une révision explicite peut changer les choix en place.
    if not remix and (OUT/ident/'Choix.json').is_file():
        if not montage_pret(OUT/ident):
            raise ValueError('Choix existants, montage incomplet. Restaurer les fichiers manquants avant de le réviser.')
        if picks is None:
            print('Ce montage est terminé. Les choix sont conservés.',flush=True)
            return
        remix=True
    if remix:
        choix=read(OUT/ident/'Choix.json') if picks is None else picks
        revision.demander(dict(id=ident,picks=choix))
        return revision.executer(ident)
    cfg=read(X/'studio'/(ident+'-projet.json'))
    dossier=OUT/ident;scene=cfg['scene'];preset=cfg['preset']
    q,v,adapter,model=PRESETS[preset]
    layers=[h for h in [('q',q,1 if q else 0),('v',v,1 if v else 0)] if h[2]]
    reuse=cfg.get('reprises',{})
    ajouts=cfg.get('imports',{})
    changed=[l['i'] for l in scene['lines'] if str(l['i']) not in reuse and str(l['i']) not in ajouts]
    lots=[]
    if preset=='core':
        local=plan(script(ident),None)
        save(X/'scenario'/(ident+'.plan.json'),local)
        if changed:
            etat(ident,3,'Core 0.2 · préparation de Qwen')
            lancer(ident,'core',['core_studio.py','render',ident],6600)
            etat(ident,76,'Core 0.2 · calage sur les prises terminées')
            has_fr=any(l['i'] in changed and l.get('language','fr')=='fr' for l in scene['lines'])
            lancer(ident,'reperes',['core_studio.py','align',ident],3800 if has_fr else None)
    elif not remix and not changed:
        etat(ident,3,'Réutilisation de toutes les voix sans synthèse')
        local=plan(script(ident),None);save(X/'scenario'/(ident+'.plan.json'),local)
    elif not remix:
        etat(ident,1,'Préparation du jeu')
        # Pour les petits essais, les consignes suffisent.
        if model:
            lancer(ident,'regie',['direction.py',ident],5450)
        else:
            local=plan(script(ident),None)
            if preset=='jeu':
                from atelier2.expression.contexte import jouer as situer
                situer(local)
            save(X/'scenario'/(ident+'.plan.json'),local)
        for k,n,_ in layers:
            key=ident+'_'+k
            path=X/'studio'/(key+'.json')
            if not path.exists():
                data=trials([ident],key,n,adapter if k=='v' else None,restrict={ident:changed})
                if k=='q' and (preset=='jeu' or any(l.get('expression') or l.get('inflexions') for l in scene['lines'])):
                    from atelier2.expression.prises import preparer as jouer
                    data=jouer(read(X/'scenario'/(ident+'.plan.json')),data,automatique=preset=='jeu',leger=preset=='rapide')
                    if cfg.get('rejouer'):
                        from atelier2.rejeu import varier
                        data=varier(data,ident)
                    save(path,data)
                if cfg.get('conseils') and preset!='rapide':
                    from atelier2.jeu import enrichir
                    plan0=read(X/'scenario'/(ident+'.plan.json'))
                    moteurs=['qwen' if z[0]=='q' else 'vox' for z in layers]
                    save(path,enrichir(plan0,data,moteurs=moteurs))
        for j,(k,n,_) in enumerate(layers):
            key=ident+'_'+k;engine='qwen' if k=='q' else 'vox'
            info=read(X/'studio'/(key+'.json'))
            lancer(ident,k,['voix.py',key,engine],6600 if k=='q' else 6700,7+j*61/len(layers),61/len(layers),key,len(info['takes']))
        prefixes=[ident+'_'+k for k,n,_ in layers]
        etat(ident,69,'Alignement de la répétition')
        lancer(ident,'controle',['aligner.py',*prefixes],3800)
        etat(ident,75,'Découpe des amorces et contrôle du texte')
        for key in prefixes:
            lancer(ident,'isoler',['repetition.py',key,'--extraire',key+'p'])
        lots=[key+'p' for key in prefixes]
        lancer(ident,'calage',['aligner.py',*lots],3800)
        if model or preset=='jeu':
            from distribution import portraits
            acteurs=sorted({f.split('/')[0] for f in portraits(scene).values()})
            lancer(ident,'empreintes',['identite.py',*acteurs,*lots],2000)
        etat(ident,83,'Mesure du débit et des appuis')
        lancer(ident,'appuis',['mesurer.py',*lots])
    elif changed:lots=[ident+'_'+k+'p' for k,n,_ in layers]
    etat(ident,87,'Choix du jeu et des silences')
    from atelier2.seances import prises_importees,reviser_imports,ecoute
    plan0=read(X/'scenario'/(ident+'.plan.json'))
    archives=prises_importees(ident,ajouts,plan0,reuse,remix=remix,depuis=cfg.get('depot_initial')) if ajouts else reuse
    if preset=='core':
        from core_studio import montage
        sel=montage(ident,archives,picks)
    else:sel=selectionner(ident,preset,lots,picks,archives)
    # Un nouveau montage ne change ni le texte ni les poids.
    for note,row in zip(sel['lines'],scene['lines']):
        if note['text']!=row['text'] or note['p']!=row['p']:raise ValueError('Réplique modifiée. Créer une nouvelle scène.')
        for key in ('gain','gap','ecoute','jeu_air'):
            if key in row:note[key]=row[key]
            else:note.pop(key,None)
    from signe_ecoute import adapter_au_creux
    sel=reviser_imports(plan0,sel)
    if cfg.get('rejouer'):
        from atelier2.rejeu import conserver
        conserver(sel,cfg['rejouer'])
    from atelier2.imports import reglages
    settings=reglages(sel,options(sel))
    adapter_au_creux(sel,settings[ident],picks or {},archives or {})
    save(X/'selection'/ident/(ident+'.json'),sel)
    from mixage import mix
    etat(ident,90,'Montage des voix, des déplacements et de la salle')
    mix(ident,[ident],settings=reglages(sel,options(sel)),keep=False)
    etat(ident,95,'Pistes séparées et repères pour Blender')
    output=livrer(X/'audio'/ident/ident,dossier,sel,True)
    # Les avertissements du comparateur sont indicatifs et distincts de l'alignement.
    tl=read(dossier/'Reperes.json')
    ecoute(ident,sel,tl,archives if not cfg.get('parent') else None)
    warns=sum(bool(l['choix']['revoir']) for l in sel['lines'])
    ecartes=sum(1 for r in output['lines'] if r.get('ecoute') and not r['ecoute']['place'])
    save(dossier/'Reprises.json',{k:{v:u[v] for v in ['parent','old','key']} for k,u in reuse.items()})
    save(dossier/'Choix.json',{str(l['i']):l['choix']['name'] for l in sel['lines']})
    duration=("%.1f"%output['duration']).replace('.',',')
    review=('aucune alerte' if not warns else '1 prise à réécouter' if warns==1 else str(warns)+' prises à réécouter')
    recap=(' · '+str(len(reuse))+' répliques conservées') if len(reuse)>1 else (' · 1 réplique conservée' if reuse else '')
    nimports=sum(l['choix']['modele']=='import' for l in sel['lines'])
    if nimports:recap+=f' · {nimports} WAV'
    if ecartes:recap+=f" · {ecartes} enchaînement(s) à vérifier"
    etat(ident,100,f"Mix prêt · {duration} s · {review}"+recap,fin=True)
    print(dossier,flush=True)
def travail(ident,picks=None,remix=False):
    try:construire(ident,picks,remix)
    except Interruption:
        state=read(X/'studio'/(ident+'-etat.json'))
        etat(ident,state['progress'],'En pause · les prises déjà terminées sont conservées.')
    except Exception as exc:
        etat(ident,0,'Travail interrompu',fin=True,erreur=str(exc)[:350]);raise
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('scenario',nargs='?',type=Path)
    parser.add_argument('--mode',choices=list(PRESETS),default='voix')
    parser.add_argument('--reprendre');parser.add_argument('--remonter')
    parser.add_argument('--verifier',action='store_true');parser.add_argument('--pret',action='store_true')
    a=parser.parse_args()
    if a.remonter:
        travail(controle_id(a.remonter),remix=True)
        return
    if a.reprendre:key=controle_id(a.reprendre)
    else:
        if not a.scenario:parser.error('Préciser le fichier de scène.')
        source=read(a.scenario)
        if a.verifier:print(normaliser(source,identifiant()));return
        key=preparer(source,a.mode);print(key,flush=True)
    if not a.pret:travail(key)
if __name__=='__main__':main()
