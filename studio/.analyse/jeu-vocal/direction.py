"""Direction de jeu à l'échelle d'une réplique. Votes indépendants, ordre contrebalancé."""
import sys,os,re,time,math,json,hashlib
from pathlib import Path
from regie import TAGS,CAD,TURNS,NAMES,plain,baseline,read,save,script,X
from garde import checkpoint
AXES={'ton':TAGS,'rythme':CAD,'entree':TURNS}
CHOIX={
 'ton':[
 "ordinaire, neutre, sans effet",
 "en chuchotant, au creux de l’oreille",
 "tendre, rassurant, doux",
 "ironique ou pince-sans-rire",
 "souriant, joyeux, amusé",
 "perplexe, inquiet, cherche à comprendre",
 "impatient, énervé, irrité",
 "appelle fort pour se faire entendre à distance",
 "triste, ému, la voix se brise",
 "froid, retenu, gêne contenue",
 "formel, sérieux, poli",
 "étonné, n’en croit pas ses oreilles"],
 'rythme':[
 "débit ordinaire et fluide","vite, sur une impulsion ou dans l’urgence",
 "calmement, en prenant son temps","en hésitant ou en cherchant ses mots"],
 'entree':[
 "rebondit immédiatement après les derniers mots","coupe la parole avant la fin de l’autre réplique",
 "attend un petit temps avant de répondre","après un long silence lourd"]}

