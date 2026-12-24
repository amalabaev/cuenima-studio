"""Tenir compte du temps d'un rire lorsqu'il est intentionnel.

Les rapports et l'audio d'origine restent intacts. Le CTC et le contrôle des
mots ajoutés priment. La comparaison de débit se limite aux mots quand une
marge contient un rire suffisamment net. Le détecteur est facultatif.
"""
from __future__ import annotations
import math,statistics
from ..homophones import avis

RIRES=frozenset(('sourire','complice','enthousiasme','rire','soulagement'))

def porter(ctrl,ligne,row,choix):
    """Le son doit signaler le geste et la consigne doit le demander."""
    from ..calage import intervalles
    prise=row['take']
    exp=prise.get('expression') or {}
    if (not ctrl or prise.get('model')!='qwen' or not exp or prise.get('continuite') or
        not {exp.get('debut'),exp.get('fin')}&(RIRES|{'sanglot','fragile'})):return {}
    q=row['q']
    if (not q.get('marks') or q.get('logp') is None or q['logp'] < (-3.45 if choix.get('nature')=='contrelecture' else -2.9)
            or choix['cer_choix']>.09 or len(q.get('words',[]))<2):
        return {}
    opt=dict(name=row['name'],modele=prise['model'],ref=prise.get('ref',''),guide=prise.get('guide',''))
    if not ctrl._courante(ligne,opt):return {}
    e=ctrl.evaluer(ligne,opt)
    if e.get('souffle')=='present' or e.get('decalage')=='a_ecouter':return {}
    obs=e.get('observations') or {}
    rires=obs.get('rire',0);larmes=obs.get('sanglot',0);air=obs.get('respiration',0)
    expr={exp.get('debut'),exp.get('fin')}
    bascule=exp['debut']!=exp['fin']
    if e.get('aigu')=='present' and not bascule:return {}
    if expr&RIRES and e.get('rire')=='present' and e.get('rire_s'):
        return dict(nature='rire',zone=e['rire_s'])
    if obs.get('parole',0)<.36:return {}
    # Lors d'une bascule, le détecteur peut confondre des larmes et un rire.
    # On accepte ici uniquement l'espace entre les mots et jamais une coupe.
    if (bascule and rires>=.08 and expr&RIRES and expr&{'fragile','sanglot'} and
        choix.get('nature')=='contrelecture' and .06<larmes<.6 and choix['cer_choix']<=.085):
        zones=[(a,b) for z,a,b in intervalles(q) if z=='entre' and b-a>=.28]
        if .35<=sum(b-a for a,b in zones)<=1.65:
            return dict(nature='bascule',zones=zones)
    if ('sanglot' in expr and not bascule and larmes>=.035 and larmes>max(rires*2.5,.026)
        and q['logp']>-1.65 and (air>=.01 or larmes>.19)):
        return dict(nature='sanglot',zone=[q['start'],q['end']])
    return {}

def cadrer(m,q,ev):
    """Réserver au geste sa durée, uniquement dans le calcul du débit."""
    out={}
    if not ev or not q['marks']:return m,q,out
    s,e=q['start'],q['end']
    if ev.get('nature')=='bascule':
        zones=ev['zones']
        temps=sum(b-a for a,b in zones)
        if temps>m['duree']*.4:return m,q,out
        out.update(transition=True,zones=zones)
        return dict(m,duree=round(m['duree']-temps,4)),q,out
    a,b=ev['zone']
    if not 0<=a<b<=q['d']+.08:return m,q,out
    intro=q['marks'][0][1]-s
    fin=e-q['marks'][-1][1]
    premier=dernier=0.
    # Les marges qui contiennent les consonnes gardent au moins 120/155 ms.
    if .36<intro<1.76 and max(0,min(q['marks'][0][1],b)-max(s,a))>=intro*.48:
        premier=intro-.12
    if .39<fin<1.86 and max(0,min(e,b)-max(a,q['marks'][-1][1]))>=fin*.48:
        dernier=fin-.155
    if m['duree']-premier-dernier<=max(.32,.30*m['duree']):return m,q,out
    out[ev['nature']]=True
    out.update(fenetre=[a,b],avant=round(premier,3),apres=round(dernier,3))
    if not (premier or dernier):return m,q,out
    d=round(m['duree']-premier-dernier,4)
    u,v=s+premier,e-dernier
    pauses=[[max(l,u),min(r,v)] for l,r in q['pauses'] if min(r,v)-max(l,u)>.12]
    paroles=[h for t,h in m.get('contour',[]) if h and u<=t<=v and 40<h<630]
    h=m['pitch']
    if len(paroles)>=9 and h and abs(math.log(statistics.median(paroles)/h,2))<.46:
        h=round(statistics.median(paroles),2)
    return dict(m,duree=d,pitch=h),dict(q,start=u,end=v,pauses=pauses),out

def lecture(ligne,row,vigilance,contrelecture=None):
    """Prononciations tolérées pour le classement. Le rapport brut reste visible."""
    if contrelecture is not None and row['take'].get('model')=='qwen':
        return contrelecture.avis(ligne,row,vigilance)
    return avis(ligne,dict(q=row['q'],parasite=vigilance))

def appui(ligne,r):
    """Distinguer un sanglot d'une voix seulement triste, un éclat d'un sourire."""
    e=r.get('expression',{})
    tonalites={e.get('debut'),e.get('fin')}
    voeux=tonalites & RIRES
    dose=min(1.,float(e.get('dose',0.))/70.)
    if r.get('parasite',{}).get('niveau') or r.get('cer_choix',r['cer'])>.09:return 0.
    if 'registre extrême' in r['revoir'] or (r.get('couleur') is not None and r['couleur']<-.025):return 0.
    geste=r.get('geste') or {}
    if geste.get('transition'):return round(6.5*dose,2)
    if geste.get('sanglot'):return round((4.8+min(4.,.75*r['motifs'].get('registre',0)))*dose,2)
    if voeux and geste.get('rire'):
        # L'effet est volontaire, la mélodie et la durée peuvent s'écarter d'un ton parlé.
        # Le contrôle de timbre, d'articulation et de registre extrême reste actif.
        p=r['motifs']
        gain=5. if 'rire' in voeux else (2.4 if 'enthousiasme' in voeux or 'sourire' in voeux else 1.)
        if 'rire' in voeux:
            gain+=min(6.,.75*p.get('registre',0)+.3*p.get('peu de relief',0))
        return round(gain*dose,3)
    if tonalites=={'agacement'} and e.get('dose',0)>=62 and not r['revoir']:
        # Une réaction tendue peut s'éloigner du registre calme du portrait.
        # On cherche de l'appui sans confondre hauteur maximale et colère.
        ref=r.get('ancrage_hz')
        h=r.get('pitch') or 0
        if h and ref and -.025<=(r.get('couleur') or 0):
            delta=12*math.log2(h/ref)
            if 2.5<=delta<11.5 and r.get('duree',0)>.67:
                gain=min(6.5,2.8+delta*.5)
                if r.get('tension',0)>-9 and delta>=5.3:gain+=2.7
                if 6.5<delta<10.8 and (r.get('couleur') or 0)>.15:gain+=1.7
                return round(gain*dose,3)
    if 'sanglot' in tonalites and e.get('dose',0)>=66 and not r['revoir']:
        # Une voix brisée peut monter sans adopter le registre d'une autre voix.
        # Ne pas appliquer la préférence de hauteur grave de la tristesse simple.
        return round(min(5.,.83*r['motifs'].get('registre',0))*dose,3)
    return 0.
