"""Application à la demande. Sur la boucle locale, session éphémère, aucun envoi externe."""
import http.server as hs,urllib.parse as urlp,webbrowser as web,threading,os,sys,json,re,subprocess as sp
import time,mimetypes,datetime as dt,secrets,argparse,traceback,math,stat
from pathlib import Path
from garde import env,ROOT as X
env()
from atelier import preparer,OUT,etat,montage_pret,controle_id,read,save,PRESETS,normaliser,verifier
from atelier2 import revision
from atelier2.moteurs import exiger,diagnostic as diagnostic_moteurs
O=OUT.parent
LEGER=os.environ.get('CUENIMA_LEGER')=='1'
PROG=X/'studio'
LOCK=threading.Lock()
SESSION=secrets.token_urlsafe(24)
CURRENT={'id':'','proc':None,'last':time.monotonic()}

def interruption_lecture(n):
    return ('Préécoute interrompue. Relancer la lecture. Si le problème persiste, consulter '
            f'.analyse/jeu-vocal/temp/maquettes/{n}/calcul.log.')

def actif():
    p=CURRENT['proc']
    if not p:return ''
    code=p.poll()
    n=CURRENT['id']
    if code is None:return n
    # Sous LOCK, libérer la tâche terminée même si son dernier état est illisible.
    CURRENT.update(proc=None,id='')
    try:
        if n.startswith('e'):
            from atelier2.maquette import arret_inattendu
            arret_inattendu(n,interruption_lecture(n))
            return ''
        if n.startswith('s') and revision.en_attente(n):
            try:revision.recuperer(n)
            except (ValueError,OSError,KeyError,RuntimeError) as exc:
                print('Montage à vérifier',n,sans_secret(exc),flush=True)
        if code:
            path=PROG/(n+'-etat.json')
            try:dernier=lecture(path) if path.is_file() else {}
            except (FileNotFoundError,UnicodeDecodeError,json.JSONDecodeError):dernier={}
            if not isinstance(dernier,dict) or not dernier.get('fin'):
                etat(n,0,'Le moteur s’est arrêté. Vérifier le journal.',fin=True,erreur='Arrêt inattendu')
    except (ValueError,OSError,KeyError,RuntimeError,TypeError) as exc:
        print('État à vérifier',n,sans_secret(exc),flush=True)
    return ''
def sans_secret(u):
    # Les journaux locaux restent sur le disque.
    return str(u).replace(SESSION,'…').replace(str(X),'sources')
def lecture(p):
    data=None
    for _ in range(4):
        try:data=read(p);break
        except PermissionError:time.sleep(.1)
    if data is None:raise ValueError('Fichier indisponible')
    return data

def lancer_tache(ident,cli,journal):
    """Sous LOCK. Seul un processus effectivement lancé réserve la séance."""
    verifier(CURRENT['proc'] is None,'Une lecture ou un rendu est déjà en cours.')
    flags=getattr(sp,'CREATE_NO_WINDOW',0)|getattr(sp,'BELOW_NORMAL_PRIORITY_CLASS',0)
    proc=None
    try:
        with journal.open('ab') as sortie:
            proc=sp.Popen(cli,cwd=X,stdin=sp.DEVNULL,stdout=sortie,stderr=sp.STDOUT,creationflags=flags)
            CURRENT.update(proc=proc,id=ident)
    except (OSError,ValueError,sp.SubprocessError,MemoryError) as exc:
        if proc is not None:return  # Le processus a démarré avant la fermeture du journal.
        lecture_cpu=ident.startswith('e')
        action='la préécoute' if lecture_cpu else 'le moteur'
        message=f'Impossible de lancer {action}. Vérifier le dossier de travail et l’installation de Python, puis réessayer.'
        if isinstance(exc,MemoryError):message=f'Mémoire insuffisante pour lancer {action}. Fermer des applications et réessayer.'
        elif isinstance(exc,OSError) and exc.errno:message+=f' Erreur système {getattr(exc,"winerror",None) or exc.errno}.'
        try:
            if lecture_cpu:
                from atelier2.maquette import arret_inattendu
                arret_inattendu(ident,message)
            else:etat(ident,0,message,fin=True,erreur=message)
        except (OSError,ValueError,RuntimeError):
            pass  # Un dossier inaccessible ne doit pas masquer la cause du refus.
        raise RuntimeError(message) from exc

