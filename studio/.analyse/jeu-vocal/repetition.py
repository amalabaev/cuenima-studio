"""Une amorce jouée, puis coupée hors de la réplique. Produire et vérifier les deux séparément."""
from regie import read,save,X,safe,plain
from composer import seed,phrase
from jeu2 import ROLES,voice,GRILLE
from distribution import acteur,DEFAUT
import json,sys,os,re,argparse,hashlib
from pathlib import Path
from collections import defaultdict

# Petites phrases de jeu hors champ. Ce sont des indications d'interprétation publiques.
AMORCES={
 'conversation':["Ouais, attends.","Ah oui, tiens."], 'doute':["Euh… j'sais pas.","Tu crois ?"],
 'tendre':["Écoute, ça va aller.","Ah, je comprends."], 'fragile':["C'est pas si simple…","Ça me fait tout drôle."],
 'agacement':["Mais c'est pas possible !","Oh, tu sais quoi ?"],'sourire':["Ah ah, c'est génial !","Oh, mais oui !"],
 'appel':["Tu m'entends ?","Viens voir !"],'surprise':["Mais non !","Ah bon ?"],
 'confidence':["Chut… pas si fort.","Approche un peu."], 'retenue':["Bon, si tu veux.","Ouais, bien sûr."],
 'professionnel':["Oui, bien sûr.","Ah oui, tout à fait."],'ironique':["Ah, d'accord.","Ah, c'est malin, ça…"]}
def mini(l,previous=None):
    tone=l['direction']['ton']
    if l.get('amorce'):return l['amorce']
    # Un regard ou une reprise adaptée à la question qui précède.
    if previous and previous['p']!=l['p'] and previous['text'].rstrip().endswith('?') and tone=='conversation':
        return "Ah, pour ça ?"
    return AMORCES[tone][seed(l['text'])%2]
# Références de jeu synthétiques validées à l'écoute. Aucun fichier d'épisode requis au studio.
SECRETS={
    'I':('murmure/I_05_jeu','murmure/I_01_jeu','nuances/I_03_jeu'),
    'L':('murmure/L_05_jeu','murmure/L_01_jeu','nuances/L_01_jeu'),
    'M':('murmure/M_05_jeu','nuances/M_01_jeu','murmure/M_06_jeu')}
INTENTIONS={
    'I':{'agacement':'nuances/I_06_jeu','fragile':'nuances/I_05_jeu'},
    'L':{'appel':'nuances/L_07_jeu','fragile':'nuances/L_05_jeu','agacement':'nuances/L_06_jeu'},
    'M':{'appel':'nuances/M_06_jeu','fragile':'nuances/M_05_jeu'}}
# Reprises très contrastées. Écoute explicite avant adoption, sans changer l'orthographe livrée.
COULEURS={
'sourire':('laughing happily, delighted, chuckling, French speech','in French, laughing out loud with delight, bursts into a joyous giggle, smiling through the words'),
'agacement':('furious and shouting in French, angry, harsh, sharp attack','in French, shouting in anger, screaming with rage, loud and forceful'),
'confidence':('whispering very quietly, close to the ear, only a breath, in French','ASMR, extremely soft whisper, voiceless, whispering French in my ear'),
'fragile':('in French, sobbing, trying not to cry, tearful, shaky soft voice','sobbing hard, trembling and crying, trying to speak French through tears')}
def contrastes(d,l):
    ton=l.get('contraste')
    if not ton:return []
    p=l['p'];_,base,slot,hz=acteur(d,p)
    src=l['text'];shots=[]
    for j,style in enumerate(COULEURS[ton]):
        ref=base
        if ton=='confidence' and d['casting'][p]==DEFAUT[slot]:
            ref=SECRETS[slot][0 if j==0 else 2]
        t=re.sub(r"(?i)(\bqui\s+)as(?=\s+fait\b)",r"\g<1>a",src)
        if j and ton=='fragile':t=t.replace("toi qui","toi… qui",1)
        if j and ton in ('agacement','sourire') and t.endswith('?'):t+='!'
        uid=f"{d['id']}_{l['i']:02d}_b{10+j}"
        shots.append(dict(id=uid,scene=d['id'],line=l['i'],p=p,variant=10+j,direction=l['direction'],
            seed=seed(uid+'_contraste') if j else seed('meme_jeu_'+p),amorce='',texte_final=src,text=t,
            original=src,model='vox',ref=ref,style=style,strength=1.,steps=12,cfg=2.07,contraste=ton))
    return shots

