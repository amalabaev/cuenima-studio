"""Repères facultatifs pour le partenaire. Aucun changement du son, du texte ou du jeu."""
from pathlib import Path
import csv,hashlib,json,math,os
from ecoute_active.kit import proposer
from signe_ecoute import caler,trouve
def partenaire(tl):
    lignes=tl['lines'];distribution={l['p'] for l in lignes}
    mapping={}
    # Un duo suffit à déduire le partenaire. En groupe garder le voisin qui reprend la parole.
    for i,l in enumerate(lignes):
        if l.get('ecoute'):continue
        if i+1<len(lignes) and lignes[i+1].get('ecoute'):continue
        if len(distribution)==2:
            mapping[l['i']]=next(p for p in distribution if p!=l['p'])
        elif i+1<len(lignes) and lignes[i+1]['p']!=l['p']:
            mapping[l['i']]=lignes[i+1]['p']
    return mapping
def mot(l,n):
    words=[w[0] for w in l['words']]
    for k in range(1,min(n,5)+1):
        fragment=' '.join(words[n-k:n])
        if len(fragment)<=45 and trouve(words,fragment)==[n-1] and len(trouve([l['text']],fragment))==1:
            return fragment
def signature(tl):
    x=[(l['i'],l['p'],l['start'],l['end'],l.get('words',[])) for l in tl['lines']]
    return hashlib.sha256(json.dumps(x,ensure_ascii=True,separators=(',',':')).encode('utf8')).hexdigest()
def propositions(tl):
    rows={l['i']:l for l in tl['lines']};listen=partenaire(tl)
    output=dict(version=1,signature=signature(tl),convention="Une seconde vaut 48 000 échantillons. Première image numérotée 1. Chaque proposition est indépendante. Aucun son ajouté.",items=[])
    if not listen:return output
    for mode in ('geste','prudent'):
        try:c=proposer(tl,listener=listen,mode=mode,fps=30)
        except (KeyError,TypeError,IndexError,ValueError) as e:
            output['note']='Repères de mot incomplets ou mal ordonnés. Suggestions suspendues.'
            return output
        for r in c['candidates']:
            n=r['line'];l=rows[n]
            if n not in listen or listen[n]!=r['listener']:continue
            if (l.get('choix',{}).get('cer') or 0)>.35:continue
            wave=r['start_sample']/48000.
            item=dict(i=n,personnage=r['listener'],parole=l['p'],t=round(wave,6),echantillon=r['start_sample'],
                      type='regard' if mode=='geste' else 'pause',zone=r['onset_range_s'],
                      image24=1+math.floor(wave*24+.5),image30=r['frame_1'])
            num=r.get('during_word_1') or r.get('after_word_1')
            if num:item['mot']=l['words'][num-1][0]
            if mode=='prudent':
                if not num:continue
                m=mot(l,num)
                if not m:continue
                delta=round(wave-l['words'][num-1][2],5)
                if abs(delta)>.4000:continue
                start,_=caler(l,dict(p=listen[n],end=r['duration_s']),dict(mot=m,decalage=delta))
                if start is None or abs(start-wave)>.0001:continue
                item.update(mot=m,decalage=delta,duree=r['duration_s'],zone_calme=r['quiet_range_s'])
            if not l['start']<=wave<l['end']:continue
            output['items'].append(item)
    output['items'].sort(key=lambda x:x['t'])
    return output
def deposer(tl,path):
    path=Path(path);path.mkdir(exist_ok=True,parents=True)
    obj=propositions(tl)
    obj['chronologies']={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in (path/'timeline.json',path/'timeline-30.json') if f.is_file()}
    from regie import save
    save(path/'Partenaire.json',obj)
    dest=path/'Partenaire.csv';temp=dest.with_suffix('.csv.part')
    with temp.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f,delimiter=';')
        w.writerow('ligne qui_parle partenaire option secondes image_24 image_30 duree_max_ms declencheur delai_ms'.split())
        for r in obj['items']:
            term=r.get('mot','')
            if term.lstrip().startswith(('+','-','=','@')):term="'"+term
            w.writerow([r['i'],r['parole'],r['personnage'],r['type'],f"{r['t']:.6f}".replace('.',','),r['image24'],r['image30'],round(1000*r['duree']) if 'duree' in r else '',term,round(1000*r['decalage']) if 'decalage' in r else ''])
    temp.replace(dest)
    return obj