def nouvel_essai(key,remix=False):
    controle_id(key)
    if actif():raise ValueError('Une création est déjà en cours. Attendre la fin du mixage.')
    log=X/'logs'/(key+'-app.log')
    if not (PROG/(key+'-projet.json')).is_file():raise ValueError('Travail introuvable')
    if revision.en_attente(key):revision.recuperer(key)
    if not revision.en_attente(key) and (OUT/key/'Choix.json').is_file() and not montage_pret(OUT/key):
        raise ValueError('Choix existants, montage incomplet. Restaurer les fichiers manquants avant de le réviser.')
    save(PROG/(key+'-pause.json'),{'pause':False})
    etat(key,0,'En attente du moteur')
    remix = remix or revision.en_attente(key) or all(
        (OUT/key/nom).is_file() for nom in ('Choix.json','Distribution.json'))
    cli=[sys.executable,'-B','-u',str(X/'atelier.py'),'--remonter' if remix else '--reprendre',key]
    lancer_tache(key,cli,log)
    return {'id':key,'pending':True}
def essai_voix(doc):
    from fabrique import portrait,depot
    if not (X/'recherche/design-qwen3-17/model.safetensors').is_file():
        raise ValueError('Le modèle VoiceDesign manque. Préparer le profil tout selon le README du kit.')
    if actif():raise ValueError('Un enregistrement est déjà en cours.')
    key=controle_id(doc['id']) if doc.get('id') else portrait(doc)
    verifier(depot(key).is_file(),'Audition inconnue.')
    save(PROG/(key+'-pause.json'),{'pause':False})
    etat(key,0,'Quatre voix en préparation')
    lancer_tache(key,[sys.executable,'-B','-u',str(X/'fabrique.py'),key],X/'logs'/(key+'-fabrique.log'))
    return {'id':key}
def audition_en_cours():
    from fabrique import etapes
    with LOCK:
        run=actif()
        # L’écoute rapide possède son propre identifiant, différent des auditions.
        data=etapes('' if run.startswith('e') else run)
        if data['running']:data['gpu']=lecture_gpu(run)
        return data
def jobs():
    items=[]
    with LOCK:
        running=actif()
        for p in sorted(OUT.glob('s*/Scene.json'),reverse=True):
            key=p.parent.name
            try:
                controle_id(key)
                if (PROG/(key+'-etude')).exists() and key!=running:continue
                attente=key!=running and revision.recuperer(key)
                q=lecture(p)
                f=PROG/(key+'-etat.json');e=lecture(f) if f.is_file() else {}
                if not (PROG/(key+'-projet.json')).is_file():continue
                items.append(dict(id=key,title=q['title'],ready=montage_pret(p.parent),running=running==key,failed=bool(e.get('erreur') or attente)))
            except (ValueError,OSError,KeyError,RuntimeError) as exc:
                # Un conflit manuel ou un disque momentanément inaccessible ne doit pas
                # faire disparaître la scène, ni permettre de publier un autre montage.
                try:
                    controle_id(key)
                    if not revision.en_attente(key):continue
                    titre=lecture(PROG/(key+'-projet.json'))['scene']['title']
                    items.append(dict(id=key,title=titre,ready=False,running=False,failed=True,
                                      bloque=sans_secret(exc)))
                except (ValueError,OSError,KeyError,TypeError):continue
    return dict(jobs=items[:120],leger=LEGER,running=running if any(p['id']==running for p in items) else '',audition=bool(running and (PROG/(running+'-portrait.json')).is_file()))
def lecture_gpu(key):
    path=max((X/'logs').glob('*-'+key+'-*.csv'),key=lambda f:f.stat().st_mtime,default=None)
    if not path or abs(time.time()-path.stat().st_mtime)>11:return None
    try:
        with path.open('rb') as handle:
            handle.seek(max(0,path.stat().st_size-500))
            row=handle.read().splitlines()[-1].decode('ascii').split(',')
        if len(row)==9:
            return {'c':round(float(row[1])),'used':int(float(row[2])),'total':int(float(row[3])),'ram':int(float(row[-1]))}
    except (OSError,IndexError,ValueError):return None