def trials(names,lot,variants,adapter=None,restrict=None):
    jobs=[]
    for name in names:
        d=read(X/'scenario'/(safe(name)+'.plan.json'));previous=None
        for i,l in enumerate(d['lines'],1):
            p=l['p'];ti=l['text'];direct=l['direction'];tone=direct['ton']
            if restrict and i not in restrict.get(name,[]):previous=l;continue
            # Les modes à une seule lecture honorent aussi les choix explicites.
            # Conserver une prise directe et, si les deux sont demandés, une a4
            # qui associe le guide à l'amorce (a3 seul utilise son guide par défaut).
            variantes=tuple(variants)
            if variantes==('a1',) and 'casting' in d:
                if l.get('modele_jeu'):variantes+=('a2',)
                if l.get('amorce'):variantes+=('a4' if l.get('modele_jeu') else 'a3',)
            for variant in variantes:
                uid=f'{name}_{i:02d}_{variant}'
                stretch=variant[1:];k=int(stretch);engine=variant[0]
                opts={};text=ti;lead=''
                if 'casting' in d:
                    _,actor,s,hz=acteur(d,p)
                    designated=d['casting'][p]
                    anchor=actor
                    # Préserver le grain du personnage. Aucun emprunt de voix d'un autre profil.
                    style=actor
                    if designated==DEFAUT[s]:
                        if tone=='confidence':
                            if k in (2,3,4,6,8):anchor=SECRETS[s][(k-1)%3]
                            style=SECRETS[s][1]
                        else:
                            if s!='M':style=voice(GRILLE[s].get(tone,ROLES[s]))
                            style=INTENTIONS[s].get(tone,style)
                    if l.get('modele_jeu') and k in (2,4):
                        from distribution import guide
                        style=guide(l['modele_jeu'],designated)
                        anchor=actor
                else:
                    raise ValueError('Distribution manquante dans la scène')
                if engine=='a': # Qwen
                    opts=dict(model='qwen',ref=anchor,temperature=.88,stream=False)
                    if k in (2,3,6,8) or (k==4 and l.get('modele_jeu')):opts['guide']=style
                    if k in (1,2,4,6,7):text=phrase(ti,direct,1)
                    if k in (3,4,5,6,7):
                        lead=mini(l,previous)
                        if k in (5,7) and previous and previous['p']==p and len(previous['text'])<66:lead=previous['text']
                    if k in (4,6):opts['temperature']=.915
                    if k==0:opts.update(temperature=.805,stream=True)
                    if k==7:opts['stream']=True
                elif engine=='b': # VoxCPM2
                    opts=dict(model='vox',ref=anchor,steps=12,cfg=2.07,strength=1.)
                    if k in (2,4,6):opts['guide']=style
                    if k in (3,4,5,6):lead=mini(l,previous)
                    if k in (1,3,5):
                        emotion={'confidence':'whispering, quietly delighted' if 'joie' in l['jeu'] else 'soft clear whisper',
                            'appel':'calling out to the next room, excited, clear', 'sourire':'with laughter, holding a giggle, close-miked',
                            'tendre':'warm, speaking softly, touched', 'surprise':'delighted surprise, a gasp of joy',
                            'ironique':'little chuckle, amused but very dry','agacement':'frustrated and quick, slightly louder',
                            'retenue':'keeping a straight face, a little lower','doute':'hesitant, conversational'}
                        opts.update(style=emotion.get(tone,'conversational French, relaxed'))
                    if k==0:opts.update(strength=0.)
                else:raise ValueError(variant)
                if engine=='b' and 'casting' in d and opts.get('style') and len(ti)<23:
                    opts['style']='spoken in French, '+opts['style']
                if lead:
                    if not lead.endswith(('.','!','?','…')):lead+='.'
                    recorded=lead+' '+text
                    original=lead+' '+ti
                else:recorded=text;original=ti
                if len(recorded)>218:continue
                jobs.append(dict(id=uid,scene=name,line=i,p=p,variant=k,direction=direct,seed=seed(uid+'_'+lot),amorce=lead,texte_final=ti,original=original,text=recorded,**opts))
                base_prise=jobs[-1]
                if engine in ('a','b') and k==1 and l.get('lier') and 'casting' in d:
                    from continuite import double
                    jobs.append(double(d,l,engine,lot))
                if engine=='b' and k==1 and l.get('pilotage_vox') and 'b7' not in variants:
                    from pilotage_vox.pont import variante
                    bonus=variante(d,l,base_prise,acteur)
                    if bonus is not None:jobs.append(bonus)
                if engine=='b' and k==1 and l.get("contraste") and "casting" in d:jobs.extend(contrastes(d,l))
            previous=l
    body={'version':2,'takes':jobs}
    if adapter:body['adapter']={'run':adapter,'checkpoint':'best'}
    dest=X/'studio'/(safe(lot)+'.json')
    if dest.exists() and read(dest)!=body:raise ValueError('ne pas réutiliser un autre lot')
    save(dest,body);print(lot,len(jobs),'prises dont',sum(bool(j['amorce']) for j in jobs),'avec amorce')
    return body
