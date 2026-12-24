"""Choix collectif des prises et dossier de réécoute. Les seuils sont des heuristiques."""
from pathlib import Path
import json,sys,re,math,argparse,statistics as st
from regie import X,safe,save,read,plain
from aligner import core,signature
from functools import lru_cache
from collections import defaultdict
sys.path.insert(0,str(X/'prosodie'))
from debit_fr import estimer

def clip(a,x,b):return max(a,min(b,x))
def charger(scenes,lots):
    scenes=set(scenes);groups=defaultdict(list)
    for lot in lots:
        f=X/'takes'/safe(lot)
        if not f.exists():raise FileNotFoundError(f)
        for p in sorted(f.glob('*.wav')):
            if not p.with_suffix('.json').exists():continue
            item=read(p.with_suffix('.json'))
            if item.get('scene') not in scenes:continue
            qv=X/'qualite'/lot/(p.stem+'.json');stats=X/'performance'/lot/qv.name
            if not qv.exists() or not stats.exists():continue
            q=read(qv);m=read(stats)
            if 'mesures' not in m:continue
            tpath=X/'timbres'/lot/qv.name
            t=read(tpath) if tpath.exists() else {}
            if q.get('sig')!=signature(p,q['text']):raise ValueError('Calage à refaire '+str(p))
            if m.get('sig')!=signature(p,q['text']+'-p3'):raise ValueError('Mesures à refaire '+str(p))
            if t.get('sig') and t['sig']!=signature(p,item['p']+'-s1'):raise ValueError('Timbre à recalculer '+str(p))
            groups[item['scene'],item['line']].append({'name':lot+'/'+p.stem,'m':m,'q':q,'take':item,'t':t})
    return groups

