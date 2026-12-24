"""Intervalles de parole et de continuité. Toutes les unités sont des secondes."""
from __future__ import annotations
from dataclasses import dataclass
import math,re,unicodedata
STEP=.040
MERGE=.55
LO=.65
TAIL=.75
MIN_SPAN=.16
MIN_SLICE=.08
LONG_GAP=.15
MIN_CUE=.10
MAX_CUE=.60
def positive(x,zero=True):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) and (x>=0 if zero else x>0)
def norm(x):
    s=unicodedata.normalize('NFD',x.lower().strip().replace('œ','oe'))
    return ''.join(c for c in s if 'a'<=c<='z' or '0'<=c<='9')
FILLER=set('euh heu enfin ben bah bon donc alors ducoup pff genre disons comment'.split())
LINKS=set('de la le les un une des mais et que ou du a l pour au en sur ce dans elle il je tu par qui vous ils on qu si ca est avec comme se plus pas mon ma me ne j c y les aux cette sa'.split())
ENDERS=set('voila quoi hein oui ouais bref exactement accord ok bien aussi tout'.split())
@dataclass(frozen=True,slots=True)
class Word:
    a:float
    b:float
    syll:int
    flag:int
    cue:str
    @property
    def d(self):return self.b-self.a
def word(text,a,b):
    """Un mot est converti immédiatement en temps, longueur indicative et catégorie."""
    t=norm(text)
    if re.fullmatch(r'(?:m{2,}|m+h+[hm]*|h+m+h*|hu+m+)',t):cue='mm'
    elif t in ('oui','ouais','ouai'):cue='oui' if t=='oui' else 'ouais'
    elif t in ('ok','okay','daccord'):cue='accord'
    else:cue=''
    p=re.sub('qu|gu(?=[ei])','k',t)
    if len(p)>3:p=re.sub('es?$','',p)
    syll=max(1,min(6,len(re.findall('[aeiouy]+',p))))
    flag=1 if t in FILLER else 2 if t in LINKS else 3 if t in ENDERS else 0
    return Word(float(a),float(b),syll,flag,cue)
def eligibility(words):
    if len(words)<4:return None
    lo=max(words[0].a+LO,words[1].a+.08)
    hi=min(max(w.b for w in words)-TAIL,words[-1].a-.08)
    if hi-lo<MIN_SPAN-1e-8:return None
    return lo,hi
def merge(intervals):
    out=[]
    for a,b in sorted(intervals):
        if b<=a:continue
        if out and a<=out[-1][1]+1e-8:
            out[-1]=(out[-1][0],max(out[-1][1],b))
        else:out.append((a,b))
    return out
def subtract(region,blocks,minimum=MIN_SLICE):
    a,b=region
    pos=a;out=[]
    for p,q in merge(blocks):
        if q<=pos:continue
        if p>=b:break
        if p-pos>=minimum-1e-8 and p>pos:out.append((pos,p))
        pos=max(pos,q)
    if b-pos>=minimum-1e-8 and b>pos:out.append((pos,b))
    return out
def grid(intervals,step=STEP):
    z=[];w=[]
    for a,b in intervals:
        n=max(1,math.ceil((b-a)/step-1e-8))
        dt=(b-a)/n
        z.extend(a+(i+.5)*dt for i in range(n))
        w.extend([dt]*n)
    return z,w
def gaps(words,minimum=LONG_GAP):
    return [(u.b,v.a) for u,v in zip(words,words[1:]) if v.a-u.b>=minimum-1e-8]
def inside(t,intervals):
    return any(a-1e-8<=t<=b+1e-8 for a,b in intervals)
