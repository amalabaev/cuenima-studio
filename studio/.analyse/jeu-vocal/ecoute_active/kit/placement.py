"""Propositions de mise en scène. Aucun fichier source ou enregistrement n'est modifié."""
from __future__ import annotations
from pathlib import Path
from functools import lru_cache
from collections import Counter
from collections.abc import Mapping
import bisect,json,math
from .chronologie import MERGE,MIN_CUE,MAX_CUE,MIN_SPAN,eligibility,subtract,grid,merge
from .indices import Track,peak_time,NAMES
from .possibilite import per_second,REG_NAMES
from .alignement import scene,timing_key,listener_id,utterances,sec,pair,optional_list,obj
D=Path(__file__).resolve().parent
MODES=('geste','prudent','leger')
EDGE=.025
PAD_LETTER=.025
@lru_cache(maxsize=1)
def parameters():
    read=lambda p:json.loads((D/p).read_text('utf8'))
    loc=read('poids.json');rates=read('frequence.json');rule=read('decision.json')['rule']
    if (loc['format']!='ecoute-fr-1' or loc['revision']!=rates['revision'] or
        loc['model']['features']!=list(NAMES[:len(loc['model']['beta'])]) or
        rates['model']['features']!=list(REG_NAMES[:len(rates['model']['beta'])])):
        raise RuntimeError('Incompatibilité entre code et paramètres.')
    s=loc['model'] if rule['placement']=='model' else {'kind':rule['placement']}
    return s,rates[rule['rate']],loc['cue_s']
def step_nearest(t,sr):return int(math.floor(t*sr+.5))
def bounds(a,b,sr):return (int(math.ceil(a*sr-1e-8)),int(math.floor(b*sr+1e-8)))
def frame(t,fps):return 1+int(math.floor(t*fps+.5))
def rtime(t):return round(t,8)
class Window:
    def __init__(self,words,allowed):
        model,rate,_=parameters()
        self.elapsed=sum(b-a for a,b in allowed)
        self.track=Track(words)
        self.t,self.dt=grid(allowed)
        z=[self.track.score(t,model) for t in self.t]
        self.peak,self.level,self.mass=peak_time(self.t,self.dt,z)
        self.a=[t-.5*w for t,w in zip(self.t,self.dt)]
        self.b=[t+.5*w for t,w in zip(self.t,self.dt)]
        self.prefix=[0.]
        for d,w in zip(self.level,self.dt):self.prefix.append(self.prefix[-1]+d*w)
        self.rate=per_second(self.track,self.elapsed,rate)
    def integral(self,t):
        i=bisect.bisect_right(self.b,t)
        if i>=len(self.a):return self.prefix[-1]
        return self.prefix[i]+self.level[i]*max(0.,t-self.a[i])
    def volume(self,t):return max(0.,self.integral(t+.2)-self.integral(t-.2))
    def optimum(self,i,j,sr):
        # L'intégrale sur ±200 ms change de pente quand un bord de fenêtre croise une cellule.
        clamp=lambda v:max(i,min(j,v))
        midpoint=(i+j)//2
        options={i,j,midpoint,clamp(step_nearest(self.peak,sr))}
        for x in self.a+self.b:
            for t in (x-.2,x+.2):
                if i<=t*sr<=j:
                    p,q=bounds(t,t,sr)
                    options.update((clamp(p),clamp(q)))
        return max(sorted(options),key=lambda v:(round(self.volume(v/sr),9),-abs(v-midpoint)))
def keep_out(lines,j,partner,duration,forbidden):
    line=lines[j]
    blocks=[]
    for i,other in enumerate(lines):
        if i==j:continue
        if other.actor==partner:
            blocks.append((other.a-.55-duration,other.b+.55))
        else:
            blocks.append((other.a-max(.35,duration+.10),other.b+.10))
    blocks.extend((a-duration,b) for a,b in line.protected+forbidden)
    return [(a-.002,b+.002) for a,b in blocks]
def quiet_zones(line,words,offset):
    for k,(u,v) in enumerate(zip(words,words[1:])):
        if v.a-u.b<.10 or v.a-u.b>MERGE+1e-8:continue
        for p,q in line.measured:
            if q-p>MERGE+1e-8:continue
            a=max(p,u.b);b=min(q,v.a)
            if b-a<.10-1e-8:continue
            cuts=[(m-PAD_LETTER,m+PAD_LETTER) for m in line.marks if a-.01<=m<=b+.01]
            for x,y in subtract((a,b),cuts,.09):
                # Jamais de dépassement pour un mot porteur, un mot final ou un repère CTC intérieur.
                weak=line.weak[offset+k+1] and k+2<len(words) and y>=b-1e-8
                yield x,y,k,v,weak
