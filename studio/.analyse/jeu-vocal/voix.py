"""Moteurs de prises locales, sans acquisition réseau. Un processus par moteur."""
import os,sys,math,random,re,json,time,contextlib,hashlib
from pathlib import Path
from garde import ROOT as X,checkpoint,env
env()
from regie import read,save,safe
import numpy as np,soundfile as sf
QT=X.parent/'qwen-tts'
VOX=X.parent/'voix-locales'
def timbre(ref):
    if '/' in ref:
        parent,name=ref.split('/')
        profile=X/'takes'/safe(parent)/(safe(name)+'.wav')
        data=read(profile.with_suffix('.json'))
        if data.get('model') not in ('design','vox','qwen'):raise ValueError('source de timbre inconnue')
    else:
        raise ValueError('Portrait de personnage non reconnu')
    if not profile.exists():raise ValueError(ref)
    info=read(profile.with_suffix('.json'))
    return profile,info['text']
def ref_name(name):
    return re.sub(r"[^\w-]",'_',name)
def clean(script):
    return re.sub(r'\s+([?!.,])',r'\1',script.strip().replace('’',"'").replace('…','...').replace('«','').replace('»',''))
def temps(phrase):
    # Tolérance plus grande pour les consonnes et les temps de jeu.
    return min(176,max(36,int(.84*len(phrase)+33)))
def output(name,item):
    tag=safe(item['id'])
    return X/'takes'/safe(name)/(tag+'.wav')
def write_take(name,item,wav,sr,seconds):
    w=output(name,item);w.parent.mkdir(exist_ok=True,parents=True)
    a=np.asarray(wav,dtype='float32').reshape(-1)
    m=float(abs(a).max()) if len(a) else 0
    if len(a)<int(.1*sr) or not np.isfinite(a).all() or m<.001:raise ValueError('prise vide '+item['id'])
    tmp=w.with_suffix('.partial')
    sf.write(tmp,a,sr,format='WAV',subtype='FLOAT')
    meta={**item,'sr':sr,'duration':round(len(a)/sr,4),'peak':round(m,5),'sec':round(seconds,3)}
    save(w.with_suffix('.json'),meta)
    tmp.replace(w)
    print(meta["id"],meta.get('ref'),meta["duration"],"s",round(seconds,3),'calcul',flush=True)
def seed_all(s):
    import torch
    random.seed(s);np.random.seed(s);torch.manual_seed(s)
class Qwen:
    def __init__(self,adapter=None):
        sys.path.insert(0,str(QT/'lib'))
        from poids import qwen_voix,reserve
        reserve(6120)
        from atelier2.moteurs import model_root
        self.model=qwen_voix(model_root()/'.analyse/qwen-tts/modele')
        self.prompts={}
        self.ctl=None
        if adapter:
            raise ValueError('Le studio utilise Qwen Base sans adaptateur')
    def prompt(self,ref,only):
        if (ref,only) not in self.prompts:
            profile,tx=timbre(ref)
            a,sr=sf.read(profile,dtype='float32')
            self.prompts[ref,only]=self.model.create_voice_clone_prompt(ref_audio=(a,sr),ref_text=tx if not only else None,x_vector_only_mode=only)[0]
        return self.prompts[ref,only]
    def batch(self,items):
        import torch
        u=items[0]; texts=[clean(z['text']).rstrip('.')+'!' if z.get('appuyer_fin') else clean(z['text']) for z in items]
        if self.ctl is not None:
            self.ctl.strength=u.get('strength',1.)
        from atelier2.expression.duo import conduire,Incompatible
        from atelier2.ancrages import ancre
        pp=[]
        import copy
        for z in items:
            only=bool(z.get('speaker_only',False))
            anchor=self.prompt(z['ref'],True) if only else ancre(self,z['ref'])
            if z.get('guide'):
                # Deux synthèses du projet. La mémoire du jeu et l'empreinte vocale restent séparées.
                guide=copy.copy(self.prompt(z['guide'],False))
                guide.ref_spk_embedding=anchor.ref_spk_embedding
                pp.append(guide)
            else:pp.append(anchor)
        def produire():
            return self.model.generate_voice_clone(text=texts,language=['French']*len(items),voice_clone_prompt=pp,
                    non_streaming_mode=not u.get('stream',False),max_new_tokens=max(temps(t) for t in texts),
                    temperature=u.get('temperature',.87),top_p=u.get('top_p',.96),top_k=u.get('top_k',48),
                    repetition_penalty=u.get('repetition',1.05))
        seed_all(u['seed'])
        try:
            with torch.inference_mode(),conduire(self,items,pp):
                return produire()
        except Incompatible:
            # Une évolution des entrées du modèle doit laisser une prise lisible.
            # Les gestionnaires du premier essai sont tous retirés à la sortie.
            from atelier2.expression.activer import activer
            for z in items:z['methode_jeu']='simple'
            seed_all(u['seed'])
            with torch.inference_mode(),activer(self.model,items,portraits=pp):
                return produire()


