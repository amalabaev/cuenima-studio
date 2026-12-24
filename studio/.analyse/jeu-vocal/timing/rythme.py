"""Estimation locale du délai entre deux répliques en français.

Le temps zéro est la fin audible de la première voix. Un délai négatif
signifie que la suivante débute avant cette fin. La médiane est une base
de montage et ne cherche pas à prédire un silence comique intentionnel.
"""
from pathlib import Path
from functools import lru_cache
import math,json,unicodedata,re
DEFAULT_MODEL=Path(__file__).resolve().parent/'models'/'rythme-fr.json'
def clean(s):
    n=unicodedata.normalize('NFD',str(s).lower().replace('œ','oe').replace('æ','ae'))
    return ''.join(c for c in n if not 0x300<=ord(c)<=0x36f)
def tokens(s):return re.findall(r"[a-z0-9]+",clean(s))
def bounded(x,lo,hi):return min(hi,max(lo,x))
def seconds(x):
    if not isinstance(x,(float,int)) or isinstance(x,bool) or not math.isfinite(x) or x<=0:
        raise ValueError('Durée attendue en secondes, positive et finie.')
    return bounded(float(x),.12,8.)
def lex_features(previous_text,next_text,previous_seconds,next_seconds,rules,history=None):
    a=tokens(previous_text);b=tokens(next_text)
    if not a or not b:raise ValueError('Deux répliques de parole sont nécessaires.')
    def frame(t,d):
        n=len(t);chars=sum(len(w) for w in t)
        beats=sum(len(re.findall('[aeiouy]+',w)) for w in t)
        d=bounded(.123+.122*max(1,beats)+.038*n,.16,8.) if d is None else seconds(d)
        x=[math.log1p(n),math.log1p(chars),math.log1p(beats),1./n,
           float(n==1),float(n<=3),float(n>9),math.log(d),math.exp(-d/.35),
           math.log((n+.75)/(d+.17)),math.log((beats+.5)/(d+.1)),
           min(1.,d/3.),float(d<=.4),float(d<=.7),float(d<=1.2),
           min(1.,max(.65-d,0.)*2.),min(1.,max(.28-d,0.)*6.)]
        return d,x
    da,va=frame(a,seconds(previous_seconds))
    db,vb=frame(b,next_seconds)
    longer=set(t for t in a if len(t)>=3)&set(t for t in b if len(t)>=3)
    x=va+vb+[
        min(da,db,.65),max(-2.,min(2.,math.log(db/da))),
        float(a[-1]==b[0]),float(a[:1]==b[:1]),float(a==b),float(bool(longer)),
        min(len(longer),4)/4.,float(b[0] in a[-4:]),
        float(len(b)<=3 and len(a)<=3),float(len(a)>6 and len(b)<=2),
        float(bool(re.search(r"[a-z]-\s*$",clean(previous_text)))),
    ]
    for loc,words in rules:
        if loc=='a0':flag=a[0] in words
        elif loc=='az':flag=a[-1] in words
        elif loc=='b0':flag=b[0] in words
        elif loc=='a4':flag=any(w in words for w in a[:4])
        elif loc=='b4':flag=any(w in words for w in b[:4])
        else:raise ValueError('Règle lexicale inconnue')
        x.append(1. if flag else 0.)
    h=[]
    for item in history or ():
        if not isinstance(item,(int,float)) or not math.isfinite(item):
            raise ValueError('Historique attendu en secondes.')
        h.append(bounded(item,-.65,1.6))
    h=h[-6:]
    x.extend([h[-1]-.18 if h else 0.,math.fsum(v-.18 for v in h)/(len(h)+1),
              math.fsum(float(v<0)-.35 for v in h)/(len(h)+1),
              math.fsum(float(v>.6)-.2 for v in h)/(len(h)+1),
              math.fsum(abs(v-.18)-.4 for v in h)/(len(h)+1)])
    return x
def edge_features(text,total,duration,first):
    """Durée du mot demandé, tirets et apostrophes internes inclus."""
    surface=re.findall(r"[a-z0-9]+(?:['’-][a-z0-9]+)*",clean(text))
    if not surface:raise ValueError('Aucun mot pour la mesure de bord.')
    word=surface[0 if first else -1]
    graphemes=re.sub('[^a-z0-9]','',word);chars=len(graphemes)
    syllables=max(1,len(re.findall('[aeiouy]+',graphemes)))
    n=len(surface)
    if not isinstance(duration,(int,float)) or not math.isfinite(duration) or duration<=0:
        raise ValueError('La durée du mot doit être en secondes et positive.')
    d=bounded(duration,.04,min(total,1.4))
    share=d/total
    l=math.log(d)
    soft=(.15+.18*syllables)
    # Valeurs bornées pour les durées extrêmes et les alignements de bord imparfaits.
    return [l,math.sqrt(d),math.log(d/soft),math.log(d/(.13+.045*chars)),
            math.log1p(chars),math.log1p(syllables),
            share,min(2.5,share*n),float(n>1)*l,float(n>1)*math.log(d/soft),
            float(n>1)*bounded(l-math.log(total/n),-2.,2.),
            float(d<.115),float(d>.435),min(.7,d)]
