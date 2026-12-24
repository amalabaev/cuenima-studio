"""Placement d'un signe d'écoute dans la réplique d'un autre personnage.
Tout est exprimé en secondes sur les mots recalés du montage courant.
"""
from __future__ import annotations
import math,re,unicodedata
def mots(x):
    t=unicodedata.normalize('NFD',str(x).casefold().replace("œ","oe"))
    return re.findall('[a-z0-9]+',''.join(c for c in t if not unicodedata.combining(c)))
def trouve(tokens,terme):
    cible=mots(terme);seq=[];inds=[]
    if not cible:return []
    for i,token in enumerate(tokens):
        for w in mots(token):seq.append(w);inds.append(i)
    return [inds[k+len(cible)-1] for k in range(len(seq)-len(cible)+1) if seq[k:k+len(cible)]==cible]
def normaliser(value,parents,line):
    if not parents or parents[-1]['p']==line['p'] or parents[-1].get('ecoute'):
        raise ValueError("Un signe d’écoute doit suivre la phrase d’un autre personnage.")
    if len(mots(line['text']))>5 or len(line['text'])>35:
        raise ValueError("Prévoir un signe d’écoute bref, limité à cinq mots.")
    if isinstance(value,str):value={'mot':value}
    if not isinstance(value,dict):
        raise ValueError('Le signe d’écoute requiert un mot repère.')
    mot=value.get('mot');decalage=value.get('decalage',.035)
    if not isinstance(mot,str) or not mot.strip() or len(mot)>45:
        raise ValueError('Préciser un mot ou un groupe de mots de la réplique précédente.')
    rep=trouve([parents[-1]['text']],mot)
    if not rep:
        raise ValueError(f'« {mot} » est absent de la réplique précédente.')
    if len(rep)>1:raise ValueError(f'« {mot} » revient plusieurs fois. Préciser le mot voisin.')
    if isinstance(decalage,bool) or not isinstance(decalage,(float,int)) or not math.isfinite(decalage) or abs(decalage)>.4:
        raise ValueError("Le décalage d’écoute doit être compris entre −400 et +400 ms.")
    quiet=value.get('dans_pause',False)
    if not isinstance(quiet,bool):raise ValueError('Le mode de pause doit être vrai ou faux.')
    out={'mot':mot.strip(),'decalage':round(decalage,5)}
    if quiet:out['dans_pause']=True
    return out
def caler(previous,d,v):
    """Accepter les doublages fiables. Sinon, laisser un tour de parole normal."""
    ref=previous.get('words',[]);i=trouve([z[0] for z in ref],v.get('mot',''))
    info={'type':'écoute','parent':previous['i'],**v,'place':False}
    def fail(raison):
        info['raison']=raison
        return None,info
    if len(i)!=1:return fail('mot non retrouvé dans le son')
    if previous['p']==d['p'] or previous.get('ecoute',{}).get('place'):return fail('même voix ou cumul')
    if previous.get('choix',{}).get('cer',0) is not None and (previous.get('choix',{}).get('cer') or 0)>.35:
        return fail('calage du texte incertain')
    mot,a,b=ref[i[0]]
    if b-a<.024 or a<previous['start']-.09 or b>previous['end']+.07:return fail('mot trop incertain')
    if d['end']>1.3:return fail('réaction trop longue')
    if d['end']<.07:return fail('réaction trop courte')
    at=round(b+v.get('decalage',.035),5)
    if v.get('dans_pause'):
        # Confirmer sur le montage courant que la pause et les mots s'accordent.
        # Le calcul de suggestion garde 25 ms. Une fois le son connu, conserver
        # au minimum 8 ms de part et d’autre de la zone vocale détectée.
        following=i[0]+1
        if following>=len(ref):return fail('dernier mot, pas de creux intérieur')
        spots=[]
        for begin,end in previous.get('pauses',[]):
            left=max(b,begin)+.008
            right=min(ref[following][1],end)-.008-d['end']
            if left>right:continue
            margin=min(.017,(right-left)/2)
            debut=min(right-margin,max(left+margin,at))
            if abs(debut-at)<=.27:spots.append((abs(at-debut),debut,left-.008,right+.008+d['end']))
        if not spots:return fail('aucune pause assez longue à cet endroit')
        _,new,left,right=min(spots)
        info.update(pause_s=[round(left,6),round(right,6)],ajustement=round(new-at,6))
        at=round(new,6)
    if at-previous['start']<.22 or previous['end']-at-d['end']<.155:
        return fail('pas assez de place avant la fin de la phrase')
    return at,{**info,'place':True,'repere_fin':b,'position':round(at-previous['start'],6),'duree_mere':round(previous['end']-previous['start'],6)}
def sous_titres(d,timecode):
    """Afficher les deux voix sans cues SRT superposés ni troncature du parent."""
    normal=[l for l in d['lines'] if not l.get('ecoute',{}).get('place')]
    doubles={l['ecoute']['parent']:l for l in d['lines'] if l.get('ecoute',{}).get('place')}
    rows=[]
    def ajouter(a,b,caption):
        if b-a<.015:return
        rows.append(f"{len(rows)+1}\n{timecode(a)} --> {timecode(b)}\n{caption}\n")
    for i,l in enumerate(normal):
        a=l['start'];b=min(d['duration'],l['end']+.09)
        if i+1<len(normal):b=min(b,normal[i+1]['start']-.005)
        titre=l['name']+' · '+l['text']
        c=doubles.get(l['i'])
        if c:
            u=max(a,c['start']-.015)
            v=min(b,max(c['end']+.06,c['start']+.54))
            if u-a<.34:u=a
            if b-v<.34:v=b
            ajouter(a,u-.004,titre)
            ajouter(u,v,titre+'\n'+c['name']+' · '+c['text'])
            ajouter(v+.004,b,titre)
        else:ajouter(a,b,titre)
    return '\n'.join(rows)

def adapter_au_creux(selection,options,force,archive):
    """Choisir une variante qui tient sans étirement. Une prise verrouillée reste prioritaire."""
    from mixage import prepare
    lines=selection['lines']
    for before,after in zip(lines,lines[1:]):
        i=after['i'];key=str(i);v=after.get('ecoute') or {}
        if not v.get('dans_pause') or key in archive or key in force or i in force:continue
        avant,_=prepare(before,options.get(str(before['i']),{}))
        possibles=[]
        for take in after['options']:
            if take.get('continuite'):continue
            signal,_=prepare({**after,'choix':take},options.get(key,{}))
            at,info=caler(avant,signal,v)
            if at is None:continue
            score=take['cout']+abs(info.get('ajustement',0))*12
            possibles.append((score,take['name'],take))
        if possibles:after['choix']=min(possibles,key=lambda u:(u[0],u[1]))[2]