class Design:
    def __init__(self):
        sys.path.insert(0,str(QT/'lib'))
        from poids import qwen_voix,reserve
        reserve(6050)
        self.model=qwen_voix(X/'recherche/design-qwen3-17',QT/'modele/speech_tokenizer')
    def batch(self,items):
        import torch
        u=items[0];texts=[clean(z['text']) for z in items];seed_all(u['seed'])
        with torch.inference_mode():
            out,sr=self.model.generate_voice_design(text=texts,instruct=[z['style'] for z in items],language=['French']*len(items),
                        non_streaming_mode=not u.get('stream',False),max_new_tokens=max(temps(t) for t in texts),
                        temperature=u.get('temperature',.9),top_k=u.get('top_k',50),top_p=u.get('top_p',.96),repetition_penalty=u.get('repetition',1.05))
        return out,sr

class Vox:
    def __init__(self,adapter=None):
        from poids import reserve
        sys.path.insert(0,str(X/'entrainement'))
        from atelier_cpu import gpu,run_path
        gpu(6240,X)
        import voxlora as vx
        self.vx=vx;self.adapter=adapter
        if adapter:
            folder=run_path(safe(adapter['run']))
            score=read(folder/(adapter.get('checkpoint','best')+'.json'))
            weights=folder/('step-%05d'%score['step'])/'lora_weights.safetensors'
            if hashlib.file_digest(weights.open('rb'),'sha256').hexdigest()!=score['sha256']:raise ValueError('somme adaptateur invalide')
            self.model=vx.inference_model(read(folder/'architecture.json'),weights,folder,512,True)
        else:
            m=vx.skeleton(512,True,True)
            vx.load_part(m,'render',0,512,X)
            m.audio_vae=vx.vae(m,True)
            assert not any(x.is_meta for x in [*m.parameters(),*m.buffers()]),"Tenseurs non initialisés"
            m.stop_head.register_forward_pre_hook(lambda _m,_x:checkpoint())
            self.model=m.eval()
    def batch(self,items):
        import torch
        assert len(items)==1
        item=items[0]
        q=clean(item['text']);style=item.get('style','')
        # Avec une continuation, VoxCPM2 peut lire la consigne entre parenthèses.
        if (item.get('continuation') or item.get('guide')) and style:
            raise ValueError('VoxCPM2 exige de choisir entre un guide audio et une indication écrite.')
        text=('('+style.replace('(',' ').replace(')',' ')+')' if style else '')+q
        seed_all(item['seed'])
        ref=item.get('ref')
        if ref:
            source,words=timbre(ref);wav=str(source)
        else:wav,words='',''
        prompt=item.get('continuation',False)
        prompt_wav=wav if prompt else ''
        if item.get('guide'):
            source,words=timbre(item['guide'])
            prompt=True;prompt_wav=str(source)
        if self.adapter:self.vx.scale(self.model,float(item.get('strength',1.)))
        if item.get('pilotage_vox'):
            from pilotage_vox.pont import jouer
            return jouer(self.model,item,q,wav,checkpoint)
        if len(self.model.text_tokenizer((words if prompt else '')+text))>240:raise ValueError('texte de génération trop long')
        with torch.inference_mode(),open(os.devnull,'w') as sink,contextlib.redirect_stderr(sink):
            raw=self.model.generate(target_text=text,reference_wav_path=wav,prompt_wav_path=prompt_wav,prompt_text=words if prompt else '',
                cfg_value=item.get('cfg',2.1),max_len=min(156,max(32,round(len(q)*.84)+26)),inference_timesteps=item.get('steps',12),retry_badcase=False)
        return [raw.float().cpu().numpy().reshape(-1)],self.model.sample_rate

