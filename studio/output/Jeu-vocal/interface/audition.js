'use strict';
/* Comparer sans toucher au montage. Une seule prise varie dans le mix par essai. */
window.auditionCuenima=function audition(api){
 const {creer,bouton,lignes,items,rep,controle,nom,requete,ligne,choisir,arreter,retour,occupe}=api;
 const txt=(node,v)=>{node.textContent=String(v)};
 const codes='ABCD',numero=j=>String(j+1).padStart(2,'0');
 const section=(c)=>creer('div',c),aide=s=>creer('p','aide',s);
 const essais=new Map(),bilan=new Map();
 let duree=0,entree=null,active=null,player=null,raf=0,audio=null,attente=null;
 let multi=false,timer=null,depart=0,fin=0,index=0,bloc=0,ticket=0,revele=false,originelle='';
 const ensemble={mode:'raccord',sortie:0,lectures:0};
 let liste=[],fiches=[],start=0,identite=0;
 const dialogue=creer('dialog','ecouter-prises');
 dialogue.setAttribute('aria-labelledby','audition-titre');
 const panneau=section('audition-contenu'),barre=section('audition-haut'),bas=section('audition-bas'),visu=section('audition-visu');
 const titre=creer('h2','','Choisir à l’oreille');titre.id='audition-titre';
 const annuler=bouton('Fermer',()=>dialogue.close(),'Fermer et revenir au montage','second petit fin-audition');
 
 const choix=creer('select','audition-filtre');
 choix.setAttribute('aria-label','Passages à comparer');
 const stage=section('audition-phrase'),acte=creer('p','audition-acte'),phrase=creer('p','audition-texte');
 const precedent=creer('p','partenaire'),suivant=creer('p','partenaire');
 stage.append(precedent,acte,phrase,suivant);
 const mode=creer('select','audition-duree');
 mode.setAttribute('aria-label','Partie de l’échange à écouter');
 for(const [k,v] of [['raccord','Avec la fin et la reprise'],['centre','Centré sur la réplique'],['entier','Échange complet']])mode.add(new Option(v,k));
 const info=creer('p','audition-message');info.setAttribute('role','status');
 const auditionner=bouton('Tout écouter',()=>multi?stop():jouer(0,true),'Écouter les prises à la suite','primary audition-suite');
 const masque=bouton('Dévoiler les prises',()=>{revele=!revele;montrer()},'Montrer ou masquer les noms','lien petit audition-masque');
 const autre=bouton('Autres prises',()=>{bloc++;ouvrir(index,true)},'Comparer une autre série avec la même prise de départ','second petit audition-bloc');
 const avance=creer('input','audition-auto');avance.type='checkbox';
 const auto=creer('label','audition-enchaine');auto.append(avance,creer('span','','Avancer après un choix'));
 const avant=bouton('←',()=>aller(-1),'Passage précédent','second petit audition-arriere');
 const apres=bouton('Suivante →',()=>aller(1),'Passage suivant','second petit audition-apres');
 const exporter=bouton('Bilan',sauver,'Télécharger le bilan de cette écoute, sans texte ni audio','lien petit audition-fiche');
 const repBarre=section('audition-nav');repBarre.append(avant,choix,apres);
 const actions=section('audition-actions');actions.append(mode,auditionner,masque,autre);
 const foot=creer('p','audition-chiffres');
 const note=aide('A, B, C et D relancent les prises. Une seule réplique varie dans le mix. Un départ lié à la prise peut aussi changer. Tes choix restent des retouches jusqu’à l’enregistrement.');
 const bilanUI=section('audition-bilan');
 bilanUI.append(foot,exporter);
 barre.append(titre,annuler);bas.append(bilanUI,auto);
 panneau.append(barre,repBarre,stage,actions,visu,info,bas,note);dialogue.append(panneau);
 const entrer=bouton('Comparer à l’aveugle',lancer,'Comparer plusieurs prises dans le dialogue, sans voir leur nom','second petit ouvrir-audition');
 const aideIntro=creer('span','aide'),zone=section('essai-rapide');
 zone.append(entrer,aideIntro);
 function disponible(j){
   return lignes[j]?.options.length>1&&!items[j].importe&&!items[j].depotEnCours
 }
 function important(j){
   const c=items[j].courante(),a=controle(c.key);
   return !!(rep(j).alertes?.length||c?.warnings?.length||a.alertes?.length||a.decalage==='a_ecouter'||a.souffle==='present'||a.aigu==='present')
 }
 function parcourir(filtre){
   return lignes.map((l,j)=>j).filter(j=>disponible(j)&&
     (!filtre||filtre==='tout'||filtre==='revoir'&&important(j)||lignes[j].p===filtre))
 }
 function maj(){
   const total=parcourir('tout'),priorite=total.filter(important),n=total.length;
   zone.hidden=!n;
   entrer.disabled=!n||occupe()||items.some(c=>c.depotEnCours);
   if(n){
     const q=ligne(),p=disponible(q);
     txt(entrer,p?'Comparer à l’aveugle':'Écouter les variantes');
     txt(aideIntro,p?lignes[q].options.length+' prises pour la réplique '+numero(q):
       n+(n>1?' répliques à comparer':' réplique à comparer'));
     if(priorite.length)txt(aideIntro,aideIntro.textContent+' · '+priorite.length+' à vérifier')
   }
 }
 function ouvrirContexte(){
   if(!audio||audio.state==='closed')audio=new AudioContext();
   if(audio.state==='suspended')audio.resume().catch(()=>{});
 }
 function permuter(x){
   const u=new Uint32Array(x.length);crypto.getRandomValues(u);
   for(let j=x.length-1;j>0;j--){const i=u[j]%(j+1);[x[j],x[i]]=[x[i],x[j]]}
   return x
 }
 function lancer(){
   if(entrer.disabled||dialogue.open)return;
   if(!dialogue.isConnected)zone.parentNode.append(dialogue);
   arreter();ouvrirContexte();
   const j=ligne(),trier=[['tout','Toutes'],['revoir','À vérifier']];
   const roles=new Map(lignes.map(v=>[v.p,nom(v)]));
   choix.replaceChildren();
   for(const [k,label]of [...trier,...roles]){
     const n=parcourir(k).length;
     if(n)choix.add(new Option(label+' · '+n,k))
   }
   choix.value='tout';liste=parcourir('tout');
   if(!liste.length)return;
   index=liste.includes(j)?j:liste.find(important)??liste[0];
   dialogue.showModal();annuler.focus({preventScroll:true});
   entree=performance.now();ouvrir(index)
 }
 function aller(pas){
   const k=liste.indexOf(index)+pas;
   if(k>=0&&k<liste.length)ouvrir(liste[k])
 }
 choix.addEventListener('change',()=>{
   liste=parcourir(choix.value);
   if(!liste.length){
     choix.value='tout';liste=parcourir('tout')
   }
   ouvrir(liste.includes(index)?index:liste[0])
 });
 function stop(){
   if(player){
     ensemble.sortie+=Math.max(0,Math.min(fin-depart,audio.currentTime-start));
     player.onended=null;try{player.stop()}catch(_){}player.disconnect()
   }
   if(raf)cancelAnimationFrame(raf);raf=0;clearTimeout(timer);player=null;multi=false;active=null;
   txt(auditionner,'Tout écouter');auditionner.setAttribute('aria-pressed','false');
   for(const f of fiches){
     f.carte.classList.remove('audible');f.lire.setAttribute('aria-pressed','false');
     txt(f.lire,'Écouter '+f.lettre);f.progress.value=0
   }
 }
 function annulerRequetes(){
   attente?.abort();attente=null;ticket++;stop();fiches=[]
 }
 function message(t,err=false){
   info.classList.toggle('audition-erreur',err);txt(info,t)
 }
 function listeChoisie(j,original){
   // Privilégier les alternatives suggérées et conserver le contrôle de départ.
   const r=rep(j),les=lignes[j].options;
   const orig=les.find(v=>v.key===original);
   const alternative=les.find(v=>v.key!==original&&v.model==='qwen'&&!v.expression);
   const libres=new Set([alternative?.key,...(r.variantes||[]).map(v=>v.key),...les.map(v=>v.key)]);
   libres.delete(original);libres.delete(undefined);
   let propositions=Array.from(libres,k=>les.find(v=>v.key===k)).filter(Boolean);
   const nb=Math.max(1,Math.ceil(propositions.length/3));bloc=bloc%nb;
   autre.hidden=nb<=1;
   if(nb>1)txt(autre,'Autres prises · '+(bloc+1)+'/'+nb);
   propositions=propositions.slice(bloc*3,bloc*3+3);
   return permuter([orig,...propositions].filter(Boolean))
 }
 function voisin(noeud,l){
   txt(noeud,l?nom(l)+' · '+l.text:'');noeud.hidden=!l
 }
 function preparer(opt,k){
   const lettre=codes[k],carte=section('audition-carte');
   const nomPrise=creer('p','audition-nom',lettre);
   const lire=bouton('Écouter '+lettre,()=>jouer(k),'Écouter la prise '+lettre,'second petit audition-lecture');
   const choisir=bouton('Garder '+lettre,()=>retenir(k),'Choisir la prise '+lettre+' pour cette réplique','lien petit audition-choix');
   const progress=creer('progress','audition-progress');progress.max=1;progress.value=0;progress.setAttribute('aria-label','Écoute '+lettre);
   const precision=creer('span','audition-detail','');
   precision.hidden=true;choisir.disabled=lire.disabled=true;
   carte.append(nomPrise,progress,lire,choisir,precision);visu.append(carte);
   return {opt,lettre,carte,lire,choisir,progress,precision,son:null,centree:null}
 }
 function montrer(){
   txt(masque,revele?'Masquer les noms':'Dévoiler les prises');
   masque.setAttribute('aria-pressed',String(revele));
   const k=items[index].courante().key;
   for(const f of fiches){
     const n=lignes[index].options.findIndex(o=>o.key===f.opt.key);
     txt(f.precision,revele?[f.opt.key===originelle?'Départ de l’écoute':'',api.titre(f.opt,n)].filter(Boolean).join(' · '):'');
     f.precision.hidden=!revele;
     f.carte.classList.toggle('selectionnee',f.opt.key===k&&(revele||bilan.get(index)?.id===identite));
   }
   rafraichir()
 }
 function rafraichir(){
   const choixFaits=Array.from(bilan.entries()).filter(([j,z])=>items[j].courante().key===z.clef&&!items[j].importe);
   const autrePrise=choixFaits.filter(([j,z])=>z.clef!==items[j].regie.temoin[0]).length;
   txt(foot,choixFaits.length?(choixFaits.length+' choix'+' · '+autrePrise+(autrePrise>1?' changements':' changement')):'Écoute sans modifier le montage.');
   exporter.disabled=essais.size===0
 }
 function ouvrir(j,suite=false){
   if(!dialogue.open)return;
   annulerRequetes();visu.replaceChildren();
   index=j;identite++;revele=false;
   const l=lignes[j];
   if(!suite){bloc=0;originelle=items[j].courante().key}
   const place=liste.indexOf(j);
   avant.disabled=place<=0;apres.disabled=place>=liste.length-1;
   txt(acte,numero(j)+'  /  '+nom(l)+'  ·  '+(place+1)+' sur '+liste.length);
   txt(phrase,l.text);voisin(precedent,lignes[j-1]);voisin(suivant,lignes[j+1]);
   const possibles=listeChoisie(j,originelle);
   fiches=possibles.map(preparer);
   visu.style.setProperty('--nombre',Math.max(1,fiches.length));
   auditionner.disabled=masque.disabled=true;
   montrer();
   attente=new AbortController();
   const tag=ticket;
   charger(tag,attente.signal).catch(e=>{
     if(tag!==ticket||e.name==='AbortError')return;
     stop();message(e.message||'Lecture indisponible. Rouvre le montage.',true)
   })
 }
 async function charger(tag,signal){
   const base=requete();base.i=index+1;
   for(const [n,f]of fiches.entries()){
     message('Préparation des prises '+(n+1)+' sur '+fiches.length+'…');
     const body=JSON.stringify({...base,picks:{...base.picks,[index+1]:f.opt.key}});
     const reponse=await fetch('api/extrait',{method:'POST',headers:{'X-Atelier':'1','Content-Type':'application/json'},body,signal});
     if(tag!==ticket)return;
     if(!reponse.ok)throw Error((await reponse.json()).error||'La scène a changé.');
     const meta=JSON.parse(reponse.headers.get('X-Reperes')),octets=await reponse.arrayBuffer();
     if(tag!==ticket)return;
     f.centree=meta?.lignes?.find(v=>v.i===index+1);
     if(!f.centree)throw Error('Repères de parole incomplets.');
     f.son=await audio.decodeAudioData(octets);
     if(tag!==ticket)return;
     const a=f.centree;
     if(!Number.isFinite(a.debut)||a.debut<-.005||a.fin<=a.debut||a.fin>f.son.duration+.02)throw Error('Calage incompatible avec le son.');
     f.lire.disabled=false
   }
   if(tag!==ticket)return;
   auditionner.disabled=masque.disabled=fiches.length<2;
   if(!player)message('Chaque lettre correspond à une prise. L’ordre a été tiré au sort.')
 }
 mode.addEventListener('change',()=>{stop();ensemble.mode=mode.value;message('La prochaine lecture utilisera ce cadrage sonore.')});
 function bornes(f){
   const a=f.centree,d=f.son.duration;
   const [u,v]=ensemble.mode==='centre'?[.075,.12]:ensemble.mode==='raccord'?[1.15,.81]:[d,d];
   return [Math.max(0,a.debut-u),Math.min(d,a.fin+v)]
 }
 function peindre(){
   if(!player||!active)return;
   active.progress.value=Math.min(1,Math.max(0,(audio.currentTime-start)/(fin-depart)));
   raf=requestAnimationFrame(peindre)
 }
 async function jouer(k,serie=false){
   const f=fiches[k];
   if(!f?.son||!dialogue.open)return;
   const bascule=f===active&&!serie;
   stop();
   if(bascule){message('Écoute interrompue.');return}
   const tag=ticket;
   try{
     if(audio.state==='suspended')await audio.resume();
     if(tag!==ticket||!dialogue.open)return;
     stop();
     if(audio.state!=='running')throw Error('Relance la lecture depuis cette fenêtre.');
     multi=serie;active=f;
     [depart,fin]=bornes(f);
     const source=audio.createBufferSource();
     source.buffer=f.son;source.connect(audio.destination);player=source;
     if(!essais.has(index))essais.set(index,new Map());
     const fois=essais.get(index);
     fois.set(f.opt.key,(fois.get(f.opt.key)||0)+1);ensemble.lectures++;
     source.onended=()=>{
       if(player!==source||tag!==ticket)return;
       stop();f.progress.value=1;
       if(serie&&k+1<fiches.length){
         multi=true;txt(auditionner,'Arrêter');auditionner.setAttribute('aria-pressed','true');
         timer=setTimeout(()=>{if(ticket===tag)jouer(k+1,true)},300)
       }else message('Fin de la prise '+f.lettre+'.')
     };
     start=audio.currentTime;
     source.start(0,depart,fin-depart);
     peindre();rafraichir();message('Lecture de la prise '+f.lettre+'.');
     f.choisir.disabled=false;
     f.lire.setAttribute('aria-pressed','true');txt(f.lire,'Arrêter '+f.lettre);
     f.carte.classList.add('audible');
     if(serie){txt(auditionner,'Arrêter');auditionner.setAttribute('aria-pressed','true')}
   }catch(e){stop();message(e.message||'Lecture impossible.',true)}
 }
 function retenir(k){
   const f=fiches[k];
   if(!f?.son||f.choisir.disabled||occupe())return;
   stop();
   try{
     choisir(index,f.opt.key);
     bilan.set(index,{id:identite,clef:f.opt.key});
     montrer();
     message('Prise '+f.lettre+' retenue. Tu peux encore changer d’avis.');
     if(avance.checked&&liste.at(-1)!==index)aller(1)
   }catch(e){message(e.message||'Choix indisponible.',true)}
 }
 function sauver(){
   // Aucun texte, nom, chemin, fichier audio, profil ou identifiant de la machine.
   const details=[];
   for(const [j,n]of essais){
     const b=bilan.get(j),r=items[j].courante(),opp=items[j].regie.temoin[0];
     const decision=!!b&&b.clef===r.key&&!items[j].importe;
     details.push({ligne:j+1,offertes:lignes[j].options.length,lectures:[...n.values()].reduce((a,b)=>a+b,0),
       lancees:n.size,choix_dans_ecoute:decision,conservee:decision?opp===r.key:null})
   }
   const t=duree+(entree===null?0:performance.now()-entree);
   const bilanActuel={version:1,ecoute:'Cuenima Studio',repliques:lignes.length,
     secondes_fenetre_visible:Math.round(t/100)/10,secondes_lues:Math.round(10*(ensemble.sortie+
       (player?Math.max(0,Math.min(fin-depart,audio.currentTime-start)):0)))/10,
     lectures:ensemble.lectures,details};
   const a=creer('a');a.download='Bilan-audition.json';
   a.href=URL.createObjectURL(new Blob([JSON.stringify(bilanActuel,null,2)],{type:'application/json'}));
   a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
   message('Bilan de cette fenêtre, sans le texte ni les sons. Le temps inclut la préparation des écoutes.')
 }
 dialogue.addEventListener('keydown',e=>{
   if(!dialogue.open||e.altKey||e.ctrlKey||e.metaKey||e.repeat||e.target.tagName==='SELECT')return;
   const k=codes.indexOf(e.key.toUpperCase());
   if(k>=0&&e.key.length===1&&fiches[k]?.son){e.preventDefault();jouer(k)}
   else if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();aller(e.key==='ArrowRight'?1:-1)}
 });
 function pauseTemps(){
   if(entree!==null)duree+=performance.now()-entree;
   entree=null
 }
 function visibilite(){
   if(dialogue.open){
     if(document.hidden){stop();pauseTemps()}
     else if(entree===null)entree=performance.now()
   }
 }
 function fermer(){
   pauseTemps();annulerRequetes();visu.replaceChildren();
   if(audio){audio.close().catch(()=>{});audio=null}
 }
 document.addEventListener('visibilitychange',visibilite);
 function sortir(){
   fermer();retour(index);maj()
 }
 dialogue.addEventListener('close',sortir);
 function detruire(){
   document.removeEventListener('visibilitychange',visibilite);
   dialogue.removeEventListener('close',sortir);fermer();
   if(dialogue.open)dialogue.close();
   dialogue.remove()
 }
 return {zone,maj,detruire}
};
