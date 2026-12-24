"""Détecter le passage sur un groupe de mots pendant la production du son.

Observation causale en lecture seule de 16 têtes d'attention de Qwen 1.7B Base.
Elle ne contient ni transcription ni preuve qu'un mot a bien été prononcé.
Le contrôle du texte et les repères de montage viennent du son final.
"""
from __future__ import annotations
import contextlib,math,re
from . import DOSAGES,secondes

# Calibrage sur les 178 occurrences après ponctuation du jeu de développement.
# Une seule régression commune, sans voix, mots ou texte de référence.
PAUSE=(
    -4.0958451, 0.8824915, 0.5127591, -0.0404353, 0.0670433, 0.1513049, 0.0874623, -0.0711492,
    -0.0499206, -0.1084161, 0.0895278, 0.0830846, -0.0529577, -0.3478048, -0.0189679, 0.0443662,
    -0.0458005, 0.8623638, 0.3492708, 0.0876625, -0.1943458, 0.0351608, -0.1325596, 0.2649558,
    -0.2880883, 0.166744, -0.1933827, -0.0782006, 0.0348352, 0.3730759, 0.0032612, -0.0886139,
    -0.0289327, 1.8379117, 2.8993882, -0.2992184, -0.3990998, -0.6355436, -0.0891786, -0.8501688,
    -0.1328478, -0.4551124, 0.9225233, -0.2527781, 0.3602911, 1.1414043, 0.9635983, -2.9317392,
    0.7484318, -0.205973, 0.0231603, -0.0532635, 0.0546642, -0.0946214, 0.0244146, -0.0189849,
    0.0300864, -0.0504659, 0.0385092, 0.017995, -0.020603, -0.0927904, 0.6817533, -0.0975057,
    -0.0480722, -1.1339001, -1.6046667, 0.8871633, 0.0702442, 0.3502662, 0.0895114, 0.5104763,
    -0.0024183, -0.0659672, -0.5834996, 0.0565035, -0.0240424, 0.4391759, 0.6056649, -2.413312,
    0.7850987,
)

def situer(tokenizer,texte,pivot):
    from regie import plain
    from voix import clean
    tx=clean(texte)
    cherche=plain(clean(pivot))
    if not cherche:return None
    m=list(re.finditer(r'(?<!\w)'+re.escape(cherche)+r'(?!\w)',plain(tx)))
    if len(m)!=1:return None
    decalage=m[0].start()
    if not decalage:return None
    offsets=tokenizer(tx,add_special_tokens=False,return_offsets_mapping=True)['offset_mapping']
    token=next((i for i,(_,b) in enumerate(offsets) if b>decalage),None)
    if token is None or token<1:return None
    return len(offsets),token,bool(re.search(r'[,;:!?…\.]\s*$',tx[:decalage]))

def eligibles(api,rows,portraits):
    if not portraits or len(rows)!=len(portraits):return {}
    r={}
    for i,(ligne,p) in enumerate(zip(rows,portraits)):
        opt=ligne.get('expression')
        if (ligne.get('suivi_mot')!=1 or not opt or not opt.get('pivot') or
                not opt.get('dose') or opt['debut']==opt['fin'] or ligne.get('stream') or
                not getattr(p,'icl_mode',False) or getattr(p,'ref_code',None) is None):continue
        try:
            rep=situer(api.processor.tokenizer,ligne['text'],opt['pivot'])
        except (TypeError,KeyError,AttributeError,ValueError,NotImplementedError):
            # Certaines versions de tokeniseur ne fournissent pas les offsets.
            rep=None
        if not rep:continue
        n,c,pause=rep
        d,instant=secondes(ligne['text'],opt)
        g=float(ligne.get('intensite_interne',opt['dose']))/100.
        d_fin=ligne.get('intensite_fin')
        h=g if d_fin is None else float(d_fin)/100.
        if not (2<=n<=190 and 0<c<n):continue
        r[i]=(n,c,int(p.ref_code.shape[0]),instant,g*DOSAGES[opt['debut']],h*DOSAGES[opt['fin']],pause)
    return r

