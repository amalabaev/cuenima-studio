"""Créer quatre voix fictives à partir d'une direction, sans enregistrement ni référence fournie."""
from __future__ import annotations
import sys,os,re,secrets,shutil,datetime as dt,argparse
from pathlib import Path
from atelier import identifiant,controle_id,verifier,propre,etat,lancer,Interruption,OUT,X
from regie import read,save
from distribution import CATALOGUE,CUSTOM,charger_catalogue,ajouter,table
from composer import seed
FOLDER=OUT.parent/'Voix'
def nom(s):return 'partenaire_'+controle_id(s)
def depot(s):return X/'studio'/(controle_id(s)+'-portrait.json')
def portrait(raw):
    verifier(isinstance(raw,dict),'Décris la voix à tester.')
    instruction=propre(raw.get('description'),254,'Description',True)
    texte=propre(raw.get('phrase'),119,'Réplique',True)
    verifier(len(instruction)>=14,'Précise un peu le timbre ou la manière de parler.')
    verifier(len(re.findall(r'[a-zA-ZÀ-ž]',texte))>=28 and len(texte.split())>=7,'Choisis une phrase de sept mots ou plus pour bien entendre le timbre.')
    verifier(not re.search(r'[()<>\[\]{}]',texte+instruction),'Évite les parenthèses, balises et crochets.')
    who=raw.get('p')
    verifier(who in ('I','L','M'),'Précise un rôle.')
    key=identifiant();lot=nom(key)
    trials=[]
    for pos,model in enumerate(('design','design','vox','vox'),1):
        extra={'temperature':(.89 if pos==1 else .96)} if model=='design' else {'steps':14,'cfg':2.18 if pos==3 else 1.98}
        trials.append(dict(id='essai_'+str(pos),model=model,scene=lot,p=who,line=pos,ref='',text=texte,original=texte,style=instruction,seed=seed(lot+str(pos)),**extra))
    save(depot(key),dict(id=key,description=instruction,phrase=texte,p=who))
    save(X/'studio'/(lot+'.json'),dict(version=1,takes=trials))
    return key
def audition(key):
    key=controle_id(key)
    os.environ['JV_SESSION']=key
    lot=nom(key);doc=read(depot(key))
    try:
        etat(key,2,'Préparation des voix fictives')
        lancer(key,'design',['voix.py',lot,'design','--batch','1'],6600)
        etat(key,39,'Deux propositions de Qwen prêtes · enregistrement de VoxCPM2')
        lancer(key,'vox',['voix.py',lot,'vox'],6700)
        etat(key,74,'Écoute de la phrase et mesure de la hauteur')
        lancer(key,'aligner',['aligner.py',lot],3800)
        lancer(key,'analyse',['mesurer.py',lot])
        import soundfile as sf
        from audition import balancer
        dossier=FOLDER/key
        dossier.mkdir(parents=True,exist_ok=True)
        takes=[]
        for take in read(X/'studio'/(lot+'.json'))['takes']:
            f=take['id']
            wave=X/'takes'/lot/(f+'.wav')
            info=read(X/'qualite'/lot/(f+'.json'))
            profil=read(X/'performance'/lot/(f+'.json'))
            y,q=balancer(wave)
            sf.write(dossier/(f+'.wav'),y,48000,subtype='PCM_16')
            warning=[]
            if not (.85<=info['end']-info['start']<=11.):warning.append('durée inhabituelle')
            if info['cer']>=.18:warning.append('prononciation à vérifier')
            if not profil.get('pitch'):warning.append('hauteur peu lisible')
            takes.append(dict(id=f,model=take['model'],hz=profil.get('pitch') or 0,warning=warning,heard=info['heard'][:200],cer=info['cer'],preview=f'Voix/{key}/{f}.wav'))
        save(dossier/'Audition.json',dict(**doc,essais=takes))
        etat(key,100,'Quatre voix à écouter',fin=True)
    except Interruption:
        etat(key,0,'Audition suspendue.')
    except Exception as exc:
        etat(key,0,'Audition interrompue.',fin=True,erreur=str(exc)[:280]);raise
def retenir(raw):
    key=controle_id(raw.get('id'))
    item=raw.get('take')
    verifier(isinstance(item,str) and re.fullmatch('essai_[1-4]',item),'Sélectionner un des quatre extraits.')
    act=propre(raw.get('label'),32,'Nom de la voix',True)
    verifier(re.fullmatch(r"[\wÀ-ž][\wÀ-ž ’'.-]{1,31}",act),'Choisis un nom simple de 2 à 32 caractères.')
    charger_catalogue()
    profile=read(FOLDER/key/'Audition.json')
    info=next(z for z in profile['essais'] if z['id']==item)
    ref=nom(key)+'/'+item
    known=next((k for k,v in CATALOGUE.items() if v[1]==ref),None)
    if known:return {'voice':known,'bank':table()}
    code='local'+secrets.token_hex(6)
    verifier(not any(act.casefold()==v[0].casefold() for v in CATALOGUE.values()),'Ce nom de voix est déjà utilisé.')
    freq=max(65.,min(420.,float(info['hz'] or 172.)))
    ajouter(code,(act,ref,profile['p'],freq),FOLDER/key/(item+'.wav'))
    return {'voice':code,'bank':table()}
def etapes(running):
    if running and not depot(running).is_file():running=''
    jobs=[]
    for p in sorted((X/'studio').glob('s*-portrait.json'),reverse=True):
        if len(jobs)>=24:break
        try:
            key=controle_id(p.stem[:-9])
            f=FOLDER/key/'Audition.json'
            st=X/'studio'/(key+'-etat.json')
            state=read(st) if st.exists() else dict(progress=0,detail='Préparation')
            doc=read(f) if f.exists() else read(p)
            jobs.append(dict(**doc,state=state,active=key==running))
        except (OSError,ValueError,KeyError):continue
    return {'running':running,'auditions':jobs,'bank':table()}
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('id')
    audition(ap.parse_args().id)
