# SPDX-License-Identifier: Apache-2.0
"""Repères de réécoute des interstices de parole. Aucun traitement automatique."""
from __future__ import annotations
from pathlib import Path
import json,math,argparse,re
import numpy as np
if __package__:
    from . import appui_fr as af,mesures_fr as mf
else:
    import appui_fr as af,mesures_fr as mf
D=Path(__file__).resolve().parent

def reperer(mono,sr,calage):
    """Signale des intervalles d'énergie non voisée entre mots, temps en secondes.

    Une consonne finale peut aussi déclencher ce contrôle. L'analyse s'applique
    avant ajout de musique ou d'ambiance et nécessite le calage d'origine.
    """
    x,s,_=mf.lire((mono,sr))
    tr=mf.trace((x,s))
    words=calage.get('words') or []
    if tr is None or len(words)<2:return []
    if abs(calage.get('d',len(x)/s)-len(x)/s)>.006:raise ValueError('Calage et prise de durées différentes.')
    t,db,full,hiss=af._bands(x,s)
    tv=tr['offset']+np.arange(len(tr['mask']))*.01+.005
    speech=np.zeros(len(t),dtype=bool)
    for token,a,b in words:
        if not 0<=a<b<=len(x)/s+.002:raise ValueError('Borne de mot non valable.')
        speech|=(t>=a)&(t<b)
    if speech.sum()<15:return []
    ref=np.percentile(full[speech],80)
    out=[]
    for idx,(q,r) in enumerate(zip(words,words[1:])):
        lo,hi=q[2],r[1]
        if hi-lo<.145:continue
        sub=(t>=lo+.025)&(t<=hi-.025)
        y=full[sub]-ref
        for i,j in mf._runs(y>-22):
            if j-i<12:continue
            bins=t[sub][i:j];en=y[i:j]
            pct=float(np.percentile(en,70))
            if pct<-14:continue
            active=(tv>=bins[0])&(tv<=bins[-1])
            voiced=float(np.mean(tr['mask'][active])) if np.any(active) else 0.
            if voiced>.33:continue
            out.append(dict(apres_mot=idx+1,debut_s=round(float(bins[0]),4),fin_s=round(float(bins[-1]),4),
                            niveau_relatif_db=round(pct,3),part_voisee=round(voiced,4),
                            priorite='réécouter' if pct>-8.5 else 'conserver si naturel'))
    return out

def montage(nom):
    if not re.fullmatch(r'[a-zA-Z0-9_-]+',nom):raise ValueError('Nom de montage invalide')
    root=D.parent
    items=[];total=0
    read=lambda p:json.loads(p.read_text('utf-8-sig'))
    for p in sorted((root/'audio'/nom).glob('*/timeline.json')):
        data=read(p)
        for line in data['lines']:
            total+=1;tag=line['prise']
            if not re.fullmatch(r'[a-zA-Z0-9_-]+/[a-zA-Z0-9_-]+',tag):raise ValueError('Référence de prise invalide')
            track=root/'takes'/(tag+'.wav')
            x,s,_=mf.lire(track)
            cal=read(root/'qualite'/(tag+'.json'))
            for result in reperer(x,s,cal):
                items.append(dict(scene=p.parent.name,ligne=line['i'],prise=tag,**result))
    if not total:raise ValueError('Aucune prise référencée')
    report=dict(montage=nom,lignes=total,signalements=len(items),repere='Prise sèche avant découpe. Temps en secondes.',
         methode='Énergie sur un intervalle non voisé d’au moins 60 ms entre deux mots du calage. Comparaison au 80e centile d’énergie de parole.',
         limites='Une consonne ou une inspiration voulue peut être signalée. Les seuils sont heuristiques et n’appliquent aucune atténuation.',
         instants=sorted(items,key=lambda q:-q['niveau_relatif_db']))
    dest=D/'reports'/('interstices_'+nom+'.json')
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(report,ensure_ascii=False,indent=1),encoding='utf8')
    print(total,'prises,',len(items),'intervalles. Rapport',dest.name)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('montage',help='Nom de dossier de chronologies du laboratoire')
    montage(parser.parse_args().montage)
