"""Adaptation en lecture seule des temps absolus de timeline.json."""
from __future__ import annotations
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
import json,math,hashlib
from .chronologie import positive,word,norm,MERGE,merge
WEAK=set('a au aux ce ces dans de des du elle elles en et euh il ils je la le les mais on que qui sur un une vous'.split())
def sec(value,zero=True):
    if not positive(value,zero):raise ValueError('Temps attendu en secondes, fini et positif ou nul.')
    return float(value)
def optional_list(x):
    if x is None:return []
    if isinstance(x,(tuple,list)):return x
    raise ValueError('Séquence attendue.')
def obj(x):
    if x is None:return {}
    if not isinstance(x,Mapping):raise ValueError('Dictionnaire attendu.')
    return x
def label(x):
    if isinstance(x,bool) or not isinstance(x,(int,str)) or not str(x).strip() or len(str(x))>128:
        raise ValueError('Identifiant de ligne ou de personnage invalide.')
    return x
def pair(x):
    if isinstance(x,Mapping):a,b=x.get('start'),x.get('end')
    elif isinstance(x,(tuple,list)) and len(x)==2:a,b=x
    else:raise ValueError('Deux bornes de temps sont requises.')
    a,b=sec(a),sec(b)
    if b<=a:raise ValueError('Un intervalle doit commencer avant sa fin.')
    return a,b
def aligned(raw):
    values=[];weak=[]
    for w in optional_list(raw):
        if isinstance(w,Mapping):
            text=w.get('word',w.get('text'))
            a,b=pair(w)
        elif isinstance(w,(tuple,list)) and len(w)==3:
            text=w[0];a,b=pair(w[1:])
        else:raise ValueError('Format de mot inattendu.')
        if not isinstance(text,str) or not text.strip():raise ValueError('Mot manquant.')
        if values and (a<values[-1].a or b<values[-1].b or a<values[-1].b-.02000001):
            raise ValueError('Alignements non ordonnés ou se chevauchant de plus de 20 ms.')
        values.append(word(text,a,b))
        weak.append(norm(text) in WEAK)
    return values,weak
@dataclass(slots=True)
class Line:
    id:object
    actor:object
    a:float
    b:float
    words:list
    weak:list
    measured:list
    marks:list
    protected:list
    source_timing:tuple
def _adapt(raw,k,protect):
    actor=label(raw.get('p',raw.get('speaker')))
    index=label(raw.get('i',k))
    w,weak=aligned(raw.get('words',[]))
    a=sec(raw.get('start',w[0].a if w else None))
    b=sec(raw.get('end',w[-1].b if w else None))
    if b<=a:raise ValueError('Durée de réplique incorrecte.')
    if w and (w[0].a<a-.03 or w[-1].b>b+.03):
        raise ValueError('Les temps de mots doivent être absolus dans la scène.')
    # Seules les pauses explicites, recoupées plus tard avec les mots, peuvent accueillir un son.
    pause=merge([pair(z) for z in optional_list(raw.get('pauses'))])
    if any(u<a-.04 or v>b+.04 for u,v in pause):
        raise ValueError('Les temps de pauses doivent être absolus dans la scène.')
    marks=[]
    for mark in optional_list(raw.get('marks')):
        if not isinstance(mark,(tuple,list)) or len(mark)!=2:
            raise ValueError('Format de repère de lettre incorrect.')
        t=sec(mark[1])
        if a<=t<=b:marks.append(t)
    external=[]
    for ix in optional_list(protect.get(index,protect.get(str(index),[]))):
        if not isinstance(ix,int) or isinstance(ix,bool) or not 1<=ix<=len(w):
            raise ValueError('Mot protégé hors réplique. Le premier mot porte le numéro 1.')
        u=w[ix-1];external.append((u.a-.12,u.b+.12))
    origin=sec(raw.get('dry_start',a))
    track_length=sec(raw['dry_duration']) if raw.get('dry_duration') is not None else None
    marked=[]
    accent=obj(raw.get('accent'))
    if 'debut' in accent and 'fin' in accent:
        lo,hi=pair((accent['debut'],accent['fin']))
        marked.append((origin+lo-.12,origin+hi+.16))
    breath=obj(raw.get('souffle'))
    for x in optional_list(breath.get('interventions')):
        lo,hi=pair((x['debut_s'],x['fin_s']))
        marked.append((origin+lo-.075,origin+hi+.075))
    for x in optional_list(raw.get('edits')):
        amount=x.get('ajout',0.)
        if not isinstance(amount,(float,int)) or not math.isfinite(amount):
            raise ValueError('Modification de durée invalide.')
        if amount>=.08:
            start=origin+sec(x['debut'])
            marked.append((start-.13,start+amount+.13))
    # Un long blanc est une rupture de tour, y compris quand les mots sont mal alignés.
    for u,v in pause:
        if v-u>MERGE+1e-8:marked.append((u-.10,v+.10))
    return Line(index,actor,a,b,w,weak,pause,sorted(marks),merge(marked+external),
                (origin,track_length,merge(marked)))
