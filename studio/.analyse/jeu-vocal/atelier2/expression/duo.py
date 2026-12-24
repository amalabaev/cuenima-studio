"""Deux contextes vocaux et un seul flux de codes du codec.

Le premier contexte connaît le timbre et l'intention de départ. Le second
a entendu la même voix dans l'état d'arrivée. Les deux voient exactement
les trames déjà jouées. En une seule passe, l'échantillonnage des mots reste
commun, tout comme le sous-décodeur du son. Ne pas réassembler deux WAV.
"""
from __future__ import annotations
import contextlib,copy,re
from .suivi import Lecture
from .souvenirs import distribuer,INTENTIONS

class Incompatible(ValueError):
    pass

def regler(r,*,ancrer=False):
    """Une intention explicite, deux exemples du même rôle et un seul tirage.

    L'option ancrer ajoute la lecture de repos du personnage en référence.
    Elle est distincte de la branche d'étude à deux contextes.
    """
    opt=r.get('expression') or {}
    if (r.get('variant')!=12 or r.get('stream') or r.get('ref') not in INTENTIONS
            or not opt.get('pivot') or opt.get('dose',0)<57 or opt.get('debut')==opt.get('fin')):return
    from regie import plain
    tx=plain(r['text'])
    if len(tx)>140 or tx.startswith(plain(opt['pivot'])):return
    def trouver(n):
        return distribuer(r['ref'],dict(debut=n,fin=n,dose=opt['dose']),12)[0]
    a,b=map(trouver,(opt['debut'],opt['fin']))
    if a==b:return
    if a:r['guide']=a
    if b:r['deuxieme']=b
    r.update(double_jeu=3 if ancrer else 2,suivi_mot=1)

def proposer(r,demande):
    """Variante du mode Jeu à écouter à côté de la lecture habituelle.

    Aucune modification du texte, d'un WAV, d'un portrait personnel ou d'un
    personnage sans exemple correspondant à la bascule.
    """
    if r.get('variant')!=13 or r.get('appui_vocal') or r.get('guide'):return False
    candidat=dict(r,variant=12,expression=dict(demande))
    regler(candidat,ancrer=candidat.get('ref')!='age/mamie_07_v')
    if not candidat.get('double_jeu'):return False
    r.update(candidat)
    r['variant']=13
    return True

def capture_inputs(tt,produire):
    """Demander à l'API officielle de composer le préfixe, sans produire du son."""
    class Prepare(Exception):
        pass
    donnees={}
    absent=object()
    avant=vars(tt).get('generate',absent)
    def intercepter(**kw):
        donnees.update(kw)
        raise Prepare()
    tt.generate=intercepter
    try:
        try:produire()
        except Prepare:return donnees
        raise Incompatible("L'API ne prépare plus les entrées de la même façon.")
    finally:
        if avant is absent:del tt.generate
        else:tt.generate=avant

def invitations(modele,rows,portraits):
    # Deux guides de fiction déjà associés à chaque rôle.
    ps=[]
    for r,item in zip(rows,portraits):
        p=copy.copy(modele.prompt(r['ref'],False))
        g=r.get('deuxieme')
        if g:
            s=modele.prompt(g,False)
            p.ref_code=s.ref_code
            p.ref_text=s.ref_text
        p.ref_spk_embedding=item.ref_spk_embedding
        ps.append(p)
    return ps
