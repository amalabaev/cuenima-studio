"""Passer de l'écoute rapide au plateau sans synthèse supplémentaire ni GPU."""
from __future__ import annotations
from pathlib import Path
import os,re,stat,hashlib,shutil,tempfile,json
from garde import ROOT as X,available
from regie import read,save
from .maquette import chemin

def _certifier(f,dossier,taille):
    s=f.lstat()
    if (not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or f.resolve().parent!=dossier.resolve()
        or not 0<s.st_size<=taille or getattr(s,'st_file_attributes',0)&0x400):
        raise ValueError('Fichier de maquette non valable. Relancer l’écoute rapide.')
    return s.st_size

def signer(f,n):
    if type(n)!=int or not 1<=n<=50:raise ValueError('Nombre de prises incorrect.')
    h=hashlib.sha256()
    for nom in ['demande.json']+[f'{i:03d}.wav' for i in range(1,n+1)]+['Mix.wav']:
        p=f/nom;octets=_certifier(p,f,86*1024**2 if nom=='Mix.wav' else 26*1024**2)
        h.update(nom.encode('ascii'));h.update(octets.to_bytes(8,'big'))
        with p.open('rb') as file:
            for bloc in iter(lambda:file.read(65536),b''):h.update(bloc)
    return h.hexdigest()

def _dossier(ident):
    from atelier import OUT
    chemin(ident)
    d=OUT.parent/'Maquettes'
    d.mkdir(exist_ok=True,parents=True)
    k=d/ident
    if (d.resolve().parent!=OUT.parent.resolve() or d.resolve()!=OUT.parent.resolve()/'Maquettes'
        or d.is_symlink() or k.is_symlink() or k.resolve()!=d.resolve()/ident):
        raise ValueError('Dossier de maquette non valable.')
    return k

def ouvrir(ident):
    cible=_dossier(ident)
    if not cible.is_dir():raise ValueError('Maquette introuvable.')
    _certifier(cible/'Mix.wav',cible,86*1024**2)
    if os.name=='nt':os.startfile(str(cible.resolve()))
    return {'ok':True}

def _scene_texte(d):
    """Le texte peut circuler sans les dépôts WAV ni la mémoire de travail du studio."""
    scene=dict(d['scene'])
    if 'voix' in d and 'variante' in d:
        voix={p:d['voix'][p] for p in 'ILM' if p in d['voix']}
        scene['prelecture']=dict(voix=voix,variante=d['variante'])
    return scene