def status(key):
    controle_id(key)
    with LOCK:
        run=actif()
        attente=key!=run and revision.recuperer(key)
        e=PROG/(key+'-etat.json');c=PROG/(key+'-projet.json')
        if not c.exists():raise ValueError('Création introuvable.')
        state=lecture(e) if e.is_file() else {'progress':0,'detail':'À reprendre','fin':False}
        if attente:
            state=dict(state,fin=False,
                       detail='Rendu en attente · tes choix sont conservés. Le dernier montage validé reste disponible.')
        info=lecture(c)
        data=dict(state=state,active=key==run,scene=info['scene'],preset=info['preset'])
        data['conservees']=list(info.get('reprises',{}))
        data['parent']=info.get('parent')
        data['imports']=list(info.get('imports',{}))
        data['conseils']=bool(info.get('conseils'))
        if key==run:
            data['gpu']=lecture_gpu(key)
            data['pause']=lecture(PROG/(key+'-pause.json')).get('pause',False)
        f=OUT/key/'Distribution.json'
        if key!=run and montage_pret(f.parent):
            data['distribution']=lecture(f)
            if all((OUT/key/p).is_file() for p in ('Reperes.json','Scene.json','Choix.json')):
                from atelier2.extrait import revision as version_extrait
                data['version']=version_extrait(key)
                jeu=info.get('rejouer')
                if jeu and data['parent']:
                    data['rejouer']={k:jeu[k] for k in ('i','meme_texte','originale','paire')}
                    try:
                        if version_extrait(data['parent'])==jeu['avant']:data['rejouer']['avant']=jeu['avant']
                    except (ValueError,OSError,KeyError):pass
            path=OUT/key/'Reperes.json'
            if 'partenaire' not in data['distribution'] and path.is_file():
                from partenaire import propositions
                data['distribution']['partenaire']=propositions(lecture(path))
    return data
def deposer_wav(content):
    from atelier2.imports import deposer
    from atelier2.maquette import DEPOT
    with LOCK:
        verifier(not actif(),'Attendre la fin du calcul avant d’importer un WAV.')
        return deposer(DEPOT,content)
def preecouter(doc):
    from atelier2.maquette import preparer as nouveau,chemin
    verifier(not actif(),'Une lecture ou un rendu est déjà en cours.')
    n=nouveau(doc)
    lancer_tache(n,[sys.executable,'-B','-u','-m','atelier2.maquette',n],chemin(n)/'calcul.log')
    return {'id':n}
def etat_lecture(n):
    from atelier2.maquette import chemin
    with LOCK:
        active=actif()
        d=lecture(chemin(n)/'etat.json')
        verifier(isinstance(d,dict) and d.get('id')==n,'État de préécoute invalide. Relancer la lecture.')
        if n!=active and not d.get('fin'):d.update(fin=True,erreur=interruption_lecture(n))
        if n==active and d.get('fin'):
            # Le dernier état précède la libération de la mémoire de Pocket.
            # Attendre aussi après une erreur avant d'autoriser une relance.
            if d.pop('erreur',None):d.update(fin=False,detail='Arrêt de la préécoute…')
            else:d.update(fin=False,progress=99,detail='Finalisation de la préécoute…')
        if d.get('erreur'):d['erreur']=sans_secret(d['erreur'])
        return d
def conseils_ecoute(n):
    controle_id(n)
    f=OUT/n/'Ecoute.json'
    with LOCK:
        vif=actif()
        verifier(n!=vif,'Attendre le mixage.')
        tl=lecture(OUT/n/'Reperes.json')
        if f.exists():
            memo=lecture(f)
            if all(memo.get('lignes',{}).get(str(l['i']),{}).get('actuelle')==l['prise'] for l in tl['lines']):
                from atelier2.seances import EDITION_JEU, variantes_ecoute
                if memo.get('edition_jeu')==EDITION_JEU or vif:return memo
                source=X/'selection'/n/(n+'.json')
                if not source.is_file():return memo
                sel=lecture(source)
                from atelier2.distribution.mesures import bonus_jeu
                if not any(bonus_jeu(o) for l in sel['lines'] for o in l.get('options',())):return memo
                cfg=lecture(X/'studio'/(n+'-projet.json'))
                conseils=variantes_ecoute(sel,None if cfg.get('parent') else cfg.get('reprises'))
                if all(conseils['lignes'][str(l['i'])]['actuelle']==l['prise'] for l in tl['lines']):
                    # Conserver les réglages, les analyses coûteuses et les choix intacts.
                    memo.update(conseils)
                    save(f,memo)
                    return memo
        verifier(not vif,'Rouvrir le comparateur après le calcul en cours.')
        from atelier2.seances import ecoute
        cfg=lecture(X/'studio'/(n+'-projet.json'))
        return ecoute(n,lecture(X/'selection'/n/(n+'.json')),tl,None if cfg.get('parent') else cfg.get('reprises'))
