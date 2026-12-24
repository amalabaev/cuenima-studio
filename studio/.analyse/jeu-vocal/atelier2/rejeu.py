"""Rejouer une réplique au milieu d'une scène, sans remplacer la version précédente."""
from __future__ import annotations
from copy import deepcopy

def preparer(doc,scene,kept,new,parent):
    from atelier import propre,verifier,normaliser,preparer as creation,OUT
    from .extrait import verifier_version,revision
    from .expression import normaliser as expression,attitude
    from continuite import partenaires
    from regie import X,read,save
    verifier_version(doc)
    params=doc.get('rejouer')
    verifier(type(params) is dict and not set(params)-{'expression','texte','jeu','accent','inflexions'},
             'Indications de reprise inconnues.')
    i=doc.get('i')
    verifier(type(i)==int and 1<=i<=len(scene['lines']),'Réplique inconnue.')
    imports=doc.get('imports',{})
    verifier(isinstance(imports,dict) and str(i) not in imports,
             'Retirer le WAV de cette réplique pour créer une nouvelle voix.')
    avant=revision(parent)
    scene=deepcopy(scene)
    ligne=scene['lines'][i-1]
    pair=partenaires(scene['lines']).get(i)
    if pair:
        # La prise de l'autre phrase reste intacte, seule la liaison est retirée.
        scene['lines'][max(pair,i)-1].pop('lier',None)
    for k in ('contraste','pilotage_vox','modele_jeu','amorce','lier'):
        ligne.pop(k,None)
    text=propre(params.get('texte',ligne['text']),165,'Nouvelle réplique',True)
    meme=ligne['text']==text
    if not meme or 'accent' in params:ligne.pop('accent',None)
    if 'accent' in params:
        verifier(isinstance(params['accent'],str) and len(params['accent'])<=30,"Mot d’appui incorrect.")
        if params['accent'].strip():ligne['accent']=propre(params['accent'],30,'Mot d’appui')
    ligne['text']=text
    if 'jeu' in params:ligne['jeu']=propre(params['jeu'],240,'Jeu')
    opt=expression(params.get('expression'),text)
    ligne['expression']=opt
    if 'inflexions' in params:
        from .expression.registre import normaliser as phraser
        inf=phraser(params['inflexions'])
        ligne.pop('inflexions',None)
        if inf:ligne['inflexions']=inf
    ligne['ton']=attitude(opt['debut']) if opt['dose']>0 else 'conversation'
    rem=deepcopy(kept)
    for k,v in doc.get('picks',{}).items():rem[k]['key']=v
    vieux=rem.pop(str(i));ancien=vieux['key']
    rep=dict(i=i,meme_texte=meme,avant=avant,originale=ancien,paire=pair)
    # La voix reste liée au portrait de fiction prévu pour ce rôle.
    # Le WAV d'un auteur est une piste de montage, jamais un exemple de voix.
    if meme:
        rep['options']=[o for o in vieux['options'] if o['name']==ancien]
    scene=normaliser(scene,new)
    verifier(avant==revision(parent),'Le montage de départ a changé.')
    ident=creation(scene,'jeu',ident=new,params={'imports':imports})
    f=X/'studio'/(ident+'-projet.json')
    cfg=read(f)
    cfg.update(parent=parent,reprises=rem,rejouer=rep)
    verifier(set(rem)=={str(u['i']) for u in scene['lines'] if u['i']!=i},
             'Une voix à conserver manque dans la copie.')
    save(f,cfg)
    return ident

def varier(lot,projet):
    """Même tirage après une pause, nouveau tirage à la reprise d'une nouvelle interprétation."""
    from composer import seed
    for r in lot['takes']:r['seed']=seed(projet+'/'+r['id']+'/'+r['text'])
    return lot

def conserver(sel,rep):
    if not rep:return
    ligne=sel['lines'][rep['i']-1]
    # L'ancienne prise sélectionnée reste écoutable à côté des nouvelles.
    for v in rep.get('options',[]):
        if not any(x['name']==v['name'] for x in ligne['options']):
            ligne['options'].append(deepcopy(v))
