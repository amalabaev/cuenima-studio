"""Deux montages enregistrés à écouter en aveugle. Aucune publication automatique."""
from __future__ import annotations
import contextlib, datetime, hashlib, io, json, os, re
from pathlib import Path
from .projection import fabriquer, depouiller

X=Path(__file__).resolve().parents[1]
O=X.parents[1]/'output'/'Jeu-vocal'
ID=r's[0-9]{6}_[0-9]{6}_[a-f0-9]{4}'
BROUILLON=r'e[a-f0-9]{20}'
STAMP=r'[0-9]{6}-[0-9]{6}-[0-9]{6}(?:-[a-f0-9]{12})?'
PROJET=re.compile(rf'(?P<creation>{ID})(?:~(?P<archive>{STAMP}))?|(?P<maquette>{BROUILLON})')
MAX=54*1024**2

def requis(value,raison):
    if not value:raise ValueError(raison)

def fichier(p,maximum=MAX):
    requis(p.resolve()==p and p.is_file() and 0<p.stat().st_size<=maximum,'Cette piste est indisponible.')
    return p

def lieu(cle,actif=''):
    m=PROJET.fullmatch(cle) if isinstance(cle,str) else None
    requis(m,'Cette version n’existe pas.')
    i=m['maquette']or m['creation']
    requis(i!=actif,'Laisse le montage se terminer.')
    if m['maquette']:p=O/'Maquettes'/i
    else:
        requis(not (X/'studio'/(i+'-revision.json')).exists(),'Actualisation en cours.')
        requis(not (X/'studio'/(i+'-etude')).exists(),'Cette étude ne figure pas dans les créations.')
        p=O/'Creations'/i
        if m['archive']:p=p/'Versions'/m['archive']
    requis(p.resolve()==p and p.is_dir(),'Montage absent.')
    return p

def decrire(cle,actif):
    p=lieu(cle,actif)
    f=fichier(p/'Scene.json',600000)
    title=json.loads(f.read_text('utf-8-sig'))['title']
    requis(type(title)==str and 0<len(title)<=130,'Titre absent.')
    h=hashlib.sha256(cle.encode('ascii'))
    sec=(p/'Voix.wav').is_file()
    for nom in ['Scene.json','Mix.wav']+(['Voix.wav'] if sec else []):
        stat=fichier(p/nom,600000 if nom.endswith('json')else MAX).stat()
        h.update(f'{stat.st_size}_{stat.st_mtime_ns}\n'.encode())
    q=(p/'Mix.wav').stat().st_mtime
    return dict(id=cle,titre=title,sec=sec,version=h.hexdigest()[:24],
              type='Maquette' if cle.startswith('e') else 'Archive' if '~' in cle else 'Montage',
              date=datetime.datetime.fromtimestamp(q).strftime('%d/%m/%y · %H h %M'),ordre=int(q*1000))

def catalogue(actif=''):
    result=[]
    def ajouter(cle):
        with contextlib.suppress(OSError,KeyError,TypeError,ValueError,RuntimeError,OverflowError,RecursionError):
            result.append(decrire(cle,actif))
    for nom,regex in [('Creations',ID),('Maquettes',BROUILLON)]:
        racine=O/nom
        if not racine.is_dir() or racine.resolve()!=racine:continue
        for p in racine.iterdir():
            if not re.fullmatch(regex,p.name):continue
            ajouter(p.name)
            if nom!='Creations':continue
            if len(result)>=400:break
            v=p/'Versions'
            if v.is_dir() and v.resolve()==v:
                for w in v.iterdir():
                    if re.fullmatch(STAMP,w.name):ajouter(p.name+'~'+w.name)
    return sorted(result,key=lambda q:q['ordre'],reverse=True)[:400]

def lire(f,mono):
    """Décimation par deux sans décalage sur le mix stéréo à 48 kHz du studio."""
    import numpy as np,soundfile as sf
    with sf.SoundFile(f) as source:
        requis(source.format in ('WAV','WAVEX') and source.subtype in ('PCM_16','PCM_24','FLOAT') and
                source.channels in (1,2) and source.samplerate==48000 and 4800<=len(source)<=48000*130,
                'Choisis une scène WAV de 130 secondes au maximum.')
        x=source.read(dtype='float32',always_2d=True)
    requis(np.isfinite(x).all() and np.abs(x).max()<=4.,'Niveau incorrect dans la piste.')
    if mono:x=x.mean(1,keepdims=True)
    # Anti-repliement symétrique. Les deux extrémités sont compensées par « same ».
    k=np.arange(-36,37)
    filtre=np.sinc(.45*k)*np.kaiser(len(k),7.5)
    filtre=(filtre/filtre.sum()).astype('f4')
    y=np.stack([np.convolve(t,filtre,'same')[::2]for t in x.T],axis=1)
    del x
    pic=float(np.abs(y).max())
    requis(pic>.0001,'La piste est silencieuse.')
    # Les mixages finaux gardent leur équilibre. Les voix sèches sont comparées
    # au même niveau de parole active à un unique gain près pour tout le dialogue.
    gain=min(1.,.98/pic)
    if mono:
        n=(len(y)//2400)*2400
        niv=np.mean(y[:n].reshape(-1,2400)**2,axis=1,dtype='f8')
        act=niv[niv>max(1.e-8,float(niv.max())*.001)]
        if len(act):gain=min(.10/float(np.sqrt(act.mean())),.97/pic,12.)
    flux=io.BytesIO()
    sf.write(flux,y*gain,24000,format='WAV',subtype='PCM_16')
    return flux.getvalue()

def ouvrir(doc,actif=''):
    a,b=(doc.get(k)for k in ('a','b'))
    requis(isinstance(a,dict) and isinstance(b,dict)and a.get('id')!=b.get('id'),'Sélectionne deux montages différents.')
    requis(doc.get('piste')in('Mix','Voix'),'Piste absente.')
    z=[]
    for item in [a,b]:
        cle=item.get('id')
        def verifier():
            requis(decrire(cle,actif)['version']==item.get('version'),'Ce montage a changé. Actualise la liste.')
        verifier()
        if doc['piste']=='Voix':
            requis(decrire(cle,actif)['sec'],'Cette ancienne version n’a gardé que le mix.')
        f=fichier(lieu(cle,actif)/(doc['piste']+'.wav'))
        z.append(lire(f,doc['piste']=='Voix'))
        verifier()
    return tuple(z)

def session(doc,actif=''):
    return fabriquer(*ouvrir(doc,actif))

def bilan(doc,actif=''):
    lots=doc.get('avis')
    requis(type(lots)==list and 1<=len(lots)<=30,'Choisis de 1 à 30 fichiers de réponse.')
    a,b=ouvrir(doc,actif)
    r=[];vus=set()
    for avis in lots:
        try:
            item=depouiller(avis,a,b)
            numero=item.pop('session',None)
            code=('v2',numero) if numero else ('v1',json.dumps(item,sort_keys=True))
            if code in vus:item={'error':'Même séance déjà comptée. Le premier fichier est conservé.' if numero else 'Même réponse déjà comptée.'}
            else:vus.add(code)
            r.append(item)
        except ValueError as e:r.append({'error':str(e)})
    return dict(avis=r)
