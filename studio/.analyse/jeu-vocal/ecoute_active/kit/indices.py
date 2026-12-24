"""Indices locaux observables dans une piste de mots déjà montée."""
from __future__ import annotations
from bisect import bisect_left,bisect_right
import math
from .chronologie import gaps,merge,STEP
NAMES=(
'pause','pause_vers_reprise','apres_coupure','reprise_passee',
'temps_ecoule','temps_restant','milieu',
'avant_coupure','attaque_coupure','pendant_coupure','depuis_coupure','reprise','decalage_reprise','pause_longue',
'mot_allonge_recent','mot_allonge_avant','mot_allonge_loin','fin_de_mot','mot_actuel_long','ralentissement','debit',
'liaison_recente','liaison_actuelle','hesitation','conclusion','hesitation_suivante')
FAMILIES={'pause':4,'position':7,'fenetre':14,'debit':21,'lexique':len(NAMES)}
def clip(x):return min(1.,max(0.,x))
def triangle(x,mu,r):return max(0.,1.-abs(x-mu)/r)
def default_gap(t,silences):
    return math.log(3.) if any(a<=t<=b and b-a>=.15-1e-8 for a,b in silences) else 0.
class Track:
    def __init__(self,words,silences=None):
        self.words=words
        self.a=words[0].a;self.b=max(w.b for w in words)
        self.ends=sorted((w.b,i) for i,w in enumerate(words))
        self.e=[x for x,i in self.ends]
        self.starts=[w.a for w in words]
        self.sal=[clip((w.d-.055-.068*w.syll)/.41) for w in words]
        self.pauses=merge(gaps(words,.08) if silences is None else silences)
        self.pause_starts=[a for a,b in self.pauses]
    def features(self,t):
        x=[0.]*len(NAMES)
        a=self.a;b=self.b
        x[4]=clip((t-a-.65)/2.2)
        x[5]=clip((b-t-.75)/2.2)
        x[6]=clip(1.-abs((t-a)/(b-a)-.5)*2.)
        j=bisect_left(self.pause_starts,t-1.42)
        while j<len(self.pauses) and self.pauses[j][0]<=t+.45:
            start,end=self.pauses[j]
            u=t-start;v=t-end
            if u>=0 and v<=0:
                x[0]=1.
                x[13]=max(x[13],clip((end-start-.12)/.35))
            x[1]=max(x[1],triangle(v,-.055,.21))
            x[2]=max(x[2],triangle(u,.13,.32))
            x[3]=max(x[3],triangle(v,.41,.37))
            x[7]=max(x[7],triangle(u,-.17,.22))
            x[8]=max(x[8],triangle(u,.02,.14))
            x[9]=max(x[9],triangle(u,.25,.2))
            x[10]=max(x[10],triangle(u,.48,.24))
            x[11]=max(x[11],triangle(v,.135,.17))
            x[12]=max(x[12],triangle(v,-.32,.21))
            j+=1
        k=bisect_left(self.e,t-.89)
        while k<len(self.e) and self.e[k]<=t+.44:
            end,i=self.ends[k]
            d=t-end
            sal=self.sal[i]
            x[14]=max(x[14],sal*triangle(d,.12,.32))
            x[15]=max(x[15],sal*triangle(d,-.19,.25))
            x[16]=max(x[16],sal*triangle(d,.54,.35))
            x[17]=max(x[17],triangle(d,.015,.085))
            flag=self.words[i].flag
            if flag==2:x[21]=max(x[21],triangle(d,.125,.35))
            if flag==1:x[23]=max(x[23],triangle(d,.15,.35))
            if flag==3:x[24]=max(x[24],triangle(d,.15,.38))
            k+=1
        ix=max(0,bisect_right(self.starts,t)-1)
        w=self.words[ix]
        if t<=w.b:
            x[18]=self.sal[ix]
            x[22]=float(w.flag==2)
        if ix+1<len(self.words):
            nx=self.words[ix+1]
            if nx.flag==1:x[25]=triangle(nx.a-t,.04,.32)
        fast=bisect_right(self.starts,t)-bisect_left(self.starts,t-.6)
        before=bisect_left(self.starts,t-.6)-bisect_left(self.starts,t-1.2)
        x[19]=clip((before-fast)/3.)
        x[20]=clip(fast/5.)
        return x
    def score(self,t,model):
        if model['kind']=='uniform':return 0.
        if model['kind']=='gap':return default_gap(t,self.pauses)
        values=self.features(t)
        return math.fsum(x*y for x,y in zip(values,model['beta']))
def peak_time(times,widths,log_score,radius=.20):
    """Centre d'une fenêtre de forte masse. Le lissage évite les pics au bord d'un mot."""
    if not times or len(times)!=len(widths) or len(times)!=len(log_score):
        raise ValueError('Une grille non vide et deux vecteurs de même longueur sont requis.')
    z=max(log_score)
    raw=[math.exp(x-z) for x in log_score]
    centers=[(a-.5*d,a+.5*d) for a,d in zip(times,widths)]
    scale=(sum(widths)/sum(x*w for x,w in zip(raw,widths)))
    density=[x*scale for x in raw]
    i0=0;mid=(times[0]+times[-1])*.5
    values=[]
    for i,t in enumerate(times):
        a=t-radius;b=t+radius
        while i0<len(times) and centers[i0][1]<=a:i0+=1
        k=i0;total=0.
        while k<len(times) and centers[k][0]<b:
            total+=max(.0,min(b,centers[k][1])-max(a,centers[k][0]))*density[k]
            k+=1
        values.append(total)
    index=max(range(len(times)),key=lambda j:(round(values[j],9),round(density[j],7),-abs(times[j]-mid)))
    return times[index],density,values
