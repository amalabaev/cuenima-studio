"""Intensité relative entre plusieurs tours de parole déjà connus."""
import math
from .indices import clip
REG_NAMES=('constante','duree','duree_breve','proportion_admissible','debit',
           'pause_totale','pause_maximale','densite_pauses','mots_allonges','mots_brefs',
           'fin_complete','mots_grammaticaux','hesitations','marqueurs_fin')
REG_KINDS={'duree':5,'pauses':8,'debit':10,'mots':14}
def describe(track,seconds):
    w=track.words;n=len(w);duration=track.b-track.a
    silence=[j-i for i,j in track.pauses if j-i>=.15-1e-8]
    return [
        1.,clip(math.log1p(duration)/3.),clip((4.-duration)/2.5),clip(seconds/duration),clip((n/duration-1.)/5.),
        clip(5.*sum(silence)/duration),clip(max(silence,default=0)/.55),clip(2.*len(silence)/duration),
        clip(sum(track.sal)/n*3.),clip(sum(x.d<=.14 for x in w)/n*2.),
        float(w[-1].flag not in [1,2]),clip(1.8*sum(x.flag==2 for x in w)/n),
        clip(6.*sum(x.flag==1 for x in w)/n),clip(6.*sum(x.flag==3 for x in w)/n)]
def per_second(track,seconds,params):
    if params['kind']=='constant':return params['rate']
    vals=describe(track,seconds)
    return math.exp(math.fsum(x*y for x,y in zip(vals,params['beta'])))
