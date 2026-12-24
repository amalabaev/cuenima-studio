"""Retrouver une préécoute achevée dans ce projet. Lecture sur demande, sans index persistant."""
from __future__ import annotations
import os,re,stat
from regie import read
from . import maquette
from .sortie_maquette import _certifier,_scene_texte

def dossier(ident):
    f=maquette.chemin(ident)
    # Aucun dossier supplémentaire n’est à créer pour la consultation.
    for z in (maquette.TEMP,f):
        u=z.lstat()
        if (not stat.S_ISDIR(u.st_mode) or z.resolve()!=z or
            getattr(u,'st_file_attributes',0)&0x400):
            raise ValueError('Dossier de préécoute déplacé.')
    return f

def notice(ident):
    f=dossier(ident)
    for k in ('etat','demande'):_certifier(f/(k+'.json'),f,900000)
    _certifier(f/'Mix.wav',f,86*1024**2)
    e=read(f/'etat.json')
    if not isinstance(e,dict) or e.get('id')!=ident or e.get('fin') is not True or e.get('erreur'):
        raise ValueError('Préécoute incomplète.')
    d=read(f/'demande.json')
    s=d.get('scene') if isinstance(d,dict) else None
    if not isinstance(s,dict) or not isinstance(s.get('title'),str) or not isinstance(s.get('lines'),list):
        raise ValueError('Texte de séance incomplet.')
    if not isinstance(d.get('voix'),dict):
        raise ValueError('Réglages de voix manquants.')
    n=len(s['lines']);duree=e.get('duration')
    if (not 1<=n<=50 or type(duree)not in(int,float) or not 0<duree<3000 or
            type(d.get('variante'))is not int or not 0<=d['variante']<=9):
        raise ValueError('Durée ou paramètres de séance inconnus.')
    r=dict(id=ident,titre=s['title'][:95],date=round((f/'etat.json').stat().st_mtime*1000),
           prises=n,duree=round(duree,3),variante=d['variante'],imports=bool(d.get('imports')),reprises=bool(d.get('gardees')))
    return r,d
def catalogue(en_cours=''):
    racine=maquette.TEMP
    if not racine.is_dir() or racine.resolve()!=racine:return {'ecoutes':[]}
    # Ne lire que les en-têtes des tâches récentes, jamais les WAV.
    entrees=[]
    with os.scandir(racine) as items:
        for p in items:
            if p.name==en_cours or not re.fullmatch(maquette.NOM,p.name):continue
            try:
                s=p.stat(follow_symlinks=False)
                if stat.S_ISDIR(s.st_mode):entrees.append((s.st_mtime_ns,p.name))
            except OSError:continue
    rep=[]
    for _,n in sorted(entrees,reverse=True)[:80]:
        try:item,_=notice(n)
        except (OSError,KeyError,TypeError,ValueError,OverflowError,RecursionError):continue
        rep.append(item)
    return {'ecoutes':sorted(rep,key=lambda e:e['date'],reverse=True)[:24]}

def reprendre(n):
    # Le brouillon est le même texte portable qu’à l’export de la maquette.
    # Il ne contient ni chemin d’origine, ni jeton d’import, ni prise réutilisée.
    from atelier import normaliser,identifiant
    info,d=notice(n)
    s=normaliser(d['scene'],identifiant())
    options={k:v for k,v in d['voix'].items() if k in ('I','L','M') and isinstance(v,str)
             and re.fullmatch('[a-z][a-z0-9_]{0,31}',v)}
    texte=_scene_texte(dict(scene=s,voix=options,variante=d['variante']))
    texte.pop('id',None)
    return dict(info=info,texte=texte)
