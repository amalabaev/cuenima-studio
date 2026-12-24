"""Mise en place de dialogues. Montage non destructif des silences, pistes sèches et salle stéréo."""
from garde import ROOT as X,env
env()
import sys,os,json,math,re,argparse
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal
from regie import read,save,safe,plain,NAMES
from aligner import audio,bounds,signature
from master import master,db,amp,wav,SR
from selection import clip
from atelier2.lieux import stems
from prosodie_fr import sculpter
sys.path.insert(0,str(X/'timing'))
import rythme
def sec(n):return round(n/SR,6)
def samples(t):return int(round(SR*t))
def fader(y,n):
    n=min(len(y)//2,n)
    if n>1:
        ramp=np.sin(np.linspace(0,np.pi/2,n,dtype='float32'))**2
        y[:n]*=ramp;y[-n:]*=ramp[::-1]
    return y
def placement(l,mode,params):
    d=l['direction'];tone=d['ton'];p=l['p'];jeu=plain(l.get('jeu',''))
    pos={'I':(-.20,1.00,12.),'L':(.19,1.08,-18.),'M':(.29,1.42,-14.)}
    pan,dist,angle=pos[p]
    occlusion=0.;whisper=tone=='confidence'
    if whisper:dist=.65;angle*=1.28
    if tone=='appel' and re.search('depuis|loin|autre cote',jeu):dist=2.36;angle*=1.42
    if 'derriere' in jeu:occlusion=.25
    if 'micro' in jeu and whisper:angle*=1.65
    if mode=='brut':whisper=False
    loc=dict(pan=pan,distance=dist,angle=angle,whisper=whisper,occlusion=occlusion)
    for opt in (l.get('espace',{}),params.get('espace',{})):
        for k,v in opt.items():
            if k not in {'distance','pan','angle','height','whisper','occlusion','end_distance','end_pan','end_angle','end_height','end_occlusion','motion'}:raise ValueError(k)
            loc[k]=v
    return loc
def active(x):
    n=round(.02*SR)
    a=np.pad(x,(0,(-len(x))%n))
    power=(a.reshape(-1,n)**2).mean(1)
    keep=power>np.quantile(power,.93)*.0138
    if not keep.any():raise ValueError('prise muette')
    return db(float(np.sqrt(power[keep].mean())))
def raccourcir(y,q,line,params,enable):
    # La coupe est située entièrement dans le creux acoustique, à distance des consonnes.
    # Les indices CTC sont convertis par exactement la même fonction de temps.
    cuts=[];style=line['direction']
    user=params.get('silences',{})
    if enable:
        for k,(a,b) in enumerate(q['pauses'],1):
            i,j=map(samples,(a,b));length=j-i
            cap={'posé':.365,'coulé':.29,'hésitant':.475,'vif':.19}[style['rythme']]
            if '…' in line['text']:cap+=.08
            explicit=str(k) in user
            # Les bornes de saisie ne concernent que les durées éditées.
            if not explicit and (line.get('garder_pauses') or params.get('garder_pauses')):continue
            target=float(user.get(str(k),cap))
            if not .08<=target<=5:raise ValueError('pause hors plage')
            if not explicit and length<samples(target+.085):continue
            remove=length-samples(target);center=round((i+j)/2)
            if abs(remove)<samples(.025):continue
            if remove<0:
                cuts.append((center,center,abs(remove)))
            else:
                x0=center-remove//2;x1=x0+remove
                if x0<i+samples(.034) or x1>j-samples(.034):raise ValueError('pas de marge de coupe')
                cuts.append((x0,x1,0))
    def clock(t):
        f=samples(t)
        return sec(f+sum(pad-min(f-l,r-l) for l,r,pad in cuts if f>=l))
    for a,b,g in reversed(cuts):
        head=y[:a].copy();tail=y[b:].copy();ramp=np.linspace(1.,0.,samples(.009),dtype='float32')
        head[-len(ramp):]*=ramp;tail[:len(ramp)]*=ramp[::-1]
        y=np.concatenate([head,np.zeros(g,dtype='float32'),tail])
    return y,clock,[dict(debut=sec(a),fin=sec(b),ajout=sec(g)) for a,b,g in cuts]
def prepare(line,params,mode='jeu'):
    lot,key=line['choix']['name'].split('/');lot=safe(lot);key=safe(key)
    file=X/'takes'/lot/(key+'.wav')
    q=read(X/'qualite'/lot/(key+'.json'))
    if q.get('sig')!=signature(file,q['text']):raise ValueError('prise modifiée après calage')
    y=audio(file);n=len(y)
    from atelier2.calage import ajuster
    q=ajuster(q,y,SR)
    souffle={}
    if mode=='jeu' and params.get('respiration'):
        from souffle_fr import adoucir_souffles
        y,souffle=adoucir_souffles(y,SR,q,**params['respiration'])
    focus={}
    if mode=='jeu' and (params.get('accent') or line.get('accent')):
        from appui_fr import accentuer_mot
        key_focus=params.get('accent') or line['accent']
        if isinstance(key_focus,str):key_focus=dict(mot=key_focus)
        y,focus=accentuer_mot(y,SR,q,**key_focus)
    y,ts,cuts=raccourcir(y,q,line,params,mode=='jeu')
    core0,core1=samples(ts(q['start'])),samples(ts(q['end']))
    # The English 16 kHz aligner pads its last resampling frame and rounds to
    # 0.1 ms. Never let a fractional tail exceed the real 48 kHz buffer.
    if str(q.get('alignment') or '').startswith('en-') and 0 < core1-len(y) <= 5:
        core1=len(y)
    begin=max(0,core0-samples(float(params.get('avant',.088))))
    finish=min(len(y),core1+samples(float(params.get('apres',.15))))
    if not 0<=begin<=core0<core1<=finish<=len(y):raise ValueError('bords invalides')
    z=y[begin:finish].astype('float32',copy=True)
    info={'corrige':False}
    amount=0. if mode!='jeu' or line['direction']['ton']=='confidence' else float(params.get('appuis',.63))
    if amount>0:z,info=sculpter(z,SR,intensite=amount)
    z=fader(z,min(samples(.006),max(80,core0-begin),max(80,finish-core1)))
    # Filtre coupe-bas discret, gain constant pour la réplique, pas de compression temporelle.
    z=signal.sosfilt(signal.butter(2,58,btype='highpass',fs=SR,output='sos'),z).astype('float32')
    tone=line['direction']['ton']
    offset={'confidence':-3.1,'tendre':-1.,'fragile':-1.75,'retenue':-1.05,'agacement':.45,'appel':1.35,'sourire':.25}.get(tone,0.) if mode=='jeu' else 0.
    gain=float(params.get('gain',0.)) if mode=='jeu' else 0.
    if not -10<=gain<=10:raise ValueError('gain hors plage')
    z*=amp(-20.9+offset+gain-active(z))
    # Portes acoustiques et annotations locales, origine sur l'attaque réelle.
    def local(t):return sec(samples(ts(t))-core0)
    meta=dict(i=line['i'],p=line['p'],name=NAMES[line['p']],text=line['text'],jeu=line.get('jeu',''),prise=lot+'/'+key,choix={k:line['choix'][k] for k in ('modele','cer','revoir','signaux')},
          direction=line['direction'],start=0.,end=sec(core1-core0),dry_start=sec(begin-core0),dry_duration=sec(len(z)),
          marks=[[c,local(t)] for c,t in q['marks']],words=[[w,local(a),local(b)] for w,a,b in q['words']],pauses=[[local(a),local(b)] for a,b in q['pauses']],
          edits=cuts,appuis=info,accent=focus,souffle=souffle,espace=placement(line,mode,params))
    if line['choix'].get('core'):
        meta.update(language=line.get('language','fr'),core=line['choix']['core'],
                    alignment=q.get('alignment','fr-ctc'),estimated=q.get('estimated',False))
    canal=params.get('canal',line.get('canal','direct'))
    if mode=='jeu' and canal=='telephone':meta['canal']=canal
    geste=params.get('geste',line.get('geste'))
    if geste and mode=='jeu':meta['geste']=geste
    return meta,z
def gap(previous,line,hist,mode,params):
    if not previous:return round(float(params.get('depart',.237)),4),dict(type='départ')
    same=previous['p']==line['p'];dd=previous['end']-previous['start'];dn=line['end']
    style=line['direction'];kind=style['entree']
    if mode!='jeu':return .34,dict(type='fixe')
    inputs=[previous['text'],line['text'],dd,dn]
    kw={'history':hist[-6:],'same_speaker':same}
    info=rythme.predict(*inputs,**kw)
    quant={'interruption':.20,'enchaîné':.47,'attente':.635,'suspendu':.92}.get(kind,.5)
    if style['rythme']=='vif' and kind=='enchaîné':quant-=.10
    if same and kind=='enchaîné':quant=.56
    raw=rythme.quantile(*inputs,p=quant,**kw)
    lo,hi={'interruption':(-.117,.021),'enchaîné':(.037,.31),'attente':(.218,.53),'suspendu':(.82,1.36)}[kind]
    if same:lo=max(.13,lo);hi=max(.19,hi)
    lo=max(lo,.07-min(dd,dn))
    if lo<0 and previous['words']:
        w,a,b=previous['words'][-1];lo=max(lo,-max(0.,(b-a)*.37))
        if len(previous['words'])<2:lo=max(lo,-.045)
    v=clip(lo,raw,max(lo,hi));reason='modèle et direction'
    if 'gap' in params:
        v=float(params['gap']);reason='choix au montage'
        if not math.isfinite(v) or v<-.38 or v>6.:raise ValueError('entrée hors plage')
        borne=max(.065-min(dd,dn),.085 if same else -.38)
        if v<borne:
            info['demande']=v;info['limite']='marge de fin de réplique'
            v=borne
    return round(v,4),dict(type=kind,mode=reason,quantile=round(quant,3),proposition=round(raw,4),**info)
def global_clock(d,start):
    t0=samples(start)
    def f(t):return sec(t0+samples(t))
    for k in ['start','end','dry_start']:d[k]=f(d[k])
    if d.get('respiration_jeu'):
        from atelier2.respirer import decalage
        decalage(d,start,SR)
    d['marks']=[[w,f(t)] for w,t in d['marks']]
    d['words']=[[w,f(t),f(u)] for w,t,u in d['words']]
    d['pauses']=[[f(t),f(u)] for t,u in d['pauses']]
def timeline(plan,mode,folder,settings,*,preparer=None,sauver_directs=True):
    """Un seul calcul d'entrées pour les prises finales et les préécoutes sans calage."""
    preparer=preparer or prepare
    history=[];previous=None;events=[];lines=[]
    for line in plan['lines']:
        opts=settings.get(str(line['i']),{})
        d,z=preparer(line,opts,mode)
        jeu=(line.get('choix') or {}).get('expression')
        demande=line.get('expression') or line.get('expression_auto')
        if demande:d['demande_jeu']=dict(demande)
        if jeu:d['expression']=dict(jeu)
        if mode=='jeu' and line.get('jeu_air'):
            from atelier2.respirer import ajouter
            z=ajouter(d,z,line,line['jeu_air'],SR)
        d['name']=plan.get('personnages',{}).get(line['p'],d['name'])
        t0=None
        signe=opts.get('ecoute',line.get('ecoute'))
        if mode=='jeu' and signe and previous:
            from signe_ecoute import caler
            t0,d['ecoute']=caler(previous,d,signe)
        en_parallele=t0 is not None
        if en_parallele:
            dt=round(t0-previous['end'],6)
            info=dict(type='écoute',mode='mot repère')
        else:
            # Pour un tour normal après une réaction repoussée, garder une marge si l'acteur est le même.
            if previous and previous.get('ecoute') and 'gap' in opts and previous['p']==d['p']:
                opts={**opts,'gap':max(opts['gap'],.085)}
            dt,info=gap(previous,d,history,mode,opts)
            t0=dt+(previous['end'] if previous else 0.)
        if lines:
            # Une réponse volontairement anticipée doit laisser au même acteur
            # le temps de terminer son propre signe d'écoute. Ne jamais inverser les départs.
            earliest=max(lines[-1]['start']+.015,
                         max((l['end']+.085 for l in lines if l['p']==d['p']),default=0.))
            if earliest>t0+1e-6:
                info['recalage_s']=round(earliest-t0,6)
                t0=earliest;dt=round(t0-previous['end'],6)
                if en_parallele:
                    if t0+d['end']>previous['end']-.095 or (d['ecoute'].get('pause_s') and t0+d['end']>d['ecoute']['pause_s'][1]-.008):
                        en_parallele=False
                        d['ecoute'].update(place=False,raison='prise rapprochée du même personnage')
                        dt,info=gap(previous,d,history,mode,opts)
                        t0=max(earliest,previous['end']+dt)
                        dt=round(t0-previous['end'],6)
                    else:
                        d['ecoute'].update(position=round(t0-previous['start'],6),recalage_s=info['recalage_s'])
        if (not en_parallele and (d.get('respiration_jeu') or
                previous and previous.get('respiration_jeu'))):
            from atelier2.respirer import caler
            t0,dt=caler(d,t0,previous,dt,lines,info)
        global_clock(d,t0)
        if d.get('accent'):
            from atelier2.expression.appui import repere as repere_accent
            accent=repere_accent(d)
            if accent:d['repere_appui']=accent
        if jeu or demande:
            from atelier2.expression import repere_jeu
            if jeu:
                repere=repere_jeu(d)
                if repere:d['repere_jeu']=repere
            elif demande:
                # Le texte indique une bascule. La prise retenue a pu être
                # enregistrée, directe ou importée sans pilotage vocal.
                repere=repere_jeu(dict(d,expression=demande))
                if repere:d['repere_demande']=repere
        if d['dry_start']<0:raise ValueError('attaque négative')
        if previous and not en_parallele and d['p']!=previous['p']:history.append(dt)
        d['gap']=dt;d['rythme']=info
        if sauver_directs:
            dry=folder/'dry'/('%02d-%s.wav'%(d['i'],d['p']))
            wav(dry,z,False)
            d['dry']=str(dry)
        events.append(dict(start=d['dry_start'],audio=z,speaker=d['p'],**d['espace']))
        lines.append(d)
        if not en_parallele:previous=d
    total=sec(samples(max(l['dry_start']+l['dry_duration'] for l in lines)+float(settings.get('tail',.55))))
    return dict(id=plan['id'],title=plan['title'],scene=plan['scene'],context=plan.get('context',''),mode=mode,duration=total,sr=SR,lines=lines),events
def timecode(t):
    n=max(0,int(round(t*1000)))
    return '%02d:%02d:%02d,%03d'%(n//3600000,n//60000%60,n//1000%60,n%1000)
def subs(d):
    if any(l.get('ecoute',{}).get('place') for l in d['lines']):
        from signe_ecoute import sous_titres
        return sous_titres(d,timecode)
    # SRT pour les lecteurs sans prise en charge de chevauchements.
    rows=[]
    for i,l in enumerate(d['lines']):
        z=l['end']+.09
        if i<len(d['lines'])-1:z=min(z,d['lines'][i+1]['start']-.005)
        rows.append(f"{i+1}\n{timecode(l['start'])} --> {timecode(z)}\n{l['name']} · {l['text']}\n")
    return '\n'.join(rows)
def dry_bus(events,duration,who=None):
    n=samples(duration)
    x=np.zeros(n,dtype='float32')
    for e in events:
        if who and e['speaker']!=who:continue
        u=samples(e['start']);v=e['audio']
        x[u:u+len(v)]+=v
    return x
def read_events(tl):
    return [dict(start=d['dry_start'],audio=audio(d['dry']),speaker=d['p'],**d['espace']) for d in tl['lines']]
def render(tl,events,path,scene,stems_out=False,options=None):
    settings=options or {}
    if scene=='sec':
        mono=dry_bus(events,tl['duration']);y=np.stack([mono,mono],axis=1)
    else:
        from perspective import appliquer,objets
        from atelier2.regie_son import separer
        fx,niveau=separer(settings)
        tracks=stems(appliquer(events,tl['lines'])+objets(tl['lines'],SR,niveau),tl['duration'],scene,SR,**fx)
        y=sum(tracks.values())
        if stems_out:
            for k,x in tracks.items():wav(path.parent/'stems'/(k+'.wav'),x,False)
    if len(y)!=samples(tl['duration']):
        if abs(len(y)-samples(tl['duration']))>1:raise ValueError('longueur du décor')
        y=np.pad(y,((0,1),(0,0)))[:samples(tl['duration'])]
    y,meta=master(y)
    wav(path,y)
    return meta
def mix(dossier,noms,mode='jeu',destination=None,settings=None,ambiances=None,keep=False):
    for s in noms:
        plan=read(X/'selection'/safe(dossier)/(safe(s)+'.json'))
        folder=X/'audio'/safe(destination or dossier)/s
        params=(settings or {}).get(s,{})
        tl,events=timeline(plan,mode,folder,params)
        if keep:
            for p in dict.fromkeys(l['p'] for l in tl['lines']):
                wav(folder/'stems'/('acteur-'+p+'.wav'),dry_bus(events,tl['duration'],p),False)
        stats={}
        for place in dict.fromkeys(ambiances or ['sec',plan['scene']]):
            stats[place]=render(tl,events,folder/(safe(place)+'.wav'),place,keep and place==plan['scene'],params.get('acoustique',{}))
        tl['masters']=stats
        save(folder/'timeline.json',tl)
        (folder/'dialogue.srt').write_text(subs(tl),encoding='utf-8-sig')
        print(s,round(tl['duration'],2),'s · relais',', '.join(str(round(l['gap'],2)) for l in tl['lines'][1:]),'· LUFS',[v['lufs'] for v in stats.values()],flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('tag');p.add_argument('scenes',nargs='+')
    p.add_argument('--mode',choices=('jeu','brut'),default='jeu');p.add_argument('--sortie')
    p.add_argument('--options',type=Path);p.add_argument('--ambiances',nargs='+');p.add_argument('--pistes',action='store_true')
    a=p.parse_args();mix(a.tag,a.scenes,a.mode,a.sortie,read(a.options) if a.options else None,a.ambiances,a.pistes)