def indications(doc):
    from atelier2.jeu import proposer
    from atelier2.tempo import proposer as intervalles
    from atelier import identifiant
    scene=normaliser(doc.get('scene'),identifiant())
    from atelier2.expression.contexte import completer
    from atelier2.expression.contraste import proposer as contraste
    from atelier2.expression.appui import candidat
    return {'jeu':completer(scene,proposer(scene)),'tempo':intervalles(scene,mode='conseil'),
            'appuis':[] if LEGER else contraste(scene,candidat=candidat)}
def enregistrer(p,doc):
    cmd=p.strip('/')
    with LOCK:
        if LEGER and cmd in ('lancer','reprendre','inventer','rejouer','adopter','remonter','copie','memoriser'):
            raise ValueError('Cette action demande le studio de production. Utiliser Écoute rapide pour créer une maquette.')
        if cmd=='prelecture':return preecouter(doc)
        if cmd in ('lectures-recentes','texte-lecture'):
            from atelier2.historique import catalogue,reprendre as texte_precedent
            if cmd=='lectures-recentes':return catalogue(actif())
            n=doc.get('id')
            verifier(n and n!=actif(),'Attendre la fin de la préécoute.')
            return texte_precedent(n)
        if cmd in ('maquette','dossier-maquette'):
            from atelier2.sortie_maquette import publier,ouvrir
            verifier(not actif(),'Attendre la fin de la lecture avant d’exporter la maquette.')
            if cmd=='maquette':return publier(doc.get('id'))
            return ouvrir(doc.get('id'))
        if cmd=='indications':return indications(doc)
        if cmd=='raccords':
            from atelier2.expression.contexte import raccords
            return {'changements':raccords(doc)}
        if cmd=='interrompre':
            from atelier2.maquette import chemin
            f=chemin(doc.get('id'))
            if actif()==doc.get('id'):(f/'annuler').touch()
            return {'ok':True}
        if cmd=='oublier-wav':
            from atelier2.imports import retirer
            from atelier2.maquette import DEPOT
            verifier(not actif().startswith('e'),'Attendre la fin de la préécoute.')
            retirer(DEPOT,doc.get('token'))
            return {'ok':True}
        if cmd in ('lancer','copie','rejouer','reprendre','remonter') and actif():raise ValueError('Un autre enregistrement est en cours.')
        if cmd=='memoriser':
            from distribution import souvenir,references_publiques
            key=souvenir(doc.get('id'),doc.get('take'),doc.get('name'))
            return {'code':key,'guides':references_publiques()}
        if cmd=='inventer':
            exiger('portrait')
            return essai_voix(doc)
        if cmd=='adopter':
            from fabrique import retenir
            return retenir(doc)
        if cmd=='pause-voix':
            key=controle_id(doc['id'])
            verifier(actif()==key and (PROG/(key+'-portrait.json')).exists(),'Audition terminée.')
            save(PROG/(key+'-pause.json'),{'pause':True})
            return {'ok':True}
        if cmd in ('copie','rejouer','remonter'):
            ident=controle_id(doc.get('id',''))
            if revision.en_attente(ident):revision.recuperer(ident)
            from atelier2.extrait import verifier_version
            verifier_version(doc)
        if cmd in ('copie','rejouer'):
            from atelier2.seances import copie
            if cmd=='rejouer':exiger('jeu')
            elif doc.get('imports'):exiger('wav')
            return nouvel_essai(copie(doc,rejouer=cmd=='rejouer'))
        if cmd=='lancer':
            key=preparer(doc.get('scene'),doc.get('mode'),source=doc.get('reprendre'),params=doc,verifier_moteurs=True)
            return nouvel_essai(key)
        key=controle_id(doc.get('id',''))
        base=OUT/key
        if not base.is_dir() or not (base/'Scene.json').is_file():raise ValueError('Création introuvable')
        if cmd=='pause':
            verifier(actif()==key,'La séance est déjà terminée.')
            save(PROG/(key+'-pause.json'),{'pause':True});return {'ok':True}
        if cmd=='reprendre':return nouvel_essai(key)
        if cmd=='dossier':
            # Ouvre exclusivement le dossier de travail validé de ce rendu.
            if base.resolve().parent!=OUT.resolve():raise ValueError('Dossier invalide')
            if os.name=='nt':os.startfile(str(base.resolve()))
            return {'ok':True}
        if cmd=='remonter':
            revision.demander(doc)
            return nouvel_essai(key,True)
        raise ValueError('Commande inconnue')