def make(name,label,batch_size,only=None,limit=None):
    req=read(X/'studio'/(safe(name)+'.json'))
    done=0;span=time.monotonic()
    adapter=req.get('adapter')
    jobs=req['takes'];ids=[d['id'] for d in jobs];assert len(ids)==len(set(ids))
    groups={};a_faire=set()
    for row in jobs:
        assert 1<=len(row['text'])<=230
        desired=row.get('model','qwen')
        if desired!=label:continue
        cible=not only or re.search(only,row['id']) is not None
        if not cible and label!='qwen':continue
        if adapter:row=dict(row,adapter=adapter)
        path=output(name,row)
        if path.exists() and path.with_suffix('.json').exists():
            meta=read(path.with_suffix('.json'))
            if not all(meta.get(k)==v for k,v in row.items()):raise ValueError('Prise déjà utilisée avec d’autres paramètres '+str(path))
            if label!='qwen':continue
        elif cible:a_faire.add(row['id'])
        key=(row.get('strength',1.),row.get('temperature',.87),row.get('stream',False),row.get('top_p',.96),row.get('top_k',48),row.get('repetition',1.05),row['id'] if row.get('phrases') else 'triple3' if row.get('double_jeu')==3 else 'double2' if row.get('double_jeu')==2 else 'dirige' if row.get('expression') else '')
        groups.setdefault(key,[]).append(row)
    if not a_faire:
        print('Lot complet',label)
        return
    checkpoint()
    if label=='qwen':model=Qwen(adapter)
    elif label=='design':model=Design()
    elif label=='vox':model=Vox(req.get('adapter'))
    else:raise ValueError(label)
    import torch
    print('Moteur chargé',label,round(time.monotonic()-span,2),'s /',round(torch.cuda.memory_allocated()/2**20),'Mio',flush=True)
    for key,rows in groups.items():
        chunks=sorted(rows,key=lambda z:(len(z['text']),z['id']))
        capacite=batch_size
        if key[-1] in ('triple3','double2'):
            capacite=min(capacite,2 if len(chunks[-1]['text'])>100 else 3)
        for i in range(0,len(chunks),capacite):
            checkpoint()
            batch=chunks[i:i+capacite]
            # Garder le même ordre et la même graine après arrêt même si seuls
            # certains fichiers de ce groupe manquent au redémarrage.
            manquants=[r['id'] for r in batch if r['id'] in a_faire]
            if not manquants:continue
            if limit and limit<=done:return
            if limit:manquants=manquants[:limit-done]
            t=time.monotonic()
            ys,sr=model.batch(batch)
            assert len(batch)==len(ys)
            dt=time.monotonic()-t
            for j,(item,y) in enumerate(zip(batch,ys)):
                if item['id'] not in manquants:continue
                if y is None and item.get('pilotage_vox'):continue
                write_take(name,dict(item,batch=[z['id'] for z in batch],batch_seed=batch[0]['seed'],batch_index=j),y,sr,dt/len(batch))
            done+=len(manquants)
            session=os.environ.get('JV_SESSION','')
            if session and re.fullmatch(r's\d{6}_\d{6}_[a-f0-9]{4}',session):
                stop=X/'studio'/(session+'-pause.json')
                if stop.is_file() and read(stop).get('pause'):
                    print('Prises conservées, séance suspendue',flush=True)
                    return
            time.sleep(min(.85,dt*.068))
    print('Prises',done,'durée',round(time.monotonic()-span,2),'s pic PyTorch',round(torch.cuda.max_memory_allocated()/2**20),'Mio')
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('lot');p.add_argument('moteur',choices=['qwen','vox','design'])
    p.add_argument('--batch',type=int,default=4,choices=[1,2,3,4])
    p.add_argument('--uniquement');p.add_argument('--limite',type=int)
    a=p.parse_args()
    make(a.lot,a.moteur,1 if a.moteur=='vox' else a.batch,a.uniquement,a.limite)
