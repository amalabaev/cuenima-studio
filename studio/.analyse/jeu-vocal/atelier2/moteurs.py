"""Détection locale des ressources facultatives avant un calcul coûteux.

On ne lit que le manifeste du kit et la taille des fichiers. Le contrôle
d'intégrité complet est réservé à l'installateur. Pas de chemin privé dans la réponse.
"""
from __future__ import annotations
import json
import os
from pathlib import Path
from garde import ROOT as X

LIBELLES={'qwen':'Qwen3-TTS Base','vox':'VoxCPM2','ctc':'calage français','ctc_en':'calage anglais (facultatif)',
          'regie':'direction des dialogues','design':'Qwen3-TTS VoiceDesign'}

def model_root():
    """Optional read-only model source selected by the local launcher, never by a scene."""
    shared = os.environ.get("CUENIMA_MODEL_ROOT")
    if not shared:
        return X.parents[1]
    root = Path(shared)
    if not root.is_absolute() or not (root / ".analyse").is_dir():
        raise ValueError("CUENIMA_MODEL_ROOT doit contenir le dossier .analyse du studio.")
    return root.resolve()


def english_folder():
    # The shared French installation may predate the optional English pack.
    relative = Path('.analyse/calage-en')
    local = X.parents[1] / relative
    root = X.parents[1] if local.exists() else model_root()
    folder = root / relative
    if not folder.resolve().is_relative_to(root.resolve()):
        raise ValueError("Dossier de calage anglais hors du Studio.")
    return folder


def disponibilite(racine=None):
    x=Path(racine or X)
    try:
        m=json.loads((x/'distribution_base/modeles.json').read_text('utf-8-sig'))
        projet=x.parents[1]
        def pret(k):
            if k=='ctc_en' and k not in m:return False
            fiche=m[k]
            base=model_root() if racine is None and k in ('qwen','ctc') else projet
            if racine is None and k=='ctc_en':base=english_folder().parents[1]
            cible=base/fiche['folder']
            if not cible.resolve().is_relative_to(base.resolve()):return False
            nombres=0
            for meta in fiche['files']:
                nom=meta['path']
                if nom.endswith('.md') or nom=='LICENSE':continue
                f=cible/nom
                if not f.resolve().is_relative_to(cible.resolve()):return False
                if not f.is_file() or f.stat().st_size!=int(meta['bytes']):return False
                nombres+=1
            return nombres>0
        return {k:pret(k) for k in LIBELLES}
    except (OSError,IndexError,TypeError,ValueError,KeyError,RuntimeError):
        return None

def manques(dispo,mode):
    if not dispo:return []
    if mode=='portrait':besoins=['design','vox','ctc']
    elif mode=='core':besoins=['qwen']
    elif mode=='core_fr':besoins=['qwen','ctc']
    elif mode=='wav':besoins=['ctc']
    elif mode=='montage':besoins=[]
    else:
        from atelier import PRESETS
        q,v,_,regie=PRESETS[mode]
        # Les empreintes de timbre des modes avec direction utilisent aussi Qwen Base.
        besoins=(['qwen'] if q or regie else [])+(['vox'] if v else [])+(['regie'] if regie else [])+['ctc']
    return [LIBELLES[k] for k in besoins if not dispo.get(k)]

def diagnostic(racine=None):
    from atelier import PRESETS
    dispo=disponibilite(racine)
    if dispo is None:return None
    return {k:manques(dispo,k) for k in (*PRESETS,'core_fr','montage','wav','portrait')}

def exiger(mode):
    manque=manques(disponibilite(),mode)
    if manque:
        raise ValueError('Ressources à installer pour cette action. '+', '.join(manque)+'. Voir le guide du kit ou essayer la maquette.')

def verifier_nouveau(mode,scene,reprises,imports):
    nouveaux=any(str(i['i']) not in reprises and str(i['i']) not in imports for i in scene['lines'])
    if mode=='core' and any(l.get('language','fr')=='fr' and str(l['i']) not in reprises for l in scene['lines']):
        mode='core_fr'
    if nouveaux:exiger(mode)
    elif imports:exiger('wav')