class Ensemble:
    def __init__(self,api,rows,portraits,autres,ancres=None):
        import torch
        self.tt=tt=api.model.talker
        self.n=n=len(rows)
        self.large=3 if ancres else 2
        allp=portraits+autres+(ancres or [])
        from voix import clean
        src=[clean(r['text']) for r in rows]*self.large
        paquet=capture_inputs(tt,lambda:api.generate_voice_clone(
            text=src,language=['French']*len(src),voice_clone_prompt=allp,
            non_streaming_mode=True,max_new_tokens=12))
        self.pref=paquet['inputs_embeds']
        self.prefixe=paquet['attention_mask']
        self.masque=torch.nn.functional.pad(self.prefixe,(0,184),value=1)
        self.pos=tt.get_rope_index(self.prefixe)[0]
        self.cache=torch.arange(self.masque.size(1),device=tt.device,dtype=torch.long)
        self.largeur=self.prefixe.size(1)
        self.courant=-1
        self.liste=rows+[dict(r) for _ in range(self.large-1) for r in rows]
        from .activer import preparer
        layers,v,w=preparer(self.liste)
        self.layers=layers
        ax=torch.tensor(v,device=tt.device,dtype=torch.float32)
        self.lecture=Lecture(api,self.liste,allp,ax)
        if len(self.lecture.reperes)!=n*self.large:
            raise Incompatible('Un mot est ambigu dans le texte préparé.')
        if ancres:
            self.force,self.arrivee,self.dose,self.amorce=.42,.58,.935,.32
            self.tot=torch.zeros(n,device=tt.device)
            self.t0=torch.tensor([r['expression']['dose']/70 for r in rows],device=tt.device)
            self.source=torch.tensor([float(bool(r.get('guide'))) for r in rows],device=tt.device)
            self.fin=torch.tensor([float(bool(r.get('deuxieme'))) for r in rows],device=tt.device)
        self.inflexion=None
        if any(r.get('inflexions') for r in rows):
            from .registre import Bascule
            self.inflexion=Bascule(tt,rows,range(n))
        self.gate=None
    def avant(self,m,args,kw):
        import torch
        self.courant+=1
        i=self.courant
        large=self.largeur
        x=kw['inputs_embeds']
        if i>=184:raise RuntimeError("Lot plus long que la conduite du dialogue.")
        if i==0:
            if (x.size(0)!=self.n or x.size(1)<=1 or self.largeur<x.size(1) or
                    not torch.allclose(x,self.pref[:self.n,-x.size(1):],rtol=.001,atol=.008)):
                raise Incompatible("La disposition de l'entrée vocale a changé.")
            kw['inputs_embeds']=self.pref
            kw['cache_position']=self.cache[:large]
            kw['position_ids']=self.pos
        else:
            if x.size(0)!=self.n or x.size(1)!=1:
                raise Incompatible("Trame de voix incompatible.")
            kw['inputs_embeds']=torch.cat([x]*self.large,dim=0)
            kw['cache_position']=self.cache[large+i-1:large+i]
            kw['position_ids']=self.pos[:,:,-1:]+i
        kw['attention_mask']=self.masque[:,:large+i]
        return args,kw
    def donner(self,j):
        def reglage(module,args,sortie):
            import torch
            n=self.n
            if not j:
                l=self.lecture
                if l.stamp!=self.courant:raise Incompatible('La lecture du texte a pris du retard.')
                if self.large==2:
                    self.gate=l.avant[:n,None,None]
                    self.action=l.actif[:,:n]
                else:
                    # Le portrait ordinaire stabilise le timbre. Le signal de bascule
                    # progresse même si le générateur tarde un instant sur le mot.
                    if self.courant>1:
                        z=l.ancien[0][:n,0]
                        dep=((z+.80)/1.9+.5).clamp(0.,1.)
                        inc=dep*dep*(3.-2.*dep)
                        self.tot=torch.maximum(self.tot,torch.minimum(self.tot+.43,inc))
                    u=l.avant[:n]*(1.-self.amorce)+self.amorce*self.tot
                    volume=self.t0.clamp(.62,1.16)
                    self.avant_a=((1.-u)*self.source*volume*self.force)[:,None,None]
                    self.apres_b=(u*self.fin*volume*self.arrivee)[:,None,None]
                    t=self.courant
                    g=l.debut[:n]*(1.-u)*(.982**max(0,t-1))
                    d=l.fin[:n]*u*torch.pow(.983,(l.age[:n]-2).clamp_min(0.))
                    p=l.axes[:n,:,0 if t==0 else 1]
                    p=p[:,0]*g[:,None,None]+p[:,1]*d[:,None,None]
                    self.action=(p.transpose(0,1)*self.dose).to(self.tt.dtype)
                if self.inflexion is not None:
                    self.action=self.inflexion.appliquer(self.courant,self.action)
            h=sortie[0]
            v=self.action[j]
            x=h[:,-1:]+torch.cat([v]*self.large,dim=0)[:,None]
            if h.size(1)>1:x=torch.cat((h[:,:-1],x),1)
            return (x,*sortie[1:])
        return reglage
    def apres(self,m,args,resultat):
        import torch
        # Mélange dans le dernier état normalisé, avant échantillonnage des codes.
        etats=resultat.last_hidden_state.chunk(self.large,dim=0)
        a,b=etats[:2]
        if self.large==2:
            x=a[:,-1:]+self.gate*(b[:,-1:]-a[:,-1:])
        else:
            base=etats[2][:,-1:]
            x=base+self.avant_a*(a[:,-1:]-base)+self.apres_b*(b[:,-1:]-base)
        if a.size(1)>1:x=torch.cat((a[:,:-1],x.to(a.dtype)),1)
        resultat.last_hidden_state=x.to(a.dtype)
        if resultat.hidden_states is not None:
            resultat.hidden_states=(resultat.last_hidden_state,)
        return resultat
    @contextlib.contextmanager
    def conduire(self):
        hs=[];m=self.tt.model
        try:
            hs.append(m.register_forward_pre_hook(self.avant,with_kwargs=True))
            from .cadence import installer
            installer(hs,self.tt,self.liste,lecture=self.lecture)
            for j,n in enumerate(self.layers):hs.append(m.layers[n].register_forward_hook(self.donner(j)))
            hs.append(m.register_forward_hook(self.apres))
            with self.lecture.conduire():yield
            for r in self.liste[:self.n]:r["methode_jeu"]="double" if self.large==2 else "ancre"
        finally:
            for h in hs:h.remove()

@contextlib.contextmanager
def conduire(modele,rows,portraits):
    api=modele.model
    n=rows[0].get('double_jeu')
    if n in (2,3) and all(r.get('double_jeu')==n for r in rows):
        try:
            autres=invitations(modele,rows,portraits)
            ancres=[modele.prompt(r['ref'],False) for r in rows] if n==3 else None
            obj=Ensemble(api,rows,portraits,autres,ancres)
        except Incompatible:
            for r in rows:r['methode_jeu']='simple'
        else:
            with obj.conduire():yield
            return
    from .activer import activer
    with activer(api,rows,portraits=portraits):yield