class Lecture:
    def __init__(self,api,rows,portraits,axes):
        import torch
        self.tt=api.model.talker
        self.rows=rows
        self.axes=axes
        self.reperes=eligibles(api,rows,portraits)
        self.stamp=-1
        self.passage=None
        if not self.reperes:return
        def param(j):
            return torch.tensor([self.reperes.get(k,(1,0,0,0.,0.,0.,False))[j] for k in range(len(rows))],
                dtype=torch.float32,device=axes.device)
        self.choisi=(param(0)>1)
        self.cible=param(1)
        self.ponct=param(6)>0
        self.coeff=torch.tensor(PAUSE,dtype=torch.float32,device=axes.device)
        self.ancien=None
        self.min_avant=(param(3)*.22).clamp_min(.16)
        self.debut=param(4)
        self.fin=param(5)
        self.avant=self.debut*0.
        self.age=self.avant.clone()
        self.vus=[]
        self.cles=None
        self.banque={}
        self.actif=None

    def noter(self,nom):
        def relever(module,x,resultat):self.banque[nom]=resultat
        return relever

    def observer(self,att,args,kw,resultat):
        """Même position que le décodeur, sur les têtes de la quatrième couche."""
        import torch
        if not self.reperes:return
        from qwen_tts.core.models.modeling_qwen3_tts import apply_multimodal_rotary_pos_emb as rotary
        self.stamp+=1
        etape=self.stamp
        q=self.banque.pop('q').transpose(1,2)
        k=self.banque.pop('k').transpose(1,2)
        cos,sin=kw['position_embeddings']
        q,k=rotary(q,k,cos,sin,att.rope_scaling['mrope_section'],att.rope_scaling['interleaved'])
        if etape==0:
            m=max(x[0] for x in self.reperes.values())+1 # fin de texte incluse
            lignes=[]
            for j in range(len(self.rows)):
                if j in self.reperes:
                    n,c,r,*_=self.reperes[j]
                    # Remplissage à gauche. Le texte est suivi de sa fin,
                    # d'un début de voix et des trames de référence.
                    a=k.shape[2]-2-r-n
                    if a<9:raise ValueError('Préfixe vocal et lecture du texte incompatibles.')
                    ligne=k[j,:,a:a+n+1]
                    lignes.append(torch.nn.functional.pad(ligne,(0,0,0,m-n-1)))
                else:lignes.append(torch.zeros_like(k[j,:,:1]).expand(-1,m,-1))
            self.cles=torch.stack(lignes).transpose(-1,-2).repeat_interleave(2,dim=1).contiguous()
            self.poids=torch.arange(m,device=q.device,dtype=torch.float32)[None,:]
            limite=torch.tensor([self.reperes.get(j,(0,))[0] for j in range(len(self.rows))],device=q.device)
            self.masque=self.poids>limite[:,None]
        z=(q[:,:,-1:]@self.cles).squeeze(-2).float()*att.scaling
        probas=z.masked_fill(self.masque[:,None,:],-1e7).softmax(dim=-1)
        niveaux=(probas*self.poids[:,None,:]).sum(dim=-1)-self.cible[:,None]
        nettete=probas.amax(dim=-1)
        ancien,net=self.ancien if self.ancien is not None else (niveaux,nettete)
        self.ancien=niveaux,nettete
        infos=torch.cat((niveaux.clamp(-3.,3.),(niveaux*3).clamp(-1.,1.),nettete,
                         (niveaux-ancien).clamp(-2.,2.),nettete-net),-1)
        score=(infos*self.coeff[1:]).sum(-1)+self.coeff[0]
        position=niveaux[:,0]
        proba=torch.where(position< -1.35,torch.zeros_like(score),torch.sigmoid((score+.1)*1.15))
        proba=torch.where(position>.85,torch.ones_like(score),proba)
        # Le dosage est causal et ne peut ni sauter brusquement ni revenir en
        # arrière. Les paramètres sont communs aux trois personnages.
        u=((position+.82)/1.92+.5).clamp(0.,1.)
        u=torch.where(self.ponct,proba,u*u*(3.-2.*u))
        u=torch.minimum(u,self.avant+.47)
        u=torch.maximum(u,torch.where(self.avant>=.5,self.avant+.265,self.avant).clamp_max(1.))
        u=torch.where(self.min_avant<=.08*(etape+1),u,self.avant*0.)
        self.vus.append(u)
        self.avant=u
        self.age=self.age+(u>=.5).float()
        g=self.debut*(1.-u)*(.982**max(0,etape-1))
        d=self.fin*u*torch.pow(.983,(self.age-2).clamp_min(0.))
        if etape>157:
            g=g*math.exp(-.11*(etape-157));d=d*math.exp(-.11*(etape-157))
        z=self.axes[:,:,0 if etape==0 else 1]
        avance=z[:,0]*g[:,None,None]+z[:,1]*d[:,None,None]
        self.actif=avance.transpose(0,1).to(self.tt.dtype)

    def remplacer(self,step,cibles):
        if self.actif is None or self.stamp!=step:return cibles
        return self.actif.where(self.choisi[None,:,None],cibles)

    @contextlib.contextmanager
    def conduire(self):
        if not self.reperes:
            yield;return
        import torch
        att=self.tt.model.layers[3].self_attn
        hooks=[]
        try:
            for k in ('q','k'):
                hooks.append(getattr(att,k+'_norm').register_forward_hook(self.noter(k)))
            hooks.append(att.register_forward_hook(self.observer,with_kwargs=True))
            yield
        finally:
            for hook in hooks:hook.remove()
            self.banque.clear()
        if not self.vus:return
        trace=torch.stack(self.vus,dim=1).detach().float().cpu().numpy()
        for i,(n,c,_,estime,*_) in self.reperes.items():
            import numpy as np
            h=np.flatnonzero(trace[i]>=.5)
            self.rows[i]['passage']=dict(version=2,jeton=c,taille=n,estime=estime,
               seconde=round(float(h[0])*.08,3) if len(h) else None)