def note(line,row,median,strict=False,*,controle=None,contrelecture=None):
    m=row['m'];q=row['q'];a=row['take'];t=row['t'];p=line['p']
    assert a['p']==p
    if core(q['text'])!=core(line['text']):raise ValueError('Texte et audio différents '+row['name'])
    style=line['direction'];pace=style['rythme'];tone=style['ton']
    penalties={};warnings=[]
    def add(k,v,threshold=999):
        if v>.01:penalties[k]=round(v,3)
        if v>threshold:warnings.append(k)
    if a['model']=='vox' and (a.get('guide') or a.get('continuation')) and a.get('style'):
        add('risque de lecture de la consigne',250,0)
    from atelier2.diction import signal as verifier_diction
    from atelier2.expression.evenements import lecture,cadrer,porter
    vigilance=verifier_diction(line,row,prise=a,q=q)
    prononciation=lecture(line,row,vigilance,contrelecture)
    try:indice=porter(controle,line,row,prononciation)
    except (ValueError,KeyError,TypeError,ImportError,OSError):indice={}
    original=m
    m,q,geste=cadrer(m,q,indice if not vigilance['niveau'] else None)
    # Mots parasites, oublis, sons trop brefs. Le CER tolère « au » pour « oh ».
    expected=core(line['text'])
    n=len(expected);r=len(core(q['heard']));d=m['duree']
    cer=prononciation['cer_choix']
    if n<=5:cer*=.50
    if n==1:cer*=.33
    add('écart au texte',min(95,70*max(0,cer-.035)),15)
    add('ajout possible',min(60,max(0,r-n-2)*3),9)
    if not q['marks']:add('calage impossible',60,1)
    if not r:add('mot non reconnu',20,1)
    if q['logp'] is not None:add('articulation à vérifier',clip(0,(-q['logp']-1.1)*3,25),9)
    if m['head']>.08:add('début brusque',4,1)
    if m['tail']>.056:add('fin brusque',7,1)
    if d<=.12 or d<.016*n:add('parole tronquée',50,1)
    if q['marks'] and d>=.6:
        if (q.get('pauses') and q['pauses'][-1][0]>q['marks'][-1][1]+.03 and
                q['pauses'][-1][1]-q['pauses'][-1][0]>.185 and q['end']-q['pauses'][-1][1]<.212):
            add('fragment après la fin',38,1)
        stop=q['end']-q['marks'][-1][1]
        lead=q['marks'][0][1]-q['start']
        add('queue inattendue',min(40,40*max(0,stop-(.5 if tone in ('sourire','appel') else .37))),6)
        add('préambule inattendu',min(30,45*max(0,lead-.43)),6)
    # Les profils de timbre sont moins prédictifs pour un seul mot et les chuchotements.
    if t and t.get('methode')=='portrait':
        conf=clip(.06,(d-.18)/1.12,1)*(.055 if tone=='confidence' else .8 if tone in ('appel','fragile','surprise') else 1.)
        score=t['cos'][p];margin=t['margin']
        # Une référence dite vaut plus pour les phrases longues et stables. Un souffle n'identifie personne.
        add('couleur du personnage',clip(0,(.39-score)*15.,10)*conf)
        add('autre personnage possible',clip(0,(.085-margin)*25.,15)*conf,7.2)
        if a['model']=='qwen' and a.get('variant')==0 and tone!='confidence':add('distribution de référence du film',4)
    elif t:
        conf=clip(.10,(d-.16)/1.45,1)*(.18 if tone=='confidence' else 1.)
        add('couleur du personnage',clip(0,(.958-t['cos'][p])*140,14)*conf)
        add('autre personnage possible',clip(0,(.012-t['margin'])*320,17)*conf,8)
    # Débit de groupe. Favoriser les reprises libres au lieu de forcer une durée absolue.
    target={'vif':.88,'coulé':.99,'posé':1.09,'hésitant':1.18}[pace]
    # Avec un vrai changement d'intention, la première partie peut ralentir
    # avant la relance. Le temps de la respiration est déjà retiré par cadrer.
    if geste.get('transition'):target=max(target,1.08)
    ratio=d/max(.12,median)
    add('durée éloignée',min(16,max(0,abs(math.log(max(.01,ratio/target)))-.065)*16))
    if n>12:
        sps=n/max(.1,d-sum(max(0,z-y-.12) for y,z in q['pauses']))
        add('débit extrême',clip(0,max(8-sps,sps-22)*2,30),10)
    modele_debit=estimer(line['text'],d,sum(b-a for a,b in q['pauses'] if b-a>=.15))
    if modele_debit.get('mots',0)>=3 and modele_debit.get('ratio_duree'):
        coeff=modele_debit['ratio_duree']/target
        add('débit inhabituel',clip(0,(abs(math.log(max(.05,coeff)))-.22)*14,9),6)
    pause=max([b-a for a,b in q['pauses']] or [0])
    cap=.7 if pace=='hésitant' else (.5 if pace=='posé' else .365)
    add('coupure intérieure',min(20,max(0,pause-cap)*27),6)
    z=m['mesures'];h=m['pitch'];v=z.get('part_voisee') or 0
    # La note de profil humain n'intervient pas dans le choix artistique.
    if tone=='confidence':
        add('peu chuchoté',clip(0,32*(v-.24),20) if h else 0)
        add('voix trop pleine',clip(0,-m['tilt']-3,10))
    else:
        if not h and d>.55:add('hauteur incertaine',6,4)
        if h:
            ref=({'L':111.,'M':214.,'I':213.} if t.get('methode')=='portrait' else {'L':158.,'M':233.,'I':218.})[p]
            target={'sourire':2.8,'surprise':3.,'appel':3.4,'retenue':-1.7,'fragile':-1.8,'tendre':-.9,'agacement':1.6,'ironique':.1}.get(tone,.25)
            exp=a.get('expression') or {}
            if exp.get('debut')==exp.get('fin')=='agacement' and exp['dose']>=55:
                # Une voix qui porte monte souvent. Conserver la limite extrême indépendante.
                target=2.75+min(1.9,(exp['dose']-55)*.068)
            if exp.get('debut')==exp.get('fin')=='panique' and exp.get('dose',0)>=60:
                # La chute ou la tenue de la dernière note est libre dans un cri.
                # Le contrôle indépendant des aigus et du timbre reste en vigueur.
                target=5.+min(2.5,(exp['dose']-60)*.10)
            if row.get('reference_hz'):ref=row['reference_hz']
            diff=12*math.log(h/ref,2)
            add('registre',clip(0,(abs(diff-target)-1)*1.03,9.5))
            add('registre extrême',clip(0,(abs(diff)-8.8)*1.35,8),6)
        if tone in ('retenue','fragile','tendre','ironique') and not '?' in line['text']:
            add('finale montante',clip(0,m['end']-1,7))
        if tone=='retenue':add('trop chantant',clip(0,((z.get('ambitus_demi_tons') or 0)-6)*.7,5))
        if tone in ('appel','sourire','surprise') and d>.45:
            add('peu de relief',clip(0,(6.5-(z.get('ambitus_demi_tons') or 0))*1.33,7))
        if tone in ('doute','surprise') and '?' in line['text'] and (a.get('expression') or {}).get('fin')!='panique':add('question plate',clip(0,1.6-m['end'],5))
    if vigilance['niveau']==2:
        penalties['parole ajoutée possible']=35.
        if vigilance['raison'] not in warnings:warnings.append(vigilance['raison'])
    loss=sum(penalties.values())
    return {'name':row['name'],'cer_choix':prononciation['cer_choix'],'lecture':prononciation['raison'],'geste':geste,
            'entendu_second':prononciation.get('entendu',''),'ancrage_hz':row.get('reference_hz'),'tension':m['tilt'],'continuite':a.get('continuite',{}),'cout':round(loss,3),'cer':q['cer'],'entendu':q['heard'],'motifs':penalties,'revoir':warnings,
            'duree':original['duree'],'pitch':h,'parasite':vigilance,'modele':a['model'],'ref':a.get('ref',''),'var':a.get('variant',-1),
            'couleur':t.get('margin'),'signaux':m['alerte'],'ton':tone,'debit_fr':modele_debit,'entrainement':a.get('adapter',{}),'fin':m['end']}