def payload(line,offset,words,partner,source,sr,fps,window,index,end,zone,mode,kind):
    t=index/sr;d=(end-index)/sr
    vol=window.volume(t)
    previous=sum(u.b<=t+1e-8 for u in words)
    at=next((offset+k+1 for k,u in enumerate(words) if u.a<=t<u.b),None)
    return dict(line=line.id,speaker=line.actor,listener=partner,assignment=source,
        action=kind,mode=mode,start_s=rtime(t),duration_s=rtime(d),end_s=rtime(end/sr),
        start_sample=index,end_sample_exclusive=end,frame_1=frame(t,fps),
        end_frame_exclusive=max(frame(t,fps)+1,frame(end/sr,fps)) if d>0 else None,
        onset_range_s=[rtime(zone[0]/sr),rtime(zone[1]/sr)],
        after_word_1=offset+previous if previous else None,during_word_1=at,
        relative_density_400ms=round(vol/.4,6),ranking_score=round(vol*window.rate,8),
        original_peak_s=rtime(window.peak),shift_from_peak_ms=round((t-window.peak)*1000,2))
def gesture(line,offset,words,partner,source,sr,fps,window,allowed):
    t=window.peak
    region=next((x for x in allowed if x[0]<=t<=x[1]),None)
    if region is None:return None
    lo,hi=bounds(max(region[0],t-.2),min(region[1],t+.2),sr)
    if lo>hi:return None
    index=max(lo,min(hi,step_nearest(t,sr)))
    return payload(line,offset,words,partner,source,sr,fps,window,index,index,(lo,hi),'geste','repere_visuel')
def vocal(line,offset,words,partner,source,sr,fps,window,allowed,mode,clip_s):
    target=parameters()[2]
    if clip_s is None:
        # Cibles de durée pour une prise encore à chercher, sans inventer d'étirement temporel.
        durations=[target,.29,.25,.20]
    else:durations=[clip_s]
    proposals=[]
    for x,y,k,next_word,weak in quiet_zones(line,words,offset):
        for raw in durations:
            n=int(math.ceil(raw*sr-1e-8))
            d=n/sr
            spill=0.
            if mode=='leger' and weak:
                spill=min(.080,.25*d,max(0.,next_word.b-.03-y))
            limits=[y-EDGE]
            if spill:limits.append(y+spill)
            for limit in limits:
                for a,b in allowed:
                    first=max(a,x+EDGE)
                    last=min(b,limit-d)
                    i,j=bounds(first,last,sr)
                    if j<i:continue
                    index=window.optimum(i,j,sr);end=index+n
                    obj=payload(line,offset,words,partner,source,sr,fps,window,index,end,(i,j),mode,'mm_a_ecouter')
                    tail=max(0.,end/sr-y)
                    obj.update(next_word_1=offset+k+2,quiet_range_s=[rtime(x),rtime(y)],
                        before_ms=round((index/sr-x)*1000,3),after_ms=round((y-end/sr)*1000,3),
                        spill_ms=round(1000*tail,3),word_overlap_ms=round(max(0.,end/sr-next_word.a)*1000,3),
                        clip_basis='duree_fournie' if clip_s is not None else 'duree_a_chercher',
                        reserved_end_ms=25 if limit<y else 0,
                        quiet_basis='pause_et_mots',energy_checked=False)
                    proposals.append(obj)
    if not proposals:return None
    # Privilégier systématiquement le silence complet quand plusieurs placements sont disponibles.
    safe=[o for o in proposals if o['reserved_end_ms']==25]
    preferred=safe or proposals
    best=max(o['ranking_score'] for o in preferred)
    near=[o for o in preferred if o['ranking_score']>=.85*best]
    return max(near,key=lambda o:(o['spill_ms']==0,o['duration_s'],o['ranking_score'],-o['spill_ms']))
