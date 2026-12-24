"""Traduire les intentions d'une scène en indications de voix facultatives."""
from __future__ import annotations
from . import normaliser, direction, attitude, NOMS
from regie import plain
import re

# La colère, la peur et le rire ne correspondent pas à la même mise en voix.
# La dose est une commande de synthèse, jamais un score supposé de certitude.
INTENTIONS={
    'sourire':('sourire',61),'joie':('sourire',73),'eclat':('rire',78),
    'donner_change':('complice',51),'retenir_rire':('complice',70),
    'taquiner':('complice',62),'ironie':('ironique',57),
    'fragile':('fragile',69),'sanglot':('sanglot',76),'deception':('decu',61),
    'secret':('confidence',77),'tendre':('tendre',60),'avouer':('tendre',59),
    'peur':('peur',72),'alerte':('peur',56),'surprise':('surprise',60),
    'appeler':('appel',63),'soulagement':('soulagement',66),'rassurer':('tendre',59),
    'colere':('agacement',70),'impatience':('impatient',63),'protester':('agacement',62),
    'contenir':('contenu',64),'maitrise':('contenu',45),'preuve':('froid',48),
    'rectifier':('contenu',48),'esquiver':('doute',45),'embarras':('excuse',60),
    'declic':('excuse',60),'verifier':('doute',45),
}
def _voix(action,jeu):
    if action=='peur' and re.search(r'\b(?:paniqu\w*|terrifi\w*|terreur|affole\w*)\b',jeu):
        return 'panique',76
    if action=='secret' and re.search(r'\b(?:inaudible|chuchote\w*|souffle\w* a l.oreille)\b',jeu):
        return 'secret',73
    if action in ('maitrise','contenir','preuve','rectifier','ironie') and re.search(r'\bglacia\w*\b',jeu):
        return 'glace',66
    return INTENTIONS.get(action,('conversation',0))
def exprimer(ligne,fiche):
    """L'auteur peut choisir son intention, sa voix ou une véritable prise de référence."""
    if ligne.get('expression') or ligne.get('modele_jeu') or ligne.get('ecoute'):return None
    texte=ligne['text'];jeu=plain(ligne.get('jeu',''))
    if fiche.libre or fiche.intention=='ecouter':return None
    debut,da=_voix(fiche.jeu_debut,jeu)
    fin,db=_voix(fiche.jeu_fin,jeu)
    dose=max(da,db)
    if not dose:return None
    if re.search(r'\b(?:discret\w*|leger\w*|a peine|sans insister|un peu|poli\w*)\b',jeu):
        dose=min(dose,49)
    if re.search(r'\b(?:de toutes ses forces|eclate|a bout de nerfs)\b',jeu):
        dose=max(dose,76)
    if not jeu and not ligne.get('ton'):
        dose=max(38,dose-6)
    if debut!=fin and not fiche.pivot:
        debut=fin
        if fin=='conversation':return None
    params={'debut':debut,'fin':fin,'dose':dose}
    if debut!=fin and fiche.pivot:params['pivot']=fiche.pivot
    try:return normaliser(params,texte)
    except ValueError:
        # "Oui ... oui" : un même mot ne doit jamais passer pour un repère unique.
        if 'pivot' not in params:raise
        params.pop('pivot')
        params['centre']=max(8,min(92,round(fiche.charniere/max(1,len(texte))*100)))
        return normaliser(params,texte)
def suggestions(scene):
    from atelier2.jeu.lecture import analyser
    return [exprimer(l,f) for l,f in zip(scene['lines'],analyser(scene))]
def jouer(plan):
    """Même commande explicite dans tous les modes, détection liée au dialogue en mode jeu seulement."""
    proposals=suggestions(plan)
    for item,opt in zip(plan['lines'],proposals):
        if item.get('expression') or item.get('modele_jeu') or item.get('ecoute'):continue
        # Une consigne de ton seule conserve son dosage éprouvé, même si une
        # analyse sémantique de la réplique aurait proposé un autre jeu.
        if item.get('ton') and not item.get('jeu'):opt=direction(item)
        if opt is None:continue
        item['expression_auto']=opt
        if not item.get('ton') and opt['debut']!='conversation':
            item['direction']['ton']=attitude(opt['debut'])
    return plan
def raccords(doc):
    """Déceler une réplique inchangée qui répond désormais à une autre situation.

    Conseil seulement. Même une prise déjà choisie par l'auteur reste intacte.
    """
    from atelier import controle_id,identifiant,normaliser,verifier
    from regie import X,read
    from atelier2.jeu.lecture import analyser
    scene=normaliser(doc.get('scene'),identifiant())
    source=doc.get('reprendre')
    verifier(type(source) is dict,'La scène d’origine est introuvable.')
    parent=controle_id(source.get('id'))
    cfg=read(X/'studio'/(parent+'-projet.json'))
    ancien=cfg['scene'];indices=source.get('lignes')
    verifier(isinstance(indices,list) and len(indices)==len(scene['lines']),'Numéros de reprises incorrects.')
    if cfg.get('preset')!='jeu':return []
    avant,apres=analyser(ancien),analyser(scene)
    def option(l,fiche):
        opt=exprimer(l,fiche)
        # Le titre suffit pour une prise qui ne change que de dosage.
        if not opt:return ('conversation','conversation','')
        return (opt['debut'],opt['fin'],opt.get('pivot',''))
    def titre(v):
        a,b,mot=v
        return NOMS[a]+(' → '+NOMS[b] if a!=b else '')+(' sur « '+mot+' »' if mot else '')
    rappels=[]
    for n,ligne,fiche in zip(indices,scene['lines'],apres):
        if n is None:continue
        verifier(type(n)==int and 1<=n<=len(avant),'Réplique de départ inconnue.')
        original=ancien['lines'][n-1]
        if any(original.get(k)!=ligne.get(k) for k in ('text','p','jeu','expression','amorce','ton','modele_jeu','ecoute')):continue
        if any(ligne.get(k) for k in ('expression','modele_jeu','ton','ecoute')):continue
        if str(n) in cfg.get('imports',{}):continue
        a=option(original,avant[n-1]);b=option(ligne,fiche)
        if a!=b:rappels.append(dict(i=ligne['i'],avant=titre(a),apres=titre(b)))
    return rappels

def completer(scene,d):
    """L'éditeur propose un réglage visible et réversible, même pour un petit rôle."""
    for item,l,opt in zip(d['lines'],scene['lines'],suggestions(scene)):
        if not opt:continue
        titre=NOMS[opt['debut']]
        if opt['fin']!=opt['debut']:
            titre+=' → '+NOMS[opt['fin']]
            if opt.get('pivot'):titre+=' sur « '+opt['pivot']+' »'
        fixe=l.get('ton')
        if fixe and not l.get('jeu') and attitude(opt['debut'])!=fixe:continue
        item['suggestions'].append(dict(id='expression',titre=titre,regles=dict(expression=opt)))
    return d