class Service(hs.ThreadingHTTPServer):
    allow_reuse_address=False
    daemon_threads=True
class Page(hs.BaseHTTPRequestHandler):
    protocol_version='HTTP/1.0'
    def log_message(self,*args):pass
    def setup(self):
        super().setup();self.connection.settimeout(15.)
    def verify(self,post=False):
        host='127.0.0.1:'+str(self.server.server_address[1])
        if self.client_address[0]!='127.0.0.1' or self.headers.get('Host')!=host:return None
        parts=urlp.urlsplit(self.path)
        if parts.netloc or parts.scheme or not parts.path.startswith('/'+SESSION+'/'):return None
        types=('audio/wav','audio/x-wav','application/octet-stream') if parts.path=='/'+SESSION+'/api/wav' else ('application/json',)
        if post and (self.headers.get('Origin')!='http://'+host or self.headers.get('X-Atelier')!='1' or self.headers.get_content_type() not in types):
            return None
        if self.headers.get('Sec-Fetch-Site') not in ('same-origin','none',None):return None
        CURRENT['last']=time.monotonic()
        return parts.path[len(SESSION)+2:]
    def security(self,mime):
        self.send_header('Content-Type',mime)
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Cache-Control','no-store')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; media-src 'self' blob:; form-action 'none'")
    def data(self,obj,code=200):
        b=json.dumps(obj,ensure_ascii=False,allow_nan=False).encode('utf8')
        self.send_response(code);self.security('application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(b)));self.end_headers()
        if self.command!='HEAD':self.wfile.write(b)
    def send_file(self,p,racine=O):
        p=p.resolve()
        if racine.resolve() not in p.parents or not p.is_file():return self.data({'error':'Fichier absent.'},404)
        kind={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.jpg':'image/jpeg','.wav':'audio/wav','.mp3':'audio/mpeg','.srt':'application/x-subrip','.json':'application/json; charset=utf-8','.mp4':'video/mp4','.vtt':'text/vtt; charset=utf-8','.zip':'application/zip','.png':'image/png','.md':'text/plain; charset=utf-8'}.get(p.suffix)
        if not kind:return self.data({'error':'Fichier non accessible.'},403)
        total=p.stat().st_size;first=0;last=total-1;rangeH=self.headers.get('Range','')
        if rangeH:
            match=re.fullmatch(r'bytes=(\d{1,12})-(\d{0,12})',rangeH)
            if not match:return self.data({},416)
            first=int(match[1]);last=min(total-1,int(match[2])) if match[2] else total-1
            if first>last:return self.data({},416)
        self.send_response(206 if rangeH else 200);self.security(kind)
        if rangeH:self.send_header('Content-Range',f'bytes {first}-{last}/{total}')
        self.send_header('Accept-Ranges','bytes');self.send_header('Content-Length',str(last-first+1));self.end_headers()
        if self.command=='HEAD':return
        with p.open('rb') as f:
            f.seek(first);rest=last-first+1
            while rest:
                part=f.read(min(65536,rest))
                if not part:break
                self.wfile.write(part);rest-=len(part)
    def do_HEAD(self):return self.do_GET()
    def do_GET(self):
        key=self.verify()
        try:
            if key is None:return self.data({},403)
            if key=='interface/distribution.js':
                from distribution import charger_catalogue,table
                with LOCK:
                    charger_catalogue()
                    body=('window.COMEDIENS='+json.dumps(table(),ensure_ascii=True,allow_nan=False,separators=(',',':'))+';').encode('ascii')
                self.send_response(200)
                self.security('text/javascript; charset=utf-8')
                self.send_header('Content-Length',str(len(body)));self.end_headers()
                if self.command!='HEAD':self.wfile.write(body)
                return
            if key=='api/interpretations':
                from distribution import references_publiques
                return self.data(references_publiques())
            if key=='api/jobs':return self.data(jobs())
            if key=='api/montages':
                from atelier2.auditoire import catalogue
                with LOCK:choix=catalogue(actif())
                return self.data({'montages':choix})
            if key=='api/capacites':
                from atelier2.esquisse import diagnostic
                from atelier2.imports import MAX_OCTETS
                from atelier2.maquette import NOM
                with LOCK:
                    n=actif()
                    return self.data({'edition':2,'leger':LEGER,'moteurs':None if LEGER else diagnostic_moteurs(),'lecture':{k:v for k,v in diagnostic().items() if k not in {'ressources','dossiers','lib'}},'wav':MAX_OCTETS,'prelecture':n if re.fullmatch(NOM,n) else None})
            if key.startswith('api/ecoute/'):return self.data(conseils_ecoute(key.split('/',2)[-1]))
            if key.startswith('api/prelecture/'):
                from atelier2.maquette import chemin
                parts=key.split('/')
                if len(parts)==3:return self.data(etat_lecture(parts[2]))
                if len(parts)==4 and re.fullmatch(r'(?:Mix|\d{3})\.wav',parts[-1]):
                    lieu=chemin(parts[2])
                    return self.send_file(lieu/parts[-1],racine=lieu)
                return self.data({},404)
            if key=='api/portraits':return self.data(audition_en_cours())
            if re.fullmatch(r'Voix/s\d{6}_\d{6}_[a-f0-9]{4}/essai_[1-4]\.wav',key):return self.send_file(O/key)
            if key.startswith('api/etat/'):return self.data(status(key[9:]))
            if key=='':key='studio.html'
            if re.fullmatch(r'Interpretation/(?:Ecoutes/)?[A-Za-z0-9_-]+\.[a-z0-9]+',key):
                # Le carnet publie une liste réduite, jamais les dossiers de travail.
                ici=O/'Interpretation'
                chemin=key.split('/',1)[1]
                liste=ici/'Ecoutes/publics.json'
                if ici.resolve().parent==O.resolve() and liste.is_file() and chemin in read(liste):
                    return self.send_file(ici/chemin,racine=ici)
                return self.data({},404)
            if key in ['index.html','studio.html'] or re.fullmatch(r'interface/(?:audio/)?[a-zA-Z0-9_.-]+\.(?:js|css|jpg|wav|mp3)',key) or re.fullmatch(r'Scenarios/[a-z0-9_]+\.json',key):
                return self.send_file(O/key)
            if re.fullmatch(r'Creations/s\d{6}_\d{6}_[a-f0-9]{4}/(?:Mix\.wav|Voix\.wav|Dialogue\.srt|Reperes\.json|Scene.json|Prises/\d{2}-\d{2}\.wav)',key):return self.send_file(O/key)
            return self.data({},404)
        except (BrokenPipeError,ConnectionAbortedError,ConnectionResetError,TimeoutError):pass
        except (KeyError,ValueError,TypeError,OSError,RuntimeError) as exc:self.data({'error':sans_secret(exc)},400)
    def do_POST(self):
        key=self.verify(True)
        if not key or not key.startswith('api/'):return self.data({},403)
        try:
            verifier('Transfer-Encoding' not in self.headers and len(self.headers.get_all('Content-Length',[]))==1,'Longueur de requête requise.')
            n=int(self.headers.get('Content-Length','0'))
            if key=='api/wav':
                from atelier2.imports import MAX_OCTETS
                verifier(0<n<=MAX_OCTETS,'WAV attendu, 24 Mio maximum.')
                contenu=self.rfile.read(n)
                verifier(len(contenu)==n,'WAV incomplet.')
                return self.data(deposer_wav(contenu))
            verifier(0<n<=140000,'Requête trop longue')
            doc=json.loads(self.rfile.read(n).decode('utf8'))
            verifier(isinstance(doc,dict),'Scène non valide')
            if key in ('api/projection','api/depouiller'):
                from atelier2.auditoire import session,bilan
                with LOCK:
                    si=actif()
                    if key=='api/depouiller':data=bilan(doc,si)
                    else:data=session(doc,si)
                if key=='api/depouiller':return self.data(data)
                self.send_response(200)
                self.security('application/octet-stream')
                self.send_header('Content-Disposition','attachment; filename="ecoute.html"')
                self.send_header('Content-Length',str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            if key=='api/partenaire':
                from atelier2.partenaire import lire as partenaire
                with LOCK:
                    verifier(actif()!=doc.get('id'),'Attendre la fin du montage.')
                    data=partenaire(doc)
                return self.data(data)
            if key=='api/intonation':
                from atelier2.intonation import lire as melodie
                with LOCK:
                    verifier(actif()!=doc.get('id'),'Attendre la fin du montage.')
                    data=melodie(doc)
                return self.data(data)
            if key=='api/extrait':
                from atelier2.extrait import entendre
                with LOCK:
                    verifier(actif()!=doc.get('id'),'Attendre la fin du montage.')
                    meta,data=entendre(doc)
                self.send_response(200)
                self.security('audio/wav')
                self.send_header('X-Reperes',json.dumps(meta,separators=(',',':'),allow_nan=False))
                self.send_header('Content-Length',str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            if key=='api/fermer':
                with LOCK:
                    if actif():raise ValueError('Laisser le rendu terminer avant de fermer.')
                self.data({'ok':True});self.server.done=True;return
            return self.data(enregistrer(key[4:],doc))
        except (BrokenPipeError,ConnectionAbortedError,ConnectionResetError,TimeoutError):pass
        except (KeyError,ValueError,TypeError,OSError,RuntimeError,RecursionError) as exc:self.data({'error':sans_secret(exc)},400)
def ouvrir_studio(base):
    exemple=os.environ.get('CUENIMA_EXAMPLE')
    adresse=base+'studio.html'+('#'+exemple if exemple in ('haircut','replies') else '')
    try:
        if web.open_new_tab(adresse):return
    except Exception:
        # L'exception du navigateur peut contenir l'adresse de session.
        pass
    if sys.stdin and sys.stdout and sys.stdin.isatty() and sys.stdout.isatty():
        print('Ouverture automatique impossible. Sur ce poste, ouvrir cette adresse privée dans le navigateur.',flush=True)
        print(adresse,flush=True)
    else:
        print('Ouverture automatique impossible. Relancer le studio depuis une console interactive.',flush=True)

def adresse_test(base):
    # Le banc lit ce message par tube. Refuser notamment un fichier journal.
    try:tube=stat.S_ISFIFO(os.fstat(sys.stdout.fileno()).st_mode)
    except (OSError,AttributeError,ValueError):tube=False
    if not tube:raise SystemExit('Le mode de test attend un tube de communication.')
    print('LOCAL '+base,flush=True)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--test',action='store_true')
    args=parser.parse_args()
    for f in PROG.glob('s*-revision.json'):
        try:
            revision.recuperer(f.name.removesuffix('-revision.json'))
        except (ValueError,OSError,KeyError,RuntimeError) as exc:
            print('Montage à vérifier',f.name,sans_secret(exc),flush=True)
    with Service(('127.0.0.1',0),Page) as server:
        server.timeout=.8;server.done=False
        base='http://127.0.0.1:'+str(server.server_address[1])+'/'+SESSION+'/'
        if args.test:
            adresse_test(base)
        else:
            print('Studio en écoute locale. Pour le fermer, utiliser le bouton du studio.',flush=True)
            ouvrir_studio(base)
        while not server.done:
            server.handle_request()
            if time.monotonic()-CURRENT['last']>(120 if args.test else 3600):
                with LOCK:
                    if not actif():break
        print('Studio fermé.',flush=True)
if __name__=='__main__':main()