def _quantile(edges,cdf,p):
    if not math.isfinite(p) or p<0 or p>1:raise ValueError('Quantile invalide')
    for i in range(1,len(edges)):
        if cdf[i]>=p:
            d=cdf[i]-cdf[i-1]
            return edges[i-1]+(edges[i]-edges[i-1])*((p-cdf[i-1])/d if d>0 else 0.)
    return edges[-1]
def _distribution(x,m):
    z=[1.]+[bounded((v-mu)*inv,-4.0,4.0) for v,mu,inv in zip(x,m['mean'],m['inv'])]
    assert len(z)==len(m['weights'][0])
    cdf=[0.]
    for row in m['weights']:
        val=math.fsum(w*v for w,v in zip(row,z))
        if m['link']=='logit':val=1./(1.+math.exp(-bounded(val,-25,25)))
        cdf.append(bounded(val,cdf[-1],1.))
    cdf.append(1.)
    return m['edges'],cdf
class Model:
    def __init__(self,path=DEFAULT_MODEL):
        self.data=json.loads(Path(path).read_text(encoding='utf8'))
        if self.data['format']!='rythme-fr-v1':raise ValueError('Version de modèle incompatible.')
        self.rules=[(k,set(v)) for k,v in self.data['rules']]
    def distribution(self,previous_text,next_text,previous_seconds,next_seconds=None,*,same_speaker=False,history=None,tail_seconds=None,head_seconds=None):
        """history reçoit au plus les six dernières transitions entre personnages distincts."""
        x=lex_features(previous_text,next_text,previous_seconds,next_seconds,self.rules,history)
        k='continuation' if same_speaker else 'response'
        m=self.data[k]
        if tail_seconds is not None and k+'_tail' in self.data:
            x.extend(edge_features(previous_text,seconds(previous_seconds),tail_seconds,False))
            m=self.data[k+'_tail']
            if head_seconds is not None and next_seconds is not None and k+'_edges' in self.data:
                x.extend(edge_features(next_text,seconds(next_seconds),head_seconds,True))
                m=self.data[k+'_edges']
        return _distribution(x,m)
    def predict(self,previous_text,next_text,previous_seconds,next_seconds=None,*,same_speaker=False,history=None,tail_seconds=None,head_seconds=None):
        edges,cdf=self.distribution(previous_text,next_text,previous_seconds,next_seconds,same_speaker=same_speaker,history=history,tail_seconds=tail_seconds,head_seconds=head_seconds)
        q=lambda p:round(_quantile(edges,cdf,p),6)
        return {'gap_s':q(.5),'p_overlap':round(cdf[edges.index(0.)],6) if 0. in edges else 0.,
                'q25_s':q(.25),'q75_s':q(.75),'q10_s':q(.10),'q90_s':q(.90)}
    def quantile(self,previous_text,next_text,previous_seconds,next_seconds=None,*,p=.5,same_speaker=False,history=None,tail_seconds=None,head_seconds=None):
        edges,cdf=self.distribution(previous_text,next_text,previous_seconds,next_seconds,same_speaker=same_speaker,history=history,tail_seconds=tail_seconds,head_seconds=head_seconds)
        return round(_quantile(edges,cdf,p),6)
@lru_cache(maxsize=1)
def _default():return Model()
def predict(previous_text,next_text,previous_seconds,next_seconds=None,*,same_speaker=False,history=None,tail_seconds=None,head_seconds=None):
    return _default().predict(previous_text,next_text,previous_seconds,next_seconds,same_speaker=same_speaker,history=history,tail_seconds=tail_seconds,head_seconds=head_seconds)
def quantile(previous_text,next_text,previous_seconds,next_seconds=None,*,p=.5,same_speaker=False,history=None,tail_seconds=None,head_seconds=None):
    return _default().quantile(previous_text,next_text,previous_seconds,next_seconds,p=p,same_speaker=same_speaker,history=history,tail_seconds=tail_seconds,head_seconds=head_seconds)
