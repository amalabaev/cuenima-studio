'use strict';
/* La même cabine travaille dans la page d'écoute, l'écriture et le montage.
   Aucun texte de la scène ne sort du navigateur. Seuls les MP3 de démo sont lus. */
(()=>{
 const base=new URL('audio/',document.currentScript.src),data=window.PS_ECHANTILLONS;
 const roles={I:'Inès',L:'Léo',M:'Mamie'},portraits={jour:'I',proche:'L',malice:'M'};
 const rubriques=[
   ['Sourire',['sourire','complice','rire','enthousiasme']],
   ['Se braquer',['impatient','contenu','agacement','ironique']],
   ['Se confier',['tendre','confidence','secret','excuse']],
   ['Perdre pied',['surprise','peur','panique','doute']],
   ['Laisser paraître',['decu','fragile','sanglot','soulagement']],
   ['Changer de ton',['conversation','froid','glace','fatigue','bouscule','appel']]
 ];
 const e=(type,classe='',texte='')=>{
   const t=document.createElement(type);
   if(classe)t.className='gm-'+classe;
   if(texte)t.textContent=texte;
   return t;
 };
 const bouton=(classe,txt,agir,precision)=>{
   const b=e('button',classe,txt);b.type='button';
   if(precision)b.setAttribute('aria-label',precision);
   b.addEventListener('click',agir);return b
 };
 const presse=(b,x)=>b.setAttribute('aria-pressed',String(!!x));
 const groupe=texte=>{
   const n=e('div','groupe');n.setAttribute('role','group');n.setAttribute('aria-label',texte);return n
 };
 const nomPrise=(role,code,n)=>new URL('nuance-'+role+'-'+code+'-'+n+'.mp3',base).href;
 let unique=null;
 function monter(box,o={}){
   const {noms,textes,prises}=data;
   const ok=k=>typeof k==='string'&&Object.hasOwn(noms,k);
   const edition=typeof o.appliquer==='function',modale=box.tagName==='DIALOG';
   let qui=portraits[o.voix]||(['I','L','M'].includes(o.p)?o.p:'I'),
       quoi=ok(o.ton)?o.ton:'sourire',n=o.phrase===1?1:0;
   let memo='conversation',uid=0,son=null,raf=null,minuteur=null,actif=null,chaine=false;
   const boutons=new Map(),voix=new Map(),phrases=[];
   box.classList.add('gm-app');
   const corps=e('div','int');
   const haut=e('div','titre'),g=e('div'),h=e('h2','nom','Les voix du studio');
   g.append(e('p','surtitre','Cuenima Studio   /   Le jeu des voix'),h);
   haut.append(g);
   if(modale){
     box.setAttribute('aria-label','Exemples de jeu des voix');
     const fermer=bouton('fermer','Fermer ×',()=>box.close());haut.append(fermer)
   }else{
     const retour=e('a','fermer','Retour aux scènes ↗');
     retour.href='index.html';haut.append(retour)
   }
   corps.append(haut);
   const centre=e('div','centre'),droite=e('div','droite'),choix=e('div','catalogue');
   const ligne=e('div','acteur'),interpretes=groupe('Voix de démonstration'),changer=groupe('Texte à écouter');
   for(const [p,prenom]of Object.entries(roles)){
     const b=bouton('role',prenom,()=>{
       const autre=qui!==p;
       qui=p;actualiser();jouer(quoi,false,autre)
     });
     interpretes.append(b);voix.set(p,b)
   }
   for(const [i,q]of textes.entries()){
     const b=bouton('phrase',i?'Message':'Question',()=>{
       n=i;actualiser();jouer(quoi,false,true)
     },'Écouter « '+q+' »');
     changer.append(b);phrases.push(b)
   }
   ligne.append(interpretes,changer);
   const lecteur=e('div','lecteur'),jeu=e('div','jeu'),nom=e('strong','intention'),
         niveau=e('span','force'),titre=e('blockquote','texte'),piste=e('div','piste'),
         trace=e('div','onde'),defile=e('div','defile'),etat=e('p','etat');
   const action=bouton('lecture','',()=>{if(actif)stop();else jouer(quoi)});
   const icone=e('span','icone');icone.setAttribute('aria-hidden','true');action.append(icone);
   trace.setAttribute('aria-hidden','true');etat.setAttribute('role','status');
   for(let j=0;j<70;j++){const i=e('i');i.style.setProperty('--gm-debut',j*100+'%');trace.append(i)}
   defile.append(trace);piste.append(action,defile);
   jeu.append(nom,niveau);lecteur.append(jeu,titre,piste,etat);
   const paire=e('div','paire'),entete=e('div','legende');
   entete.append(e('h3','','Comparer deux jeux'));
   const placer=bouton('placer','Garder en A',()=>{
     stop();memo=quoi;actualiser();
     etat.textContent='Référence mémorisée. Choisis un autre jeu pour B.'
   },'Utiliser le jeu sélectionné comme référence A');
   entete.append(placer);
   const duo=e('div','duo');
   const la=bouton('ab','',()=>jouer(memo,false,true,'A'));
   const lb=bouton('ab','',()=>jouer(quoi,false,true,'B'));
   const suite=bouton('suite','A puis B',()=>{if(chaine){stop();return}jouer(memo,true,true,'A')});
   la.append(e('b','','A'),e('span'));lb.append(e('b','','B'),e('span'));
   duo.append(la,lb,suite);paire.append(entete,duo);
   const precision=e('p','info');
   precision.textContent='Exemples Qwen préenregistrés. La synthèse varie avec le texte et le personnage. Les pourcentages indiquent la consigne de jeu.';
   droite.append(ligne,lecteur,paire);
   if(edition){
     const commandes=e('div','appliquer');
     const principal=bouton('debut','Au départ',()=>valider('debut'));
     const secondaire=bouton('fin','À la fin',()=>valider('fin'));
     const regles=e('p','regles');
     function valider(position){
       const k=quoi;
       if(position==='fin'&&(!o.depart||o.depart===k))return;
       stop();
       o.appliquer(k,position);
       if(modale)box.close()
     }
     commandes.append(regles,principal,secondaire);droite.append(commandes);
     o.valeurs=()=>{
       secondaire.disabled=!o.depart||o.depart===quoi;
       regles.textContent='Appliquer « '+noms[quoi]+' » '+(o.depart?'sans changer la voix.':'au début de ta réplique.')
     };
     if(!portraits[o.voix])precision.textContent='Les trois voix sont des exemples. Le personnage de ta scène garde sa propre voix. Le jeu s’applique à la synthèse Qwen.'
   }
   droite.append(precision);
   for(const [label,styles] of rubriques){
     const rayon=e('div','ligne');
     rayon.append(e('h3','rubrique',label));
     const band=groupe(label);
     for(const code of styles){
       const b=bouton('ton',noms[code],()=>{
         const identique=quoi===code;
         quoi=code;actualiser();jouer(code,false,!identique)
       });
       boutons.set(code,b);band.append(b)
     }
     rayon.append(band);choix.append(rayon)
   }
   centre.append(droite,choix);corps.append(centre);
   if(!modale){
     const notes=e('div','pied');
     const utile=e('p','','Les deux textes sont identiques pour les trois voix. Les extraits de fiction sont sélectionnés et mis à un niveau proche pour comparer les intentions. Les voix sont synthétiques. Il reste parfois difficile de distinguer les nuances les plus discrètes.');
     const lien=e('a','studio','Écrire dans le studio ↗');lien.href='../studio.html';
     notes.append(utile,lien);corps.append(notes)
   }
   box.append(corps);
   function decrire(k,lettre=''){
     const [dose,barres]=prises[qui][k][n];
     niveau.textContent=dose?dose+' %':'Libre';
     nom.textContent=(lettre?lettre+'   /   ':'')+roles[qui]+' · '+noms[k];
     titre.textContent='« '+textes[n]+' »';
     for(const [i,v]of barres.entries())trace.children[i].style.height=v+'%';
     defile.style.setProperty('--gm-lu','0%')
   }
   function actualiser(){
     for(const [p,b]of voix)presse(b,p===qui);
     for(const [i,b]of phrases.entries())presse(b,i===n);
     for(const [k,b]of boutons)presse(b,quoi===k);
     la.lastElementChild.textContent=noms[memo];lb.lastElementChild.textContent=noms[quoi];
     placer.disabled=suite.disabled=memo===quoi;
     o.valeurs?.();
     if(!modale&&location.protocol!=='file:'){
       try{const u=new URL(location.href);u.searchParams.set('voix',qui);u.searchParams.set('jeu',quoi);
         u.searchParams.set('texte',String(n+1));history.replaceState(null,'',u)}catch{}
     }
   }
   function stop(msg=''){
     uid++;cancelAnimationFrame(raf);clearTimeout(minuteur);
     if(son){son.pause();son.removeAttribute('src');son.load();son=null}
     chaine=false;actif=null;icone.textContent='▶';action.setAttribute('aria-label','Écouter le jeu sélectionné');
     suite.textContent='A puis B';presse(suite,false);
     presse(la,false);presse(lb,false);
     for(const b of boutons.values())b.classList.remove('gm-lit');
     etat.textContent=msg||'Choisis un jeu pour entendre la prise.';decrire(quoi)
   }
   function jouer(k,enSerie=false,forcer=false,lettre=''){
     const meme=actif===k&&!forcer;
     stop();
     if(meme)return;
     o.avant?.();
     const jeton=uid;
     chaine=enSerie;actif=k;
     const z=new Audio();
     son=z;z.preload='auto';z.src=nomPrise(qui,k,n);
     if(enSerie){presse(suite,true);suite.textContent='Arrêter'}
     decrire(k,lettre);icone.textContent='Ⅱ';action.setAttribute('aria-label','Arrêter la lecture');
     etat.textContent=('Écoute '+(lettre?lettre+' · ':'')+noms[k]);
     presse(la,lettre==='A');presse(lb,lettre==='B');boutons.get(k).classList.add('gm-lit');
     function lire(){
       if(uid!==jeton||z.ended||z.paused)return;
       const v=Number.isFinite(z.duration)&&z.duration>0?Math.min(100,100*z.currentTime/z.duration):0;
       defile.style.setProperty('--gm-lu',v+'%');raf=requestAnimationFrame(lire)
     }
     z.onended=()=>{
       if(uid!==jeton)return;
       if(enSerie&&lettre==='A'){
         defile.style.setProperty('--gm-lu','100%');
         minuteur=setTimeout(()=>{if(uid===jeton)jouer(quoi,true,true,'B')},330)
       }else stop(enSerie?'Comparaison terminée.':(lettre?lettre+' · ':'')+noms[k]+' · Fin de la prise.')
     };
     const perte=()=>{if(uid===jeton)stop('Extrait indisponible. Vérifie le dossier audio de l’interface.')};
     z.onerror=perte;
     z.play().then(lire,perte)
   }
   const pause=()=>{if(actif)stop()};
   const absent=()=>{if(document.hidden)pause()};
   document.addEventListener('visibilitychange',absent);
   window.addEventListener('pagehide',pause);
   actualiser();stop();
   return ()=>{
     stop();document.removeEventListener('visibilitychange',absent);
     window.removeEventListener('pagehide',pause)
   }
 }
 window.cabineDeJeu=opts=>{
   if(!data||unique)return;
   const boite=e('dialog','fenetre');
   unique=boite;document.body.append(boite);
   const liberer=monter(boite,opts);
   const retour=document.activeElement;
   boite.addEventListener('close',()=>{
     liberer();boite.remove();unique=null;
     document.documentElement.classList.remove('gm-ouvert');
     if(retour?.isConnected)retour.focus({preventScroll:true})
   },{once:true});
   boite.addEventListener('click',evt=>{
     if(evt.target===boite){
       const r=boite.getBoundingClientRect();
       if(evt.clientX<r.left||evt.clientY<r.top||evt.clientX>r.right||evt.clientY>r.bottom)boite.close()
     }
   });
   document.documentElement.classList.add('gm-ouvert');boite.showModal()
 };
 const page=document.querySelector('[data-gammes]');
 if(page&&data){
   const param=new URLSearchParams(location.search);
   monter(page,{p:param.get('voix'),ton:param.get('jeu'),phrase:Number(param.get('texte'))-1})
 }
})();
