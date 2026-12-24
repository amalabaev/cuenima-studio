"""Vérification du texte et calage temporel du français. CTC sur le signal, sans service en ligne."""
from garde import ROOT as X,checkpoint,env
env()
from regie import read, save, safe, plain
from pathlib import Path
import os,sys,math,re,time,json,hashlib,itertools
import numpy as np, soundfile as sf
from scipy import signal
from atelier2.moteurs import model_root
ASR=model_root()/'.analyse/film70/calage'
from functools import lru_cache
@lru_cache(maxsize=1)
def vocabulaire():
    # L’écoute rapide et le montage des WAV se passent de l'alignement CTC.
    vocab=read(ASR/'vocab.json')
    return vocab,{k:t for t,k in vocab.items()}
def audio(f,rate=48000):
    y,s=sf.read(f,dtype='float32',always_2d=True)
    a=y.mean(1);g=math.gcd(s,rate)
    return signal.resample_poly(a,rate//g,s//g).astype('float32') if s!=rate else a
def intervals(mask):
    u=np.diff(np.pad(np.array(mask,dtype=np.int8),1));return list(zip(np.where(u>0)[0].tolist(),np.where(u<0)[0].tolist()))
def bounds(y,sr):
    # Fenêtre de 5 ms ; garder le /s/ initial et les consonnes finales.
    n=round(.005*sr)
    w=np.pad(y,(0,(-len(y))%n))
    e=np.sqrt(np.mean(w.reshape(-1,n)**2,axis=1))
    cut=max(float(np.quantile(e,.975))*.026,.00008)
    runs=[(u,v) for u,v in intervals(e>=cut) if v-u>=2]
    if not runs:return 0.,len(y)/sr,[],float(cut)
    start=runs[0][0]*.005
    end=min(len(y)/sr,runs[-1][1]*.005)
    pauses=[[round(b*.005,3),round(c*.005,3)] for (_,b),(c,_) in zip(runs,runs[1:]) if c-b>=34]
    return start,end,pauses,round(cut,6)
def core(s):
    return re.sub('[^a-z0-9]+','',plain(s).replace('œ','oe'))
def cer(a,b):
    p=core(a);q=core(b)
    if not p:return float(bool(q))
    d=list(range(len(q)+1))
    for j,x in enumerate(p,1):
        t=[j]
        for k,y in enumerate(q,1):t.append(min(d[k]+1,t[-1]+1,d[k-1]+int(x!=y)))
        d=t
    return round(d[-1]/len(p),4)
def recognized(logits, symbols=None):
    SYM=vocabulaire()[1] if symbols is None else symbols
    return ''.join(SYM[t] for t,_ in itertools.groupby(logits.argmax(-1)) if t>=4).replace('|',' ').strip()
def viterbi(ctc,s,vocab=None):
    VOC=vocabulaire()[0] if vocab is None else vocab
    # Alignement monotone de chaque lettre de la réplique connue. Garder les
    # séparateurs apostrophes, espaces et traits d'union de la transcription.
    s=s.lower().replace('’',"'").replace(' ','|')
    text=re.sub(r'\|+','|',''.join(t for t in s if t in VOC)).strip('|')
    z=np.zeros(len(text)*2+1,dtype=np.int64);z[1::2]=[VOC[t] for t in text]
    frames=len(ctc);n=len(z)
    if not text or len(text)>frames:return [],None
    prev=np.full(n,-1e8,dtype=np.float32);prev[0]=0
    jump=np.full(n,-1e8,dtype=np.float32);jump[2:][(z[2:]!=0)&(z[2:]!=z[:-2])]=0
    pred=np.zeros((frames,n),dtype=np.int8)
    buf=np.full((3,n),-1e8,dtype=np.float32)
    for t in range(frames):
        buf[0,:]=prev;buf[1,1:]=prev[:-1];buf[2,2:]=prev[:-2]+jump[2:]
        pred[t]=buf.argmax(0)
        prev=buf.max(0)+ctc[t,z]
    j=n-2+int(prev[n-1]>prev[n-2])
    score=float(prev[j]/max(len(text),1))
    if score<-1e6:return [],None
    path=np.zeros(frames,dtype=np.int32)
    for t in range(frames-1,-1,-1):
        path[t]=j;j-=pred[t,j]
    marks=[]
    for i,c in enumerate(text):
        ids=np.where(path==2*i+1)[0]
        if not len(ids):return [],None
        best=ids[ctc[ids,VOC[c]].argmax()]
        marks.append([c,round(float(best)*.020+.0125,4)])
    return marks,round(score,3)
def words(marks,s,e):
    seq=[];cur=[]
    for k,t in marks+[['|',0]]:
        if k=='|':
            if cur:seq.append([''.join(v[0] for v in cur),cur[0][1],cur[-1][1]]);cur=[]
        else:cur.append((k,t))
    res=[]
    for i,(txt,a,b) in enumerate(seq):
        aa=max(s,a-.05,(a+seq[i-1][2])/2) if i else s
        zz=min(e,b+.07,(b+seq[i+1][1])/2) if i<len(seq)-1 else e
        if zz>aa:res.append([txt,round(aa,4),round(zz,4)])
    return res

class CTC:
    def __init__(self,cpu=False):
        import torch
        if not cpu:
            from poids import reserve
            reserve(3100)
        torch.set_num_threads(2)
        self.dev='cpu' if cpu else 'cuda'
        from transformers import Wav2Vec2ForCTC
        self.net=Wav2Vec2ForCTC.from_pretrained(str(ASR),local_files_only=True,weights_only=True,
                                               low_cpu_mem_usage=True,attn_implementation='sdpa').eval().requires_grad_(False).to(self.dev)
        self.torch=torch
    def listen(self,y,text):
        torch=self.torch
        pad=.16
        x=np.pad(y,(int(pad*16000),)*2)
        x=(x-x.mean())/(x.std()+1e-7)
        with torch.inference_mode():
            logits=self.net(torch.from_numpy(x[None]).to(self.dev)).logits[0].log_softmax(-1).cpu().numpy()
        raw=recognized(logits)
        m,c=viterbi(logits,text)
        m=[[k,round(max(0,min(len(y)/16000,t-pad)),4)] for k,t in m]
        return dict(heard=raw,cer=cer(text,raw),marks=m,logp=c)
    def evaluate(self,f,text):
        y=audio(f,16000);n=len(y)/16000
        if n>30 or n<.075 or not np.isfinite(y).all():raise ValueError(str(f))
        s,e,pauses,threshold=bounds(y,16000)
        result=self.listen(y,text)
        return dict(text=text,d=round(n,4),start=round(s,4),end=round(e,4),pauses=pauses,threshold=threshold,
                    words=words(result['marks'],s,e),**result)
def metadata(folder):
    a={}
    for f in sorted(folder.glob('*.wav')):
        tag=f.with_suffix('.json')
        if not tag.exists():continue
        item=read(tag);text=item.get('original',item.get('text',item.get('texte','')))
        if not text:continue
        a[f.stem]=(f,text)
    return a
def signature(f,text):
    return hashlib.sha256(f.read_bytes()+text.encode()).hexdigest()
def check_lots(names,filter=None,cpu=False,limit=None,extra=None):
    pairs={name:metadata(X/'takes'/safe(name)) for name in names}
    if extra:pairs.update(extra)
    start=time.monotonic()
    model=None
    for name,rows in pairs.items():
        tgt=X/'qualite'/safe(name);tgt.mkdir(exist_ok=True,parents=True)
        count=0;stats=[]
        for key,(f,text) in rows.items():
            if filter and not re.search(filter,key):continue
            if limit and count>=limit:break
            checkpoint()
            dst=tgt/(safe(key)+'.json')
            sig=signature(f,text)
            if dst.exists() and read(dst).get('sig')==sig:continue
            if model is None:model=CTC(cpu)
            data=model.evaluate(f,text)
            save(dst,dict(sig=sig,**data))
            count+=1;stats.append(data['cer'])
            if count%24==0 or data['cer']>.43:print(key,data['cer'],data['heard'][:80],flush=True)
            if not cpu:time.sleep(.018)
        if count:print('Calage',name,count,round(time.monotonic()-start,1),'s CER normalisé médian',np.median(stats),flush=True)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('lots',nargs='+');p.add_argument('--cpu',action='store_true')
    p.add_argument('--filtre');p.add_argument('--limite',type=int)
    q=p.parse_args();check_lots(q.lots,q.filtre,q.cpu,q.limite)
