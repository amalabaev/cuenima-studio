"""Nuances acoustiques après la parole. Ne change aucun instant de la voix.

La parole seule et la parole chuchotée ont des excitations acoustiques différentes.
Le modèle produit le phrasé et le jeu. Ici on peut atténuer la périodicité des
voyelles. Le calage de la réplique en sortie est ensuite contrôlé à nouveau.
"""
from __future__ import annotations
import math

def bascule(q,opt,origine=0.):
    """Temps réel du premier mot dans le groupe, s'il est reconnu."""
    from signe_ecoute import mots
    motif=mots(opt.get('pivot',''))
    if motif:
        parts=[];ids=[]
        for i,w in enumerate(q.get('words',[])):
            if w[1]<origine-.03:continue
            for t in mots(w[0]):
                parts.append(t);ids.append(i)
        deb=[ids[i] for i in range(len(parts)-len(motif)+1) if parts[i:i+len(motif)]==motif]
        if len(deb)==1:
            k=deb[0];jour=q['words'][k][1]
            # Faire évoluer le souffle dans le silence juste avant le mot de bascule.
            pause=max(0,jour-q['words'][k-1][2]) if k else .0
            return max(0.,round(jour-origine-min(.11,pause*.6),4)),'mot'
    debut,fin=max(origine,q['start']),q['end']
    return round(debut-origine+(fin-debut)*opt.get('centre',50)*.01,4),'temps'

def part_souffle(cle,force,p):
    # Le rôle âgé perd son grain lorsqu'on enlève complètement sa hauteur.
    if cle not in ('confidence','secret') or force<=0:return 0.
    cible={'confidence':{'I':.73,'L':.80,'M':.69},'secret':{'I':.94,'L':.99,'M':.86}}
    return round(cible[cle].get(p,.72)*min(1.,max(0.,force/94.))**.68,4)
def traiter(y,sr,row,q,origine=0.):
    opt=row.get('expression')
    version=row.get('chuchotement')
    if not opt or version not in (1,2):return y,None
    v=[part_souffle(opt.get(c),opt['dose'],row['p']) for c in ('debut','fin')]
    if not max(v):return y,None
    import numpy as np
    if version==1:
        # Réouverture et reprise des calculs interrompus avant le changement de souffle.
        from atelier2.souffle.souffle import mono
    else:
        from atelier2.souffle.intime import mono
    seuil,methode=None,'constant'
    if v[0]!=v[1]:
        if not origine:
            from atelier2.calage import ajuster
            q=ajuster(q,y,sr)
        seuil,methode=bascule(q,opt,origine)
        t=np.clip((np.arange(len(y),dtype=np.float32)/sr-seuil+.059)/.109,0.,1.)
        controle=v[0]+(v[1]-v[0])*(t*t*(3.-2.*t))
    else:controle=v[0]
    resultat=mono(y,sr,controle,seed=int(row.get('seed') or 110))
    if not np.isfinite(resultat).all() or len(resultat)!=len(y):raise ValueError('Le souffle de la voix est devenu instable.')
    suivi=dict(debut=v[0],fin=v[1],seconde=seuil,source=methode)
    if version==2:suivi['version']=2
    return resultat,suivi