def scene(data,protect):
    if isinstance(data,(str,Path)):
        data=json.loads(Path(data).read_text('utf-8-sig'))
    if not isinstance(data,Mapping) or not isinstance(data.get('lines'),(tuple,list)):
        raise ValueError('Un objet timeline.json ou son chemin est requis.')
    sr=data.get('sr',48000)
    if not isinstance(sr,int) or not 8000<=sr<=384000:raise ValueError("Fréquence d'échantillonnage hors limites.")
    mapping={str(k):v for k,v in protect.items()}
    if len(mapping)!=len(protect):raise ValueError('La protection d’une ligne est ambiguë.')
    lines=sorted([_adapt(obj(line),j,mapping) for j,line in enumerate(data['lines'],1)],key=lambda e:e.a)
    duration=sec(data.get('duration',max((l.b for l in lines),default=0.)))
    if any(l.b>duration+.03 for l in lines):raise ValueError('Réplique après la fin de la scène.')
    if len({str(l.id) for l in lines})!=len(lines):raise ValueError('Identifiants de ligne ambigus.')
    if len({str(l.actor) for l in lines})!=len({l.actor for l in lines}):raise ValueError('Identifiants de rôles ambigus.')
    if any(key not in {str(l.id) for l in lines} for key in map(str,protect)):
        raise ValueError('La protection désigne une ligne inconnue.')
    return lines,sr,duration
def timing_key(lines,sr,duration):
    """Empreinte des données de placement du montage, hors chemins et protections externes."""
    data=[sr,duration,[(l.id,l.actor,l.a,l.b,[(u.a,u.b,u.syll,u.flag) for u in l.words],
                        l.weak,l.measured,l.marks,l.source_timing) for l in lines]]
    return hashlib.sha256(json.dumps(data,separators=(',',':')).encode('utf8')).hexdigest()
def utterances(line):
    # Le bord d'une réplique écrite reste prioritaire sur les regroupements automatiques.
    w=line.words
    first=0
    for i in range(1,len(w)):
        if w[i].a-w[i-1].b>MERGE+1e-8 or any(b-a>MERGE+1e-8 and w[i-1].a<(a+b)*.5<=w[i].a for a,b in line.measured):
            yield first,w[first:i]
            first=i
    if w:yield first,w[first:]
def listener_id(lines,ix,listener,voice):
    l=lines[ix]
    def known(key):
        key=label(key)
        return next((item.actor for item in lines if str(item.actor)==str(key)),key)
    if isinstance(listener,Mapping):
        who=listener.get(l.id,listener.get(str(l.id)))
        if who is None:return None,'sans_affectation'
        return known(who),'explicit'
    if listener is not None:return known(listener),'explicit'
    cast={e.actor for e in lines}-{l.actor}
    if not cast:return None,'sans_partenaire'
    if len(cast)==1:return next(iter(cast)),'duo'
    if voice:return None,'plusieurs_partenaires'
    if ix>0 and ix+1<len(lines) and lines[ix-1].actor==lines[ix+1].actor!=l.actor:
        return lines[ix-1].actor,'alternance_possible'
    return None,'role_a_definir'
