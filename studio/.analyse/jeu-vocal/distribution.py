"""Palette de voix fictives, distincte du nom des personnages et de leurs positions."""
from pathlib import Path
from regie import X,read,save,NAMES
import re,json
CATALOGUE={
  'jour':('Conversation · souple','portraits/essai_I_v1','I',210.),
  'rire':('Sourire · lumineux','portraits/essai_I_v4','I',264.),
  'nuit':('Confidence · feutré','portraits/essai_I_d6','I',168.),
  'proche':('Proximité · grave','portraits/essai_L_d1','L',109.),
  'malin':('Complice · moqueur','portraits/essai_M_d4','L',109.),
  'rond':('Grave · chaleureux','portraits/essai_L_v6','L',115.),
  'malice':('Mamie · malicieuse','age/mamie_07_v','M',231.),
  'douceur':('Douceur · posé','portraits/essai_M_d1','M',204.),
  'projection':('Comédie · projeté','age/mamie_14_d','M',254.),
  'braise':('Rocaille · franc','age/mamie_08_d','M',189.)}
DEFAUT={'I':'jour','L':'proche','M':'malice'}
CUSTOM=X/'studio/catalogue.json'
BASE_ACTEURS=dict(CATALOGUE)
def charger_catalogue():
    if CUSTOM.exists():
        data=read(CUSTOM)
        for k,(label,name,p,hz) in data.items():
            if not re.fullmatch('local[0-9a-f]{12}',k) or not re.fullmatch(r'partenaire_s\d{6}_\d{6}_[0-9a-f]{4}/essai_[1-4]',name):continue
            if p not in DEFAUT or not (X/'takes'/(name+'.wav')).is_file():continue
            CATALOGUE[k]=(str(label),name,p,float(hz))
    return CATALOGUE
charger_catalogue()
def table():
    return dict(voices={k:{'label':v[0],'example':'interface/audio/voix-'+k+'.wav'} for k,v in CATALOGUE.items()},preset=DEFAUT)
def installer_table(location):
    f=location/'distribution.js'
    tmp=f.with_suffix('.part')
    tmp.write_text('window.COMEDIENS='+json.dumps(table(),ensure_ascii=False,separators=(',',':'))+';','utf8')
    tmp.replace(f)
def ajouter(code,record,sample):
    import shutil
    location=X.parents[1]/'output/Jeu-vocal/interface'
    (location/'audio').mkdir(exist_ok=True,parents=True)
    target=location/'audio'/('voix-'+code+'.wav')
    shutil.copyfile(sample,target)
    data=read(CUSTOM) if CUSTOM.exists() else {}
    save(CUSTOM,dict(data,**{code:record}))
    # The server builds the session-specific table on demand. Never write a
    # user's custom labels into the tracked, offline sample catalogue.
    CATALOGUE[code]=record
def acteur(d,p):
    return CATALOGUE[d.get('casting',{}).get(p,DEFAUT[p])]
def portraits(d):
    return {p:acteur(d,p)[1] for p in DEFAUT}
def personnage(d,p):
    return d.get('personnages',{}).get(p,NAMES[p])
def verifier(d):
    cast=d.get('casting',{})
    if not isinstance(cast,dict) or set(cast)-set(DEFAUT) or any(str(v) not in CATALOGUE for v in cast.values()):
        raise ValueError('Voix inconnue dans la distribution.')
    people=d.get('personnages',{})
    if not isinstance(people,dict) or set(people)-set(DEFAUT):raise ValueError('Rôle inconnu.')
    chosen={}
    for p in DEFAUT:
        title=people.get(p,NAMES[p])
        if not isinstance(title,str) or not re.fullmatch(r"[\wÀ-ž][\wÀ-ž ’'.-]{0,25}",title.strip()):
            raise ValueError('Prénom invalide. Évite les symboles, les barres et la ponctuation.')
        chosen[p]=title.strip()
    if len(set(v.casefold() for v in chosen.values()))!=len(chosen):raise ValueError('Choisir des noms différents pour les trois personnages.')
    return dict(casting={**DEFAUT,**cast},personnages=chosen)
def installer(where=None):
    from audition import balancer
    import soundfile as sf
    location=Path(where) if where else X.parents[1]/'output/Jeu-vocal/interface'
    dest=location/'audio';dest.mkdir(exist_ok=True,parents=True)
    table={}
    for id,(label,name,p,hz) in CATALOGUE.items():
        source=X/'takes'/(name+'.wav')
        info=read(source.with_suffix('.json'))
        if info.get('model') not in ('vox','design') or info.get('ref'):raise ValueError('Portrait sans référence attendu')
        y,q=balancer(source)
        file=dest/('voix-'+id+'.wav')
        sf.write(file,y,48000,subtype='PCM_16')
        table[id]=dict(label=label,example='interface/audio/'+file.name)
    installer_table(location)
# Guides locaux validés à l'écoute. Ils ne modifient jamais le catalogue d'identités.
GUIDES=X/'studio/guides.json'
def guides():
    return read(GUIDES) if GUIDES.exists() else {}
def guide(code,actor):
    doc=guides()
    if not isinstance(code,str) or code not in doc or doc[code]['voix']!=actor:
        raise ValueError('Interprétation de référence absente ou attribuée à une autre voix.')
    asset=X/'takes/repertoire'/(code+'.wav')
    if not asset.is_file() or not asset.with_suffix('.json').exists():
        raise ValueError('Référence de jeu introuvable.')
    return 'repertoire/'+code
def souvenir(job,key,nom):
    """Copier la prise vocale intacte pour de nouveaux essais, uniquement parmi les sons du studio."""
    import secrets,shutil
    from atelier import OUT,propre,controle_id,verifier
    ident=controle_id(job)
    nom=propre(nom,43,'Titre de l’interprétation',True)
    data=read(OUT/ident/'Distribution.json')
    origin=read(X/'studio'/(ident+'-projet.json'))['scene']
    role=next((l['p'] for l in data['lines'] if any(t['key']==key for t in l['options'])),None)
    verifier(role and role in DEFAUT and 'casting' in origin,'Prise absente ou séance ancienne. Choisis une scène avec distribution.')
    if not isinstance(key,str) or not re.fullmatch(r's\d{6}_\d{6}_[0-9a-f]{4}_[qv]p/s\d{6}_\d{6}_[0-9a-f]{4}_\d{2}_[ab]\d{1,2}',key):
        raise ValueError('Sélectionner une réplique générée dans le studio.')
    voice=origin['casting'][role]
    path=X/'takes'/(key+'.wav')
    raw=read(path.with_suffix('.json'))
    verifier(raw['model'] in ('vox','qwen') and raw['p']==role,'Origine de la prise à vérifier.')
    verifier(.65<=raw['duration']<=10 and len(raw['text'])<=116,'Choisir une prise de 0,65 à 10 secondes qui ne dépasse pas 116 caractères.')
    saved=guides()
    for g,d in saved.items():
        if d['source']==key and d['voix']==voice:return g
    code='jeu'+secrets.token_hex(6)
    to=X/'takes/repertoire'/(code+'.wav')
    to.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(path,to)
    save(to.with_suffix('.json'),dict(raw,id=code))
    record=dict(nom=nom,voix=voice,source=key,texte=raw['text'])
    save(GUIDES,dict(saved,**{code:record}))
    return code
def references_publiques():
    return {k:{t:d[t] for t in ['nom','voix','texte']} for k,d in guides().items()}
if __name__=='__main__':installer()