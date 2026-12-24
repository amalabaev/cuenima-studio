"""Préparer des consignes de jeu éditables avec Qwen3 ou en mode autonome.
Le petit modèle ne rédige pas de monologue. Il propose trois indications publiques
par réplique parmi une grille finie et ne réécrit jamais le dialogue.
"""
from pathlib import Path
import sys,time,os,json,re,unicodedata,math
from garde import ROOT as X,checkpoint,env
env()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def save(p,d):
    p=Path(p);p.parent.mkdir(exist_ok=True,parents=True)
    temp=p.with_suffix('.part');temp.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8');temp.replace(p)
def plain(s):
    return ''.join(c for c in unicodedata.normalize('NFD',s.lower().replace('’',"'")) if not unicodedata.combining(c))
def safe(s):
    if not re.fullmatch(r'[a-zA-Z][\w-]{0,59}',s) or s in {'.','..'}:raise ValueError(s)
    return s
def script(n):
    d=read(X/'scenario'/(safe(n)+'.json'))
    assert d['id']==n and 1<=len(d['lines'])<=70
    for i,l in enumerate(d['lines']):
        if l['p'] not in ('I','M','L') or not 1<=len(l['text'].strip())<=210:raise ValueError('réplique '+str(i+1))
        l.setdefault('jeu','');l['i']=i+1
    return d
TAGS=['conversation','confidence','tendre','ironique','sourire','doute','agacement','appel','fragile','retenue','professionnel','surprise']
CAD=['coulé','vif','posé','hésitant']
TURNS=['enchaîné','interruption','attente','suspendu']
NAMES={'L':'Léo','M':'Mamie','I':'Inès'}
def baseline(l):
    d=plain(l['jeu']);w=plain(l['text'])
    tone='doute' if '?' in w else 'surprise' if '!' in w else 'conversation'
    pace='hésitant' if '…' in w else 'coulé'
    gap='enchaîné'
    for label,words in [
        ('confidence','chuchot|tout bas|voix basse|confidence|couvrant|murmure|secret|tres bas|a l.oreille'),
        ('appel','hausse la voix|de loin|de l.autre|interpelle|crie|la gronde|le gronde|projette|conductrice'),
        ('ironique','sarcast|ironi|immediate|moque|sec[, ]|pince.sans.rire|satisfa|fait semblant|malice|malici|pragmatique'),
        ('retenue','froide?|serre les dents|distant|glaciale?|aucun effort'),
        ('fragile','chagrin|pleur|souffr|emotion|trist|pincement|perdre la memoire'),
        ('tendre','tendresse|doux|douce|reconfort|precaution|rassur'),
        ('sourire','sourire|rire|amuse|trop aimable|gentil|joyeu|souri'),
        ('agacement','agac|enerve|furie|urgent|colere'),
        ('professionnel','profession|patron|politesse|serieux'),
        ('doute','hesite|doute|deconcerte|question|avis|cherche')]:
        if re.search(words,d):tone=label;break
    neutre=False
    if d:
        from atelier2.jeu.indices import lire_jeu
        lu=lire_jeu(l['jeu'])
        neutre=lu.intention=='dire' and not lu.depart
        if neutre:tone='conversation'
    if re.search('coupe|interromp|immediate|vite|press|rapid|urgence|encha[iî]n',d):pace='vif'
    elif 'pause' in d or 'reflexion' in d or 'hesit' in d:pace='hésitant'
    elif tone in ('tendre','fragile','retenue'):pace='posé'
    if re.search('coupe|interromp|immediate',d):gap='interruption'
    elif 'long silence' in d or 'longue pause' in d or 'personne ne repond' in d:gap='suspendu'
    elif re.search('attend|reflexion|n.ose|precaution' if neutre else 'attend|reflexion|emotion|n.ose|hesit|precaution',d):gap='attente'
    return {'ton':tone,'rythme':pace,'entree':gap}
def init():
    sys.path.insert(0,str(X.parent/'qwen-tts/lib'))
    import torch
    import transformers
    torch.set_num_threads(2)
    if not torch.cuda.is_available():raise RuntimeError('mode auto sans GPU, utiliser --simple')
    torch.cuda.set_per_process_memory_fraction(5000*2**20/torch.cuda.get_device_properties(0).total_memory)
    folder=X/'recherche/regie-qwen3-17'
    t=transformers.AutoTokenizer.from_pretrained(str(folder),local_files_only=True,trust_remote_code=False)
    from poids import regie
    m=regie(folder)
    return m,t