def proposer(timeline,*,listener=None,clip_s=None,fps=24.,mode='geste',limit=None,
             cooldown_s=30.,protected=None,protected_words=None):
    """Retourner des suggestions JSON sans modifier ni lire le son.

    timeline est un dictionnaire ou un chemin vers timeline.json. Tous les temps
    de la scène sont absolus, sauf les interventions locales du studio.
    listener est un rôle ou un dictionnaire {identifiant_de_ligne: rôle}.
    protected contient les intervalles absolus à protéger. protected_words
    est un dictionnaire {identifiant_de_ligne: [numéros de mots à partir de 1]}.
    En mode geste, le repère indique un seul instant, sans durée d'animation imposée.
    En mode prudent, la durée doit tenir entre deux mots, dans une pause mesurée.
    En mode leger, dépassement limité uniquement avant certains mots faibles.
    """
    if mode not in MODES:raise ValueError('Modes admis = geste, prudent, leger.')
    fps=sec(fps,False)
    if fps>240:raise ValueError('Cadence maximale de 240 images par seconde.')
    cooldown_s=sec(cooldown_s)
    if limit is not None and (not isinstance(limit,int) or isinstance(limit,bool) or limit<0):
        raise ValueError('La limite doit être un entier positif ou nul.')
    if clip_s is not None:
        if mode=='geste':raise ValueError('La durée vocale nécessite le mode prudent ou leger.')
        if not MIN_CUE<=sec(clip_s)<=MAX_CUE:raise ValueError('Durée vocale attendue entre 0,10 et 0,60 s.')
    lines,sr,total=scene(timeline,obj(protected_words))
    if isinstance(listener,Mapping):
        lookup={str(k):v for k,v in listener.items()}
        if len(lookup)!=len(listener) or set(lookup)-{str(l.id) for l in lines}:
            raise ValueError('La distribution mentionne une ligne inconnue ou ambiguë.')
        listener=lookup
    forbidden=merge([pair(q) for q in optional_list(protected)])
    if any(b>total+.001 for a,b in forbidden):raise ValueError('Protection après la fin de la scène.')
    vocal_mode=mode!='geste'
    duration=0. if not vocal_mode else math.ceil((clip_s or parameters()[2])*sr-1e-8)/sr
    skipped=Counter();candidates=[]
    for j,line in enumerate(lines):
        role,source=listener_id(lines,j,listener,vocal_mode)
        if role==line.actor:
            skipped['meme_personnage']+=1;continue
        if role is None and (vocal_mode or source in ('sans_affectation','sans_partenaire')):
            skipped[source]+=1;continue
        if not line.words:
            skipped['sans_mots']+=1;continue
        if vocal_mode and not line.measured:
            skipped['sans_pause_mesuree']+=1;continue
        blocks=keep_out(lines,j,role,duration,forbidden)
        eligible=False;free=False;choices=[]
        for position,part in utterances(line):
            region=eligibility(part)
            if region is None:continue
            region=max(region[0],line.a+.65),min(region[1],line.b-.75)
            eligible=True
            windows=subtract(region,blocks)
            if sum(b-a for a,b in windows)<MIN_SPAN-1e-8:continue
            free=True
            window=Window(part,windows)
            args=(line,position,part,role,source,sr,fps,window,windows)
            suggestion=vocal(*args,mode,clip_s) if vocal_mode else gesture(*args)
            if suggestion is not None:choices.append(suggestion)
        if choices:
            candidates.append(max(choices,key=lambda o:(o.get('spill_ms',0)==0,o['ranking_score'])))
        elif not eligible:skipped['tour_trop_court']+=1
        elif not free:skipped['intervalle_protege']+=1
        else:skipped['aucune_fenetre_compatible']+=1
    cap=max(1,int(math.floor(total/60.+.5))) if limit is None else limit
    selected=[]
    for candidate in sorted(candidates,key=lambda o:(o.get('spill_ms',0)>0,-o['ranking_score'],o['start_sample'])):
        if len(selected)>=cap:break
        if any(abs(candidate['start_sample']-u['start_sample'])/sr<cooldown_s for u in selected):continue
        selected.append(candidate)
    selected.sort(key=lambda s:s['start_sample'])
    return dict(format='ecoute-active-fr-1',mode=mode,sr=sr,fps=fps,lines=len(lines),timing_sha256=timing_key(lines,sr,total),
        selected=selected,candidates=candidates,skipped=dict(skipped),automatic_audio=False,
        ranking_basis='indice_relatif_sans_probabilite_individuelle')
def proposer_mots(words,*,pauses=None,speaker='A',listener='B',sr=48000,**kwargs):
    """Une seule réplique, temps déjà exprimés sur l'axe de la scène."""
    line=dict(i=1,p=speaker,words=words,pauses=pauses or [])
    return proposer(dict(lines=[line],sr=sr),listener=listener,**kwargs)
