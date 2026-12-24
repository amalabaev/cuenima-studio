"""Versions de montage, WAV et fiches d'écoute. Aucun appel réseau."""
from __future__ import annotations
import copy,os,re,sys,time
from pathlib import Path
from garde import ROOT as X
from regie import read,save
from atelier2.maquette import depots,DEPOT

def options_projet(scene,params,archive):
    from atelier import verifier
    from continuite import partenaires
    verifier(isinstance(params,dict),'Paramètres d’écoute incorrects.')
    docs=depots(params.get('imports',{}),len(scene['lines']))
    actuel=partenaires(scene['lines'])
    for k in docs:
        autre=actuel.get(int(k))
        if autre and str(autre) not in archive and str(autre) not in docs:
            raise ValueError(f'WAV à la réplique {k}. Dissocier sa prise continue avant de produire l’autre moitié.')
    return dict(imports=docs,conseils=params.get('conseils') is True)

def copie(doc,*,rejouer=False):
    """Une révision est un nouveau projet qui ne sollicite pas la synthèse."""
    from atelier import verifier,controle_id,preparer,OUT,normaliser,memoire,identifiant
    parent=controle_id(doc.get('id'))
    config=read(X/'studio'/(parent+'-projet.json'))
    original=config['scene']
    scene=copy.deepcopy(original)
    selection=read(X/'selection'/parent/(parent+'.json'))
    dossier=OUT/parent
    old=read(dossier/'Choix.json')
    if 'reference' in doc:verifier(doc['reference']==old,'Ce montage a changé. Rouvrir ses prises.')
    picks=doc.get('picks',{})
    changes=doc.get('changes',{})
    for v in (picks,changes):
        verifier(isinstance(v,dict) and not set(v)-set(old),'Numéro de prise inconnu.')
    verifier(len(scene['lines'])==len(selection['lines'])==len(old),'La scène a changé.')
    for i,(l,r) in enumerate(zip(scene['lines'],selection['lines']),1):
        k=str(i)
        verifier(i==r['i']==l['i'] and l['text']==r['text'] and l['p']==r['p'],'Réplique incohérente.')
        choix=picks.get(k,old[k])
        verifier(isinstance(choix,str) and choix in {t['name'] for t in r['options']},'Prise non disponible.')
        ajust=changes.get(k,{})
        verifier(isinstance(ajust,dict) and not set(ajust)-{'gap','gain','jeu_air'},'Réglage inconnu.')
        for key,value in ajust.items():
            if value is None:l.pop(key,None)
            else:
                verifier(key!='gap' or (i!=1 and not l.get('ecoute')),'Entrée fixe ou réaction placée sur un mot.')
                l[key]=value
    if 'lieu' in doc:scene['scene']=doc['lieu']
    from .regie_son import parametres
    parametres(doc,scene)
    new=identifiant()
    a=normaliser(scene,new)
    reprise={'id':parent,'lignes':list(range(1,len(old)+1))}
    kept=memoire(a,config['preset'],reprise)
    verifier(len(kept)==len(old),'Au moins une prise de cette scène est absente. Refaire un rendu depuis le texte.')
    if rejouer and config['preset']=='core':
        raise ValueError("Rejouer la réaction dans l’éditeur Core.")
    if rejouer:
        from atelier2.rejeu import preparer as reprendre
        return reprendre(doc,scene,kept,new,parent)
    new=preparer(scene,config['preset'],ident=new,source=reprise,params={'imports':doc.get('imports',{}),'conseils':config.get('conseils',False)})
    f=X/'studio'/(new+'-projet.json')
    cfg=read(f);cfg.update(parent=parent)
    for k,choix in picks.items():cfg['reprises'][k]['key']=choix
    save(f,cfg)
    return new