def transition(prev,now,codes=None):
    # Pour le même personnage uniquement. Garder sa couleur sans aplatir son jeu.
    t1=prev['ton'];t2=now['ton']
    if 'confidence' in (t1,t2) and t1!=t2:return 0.
    delta=1.75*int(prev['modele']!=now['modele'])
    if codes and 'confidence' not in (t1,t2) and prev['name'] in codes and now['name'] in codes:
        conf=clip(.12,(min(prev['duree'],now['duree'])-.2)/1.,1.)
        cosine=float(codes[prev['name']]@codes[now['name']])
        delta+=min(5.,max(0.,.46-cosine)*6.5)*conf
    if t1==t2 and min(prev['pitch'],now['pitch'])>0:
        gap=abs(12*math.log(prev['pitch']/now['pitch'],2))
        delta+=min(6,max(0,gap-4)*.5)
    return delta

def resoudre(plan,groups,force=None,archives=None):
    from atelier2.contrelecture import Relecteur
    with Relecteur() as secondaire:
        return _resoudre(plan,groups,force,archives,secondaire)

def _resoudre(plan,groups,force,archives,secondaire):
    from continuite import paire_coherente
    s=plan['id'];lists={};costs={};force=force or {}
    controle_jeu=None
    for line in plan['lines']:
        i=line['i']
        saved=(archives or {}).get(str(i))
        if saved:
            lists[i]=saved['options']
            key=force.get(str(i),saved['key']);costs[i]=[r for r in lists[i] if r['name']==key]
            if not costs[i]:raise ValueError('Prise conservée absente de la ligne '+str(i))
            continue
        pool=groups[s,i]
        if not pool:raise FileNotFoundError(f'Pas de prises mesurées pour {s} ligne {i}')
        if 'casting' in plan:
            from distribution import acteur
            for r in pool:r['reference_hz']=acteur(plan,line['p'])[3]
        usual=[u for u in pool if not u['take'].get('contraste')] or pool
        median=st.median([r['m']['duree'] for r in usual if r['q']['cer']<.18] or [r['m']['duree'] for r in usual])
        dirige=any(r['take'].get('expression') for r in pool)
        spec=force.get(str(i),force.get(i))
        modifiable=not spec and len(usual)>1
        if dirige and modifiable:
            from atelier2.controle_jeu import Ecoute
            if controle_jeu is None:controle_jeu=Ecoute(plan)
        ranking=sorted((note(line,r,median,controle=controle_jeu if dirige and modifiable else None,
                             contrelecture=secondaire if modifiable else None) for r in pool),key=lambda r:r['cout'])
        if dirige:
            from atelier2.expression.prises import considerer
            considerer(line,ranking,{r['name']:r['take'] for r in pool})
        lists[i]=ranking
        costs[i]=[r for r in ranking if not spec or r['name']==spec or r['name'].endswith('_'+spec)]
        if not spec:
            regular={u['name'] for u in usual}
            costs[i]=[r for r in costs[i] if r['name'] in regular]
            if any(v.get('expression') for v in costs[i]) and len(costs[i])>1:
                from atelier2.controle_jeu import Ecoute,proteger
                if controle_jeu is None:controle_jeu=Ecoute(plan)
                proteger(controle_jeu,line,costs[i])
                ranking.sort(key=lambda r:r['cout'])
        if not costs[i]:raise ValueError(f'{s} {i} {spec} absent')
        from atelier2.expression.grain import signaler
        signaler(pool,ranking,line)
    codes={m['name']:m['_code'] for (scene,i),pool in groups.items() if scene==s for m in pool if '_code' in m}
    chosen={}
    for p in sorted(set(l['p'] for l in plan['lines'])):
        ids=[l['i'] for l in plan['lines'] if l['p']==p]
        candidates=[]
        for i in ids:
            nxt=[]
            for r in costs[i]:
                prev=min(((a+transition(link[-1],r,codes)+paire_coherente(link[-1],r),link) for a,link in candidates),key=lambda t:t[0],default=(0.,[]))
                nxt.append((prev[0]+r['cout'],prev[1]+[r]))
            candidates=nxt
        _,path=min(candidates,key=lambda u:u[0])
        for i,r in zip(ids,path):chosen[i]=r
    return {**plan,'lines':[dict(l,choix=chosen[l['i']],options=lists[l['i']]) for l in plan['lines']]}
def choix(scenes,lots,tag,overrides=None):
    groups=charger(scenes,lots)
    for scene in scenes:
        d=read(X/'scenario'/(safe(scene)+'.plan.json'))
        sel=resoudre(d,groups,(overrides or {}).get(scene,{}))
        out=X/'selection'/safe(tag)/(scene+'.json');save(out,sel)
        print(scene,', '.join(l['choix']['name'].rsplit('_',1)[-1]+('?' if l['choix']['revoir'] else '') for l in sel['lines']))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('tag');p.add_argument('scenes',nargs='+')
    p.add_argument('--lots',nargs='+',required=True);p.add_argument('--choix',type=Path)
    a=p.parse_args();choix(a.scenes,a.lots,a.tag,read(a.choix) if a.choix else {})
