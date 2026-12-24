"""Nuances de jeu. Aucun synthétiseur ou poids chargé au démarrage du studio."""
from __future__ import annotations
import math,re,hashlib
from pathlib import Path

NOMS={
 'conversation':'Naturel','sourire':'Joie','complice':'Complicité','agacement':'Colère','impatient':'Agacement',
 'confidence':'Voix basse','secret':'Secret','fragile':'Gorge nouée','decu':'Déception','tendre':'Tendresse',
 'ironique':'Ironie sèche','surprise':'Surprise','appel':'Appel','doute':'Hésitation','peur':'Peur',
 'soulagement':'Soulagement','fatigue':'Fatigue','excuse':'Gêne','froid':'Froideur','contenu':'Colère retenue',
 'enthousiasme':'Enthousiasme','bouscule':'Précipitation',
 'rire':'Éclat de rire','sanglot':'Sanglot','panique':'Panique','glace':'Froid glacial'}
DOSAGES={
 'sourire':1.48,'agacement':1.65,'confidence':1.68,'fragile':1.47,
 'complice':1.84,'impatient':1.78,'contenu':1.68,'decu':1.65,'secret':2.05,
 'surprise':1.74,'tendre':1.76,'ironique':2.02,'appel':1.90,'doute':1.8,
 'peur':1.46,'soulagement':1.76,'fatigue':1.63,'excuse':1.82,'froid':2.02,
 'enthousiasme':1.61,'bouscule':2.,'conversation':0.,'rire':1.,'sanglot':1.,'panique':1.,'glace':1.}
FICHIER=Path(__file__).resolve().with_name('nuances.npz')
SHA='15982502fe2125d403b729ded8e81b65328fc85e1de629b726526d13a491b874'
def diagnostic():
    from .registre import disponible
    return {'phrase':disponible(),'pret':FICHIER.is_file() and FICHIER.stat().st_size<3*2**20 and hashlib.sha256(FICHIER.read_bytes()).hexdigest()==SHA,
            'nuances':NOMS,'version':2}

def normaliser(params,texte=''):
    if isinstance(params,str):params={'debut':params}
    if not isinstance(params,dict) or not params or set(params)-{'debut','fin','dose','pivot','centre'}:
        raise ValueError('Indication de jeu incorrecte.')
    debut=params.get('debut')
    fin=params.get('fin',debut)
    if any(not isinstance(n,str) or n not in NOMS for n in (debut,fin)):raise ValueError('Cette émotion n’existe pas dans la palette.')
    dose=params.get('dose',68)
    if type(dose) not in (int,float) or not 0<=dose<=100 or not math.isfinite(dose):
        raise ValueError('L’intensité doit être comprise entre 0 et 100.')
    out=dict(debut=debut,fin=fin,dose=round(dose,2))
    if debut==fin:return out
    mot=params.get('pivot','')
    if not isinstance(mot,str) or len(mot)>40:raise ValueError('Mot de bascule incorrect.')
    if mot.strip():
        mot=mot.strip()
        from regie import plain
        trouve=list(re.finditer(r"(?<!\w)"+re.escape(plain(mot))+r"(?!\w)",plain(texte)))
        if len(trouve)!=1:raise ValueError('La bascule doit pointer vers un mot ou groupe de mots unique dans la réplique.')
        out['pivot']=mot
    else:
        v=params.get('centre',50)
        if type(v) not in (float,int) or not 5<=v<=95:raise ValueError('Point de bascule hors plage.')
        out['centre']=round(v,2)
    return out
def secondes(texte,opt):
    """Repère estimé avant synthèse. Le calage du rendu reste indépendant."""
    from prosodie.debit_fr import estimer
    from regie import plain
    dur=estimer(texte)['mediane_s'] or 1.2
    dur=max(.45,min(12.,dur*1.15+.08+.18*texte.count('…')+.09*texte.count(',')))
    if opt.get('pivot'):
        s=plain(texte)
        loc=re.search(r'(?<!\w)'+re.escape(plain(opt['pivot']))+r'(?!\w)',s)
        if not loc:raise ValueError('Repère introuvable.')
        prefix=s[:loc.start()]
        poids=max(0,len(re.sub(r'\W','',prefix)))/max(1,len(re.sub(r'\W','',s)))
        centre=poids*dur
    else:centre=opt.get('centre',50)*.01*dur
    return round(dur,3),round(min(.94*dur,max(.06,centre)),3)

def repere_jeu(ligne):
    """Repère de direction demandé, sur l'horloge du mix et après coupe des silences."""
    opt=ligne.get('expression')
    if not opt or not opt.get('dose') or opt.get('debut')==opt.get('fin'):return None
    from signe_ecoute import mots
    termes=[];temps=[];m=mots(opt.get('pivot',''))
    a,b=ligne['start'],ligne['end']
    def poser(t,source):
        return dict(t=round(min(b,max(a,t)),6),source=source,
                    de=NOMS.get(opt.get('debut')),vers=NOMS.get(opt.get('fin')),mot=opt.get('pivot',''))
    if m:
        for mot,sub,fin in ligne.get('words',()):
            for s in mots(mot):
                termes.append(s);temps.append(sub)
        idx=[i for i in range(len(termes)) if termes[i:i+len(m)]==m]
        if len(idx)==1:return poser(temps[idx[0]],'mot')
    return poser(a+(b-a)*opt.get('centre',50)/100,'repli' if m else 'pourcentage')

def attitude(nuance):
    return {'complice':'sourire','secret':'confidence','impatient':'agacement','contenu':'retenue','decu':'fragile',
        'peur':'surprise','soulagement':'tendre','fatigue':'retenue','excuse':'doute','froid':'retenue',
        'enthousiasme':'sourire','bouscule':'conversation','sanglot':'fragile','rire':'sourire','panique':'surprise',
        'glace':'retenue'}.get(nuance,nuance)

def base(ligne,role=None):
    return ligne.get('expression') or {'debut':'conversation','fin':'conversation','dose':0}

def direction(ligne):
    """Proposition uniquement. Le texte et les commandes manuelles restent prioritaires."""
    from regie import plain
    t=ligne.get('direction',{}).get('ton',ligne.get('ton','conversation'))
    jeu=plain(ligne.get('jeu',''))
    if t=='professionnel':t='conversation'
    if t=='retenue':t='contenu'
    options={'sourire':64,'confidence':74,'fragile':70,'agacement':64,'tendre':54,'ironique':50,'doute':44,'appel':67,'surprise':56,'contenu':48}
    dose=options.get(t,0)
    if re.search(r'\b(?:crie|furieu\w*|hurle|joie|eclate|sanglot\w*)\b',jeu):dose=max(dose,82)
    if re.search(r'\b(?:leger\w*|legerement|peu|discret\w*|poli\w*)\b',jeu):dose=min(49,dose)
    return dict(debut=t,fin=t,dose=dose) if t in NOMS and t!='conversation' else None