def question(d,i,axis,variant):
    names=d.get('personnages') or NAMES
    ls=d['lines'];l=ls[i];actor=names[l['p']]
    kind={'ton':"Quel ton de voix joue le personnage ?",'rythme':"À quelle vitesse prononce-t-il ces mots ?",'entree':"Quand la réplique démarre-t-elle par rapport à la réplique précédente ?"}[axis]
    context=('Lieu · '+d['scene']+'. '+d.get('context',''))[:425]
    p='Direction de doublage en français. Tiens compte du jeu et de la situation. Il faut sélectionner une seule réponse parmi les propositions. Réponds uniquement par la lettre du choix.\n'
    before='\n'.join(names[k['p']]+' dit « '+k['text']+' ».' for k in ls[max(0,i-2):i])
    after=('Puis '+names[ls[i+1]['p']]+' dit « '+ls[i+1]['text']+' ».') if i+1<len(ls) else ''
    game=l.get('jeu','').strip()
    summary=actor+' dit « '+l['text']+' ».'+(' Indication de jeu pour '+actor+' · '+game+'.' if game else '')
    raw=p+context+'\n'+before+'\n'+after+'\nRéplique à classer · '+summary+'\n'+kind+'\n'
    n=len(AXES[axis])
    # L'ordre réel change indépendamment du numéro de ligne.
    offset=(int.from_bytes(hashlib.sha256((l['text']+'-'+axis).encode()).digest()[:2],'little')+variant*(n//2))%n
    order=[(k+offset)%n for k in range(n)]
    raw+='\n'.join(chr(65+k)+') '+CHOIX[axis][label] for k,label in enumerate(order))
    raw+='\n'+actor+' · '+l['text']+'\n'+kind
    return raw,order

def infer(engine,d,passes=2,batch=3):
    """L’instruction est recalculée par ligne et par axe sans jamais dicter les réponses précédentes."""
    import torch
    m,t=engine
    codes=[t.encode(chr(65+i),add_special_tokens=False)[0] for i in range(12)]
    assert len(set(codes))==12
    jobs=[];choices=[{axis:[] for axis in AXES} for l in d['lines']]
    for i,l in enumerate(d['lines']):
        for axis,opts in AXES.items():
            if axis=='entree' and i==0:continue
            for variant in range(passes):
                text,order=question(d,i,axis,variant)
                ids=t.apply_chat_template([{'role':'user','content':text}],add_generation_prompt=True,enable_thinking=False,tokenize=True)
                if hasattr(ids,'input_ids'):ids=ids.input_ids
                if len(ids)>1320:raise ValueError('Contexte trop long pour la direction')
                jobs.append((i,axis,order,ids))
    jobs.sort(key=lambda r:len(r[-1]))
    import numpy as np
    with torch.inference_mode():
        for start in range(0,len(jobs),batch):
            checkpoint()
            group=jobs[start:start+batch]
            n=max(len(q[-1]) for q in group)
            tokens=torch.full((len(group),n),t.pad_token_id,dtype=torch.long,device='cuda')
            mask=torch.zeros_like(tokens)
            for j,(_,_,_,ids) in enumerate(group):
                tokens[j,-len(ids):]=torch.tensor(ids,dtype=torch.long,device='cuda')
                mask[j,-len(ids):]=1
            pos=mask.cumsum(-1).sub(1).clamp_min(0)
            logits=m(input_ids=tokens,attention_mask=mask,position_ids=pos,use_cache=False,logits_to_keep=1).logits[:,-1,codes].float().cpu().numpy()
            for row,(i,axis,order,_) in zip(logits,group):
                z=np.array(row[:len(order)],dtype=np.float64)
                z=np.exp((z-z.max())/1.25);z/=z.sum()
                z=z[np.argsort(order)]
                choices[i][axis].append(z.tolist())
            if start%15==0:time.sleep(.034)
    results=[]
    for i,c in enumerate(choices):
        h={'confiance':[],'distribution':{},'accord':[]}
        for axis,votes in c.items():
            if not votes:
                h.update(entree='départ');h['confiance'].append(1.);h['accord'].append(True);continue
            probs=np.mean(votes,axis=0);k=int(probs.argmax())
            h[axis]=AXES[axis][k]
            h['confiance'].append(round(float(probs[k]),4))
            h['accord'].append(len(set(np.argmax(votes,axis=1).tolist()))==1)
            h['distribution'][axis]={s:round(float(a),4) for s,a in zip(AXES[axis],probs)}
        results.append(h)
    return results

def decider(prev,l,model):
    """Arbitrage. Les paramètres manuels, s’ils existent, priment sur les prédictions."""
    h=baseline(l);j=plain(l.get('jeu',''));w=plain(l['text'])
    conf=model['confiance'];same=bool(prev and prev['p']==l['p'])
    tone=model['ton'] if conf[0]>=.60 and model['accord'][0] else h['ton']
    pace=model['rythme'] if conf[1]>=.65 and model['accord'][1] else h['rythme']
    turn=model['entree'] if conf[2]>=.69 and model['accord'][2] else h['entree']
    if h['ton'] not in ('conversation','doute','surprise') and j:tone=h['ton']
    if re.search(r'perplex|deconcert|comprend pas|hesite|inquiet|dubitat',j):tone='doute'
    if re.search('souffle|chuchot|a l.oreille|tout bas|en secret|confiden|confiait un secret|en murmurant',j) and not re.search('court|bout de souffle|ne chuchote pas',j):tone='confidence'
    if tone=='confidence' and not re.search(r'chuchot|souffle|secret|voix basse|tout bas|[\s,]bas\b|murmu|confidence|micro|oreille|pas de bruit|pas fort|cach|chut',j+' '+w):tone=h['ton'] if h['ton']!='confidence' else 'conversation'
    if re.search('retient|se retient|contient|froid|dissimule|cache sa|honte|gene|facade|contrarie',j) and tone!='confidence':tone='retenue'
    if re.search('en criant|interpelle|hausse la voix|projette|a distance|loin|autre piece|appelle (vers|fort)',j) and not ('sans' in j and 'crier' not in j):tone='appel'
    if re.search('pleure|chagrin|etouffe un sanglot|larmes|pincement|gorge se serre',j):tone='fragile'
    if re.search('ravie|ravi|mort de rire|sourire|rigole|un rire|heureu|amuse',j) and tone not in ('appel','confidence','fragile','ironique','retenue'):tone='sourire'
    if re.search(r'tout naturellement|naive|factuel|banalement|sans se mefier|ne voit rien venir|en expliquant|elle explique|il explique',j) and tone in ('doute','surprise','confidence'):tone='conversation'
    if re.search(r'touche|boulevers|affectu|compassion|emu[e ]|tendresse',j) and tone not in ('confidence','sourire','appel'):tone='tendre'
    if re.search(r'perd patience|vex[ée]|contrarie|enerve|sur la defensive|exaspere',j):tone='agacement'
    if re.search(r'moque|pique|pince.sans.rire|taquin|mordant|second degre|ironie|premier degre|sarcas',j) and tone!='confidence':tone='ironique'
    if re.search(r'reste de marbre|refroidi|glace|garde son calme|sans effort|facon seche|seche\b|ton sec|rouge lui monte',j):tone='retenue'
    if re.search(r'saisi de|choqu|stupef|sursaute|eton[ne]|incredul|surpris|n.en revient pas',j) and tone not in ('confidence','appel'):tone='surprise'
    if re.search('sans crier|crie pas',j) and tone=='appel' and not re.search('appelle|projette|interpelle|hausse la voix',j):tone='conversation'
    if re.search('vas me manquer|t.aime|je tiens a toi',w) and tone in ('conversation','doute','fragile'):tone='tendre'
    if re.search('vif|urgence|enchain|immedia|rapid|d.un trait|panique|precipit|sans attendre|vite|presse|du tac au tac|tout de suite|fort et court',j):pace='vif'
    elif re.search('hesit|cherche ses mots|begai',j):pace='hésitant'
    elif re.search('calmement|lentement|articul|chaque mot|posement|prend son temps',j):pace='posé'
    elif tone=='confidence' and pace=='hésitant' and '…' not in w:pace='coulé'
    if re.search('coupe|interromp|interrompt|sans (la |le )?laisser finir|par.dessus|chevauche',j) and 'ne coupe pas' not in j:
        turn='interruption';pace='vif' if pace=='coulé' else pace
    elif h['entree']=='suspendu':turn='suspendu'
    elif re.search('immedia|au tac|vite|rebon|sans attendre|dans la foulee|enchain',j):turn='enchaîné'
    elif re.search('attend|hesit|precaution|bref (temps|silence)|gene|prend son temps|reflech|emotion|petite pause|pause avant|respire|retient|prend un temps',j):turn='attente'
    elif tone in ('fragile','retenue','tendre') and pace!='vif':turn='attente'
    elif turn=='suspendu':turn='attente'
    elif turn=='interruption' and (same or conf[2]<.8):turn='enchaîné'
    out={'ton':tone,'rythme':pace,'entree':turn}
    for axis,opts in AXES.items():
        if l.get(axis) in opts:out[axis]=l[axis]
    if not prev:out['entree']='départ'
    elif same and out['entree']=='interruption':out['entree']='enchaîné'
    return out

def preparer(d,engine):
    from copy import deepcopy
    d=deepcopy(d)
    predicted=infer(engine,d)
    prev=None
    for i,(l,r) in enumerate(zip(d['lines'],predicted)):
        l['guide']=baseline(l);l['regie']=r;l['direction']=decider(prev,l,r);prev=l
        print(i+1,l['p'],l['direction'],flush=True)
    d['planificateur']='Qwen3-1.7B, deux ordres indépendants et indications de jeu'
    return d
def main():
    from regie import init
    import argparse
    a=argparse.ArgumentParser()
    a.add_argument('noms',nargs='+');a.add_argument('--sortie',default='scenario',choices=['scenario','regie2'])
    args=a.parse_args();engine=init()
    for nom in args.noms:
        d=script(nom)
        p=preparer(d,engine)
        save(X/args.sortie/(nom+'.plan.json'),p)
if __name__=='__main__':main()