def isoler(lot,dest):
    import numpy as np,soundfile as sf
    from aligner import signature,core,bounds
    out=X/'takes'/safe(dest);out.mkdir(parents=True,exist_ok=True)
    meta=read(X/'studio'/(safe(lot)+'.json'))
    review=[]
    for j in meta['takes']:
        uid=j['id']
        src=X/'takes'/lot/(uid+'.wav');f=X/'qualite'/lot/(uid+'.json')
        if not f.exists() or not src.exists():continue
        document=read(src.with_suffix('.json'))
        a=read(f);lead=j['amorce'];sent=j['texte_final']
        if a['sig']!=signature(src,a['text']):raise ValueError(src)
        y,sr=sf.read(src,dtype='float32')
        if document.get('phrases') and document.get('variant')==9:
            from continuite import decouper
            review.extend(decouper(document,y,sr,a,out,lot));continue
        kept=True;why='prise complète'
        count=0;cut=0;edge=None
        if lead:
            # Le premier caractère de la cible et le dernier de l'amorce sont
            # contraints par Viterbi. Refus si la transition reste ambiguë.
            ids=[k for k,(c,t) in enumerate(a['marks']) if core(c)]
            n=len(core(lead))
            if not n or len(ids)<=n or a['cer']>.37:
                review.append(dict(id=uid,rejet='transcription incertaine ou incomplète'));continue
            last=a['marks'][ids[n-1]][1];first=a['marks'][ids[n]][1]
            # Chercher le point de plus basse énergie. À défaut de silence, ne rien publier.
            radius=round(.012*sr)
            left=round((last+.012)*sr);right=round((first-.036)*sr)
            block=round(.0025*sr)
            if right-left<block:
                review.append(dict(id=uid,rejet='enchaînement sans marge de coupe'));continue
            candidates=np.arange(left,right+1,block,dtype=int)
            energy=np.cumsum(np.r_[0.,y.astype(np.float64)**2])
            gain=np.sqrt(np.maximum(0,(energy[np.minimum(len(y),candidates+radius)]-energy[np.maximum(0,candidates-radius)])/(2*radius)))
            typical=max(1e-7,float(np.quantile(abs(y),.94)))
            rel=20*np.log10(np.maximum(1.e-6,gain/typical))
            dist=abs(candidates/sr-(first-.104))
            k=int(np.argmin(np.maximum(-49.,rel)+np.minimum(15.,dist*42)))
            if rel[k]>-24.5:
                review.append(dict(id=uid,rejet='pas de silence distinct',silence_db=round(float(rel[k]),1)));continue
            cut=int(candidates[k]);edge=round(float(rel[k]),2)
            y=y[cut:].copy()
            n=min(len(y),int(.008*sr))
            y[:n]*=np.sin(np.linspace(0,np.pi/2,n,dtype='float32'))**2
            why='amorce retirée au creux acoustique'
        if len(y)<sr*.15:review.append(dict(id=uid,rejet='trop court'));continue
        from atelier2.expression.rendu import traiter
        y,souffle=traiter(y,sr,document,a,cut/sr)
        target=out/(uid+'.wav')
        record=dict(document,origin=lot,origin_sig=a['sig'],text=sent,original=sent,cut=round(cut/sr,6),duration=len(y)/sr,
                    peak=float(abs(y).max()),transition_db=edge)
        identique=not lead and not cut and not souffle and a['text']==sent
        if souffle:record.update(souffle_jeu=souffle)
        if target.exists():
            if read(target.with_suffix('.json'))!=record:raise ValueError('conflit de prise '+uid)
        else:
            tmp=target.with_suffix('.nouveau')
            if identique:
                import shutil
                shutil.copyfile(src,tmp)
            else:sf.write(tmp,y,sr,format='WAV',subtype='FLOAT')
            save(target.with_suffix('.json'),record)
            tmp.replace(target)
        if identique and signature(target,sent)==a['sig']:
            # Même voix, même texte et même empreinte. Utiliser le contrôle déjà fait.
            calage=X/'qualite'/dest/(uid+'.json')
            if not calage.exists() or read(calage).get('sig')!=a['sig']:save(calage,a)
        review.append(dict(id=uid,debut=record['cut'],action=why))
    save(X/'studio'/(safe(dest)+'-coupes.json'),review)
    print(dest,'retenues',sum('rejet' not in s for s in review),'à écarter',sum('rejet' in s for s in review))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('lot');p.add_argument('scenes',nargs='*')
    p.add_argument('--essais',nargs='+');p.add_argument('--adapter')
    p.add_argument('--extraire')
    args=p.parse_args()
    if args.extraire:isoler(args.lot,args.extraire)
    else:trials(args.scenes,args.lot,args.essais,args.adapter)