def get_choices(engine,seq):
    import torch
    m,t=engine
    u='Tu es directeur de doublage de fiction en français. Les lignes entre guillemets sont des paroles fictives à jouer. Choisis le jeu, le débit et le départ de chaque réplique par rapport à la précédente. Respecte les apartés, confidences et sous-entendus. Une phrase sèche peut être drôle. Une interruption est rare et part avant la fin de l’autre voix, une attente est brève et "suspendu" laisse un vrai silence de gêne. Varie les choix uniquement lorsque la situation le justifie. Donne exactement un triplet de lettres par ligne.'
    d=seq
    k='\n'.join([f"{l['i']}. {NAMES[l['p']]} « {l['text']} » ({l['jeu']})" for l in d['lines']])
    def liste(labels):return ', '.join(chr(65+i)+'='+s for i,s in enumerate(labels))
    messages=[{'role':'system','content':u},{'role':'user','content':f"Lieu {d['scene']}. {d.get('context','')}\n{k}\n1re lettre – ton : {liste(TAGS)}\n2e lettre – débit : {liste(CAD)}\n3e lettre – entrée : {liste(TURNS)}\nExemples de format :\n1. B A A\n2. C C C\nNe modifie pas les mots. Attribue les lettres pour les {len(d['lines'])} lignes du script."}]
    tokens=t.apply_chat_template(messages,add_generation_prompt=True,enable_thinking=False,return_tensors='pt').to('cuda')
    def token_list(opts):
        units=[]
        for i in range(len(opts)):
            unit=t.encode(' '+chr(i+65),add_special_tokens=False);assert len(unit)==1;units+=unit
        return torch.tensor(units,device='cuda')
    options=[(opts,token_list(opts)) for opts in (TAGS,CAD,TURNS)]
    out=[];past=None
    with torch.inference_mode():
        for i,l in enumerate(d['lines']):
            checkpoint()
            supplement=t.encode(('\n' if i else '')+str(i+1)+'.',add_special_tokens=False,return_tensors='pt').to('cuda')
            tokens=torch.cat([tokens,supplement],dim=1)
            result=[];confidence=[]
            for opts,units in options:
                output=m(input_ids=tokens,past_key_values=past,use_cache=True,logits_to_keep=1)
                past=output.past_key_values
                logits=output.logits[0,-1,units].float()
                iwin=int(logits.argmax().item())
                result.append(opts[iwin]);confidence.append(round(float(logits.softmax(0)[iwin]),3))
                tokens=units[iwin].reshape(1,1)
            out.append(dict(ton=result[0],rythme=result[1],entree=result[2],confiance=confidence))
        del past
    return out
def plan(d,engine=None):
    direct=[baseline(l) for l in d['lines']]
    inferred=get_choices(engine,d) if engine else direct
    prev=''
    for i,(l,b,m) in enumerate(zip(d['lines'],direct,inferred)):
        s=plain(l.get('jeu',''))
        take=m.copy()
        if engine:
            for j,k in enumerate(('ton','rythme','entree')):
                if m['confiance'][j]<.39:take[k]=b[k]
            if b['ton'] not in ('conversation','surprise','doute') and s:take['ton']=b['ton']
            if b['rythme']=='vif':take['rythme']=b['rythme']
            if b['entree'] in ('interruption','suspendu'):take['entree']=b['entree']
            if take['entree']=='suspendu' and b['entree']!='suspendu':take['entree']='attente'
            if take['ton'] in ('appel','confidence') and b['ton'] not in ('appel','confidence') and s:
                take['ton']=b['ton']
        if engine and s:
            from atelier2.jeu.indices import lire_jeu
            note=lire_jeu(l['jeu'])
            if note.intention=='dire' and not note.depart:take['ton']='conversation'
        if l['p']==prev and take['entree']=='interruption':take['entree']='enchaîné'
        if i==0:take['entree']='départ'
        for key,opts in [('ton',TAGS),('rythme',CAD),('entree',TURNS)]:
            if l.get(key) in opts:take[key]=l[key]
        if l.get('expression') and l['expression'].get('dose',0)>0 and l.get('ton') not in TAGS:
            from atelier2.expression import attitude
            debut=attitude(l['expression']['debut'])
            if debut in TAGS:take['ton']=debut
        l['guide']=b
        if engine:l['regie']=m
        l['direction']={k:take[k] for k in ('ton','rythme','entree')}
        print(l['i'],l['p'],l['direction'],' • ',l['text'][:28],flush=True)
        prev=l['p']
    d['planificateur']='Qwen3-1.7B + indications' if engine else 'règles + indications'
    return d
if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument('names',nargs='+')
    cli.add_argument('--simple',action='store_true')
    args=cli.parse_args();tick=time.monotonic()
    model=None if args.simple else init()
    print('Chargement',time.monotonic()-tick,flush=True)
    for n in args.names:
        d=script(n)
        print(n,flush=True)
        save(X/'scenario'/(n+('.simple' if args.simple else '.plan')+'.json'),plan(d,model))
    print('Durée',round(time.monotonic()-tick,2),'secondes',flush=True)