def preparer(d,f,etat,t,sortie,cache):
    from regie import plan
    from .maquette import assembler
    from calage_blender import exporter
    from mixage import dry_bus,subs,wav,samples,SR
    import soundfile as sf
    scene=plan(d['scene'])
    for l in scene['lines']:
        old=d['gardees'].get(str(l['i']))
        if old:
            l['choix']=old['choix']
            l['direction']=dict(old['direction'])
            if l['i']==1 or old['old']!=l['i'] or l['direction']['entree']=='départ':
                l['direction']['entree']=plan(d['scene'])['lines'][l['i']-1]['direction']['entree']
    tl,events,opts=assembler(scene,f,etat['prises'],directs=cache)
    for k in ('duration','sr','scene','id'):
        if t.get(k)!=tl.get(k):raise ValueError('La préécoute a changé. Relancer l’écoute rapide.')
    if len(tl['lines'])!=len(t['lines']) or len(events)!=len(t['lines']):raise ValueError('Maquette incomplète.')
    for l,ref in zip(tl['lines'],t['lines']):
        if any(l.get(k)!=ref.get(k) for k in ('i','p','start','end','dry_start','text','prise')):
            raise ValueError('Les repères ont changé. Relancer l’écoute rapide.')
    info=sf.info(f/'Mix.wav')
    if info.samplerate!=SR or info.channels!=2 or info.frames!=samples(tl['duration']):
        raise ValueError('Le mix de préécoute est incomplet.')
    sortie.mkdir()
    shutil.copyfile(f/'Mix.wav',sortie/'Mix.wav')
    (sortie/'Dialogue.srt').write_text(subs(tl),encoding='utf-8-sig')
    wav(sortie/'Voix.wav',dry_bus(events,tl['duration']),False)
    roles=sorted(set(l['p'] for l in tl['lines']))
    for p in roles:
        if p not in ('I','L','M'):raise ValueError('Rôle inconnu.')
        wav(sortie/'Pistes'/(p+'.wav'),dry_bus(events,tl['duration'],p),False)
    tl.update(mode='maquette',decor=t['decor'],master=t['master'])
    # La géométrie des poses suit les voix isolées. Les pistes de travail ne voyagent pas.
    from .ancrage_cpu import appliquer
    tl['calage_cpu']=appliquer(tl,events,etat['prises'])
    rep=exporter(tl,sortie/'Bouches',fps=24)
    for l in tl['lines']:l.pop('dry',None)
    save(sortie/'Reperes.json',tl)
    save(sortie/'Scene.json',_scene_texte(d))
    (sortie/'LIRE-MOI.txt').write_text(
        'Cuenima Studio · Maquette de travail\n\n'
        'Mix.wav reprend exactement la dernière préécoute. Voix.wav est la somme des voix seules. '
        'Les pistes individuelles commencent toutes au début de la scène, en mono 48 kHz flottant.\n'
        'Les bouches à 24 et 30 images par seconde sont indicatives. Pour les nouvelles voix de maquette, '
        'le studio cherche les appuis dans la voix et les associe au texte. Si ce calcul est impossible, '
        'il répartit les lettres entre les silences. Consulte calage_cpu dans Reperes.json. '
        'Contrôle les raccords avant publication.\n'
        'Pour Blender, consulte Bouches/LISEZ-MOI.md et utilise Bouches/import_blender.py. '
        'Si tu as aussi l’extension Cuenima Studio, ouvre Bouches/timeline.json dans son panneau. '
        'Le fichier Scene.json permet de reprendre le texte, les voix de travail et la variante de lecture dans le studio. '
        'Les prises importées sont audibles dans le mix et les pistes. Conserve tes enregistrements originaux.\n',
        encoding='utf-8-sig')
    return dict(roles=roles,duree=tl['duration'],titre=tl['title'],calage=tl['calage_cpu'])

def publier(ident):
    f=chemin(ident)
    cible=_dossier(ident)
    for k in ('etat','demande','reperes'):_certifier(f/(k+'.json'),f,14*1024**2)
    etat=read(f/'etat.json')
    if etat.get('id')!=ident or not etat.get('fin') or etat.get('erreur'):
        raise ValueError('Préécoute incomplète.')
    t=read(f/'reperes.json');d=read(f/'demande.json');n=len(d['scene']['lines'])
    sig=signer(f,n)
    if sig!=t.get('empreinte'):raise ValueError('Les prises ont changé. Relancer l’écoute rapide.')
    if cible.exists():
        _certifier(cible/'Maquette.json',cible,16384)
        r=read(cible/'Maquette.json')
        if r.get('empreinte')!=sig or not all((cible/u).is_file() for u in ['Mix.wav','Bouches/timeline.json','Voix.wav','Dialogue.srt']):
            raise ValueError('Dossier déjà utilisé. Relancer la préécoute pour créer une autre maquette.')
        return dict(r,existante=True)
    if shutil.disk_usage(cible.parent).free<1024**3 or available()<max(750,round(etat['duration']*3.8)):
        raise RuntimeError('Espace ou mémoire insuffisante pour exporter les pistes.')
    with tempfile.TemporaryDirectory(prefix='montage-',dir=f) as tr:
        cache=Path(tr);rendu=cache/'son'
        doc=preparer(d,f,etat,t,rendu,cache)
        if sig!=signer(f,n):raise ValueError('Les enregistrements ont changé pendant le montage.')
        doc.update(dossier='Maquettes/'+ident,empreinte=sig)
        save(rendu/'Maquette.json',doc)
        if cible.exists() or cible!=_dossier(ident):raise FileExistsError('Dossier déjà utilisé.')
        rendu.rename(cible)
        return doc