def proteger_depot(scene,doc):
    """Figer les WAV avant de confier le premier calcul au moteur.

    Une suspension peut survenir avant la synthèse de la première phrase.
    Le retrait du fichier temporaire ne doit jamais empêcher la reprise.
    """
    from regie import plan
    from atelier2 import imports
    import io,contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        ecriture=plan(copy.deepcopy(scene),None)
    imports.preparer(X,DEPOT,ecriture,{k:[v] for k,v in doc.items()},lot=scene['id']+'_wav')
    return {k:ecriture['lines'][int(k)-1]['direction'] for k in doc}

def prises_importees(ident,doc,plan,reprises,*,remix=False,depuis=None):
    """Ne faire passer les WAV ni par le générateur ni par l'encodeur du timbre."""
    from atelier import lancer,etat
    from atelier2 import imports
    from atelier2.imports._montage import _charger
    table=depots(doc,len(plan['lines']),verifier=False)
    if not table:return reprises
    lot=ident+'_wav'
    if not remix:
        etat(ident,84,'Préparation des prises importées')
        rep=plan
        if depuis:
            rep=copy.deepcopy(plan)
            for k,direction in depuis.items():rep['lines'][int(k)-1]['direction']=direction
        imports.preparer(X,DEPOT,rep,{k:[v] for k,v in table.items()},lot=lot)
        lancer(ident,'calage-wav',['aligner.py',lot],3800)
        etat(ident,86,'Mesure des prises importées')
        lancer(ident,'mesures-wav',['mesurer.py',lot])
    rows={str(l['i']):l for l in plan['lines']}
    archives=copy.deepcopy(reprises)
    vus=set()
    for l,opt in _charger(X,ident,rows,lot):
        k=str(l['i'])
        if k not in table or k in vus:raise ValueError('Variante d’import inattendue.')
        base=archives.get(k,dict(parent=ident,old=int(k),direction=l['direction'],options=[]))
        if not any(t['name']==opt['name'] for t in base['options']):base['options'].append(opt)
        base['key']=opt['name']
        archives[k]=base
        vus.add(k)
    if vus!=set(table):raise ValueError('Lot d’import incomplet.')
    return archives

def reviser_imports(plan,sel):
    from atelier2 import imports
    if any(l['choix']['modele']=='import' for l in sel['lines']):return imports.selectionner(X,plan,[],sel=sel)
    return sel

EDITION_JEU=2

def variantes_ecoute(sel,archives=None):
    """Conseils jetables, indépendants des décisions de montage de l’auteur."""
    if any(l['choix'].get('core') for l in sel['lines']):
        # Core has already ranked the raw takes. Do not apply French listening heuristics.
        lignes={l['i']:dict(actuelle=l['choix']['name'],repere=None,verrouillee=True,
                             alertes=l['choix']['revoir'],variantes=[]) for l in sel['lines']}
        return dict(version=1,lignes=lignes,proposition=None,limites=[],edition_jeu=EDITION_JEU,core=True)
    from atelier2.distribution import conseiller
    from distribution import portraits
    ref=portraits(sel) if 'casting' in sel else None
    force={str(l['i']):l['choix']['name'] for l in sel['lines'] if l['choix']['modele']=='import'}
    return dict(conseiller(sel,voix=ref,force=force,archives=archives),edition_jeu=EDITION_JEU)

def ecoute(ident,sel,tl,archives=None,dossier=None):
    """Calculer une seule fois les variantes d'écoute. Pas de changement automatique."""
    from atelier2.tempo import proposer
    from atelier import OUT
    result=variantes_ecoute(sel,archives)
    tempo=proposer(sel,mesures=tl,mode='conseil')
    rep={}
    for x in tl['lines']:
        rep[str(x['i'])]={k:x.get(k) for k in ('start','end','gap','dry_start','dry_duration','ecoute')}
    from atelier2.controle_jeu import rapport
    ecarts=dict(version=1,prises={},limites=[]) if result.get('core') else rapport(sel)
    result.update(tempo=tempo,reperes=rep,id=ident,ecarts=ecarts)
    save((dossier or OUT/ident)/'Ecoute.json',result)
    return result
