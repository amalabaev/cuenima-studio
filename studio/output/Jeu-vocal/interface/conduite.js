'use strict';
/* L'écriture reste disponible dans le fichier local. L'audio demande le serveur. */
window.conduiteCuenima=function(adapter){
 const {$,set,create,select,input,field,btn,api,current,update,hosted,fail,stopVoices,core}=adapter;
 const rows=()=>[...$('repliques').children];
 const state={cap:null,job:null,lancement:false,chargements:0,suivi:null,dernier:null,indications:null,voixFichier:{}};
 const nuances={conversation:'Naturel',sourire:'Joie',rire:'Éclat de rire',agacement:'Colère',confidence:'Voix basse',secret:'Secret',fragile:'Gorge nouée',sanglot:'Sanglot',complice:'Complicité',impatient:'Agacement',contenu:'Colère retenue',decu:'Déception',tendre:'Tendresse',ironique:'Ironie sèche',surprise:'Surprise',appel:'Appel',doute:'Hésitation',peur:'Peur',panique:'Panique',soulagement:'Soulagement',fatigue:'Fatigue',excuse:'Gêne',froid:'Froideur',glace:'Froid glacial',enthousiasme:'Enthousiasme',bouscule:'Précipitation'};
 const expr=(t)=>t?[(nuances[t.debut]||t.debut)+(t.fin&&t.debut!==t.fin?' → '+(nuances[t.fin]||t.fin):''),t.dose+' %'].join(' · '):'Émotion';
 const fmt=(n)=>Number(n).toFixed(1).replace('.',',')+' s';
 const dom=(n)=>{while(n.firstChild)n.firstChild.remove();return n};
 const dire=(id,msg)=>{const el=$(id);set(el,msg);el.hidden=!msg};
 const a=(s)=>create('p','aide',s);
 function message(el,s){el.hidden=!s;set(el,s)}
 function son(actif){
   document.querySelectorAll('#atelier audio').forEach(z=>{if(z!==actif)z.pause()});
   if(actif!==$('bande'))adapter.arreter();
 }
 function audio(src){
   const v=create('audio','ecoute-ligne');v.preload='metadata';v.controls=true;v.src=src;
   v.onplay=()=>son(v);return v
 }
 function demandeLecture(){
   return {scene:current(),mode:$('preset').value,reprendre:adapter.reuse(),imports:sources(rows()),
     variante:Number($('piste-variante').value),voix:voix()}
 }
 function correspond(lecture){
   // Une écoute retrouvée après rechargement n'a plus de demande connue dans cet onglet.
   return !!lecture?.tx&&lecture.tx===JSON.stringify(demandeLecture())
 }
 function sources(liste){
   const out={};liste.forEach((el,i)=>{if(el.importe?.token)out[String(i+1)]=el.importe.token});return out
 }
 function nettoyer(el,oublier=false){
   if(el.lien)URL.revokeObjectURL(el.lien);
   if(oublier)for(const token of el.sons?.keys()||[])api('oublier-wav',{token}).catch(()=>{});
   el.sons?.clear();el.lien='';el.fichier=null;el.importe=null
 }
 function depot(el,label='Ajouter un WAV'){
   el.sons=new Map();
   const ligne=create('div','depot');
   const appel=btn(label,()=>fichier.click(),'Choisir une voix enregistrée pour cette réplique','second petit ouvrir-wav');
   const fichier=create('input');fichier.type='file';fichier.hidden=true;fichier.accept='audio/wav,audio/x-wav,.wav';
   const info=create('span','detail-wav');info.setAttribute('role','status');
   const place=create('div','wav-present');place.hidden=true;
   const activite=actif=>{
     appel.disabled=retirer.disabled=el.depotEnCours=actif;
     state.chargements=Math.max(0,state.chargements+(actif?1:-1));
     el.attente?.();update()
   };
   el.changerSon=token=>{
     if(el.importe?.token===token)return;
     if(el.lien)URL.revokeObjectURL(el.lien);
     el.importe=null;el.lien='';el.fichier=null;
     dom(place).hidden=true;message(info,'');appel.hidden=false;
     if(token&&el.sons.has(token)){
        const {fiche,f}=el.sons.get(token);
        el.importe=fiche;el.fichier=f;el.lien=URL.createObjectURL(f);
        appel.hidden=true;
        message(info,[f.name,fmt(fiche.duree),...(fiche.alertes||[])].join(' · '));
        place.hidden=false;place.append(audio(el.lien),retirer);
        place.append(a('Le montage utilisera ce WAV. Le fichier de texte ne contient pas le son.'));
     }
   };
   const retirer=btn('Retirer',async()=>{
     const token=el.importe?.token;if(!token||el.depotEnCours)return;
     activite(true);
     try{
       if(!el.regie){
          await api('oublier-wav',{token});el.sons.delete(token)
       }
       el.changerSon('');
       el.expose?.()
     }catch(e){message(info,e.message)}finally{activite(false)}
   },'Retirer le WAV temporaire','petit lien');
   fichier.onchange=async()=>{
     const f=fichier.files?.[0];if(!f||el.depotEnCours)return;
     activite(true);
     try{
       if(f.size>(state.cap?.wav||25165824))throw Error('Choisir un fichier de 24 Mio maximum.');
       message(info,'Vérification du son…');
       const r=await fetch('api/wav',{method:'POST',headers:{'Content-Type':'audio/wav','X-Atelier':'1'},body:f});
       const fiche=await r.json();
       if(!r.ok||!fiche?.token)throw Error(fiche?.error||'WAV non reconnu.');
       if(!el.isConnected){await api('oublier-wav',{token:fiche.token});return}
       el.sons.set(fiche.token,{f,fiche});el.changerSon(fiche.token);el.expose?.()
     }catch(e){message(info,e.message)}
     finally{activite(false);fichier.value=''}
   };
   ligne.append(appel,fichier,info,place);return ligne;
 }
 const axes=[['hauteur','Hauteur','Plus grave','Plus aiguë'],['portee','Portée','Tout près','Au loin'],['debit','Débit','Plus posé','Plus rapide']];
 const calibre=c=>['jour','proche','malice'].includes(c);
 const signe=v=>v>0?'+'+Math.round(v):v<0?'−'+Math.round(-v):'0';
 const bascule=t=>{
   const z=t.expression||{};
   if(!z.fin||z.debut===z.fin)return '';
   if(t.core?.trace?.pivot&&Number.isFinite(t.core.trace.passage_s))return '';
   if(t.jeu_double&&z.pivot)return 'Suivi de « '+z.pivot+' »';
   if(t.jeu_double)return 'Deux intentions liées';
   if(z.pivot)return 'Repère estimé sur « '+z.pivot+' »';
   return Number.isFinite(z.centre)?'Bascule vers '+z.centre+' % du texte':'Bascule estimée'
 };
 const phraser=q=>axes.filter(([k])=>q?.[k]||k==='debit'&&q?.debit_fin!=null).map(([k,l])=>{
   const suite=k==='debit'&&q.debit_fin!=null?' → '+signe(q.debit_fin):'';
   return l+'\u00a0'+signe(q[k]||0)+suite
 }).join(' · ');
 function pupitre(initial){
   const el=create('details','registre-voix');
   const titre=create('summary'),cadre=create('div','courbes-voix'),champs=new Map(),
         acces=create('div','doses-voix'),note=a(''),annuler=btn('Tout à zéro',()=>poser({}),'Effacer les trois inflexions','lien petit');
   let valeurs={},limite='',info='',bascule=false;
   const seconde=create('div','deux-debits'),lier=create('input','debit-varie');
   lier.type='checkbox';
   const accord=create('label','debit-coche');
   accord.append(lier,document.createTextNode(' Changer de débit au repère'));
   const apres=create('input','inflexion-fin'),niveau=create('output','dose'),
         cible=field('Débit après le repère',apres,'force-jeu');
   apres.type='range';apres.min=-100;apres.max=100;apres.step=1;apres.value='0';
   apres.setAttribute('aria-label','Débit après le repère');
   const repere=create('p','aide');
   const jet=create('div','debit-raccourcis');
   const arcs=[['Accélérer',-51,68],['Ralentir',65,-56],['Revenir au naturel',63,0]];
   for(const [titre,a,b]of arcs){
     const bouton=btn(titre,()=>poser({...valeurs,debit:a,debit_fin:b}),titre+' au repère','second petit');
     jet.append(bouton)
   }
   const finLegende=create('div','paliers-voix');
   finLegende.append(create('span','','Plus posé'),create('span','','Plus rapide'));
   finLegende.setAttribute('aria-hidden','true');
   cible.append(niveau,finLegende);
   seconde.append(accord,cible,jet,repere);
   function lire(){
     const z={...valeurs};
     if(bascule&&lier.checked&&Number(apres.value)!==(z.debit||0))z.debit_fin=Number(apres.value);
     return z
   }
   function contexte(actif,mot){
     bascule=Boolean(actif);
     const indication=mot?.trim()?'sur « '+mot.trim()+' »':'vers la position indiquée';
     set(repere,'Le débit de départ se règle au-dessus. Qwen tente de changer '+indication+', dans une seule prise.');
     ecrire()
   }
   function ecrire(){
     const notes=lire(),baisse=Math.hypot(notes.hauteur||0,notes.portee||0,Math.max(Math.abs(notes.debit||0),Math.abs(notes.debit_fin||0)))>100.01;
     const ordres=phraser(notes);
     seconde.hidden=!bascule;
     lier.disabled=apres.disabled=!!limite;
     cible.hidden=repere.hidden=!lier.checked;
     niveau.value=signe(Number(apres.value));
     apres.setAttribute('aria-valuetext',Number(apres.value)===0?'Débit naturel':niveau.value);
     jet.querySelectorAll('button').forEach(b=>b.disabled=!!limite);
     set(titre,ordres?'Phrasé · '+ordres:'Phrasé · hauteur, portée et débit');
     el.classList.toggle('regle',!!ordres);annuler.hidden=!ordres;
     for(const [k,l] of axes){
       const [f,u]=champs.get(k),v=Number(valeurs[k]||0);
       f.disabled=!!limite;
       u.value=signe(v);
       f.setAttribute('aria-valuetext',v===0?'Sans inflexion':signe(v));
     }
     acces.querySelectorAll('button.second').forEach(c=>{c.disabled=!!limite});
     const avis=baisse?'Les trois gestes sont atténués ensemble pour éviter de forcer la voix. ':'';
     const conseilDebit='Le zéro laisse faire la voix. Ces degrés de jeu influencent Qwen pendant la synthèse. Ils ne changent ni le volume du mix, ni la maquette rapide.';
     const msg=limite||info||avis+conseilDebit;
     if(note.textContent!==msg)set(note,msg)
   }
   lier.oninput=ecrire;apres.oninput=ecrire;
   apres.addEventListener('dblclick',()=>{apres.value='0';apres.dispatchEvent(new Event('input',{bubbles:true}))});
   function charger(choix){
     valeurs={};
     lier.checked=choix?.debit_fin!=null&&Number.isFinite(Number(choix.debit_fin));
     apres.value=lier.checked?Number(choix.debit_fin):0;
     for(const [k] of axes){
       const val=Number(choix?.[k]);
       const [f]=champs.get(k);f.value=Number.isFinite(val)?Math.max(-100,Math.min(100,val)):0;
       if(val&&Math.abs(val)<=100)valeurs[k]=val
     }
     ecrire()
   }
   function poser(v){charger(v);el.dispatchEvent(new Event('input',{bubbles:true}))}
   for(const [k,l,bas,haut] of axes){
     const f=create('input','inflexion-'+k),u=create('output','dose'),legende=create('div','paliers-voix');
     f.type='range';f.min=-100;f.max=100;f.value='0';f.step=1;
     f.setAttribute('aria-label',l+' de la voix');
     const label=field(l,f,'force-jeu');
     legende.append(create('span','',bas),create('span','',haut));legende.setAttribute('aria-hidden','true');
     label.append(u,legende);cadre.append(label);champs.set(k,[f,u]);
     f.addEventListener('input',()=>{if(+f.value)valeurs[k]=+f.value;else delete valeurs[k];ecrire()});
     f.addEventListener('dblclick',()=>{f.value='0';f.dispatchEvent(new Event('input',{bubbles:true}))})
   }
   for(const [l,q] of [['À l’oreille',{hauteur:-14,portee:-83,debit:-23}],['De l’autre côté du quai',{hauteur:9,portee:89,debit:-9}],['Dans l’urgence',{hauteur:14,portee:-13,debit:84}],['Prendre son temps',{hauteur:-11,portee:-8,debit:-68}]]){
     acces.append(btn(l,()=>poser(q),'Essayer ce phrasé · '+phraser(q),'second petit'))
   }
   acces.append(annuler);el.append(titre,cadre,seconde,acces,note);
   charger(initial);
   return {el,charger,contexte,lire,etat:(ref,msg='',raison='')=>{
     const manque=ref&&!calibre(ref)?'Le phrasé est disponible avec Conversation, Proximité et Mamie.':raison;
     if(info!==msg||limite!==manque){info=msg;limite=manque;ecrire()}
     return !!(limite&&Object.keys(lire()).length)
   }}
 }
 const sonsAir={bref:'Souffle bref',inspire:'Inspiration',souffle:'Soupir',retenu:'Rire retenu',rire:'Petit rire'};
 function respiration(initial,onchange,essai){
    const el=create('details','air-jeu'),titre=create('summary'),champs=create('div','air-champs'),
        son=select(sonsAir,'','Aucun'),position=select({avant:'Avant les mots',pause:'Dans une pause',apres:'Après les mots'},'avant'),
        force=create('input','air-db'),nb=create('output','dose'),note=a(''),actions=create('div','air-actions');
    son.className='air-son';position.className='air-position';
    force.type='range';force.min=-9;force.max=5;force.step=.5;
    const volume=field('Niveau du geste',force,'force-jeu');
    volume.append(nb);
    let blocage='',message='',charge=false;
    function lire(){
       return Object.hasOwn(sonsAir,son.value)?{nature:son.value,position:position.value,niveau:Number(force.value)}:null
    }
    function dessiner(){
       const opt=lire();
       const t=opt?'Souffle et rire · '+sonsAir[opt.nature]:'Souffle et rire';
       if(titre.textContent!==t)set(titre,t);
       force.disabled=position.disabled=!opt||!!blocage;
       son.disabled=!!blocage;
       const v=Number(force.value);
       nb.value=(v>0?'+':'')+String(v).replace('.',',')+' dB';
       force.setAttribute('aria-valuetext',nb.value);
       const exp=blocage||message||(!opt?'Ajouter un geste du même personnage au montage. Aucune nouvelle synthèse.':
          opt.position==='pause'?'Le studio cherche un silence net entre les mots, près du repère s’il y en a un. S’il manque, le dialogue reste intact.':
          'Le geste entre dans le silence disponible. Si le temps manque, le studio décale les mots et recale les bouches.');
       if(note.textContent!==exp)set(note,exp);
       actions.hidden=!opt;
       if(jouer)jouer.disabled=!!blocage;
       effacer.disabled=!opt
    }
    function charger(x){
       charge=true;son.value=x?.nature||'';position.value=x?.position||'avant';force.value=String(Number(x?.niveau)||0);dessiner();charge=false
    }
    function changer(){if(charge)return;dessiner();onchange?.(lire())}
    force.addEventListener('input',dessiner);
    for(const f of [force,son,position])f.addEventListener('change',changer);
    const jouer=essai?btn('▷ Dans l’échange',essai,'Écouter le passage avec le geste','second petit air-essai'):null;
    if(jouer)actions.append(jouer);
    const effacer=btn('Retirer le geste',()=>{charger(null);changer();el.dispatchEvent(new Event('input',{bubbles:true}))},'Retirer le geste','lien petit air-sans');
    actions.append(effacer);
    champs.append(field('Geste',son),field('Quand',position),volume);
    el.append(titre,champs,note,actions);
    function etat(raison='',info=''){blocage=raison;message=info;dessiner()}
    charger(initial);
    return {el,lire,charger,etat}
 }
 function ajout(bloc,r){
   const b=create('div','trousse'),pod=create('div','nuance'),panel=create('div','jeu-options'),propo=create('div','idee');
   panel.hidden=propo.hidden=true;
   const ouvrir=btn('',()=>{panel.hidden=!panel.hidden;ouvert()},'Régler l’émotion dans la réplique','second petit ouvrir-jeu');
   const ouvert=()=>{ouvrir.setAttribute('aria-expanded',String(!panel.hidden))};
   const debut=select(nuances,'','Selon la direction'),fin=select(nuances,'','Même émotion');
   const dose=create('input'),nombre=create('output','dose'),courbe=create('div','trait-jeu');
   debut.className='sel-debut';fin.className='sel-fin';
   dose.type='range';dose.min=0;dose.max=100;dose.step=1;dose.value=68;
   if(r.expression?.dose!=null&&!Number.isInteger(r.expression.dose))dose.step='.01';
   const pivot=input('','Ex. mais, enfin…',40),avert=a('');pivot.className='sel-pivot';
   const centre=create('input'),loc=create('output','dose');centre.type='range';centre.min=5;centre.max=95;centre.step=1;centre.value=50;
   if(r.expression?.centre!=null&&!Number.isInteger(r.expression.centre))centre.step='.01';
   const ligne=create('div','jeu-ligne'),dl=field('Intensité',dose,'force-jeu'),dd=field('Au départ',debut),ff=field('À la fin',fin);
   dl.append(nombre);ligne.append(dd,ff,dl);panel.append(ligne);
   const suite=create('div','jeu-ligne bascule'),pd=field('Sur quels mots ?',pivot),cd=field('Ou vers',centre,'force-jeu');
   cd.append(loc);suite.append(pd,cd);
   const rep=create('p','aide','Repère approximatif avant la synthèse. Indique des mots qui ne reviennent qu’une fois dans la phrase.');
   panel.append(suite,rep,courbe,avert);
   const reinit=btn('Revenir au jeu automatique',()=>{bloc.affect(null);update()},'Effacer la consigne de la palette','lien petit');
   const voix=pupitre(r.inflexions);
   let interprete='';
   const echantillons=btn('▷ Écouter les émotions',()=>{
     son(null);stopVoices?.();
     window.cabineDeJeu({voix:interprete,p:bloc.elements.p.value,ton:debut.value,depart:debut.value,
       appliquer:(k,endroit)=>{
        if(!bloc.isConnected)return;
        const champ=endroit==='fin'?fin:debut;
        champ.value=k;if(fin.value===debut.value)fin.value='';
        champ.dispatchEvent(new Event('input',{bubbles:true}))
       }})
   },'Comparer les émotions sur deux phrases de démonstration','gm-ouvrir');
   const air=respiration(r.jeu_air);
   panel.append(echantillons,reinit,voix.el,air.el);
   bloc.lireAir=air.lire;
   bloc.inflexions=voix.lire;
   bloc.actuVoix=ref=>{
     interprete=ref;
     const e=bloc.elements;
     const signe=!e.ecoute.disabled&&e.ecoute.value.trim();
     air.etat(signe?'Ce signe d’écoute est déjà placé sur les mots du partenaire.':
       bloc.core.ownVoice()?'Les gestes enregistrés sont réservés aux voix françaises de référence.':
       ref&&!calibre(ref)?'Choisis Conversation, Proximité ou Mamie pour utiliser ce geste.':
       bloc.importe?'La voix enregistrée reste intacte.':$('preset').value==='vox'?'Ce geste s’applique aux prises Qwen.':'',
       state.cap?.leger?'Le geste reste enregistré pour le montage des voix Qwen.':'');
     const msg=bloc.importe?'La prise importée conserve son phrasé.':state.cap?.leger?'Le phrasé est sauvegardé pour la synthèse Qwen sur le poste de rendu.':'';
     const raison=$('preset').value==='vox'?'Le phrasé s’applique aux modes avec Qwen.':
       e.modele_jeu.value||!e.ecoute.disabled&&e.ecoute.value.trim()?'Retire le modèle de jeu ou le signe d’écoute pour régler le phrasé.':'';
     return $('preset').value==='core'?false:voix.etat(ref,msg,raison)
   };
   const lecture=()=>{
     if(!debut.value)return null;
     const obj={debut:debut.value,fin:fin.value||debut.value,dose:Number(dose.value)};
     if(obj.debut!==obj.fin){
       if(pivot.value.trim())obj.pivot=pivot.value.trim();
       else obj.centre=Number(centre.value)
     }
     return obj
   };
   const dessiner=()=>{
     const d=lecture(),actif=d!=null,bascule=actif&&d.debut!==d.fin;
     suite.hidden=rep.hidden=!bascule;
     fin.disabled=dose.disabled=!actif;centre.disabled=!!pivot.value.trim();
     reinit.hidden=!actif;nombre.value=dose.value+' %';loc.value=centre.disabled?'Mot repère':centre.value+' %';
     voix.contexte(bascule&&d.dose>0,pivot.value);
     const jeuCourt=$('preset').value==='core'?'':phraser(voix.lire());
     ouvrir.classList.toggle('ecrit',actif||!!jeuCourt);set(ouvrir,(actif?expr(d):jeuCourt?'':'＋ Émotion')+(jeuCourt?(actif?' · ':'')+'Phrasé':''));ouvert();
     if(!actif)message(avert,$('preset').value==='core'?'Lecture naturelle. Choisis une émotion pour diriger la voix.':jeuCourt?'Le phrasé se combine avec la direction automatique.':'Choisis une émotion ou ajuste le phrasé pendant la synthèse.');
     else{
       const e=el=>['fragile','agacement','impatient','peur','sourire','appel','panique','rire','sanglot'].includes(el);
       const muted=el=>['ironique','decu','excuse','tendre','doute','contenu','froid'].includes(el);
       const t=$('preset').value==='vox'?'Ce jeu nécessite un mode avec Qwen.':
        bloc.importe?'Cette direction reste en mémoire. Le WAV remplace la synthèse.':
        d.dose>62&&['panique','rire','sanglot'].some(z=>[d.debut,d.fin].includes(z))?'Jeu appuyé. Une respiration ou un rire peut précéder les mots. Vérifie le timbre et la diction.':
        d.dose>84&&(e(d.debut)||e(d.fin))?'Jeu très appuyé. Vérifie les aigus, les souffles et le timbre.':
        muted(d.debut)||muted(d.fin)?'Nuance discrète, parfois difficile à distinguer selon la voix.':
        d.dose===0||d.debut==='conversation'&&d.fin===d.debut?(jeuCourt?'Seul le phrasé est demandé.':'Lecture directe, sans intervention sur la voix.'): 'Cette indication agit sur les voix Qwen du rendu final.';
       message(avert,t)
     }
     courbe.hidden=!actif;
     if(actif){
       const t=bloc.elements.text.value.toLowerCase(),mot=pivot.value.trim().toLowerCase();
       const pct=mot&&t.includes(mot)?Math.max(2,100*t.indexOf(mot)/Math.max(1,t.length)):Number(centre.value);
       courbe.style.setProperty('--pivot',Math.round(pct)+'%');
       courbe.style.setProperty('--niveau',(.33+.0065*d.dose).toFixed(2));
       courbe.classList.toggle('tourne',bascule);
       courbe.textContent=(nuances[d.debut]||d.debut)+(bascule?' → '+(nuances[d.fin]||d.fin):'')
     }
   };
   bloc.affect=v=>{
     if(typeof v==='string')v={debut:v};
     for(const code of [v?.debut,v?.fin])if(code&&!Object.hasOwn(nuances,code)){
       for(const d of [debut,fin])if(!Array.from(d.options).some(z=>z.value===code))d.add(new Option(code,code));
     }
     debut.value=v?.debut||'';fin.value=(v?.fin&&v?.fin!==v?.debut)?v.fin:'';
     dose.value=v?.dose??68;pivot.value=v?.pivot||'';centre.value=v?.centre??50;dessiner()
   };
   for(const ctrl of [debut,fin,pivot,centre,dose])ctrl.addEventListener('input',()=>{
     if((ctrl===debut||ctrl===fin)&&ctrl.value&&ctrl.value!=='conversation'&&Number(dose.value)===0)dose.value=68;
     dessiner();update()
   });
   voix.el.addEventListener('input',()=>{dessiner();update()});
   bloc.elements.text.addEventListener('input',dessiner);
   bloc.expose=dessiner;bloc.emotion=lecture;bloc.proposition=propo;
   b.append(ouvrir);
   if(hosted)b.append(depot(bloc,'＋ WAV'));
   pod.append(b,panel,propo);bloc.append(pod);bloc.affect(core.expression(r.expression));
   bloc.core=core.attach(bloc,r,{panel,voix,echantillons,air,reinit,ouvert});
 }
 function setRegles(b,regles){
   const e=b.elements;
   for(const [k,v] of Object.entries(regles)){
     if(k==='lier')e.lier.value=v?'oui':'non';
     else if(k==='pilotage_vox'){adapter.pilotage(b,v)}
     else if(k==='expression')b.affect(v);
     else if(e[k])e[k].value=k==='gap'?Math.round(1000*v):v
   }
 }
 function instant(b){
   return {expression:b.emotion(),...Object.fromEntries(['ton','rythme','entree','amorce','accent','lier','gap','pilotage_vox'].map(k=>[k,b.elements[k].value]))}
 }
 function annuler(b){
   const h=b.memo;if(!h)return;
   const actuel=instant(b);
   // Si une valeur a été changée à la main depuis le conseil, elle est à l’auteur.
   for(const [k,v] of Object.entries(h)){
     if(!b.dernierAvis||!(k in b.dernierAvis)||JSON.stringify(actuel[k])!==JSON.stringify(b.dernierAvis[k]))continue;
     if(k==='expression')b.affect(v);else b.elements[k].value=v
   }
   b.dernierAvis=null;
   b.memo=null;b.undo.hidden=true;update()
 }
 function afficherAvis(b,u,t,accent){
   const z=dom(b.proposition);z.hidden=false;
   const head=create('div','avis-jeu');
   const span=create('span','',u.partenaire?('En réponse à '+u.partenaire):'Départ de scène');
   head.append(span,create('strong','',u.but));z.append(head,a(u.consigne));
   const list=create('div','desirs'),sug=u.suggestions||[];
   const prendre=(regles,button)=>{
     const avant=instant(b);
     if(!b.memo){b.memo={};b.dernierAvis={}}
     setRegles(b,regles);b.undo.hidden=false;
     const apres=instant(b);
     for(const k of Object.keys(avant)){
       if(JSON.stringify(apres[k])===JSON.stringify(avant[k]))continue;
       if(!(k in b.memo)||JSON.stringify(avant[k])!==JSON.stringify(b.dernierAvis[k]))b.memo[k]=avant[k];
       b.dernierAvis[k]=apres[k]
     }
     list.querySelectorAll('.conseil').forEach(x=>x.classList.toggle('actuel',x===button));
     update()
   };
   for(const s of sug){
     if(s.regles?.pilotage_vox&&b.elements.pilotage_vox.disabled)continue;
     if(s.regles?.expression&&($('preset').value==='vox'||b.importe))continue;
     const k=btn(s.titre,()=>prendre(s.regles,k),'Appliquer « '+s.titre+' »','second petit conseil');
     list.append(k)
   }
   if(accent&&!b.importe&&$('preset').value==='jeu'){
     const source=JSON.stringify(rows().map(r=>[r.elements.p.value,r.elements.text.value]));
     const raison=a(accent.raison+' Essaie la correction à voix haute.');raison.classList.add('raison-appui');
     const k=btn('Souligner « '+accent.mot+' »',()=>{
       if(b.importe||$('preset').value!=='jeu'||source!==JSON.stringify(rows().map(r=>[r.elements.p.value,r.elements.text.value]))){
         set(raison,'Le dialogue a changé. Relance les conseils pour ce texte en mode Jeu dirigé.');return
       }
       if(b.elements.accent.value.trim()&&b.elements.accent.value!==accent.mot){
         set(raison,'Tu as déjà choisi un autre mot dans les réglages de jeu.');return
       }
       prendre({accent:accent.mot},k);set(raison,accent.raison+' Mot ajouté dans les réglages de jeu.')
     },accent.raison,'second petit conseil mot-propose');
     z.append(raison);list.append(k)
   }
   if(t&&t.delta_ms&&t.i!==1&&!t.protege&&!b.elements.gap.disabled){
     const k=btn((t.gap_ms<0?'Anticiper de '+Math.abs(t.gap_ms):'Attendre '+t.gap_ms)+' ms',()=>prendre({gap:t.gap_ms/1000},k),t.raison,'second petit conseil');list.append(k)
   }
   const undo=btn('Annuler',()=>{annuler(b);list.querySelectorAll('.actuel').forEach(l=>l.classList.remove('actuel'))},'Annuler les propositions de cette ligne','lien petit');
   undo.hidden=!b.memo;b.undo=undo;list.append(undo);z.append(list)
   undo.addEventListener('click',()=>{if(accent&&z.querySelector('.raison-appui'))set(z.querySelector('.raison-appui'),accent.raison)})
 }
 async function conseiller(){
   if($('preset').value==='core')return;
   const bouton=$('jeu-proposer');
   try{
     if(!$('formulaire').reportValidity())return;
     bouton.disabled=true;const s=current();const key=JSON.stringify(s);
     const d=await api('indications',{scene:s});
     if($('preset').value==='core')return;
     if(JSON.stringify(current())!==key)throw Error('Le texte a changé pendant la lecture. Relance les conseils.');
     const list=rows(),names=s.personnages||{};
     d.jeu.lines.forEach((u,i)=>afficherAvis(list[i],{...u,partenaire:i===0?'':(names[u.partenaire]||u.partenaire)},d.tempo[i],d.appuis?.find(a=>a.i===i+1)));
     $('jeu-masquer').hidden=false;dire('jeu-info','Lis la proposition sous chaque phrase. Un clic applique seulement les indications choisies.');
     list[0].proposition.scrollIntoView({block:'nearest'})
   }catch(e){fail(e)}finally{bouton.disabled=false}
 }
 function cacher(){rows().forEach(z=>{if(z.proposition)z.proposition.hidden=true});$('jeu-masquer').hidden=true;dire('jeu-info','')}
 function voix(){return Object.fromEntries([...'ILM'].map(p=>[p,$('pre-voix-'+p)?.value]).filter(x=>x[1]))}
 function reglagesLecture(){
   // Un passage dans l'éditeur hors ligne ou sur un poste incomplet ne doit pas changer la distribution.
   const choix=voix();
   for(const [p,code] of Object.entries(state.voixFichier)){
     if(!state.cap?.lecture.voix.includes(code))choix[p]=code
   }
   return {voix:choix,variante:Number($('piste-variante').value)}
 }
 function archiveLecture(){
   const prelecture=reglagesLecture();
   return Object.keys(prelecture.voix).length||prelecture.variante?{prelecture}:{}
 }
 function noterLecture(){state.lectureSauvee=reglagesLecture()}
 function lectureModifiee(){return JSON.stringify(reglagesLecture())!==JSON.stringify(state.lectureSauvee)}
 function appliquerVoix(){
   const absentes=[],catalogue=state.cap.lecture;
   for(const [p,code] of Object.entries(state.voixFichier)){
     if(catalogue.voix.includes(code))$('pre-voix-'+p).value=code;
     else{
       if(catalogue.voix.includes(catalogue.defaut[p]))$('pre-voix-'+p).value=catalogue.defaut[p];
       absentes.push(p)
     }
   }
   if(!catalogue.pret)dire('pre-note','Préécoute à installer, ou associe un WAV à chaque phrase.');
   else if(absentes.length)
     dire('pre-note','Voix de travail indisponible pour '+absentes.join(', ')+'. L’écoute utilise les voix affichées. Le texte conserve les voix d’origine tant que tu ne les changes pas.')
 }
 function chargerLecture(d){
   state.voixFichier={};
   for(const p of 'ILM'){
     const code=d?.voix?.[p];
     if(typeof code==='string'&&/^[a-z][a-z0-9_]{0,31}$/.test(code))state.voixFichier[p]=code
   }
   const liste=$('piste-variante');
   if(Number.isInteger(d?.variante)&&d.variante>=0&&d.variante<10){
     const cle=String(d.variante);
     // L'API sait aussi lire les variantes 5 à 10, absentes de la liste initiale.
     if(![...liste.options].some(o=>o.value===cle))liste.add(new Option('Lecture '+(d.variante+1),cle));
     liste.value=cle
   }else if(!state.cap)liste.value='0';
   if(state.cap)appliquerVoix();
   noterLecture()
 }
 function masquer(){
   const p=$('pre-bande');p.pause();p.removeAttribute('src');p.hidden=true;
   $('pre-export').hidden=$('pre-dossier').hidden=true;dire('pre-sortie','');
   dire('pre-son','');$('pre-lignes').replaceChildren();$('pre-rendu').hidden=true;$('pre-mix').hidden=true;$('pre-mix').onclick=null;state.dernier=null;dire('pre-note','')
 }
 function fin(){
   clearTimeout(state.suivi);state.job=null;state.lancement=false;$('pre-pause').hidden=true;$('pre-barre').hidden=true;update()
 }
 async function suivre(id,tx){
   if(state.job!==id)return;
   try{
     const rep=await api('prelecture/'+id);
     if(state.job!==id)return;
     $('pre-barre').value=rep.progress;dire('pre-note',rep.detail);
     const lines=$('pre-lignes');
     for(let i=lines.children.length;i<(rep.prises||[]).length;i++){
       const p=rep.prises[i],l=btn((p.i+' · '+p.text),()=>{
         const v=$('pre-bande');v.src='api/prelecture/'+id+'/'+p.file;v.hidden=false;
         v.play().catch(e=>{if(e.name!=='AbortError')fail(e)});dire('pre-son','Réplique '+p.i+' · '+p.voix)
       },'Écouter la réplique '+p.i+' avec '+p.voix,'raccourci');
       lines.append(l);$('pre-rendu').hidden=false
     }
     if(rep.fin){
       fin();if(rep.erreur)throw Error(rep.erreur);
       state.dernier={id,tx};
       $('pre-export').hidden=false;
       dire('pre-sortie','Mix, voix par rôle, sous-titres et bouches de travail pour Blender.');
       const trigger=(play=true)=>{
         const v=$('pre-bande');v.src='api/prelecture/'+id+'/Mix.wav';v.hidden=false;
         if(play)v.play().catch(e=>{if(e.name!=='AbortError')fail(e)});dire('pre-son','Lecture complète · '+fmt(rep.duration))
       };
       $('pre-mix').hidden=false;$('pre-mix').onclick=()=>trigger();if($('pre-bande').paused)trigger(false);
       dire('pre-note','Prêt en '+fmt(rep.calcul_s)+' · '+rep.reutilisees+' prise'+(rep.reutilisees>1?'s':'')+' en cache. '+(rep.limites||[]).join(' '));
       $('pre-rendu').hidden=false;update();
     }else state.suivi=setTimeout(()=>suivre(id,tx),550);
   }catch(e){fin();dire('pre-note',e.message)}
 }
 async function livrer(){
   const cible=state.dernier;if(!cible||state.job||state.sortie)return;
   if(state.chargements||!correspond(cible)){
     dire('pre-sortie','Relance une écoute rapide du texte affiché pour exporter sa maquette.');return
   }
   try{
     state.sortie=true;$('pre-export').disabled=true;update();
     dire('pre-sortie','Préparation des pistes et des repères…');
     const n=await api('maquette',{id:cible.id});
     if(cible!==state.dernier)return;
     $('pre-export').hidden=true;$('pre-dossier').hidden=false;
     const avis=n.calage,rep=avis?.alignees||[],alertes=[...(avis?.a_verifier||[]),...(avis?.repli||[])].sort((a,b)=>a-b);
     const etat=rep.length?'Calage acoustique de '+rep.length+(rep.length===1?' réplique.':' répliques.'):'Repères de travail, à vérifier dans Blender.';
     dire('pre-sortie','Enregistré dans Jeu-vocal/'+n.dossier+' · '+fmt(n.duree)+' · Bouches de travail à 24 et 30 i/s. '+etat+
       (alertes.length?' À vérifier sur '+(alertes.length===1?'la réplique ':'les répliques ')+alertes.join(', ')+'.':''));
   }catch(e){if(cible===state.dernier)dire('pre-sortie',e.message)}
   finally{state.sortie=false;update()}
 }
 async function lire(){
   if(rows().some(b=>b.core.enabled()))return;
   if(!state.cap||state.lancement||state.job||state.sortie||state.chargements||!$('formulaire').reportValidity())return;
   try{
     masquer();son(null);stopVoices();
     state.lancement=true;update();
     const demande=demandeLecture(),tx=JSON.stringify(demande);
     const d=await api('prelecture',demande);
     state.lancement=false;state.job=d.id;$('pre-barre').hidden=false;$('pre-pause').hidden=false;$('pre-pause').disabled=false;
     update();suivre(d.id,tx)
   }catch(e){fin();dire('pre-note',e.message)}
 }
 function manque(mode){
   const m=state.cap?.moteurs,req=m?.[mode];
   if(!req?.length)return '';
   const aide=['core','core_fr'].includes(mode)?'Complète l’installation du studio GPU pour diriger les voix avec Core.':
     mode==='portrait'?'Pour inventer une voix, installe le profil « tout ». Les voix déjà disponibles restent utilisables.':
     mode==='wav'?'Installe le calage pour produire les pistes et les repères à partir des WAV.':
     !m.jeu?.length?'Choisis Jeu dirigé ou Rapide, ou complète l’installation.':
     state.cap.lecture.pret?'Essaie l’écoute rapide ou complète l’installation.':'Complète l’installation avec le guide du kit.';
   return 'À installer pour ce choix · '+req.join(', ')+'. '+aide
 }
 function maj(liste,busy,n,aCreer){
   if(!hosted)return;
   state.actualiserHistorique?.();
   const bloque=state.lancement||!!state.job||!!state.chargements||!!state.sortie;
   if(bloque)$('go').disabled=$('fab-go').disabled=true;
   $('pre-lire').disabled=!state.cap||busy||bloque;
   const mode=$('preset').value;
   if(mode!==state.mode){state.mode=mode;for(const b of liste)b.expose?.()}
   const imp=liste.filter(l=>l.importe).length;
   const extras=['jeu','vox','core'].includes(mode)?0:aCreer.reduce((k,l)=>{
     if(Object.keys(l.inflexions?.()||{}).length)return k+(mode==='rapide'?1:2);
     const opt=l.emotion?.();
     if(!opt?.dose||(opt.debut==='conversation'&&opt.fin===opt.debut))return k;
     return k+(mode==='rapide'||opt.dose<42?1:2)
   },0);
   const autres=$('plus-jeu').checked&&!['rapide','core'].includes(mode)?Math.ceil(aCreer.length/4):0;
   const total=n+extras+autres;
   set($('essais'),total?(imp?imp+' WAV + ':'')+total+(total>1?' prises max.':' prise max.'):imp===liste.length?'WAV uniquement':imp?imp+' WAV · montage seul':'Montage seul');
   const different=!!state.dernier&&!correspond(state.dernier);
   $('pre-export').disabled=bloque||different;
   $('pre-different').hidden=!different;
   if(different)set($('pre-different'),(state.dernier.tx?'Le texte ou les réglages ont changé.':'Écoute récupérée après ouverture du studio.')+
     ' Relance une écoute rapide du texte affiché pour exporter sa maquette.');
   if(state.cap?.leger){
     $('go').disabled=busy||bloque;set($('go'),state.job?'Lecture en cours…':'Écoute rapide');
     set($('essais'),imp?imp+' WAV':'Sur processeur')
   }else if(state.cap?.moteurs){
     const cle=aCreer.length?(mode==='core'&&aCreer.some(b=>!b.core.enabled())?'core_fr':mode):imp?'wav':'montage';
     const t=manque(cle);
     if(t){set($('note'),t);$('go').disabled=true}
     if(manque('portrait'))$('fab-go').disabled=$('fab-reprise').disabled=true
   }
 }
 function recente(){
   const volet=$('hist-pre');
   if(!volet||!volet.addEventListener)return;
   const choix=$('hist-select'),lecteur=$('hist-audio'),texte=$('hist-texte'),
         livrer=$('hist-sortie'),ouvrir=$('hist-ouvrir'),rafraichir=$('hist-relire');
   let etape=0,liste=[],action=false;
   const expliquer=msg=>dire('hist-note',msg);
   function verrou(){
      for(const x of [choix,rafraichir,ouvrir])x.disabled=action;
      livrer.disabled=texte.disabled=action||!!state.job||!!state.lancement||!!state.sortie||!!state.chargements;
   }
   state.actualiserHistorique=verrou;
   const selection=()=>liste.find(z=>z.id===choix.value);
   function changer(){
      const item=selection();lecteur.pause();lecteur.removeAttribute('src');
      lecteur.hidden=livrer.hidden=texte.hidden=!item;ouvrir.hidden=true;
      expliquer('');dire('hist-detail','');verrou();
      if(!item)return;
      lecteur.src='api/prelecture/'+item.id+'/Mix.wav';
      dire('hist-detail',item.titre+' · '+fmt(item.duree)+' · '+item.prises+(item.prises>1?' répliques':' réplique')+
        ' · Lecture '+(item.variante+1)+'. '+(item.imports||item.reprises?
        'Les WAV ou les prises reprises restent dans ce mix. Le texte seul ne les recharge pas.':'Tu peux réécouter cette version sans toucher au texte en cours.'))
   }
   async function actualiser(){
      if(action||!volet.open)return;
      const t=++etape,avant=choix.value;
      expliquer('Recherche des écoutes…');
      try{
        const r=await api('lectures-recentes',{});
        if(t!==etape||!volet.open||action)return;
        liste=r.ecoutes;choix.replaceChildren(new Option(liste.length?'Choisir une écoute…':'Aucune écoute terminée',''));
        for(const it of liste){
           const date=new Date(it.date).toLocaleString('fr-FR',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit'});
           choix.add(new Option(date+' · '+it.titre+' · '+fmt(it.duree),it.id))
        }
        if(liste.some(x=>x.id===avant))choix.value=avant;
        changer();
      }catch(e){if(t===etape)expliquer(e.message)}
   }
   async function faire(quoi){
      const n=selection();if(action||!n)return;
      ++etape;action=true;verrou();
      try{
        if(quoi==='texte'){
           expliquer('Ouverture du texte…');
           const b=await api('texte-lecture',{id:n.id});
           if(b.info.id!==n.id)throw Error('Cette séance a changé.');
           if(state.job||state.lancement||state.sortie||state.chargements)throw Error('Attends la fin du travail en cours.');
           if(adapter.rouvrir(b.texte)){
              lecteur.pause();expliquer('Texte, voix de travail et variante rouverts. Le son de cette séance reste disponible ici.')
           }else expliquer('Le texte en cours est conservé.')
        }else if(quoi==='sortie'){
           state.sortie=true;update();expliquer('Export de « '+n.titre+' »…');
           const r=await api('maquette',{id:n.id});
           expliquer('Écoute enregistrée dans Jeu-vocal/'+r.dossier+'. Le texte en cours est inchangé.');
           ouvrir.hidden=false
        }else await api('dossier-maquette',{id:n.id})
      }catch(e){expliquer(e.message)}
      finally{if(quoi==='sortie')state.sortie=false;action=false;verrou();update()}
   }
   volet.addEventListener('toggle',()=>{if(volet.open)actualiser();else{++etape;lecteur.pause()}});
   choix.onchange=changer;rafraichir.onclick=actualiser;
   livrer.onclick=()=>faire('sortie');texte.onclick=()=>faire('texte');ouvrir.onclick=()=>faire('ouvrir');
   lecteur.onplay=()=>son(lecteur);
 }
 function init(){
   if(!hosted)return;
   recente();
   $('atelier').addEventListener('play',e=>{if(e.target.tagName==='AUDIO')document.querySelectorAll('#atelier audio').forEach(z=>{if(z!==e.target&&!z.paused)z.pause()})},true);
   $('pupitre').hidden=false;$('plus-jeu-case').hidden=false;
   $('jeu-proposer').onclick=conseiller;$('jeu-masquer').onclick=cacher;
   $('pre-export').onclick=livrer;
   $('pre-dossier').onclick=async()=>{
     try{if(state.dernier)await api('dossier-maquette',{id:state.dernier.id})}catch(e){dire('pre-sortie',e.message)}
   };
   $('pre-lire').onclick=lire;$('pre-bande').onplay=()=>son($('pre-bande'));
   $('pre-pause').onclick=async()=>{
     if(!state.job)return;
     try{$('pre-pause').disabled=true;await api('interrompre',{id:state.job})}catch(e){fail(e)}
   };
   $('formulaire').addEventListener('input',e=>{if(state.dernier||e.target.closest('.jeu-options'))update()});
   api('capacites').then(cap=>{
     state.cap=cap;
     if(cap.leger){
       $('atelier').classList.add('leger');set($('mode'),'Local · version légère');
       $('atelier').querySelector('.note-legere').hidden=false
     }else if(cap.moteurs&&Object.values(cap.moteurs).some(a=>a.length)){
       set($('mode'),cap.moteurs.core_fr?.length===0?'Local · Qwen et Core prêts':'Local · installation partielle');
       if(manque('portrait')){
         const avert=create('p','aide',manque('portrait'));avert.id='fab-manque';
         $('fab-etat').insertAdjacentElement('afterend',avert)
       }
     }
     const vo=cap.lecture.voix;
     for(const p of 'ILM'){
       const lib=select(Object.fromEntries(vo.map(v=>[v,v.replaceAll('_',' ').replace(/^./,c=>c.toUpperCase())])),cap.lecture.defaut[p]);
       lib.onchange=()=>{delete state.voixFichier[p]};
       lib.id='pre-voix-'+p;$('pre-voix').append(field('Rôle '+p,lib))
     }
     appliquerVoix();
     // Un texte peut avoir été ouvert avant la réponse du studio.
     if(state.lectureSauvee)state.lectureSauvee.voix=reglagesLecture().voix;
     if(cap.prelecture){
       state.job=cap.prelecture;$('pre-pause').hidden=$('pre-barre').hidden=false;
       suivre(cap.prelecture,null)
     }
     update()
   }).catch(e=>dire('pre-note',e.message));
   update()
 }

 function tableSon(initial,callback,apercu=false){
   const noeud=create('details','interpretes mixer-son');
   const sous=create('span','resume-niveaux'),entete=create('summary','','Ambiance et bruitages ');
   entete.append(sous);noeud.append(entete);
   const note=create('p','aide',apercu?'Écoute les niveaux sur cet échange. « Avant » garde les niveaux enregistrés. Le bouton de copie du décor les applique à toute la scène.':'Les mouvements et les bruitages suivent les répliques. Ajuste leur place dans le mix sans refaire les voix.');
   const grille=create('div','niveaux'),refs={},bas=create('div','choix-niveaux');
   const noms={fond:'Fond sonore',details:'Détails du lieu',salle:'Réverbération',gestes:'Bruitages'};
   function prendre(){
     const res={};
     for(const cle in refs){
       const v=Number(refs[cle].r.value);
       if(v)res[cle]=v
     }
     return res
   }
   function marquer(){
     for(const [k,{r,o}] of Object.entries(refs)){
       const a=Number(r.value),v=a<=-36?'Coupé':(a>0?'+':'')+String(a).replace('.',',').replace('-','−')+' dB';
       set(o,v);r.setAttribute('aria-valuetext',v)
     }
     const actif=Object.keys(prendre()).length>0;
     set(sous,actif?'· personnalisé':'');
     const conjoint=Number(refs.fond.r.value)<=-36;
     refs.details.r.disabled=conjoint;
     if(conjoint)set(refs.details.o,'Coupé')
   }
   function poser(data,alerter=true){
     for(const k in refs){
        const val=data?.[k]??0;
        if(typeof val!=='number'||!Number.isFinite(val)||val< -36||val>8)throw Error('Niveau sonore incorrect.');
        refs[k].r.value=String(val)
     }
     marquer();if(alerter)callback()
   }
   for(const [k,nom] of Object.entries(noms)){
     const n=create('label','niveau-son'),r=create('input'),o=create('output');
     r.type='range';r.min='-36';r.max='8';r.step='0.5';r.dataset.canal=k;r.setAttribute('aria-label',nom);
     r.oninput=()=>{marquer();callback()};
     n.append(create('span','',nom),o,r);
     refs[k]={r,o};grille.append(n)
   }
   function proposer(nom,obj){
     const a=btn(nom,()=>poser(obj),nom,'second petit');
     bas.append(a)
   }
   proposer('Dialogue intime',{fond:-6,details:-12,salle:-5,gestes:-3});
   proposer('Lieu animé',{fond:4,details:2,salle:2,gestes:2});
   proposer('Sans fond',{fond:-36});
   proposer('Niveaux du lieu',{});
   if(apercu||Object.keys(initial||{}).length)proposer('Réinitialiser',initial||{});
   noeud.append(note,grille,bas);poser(initial,false);
   const original=JSON.stringify(prendre());
   return {noeud,prendre,poser,change:()=>JSON.stringify(prendre())!==original,
      masquer:(sec)=>{noeud.hidden=sec}}
 }
 let consoleSon;
 function chargerSon(v){
   const f=tableSon(v,()=>update());
   $('mix-general').replaceChildren(f.noeud);consoleSon=f;
   const masquer=()=>f.masquer($('lieu').value==='sec');
   state.ecouteLieu?.abort();state.ecouteLieu=new AbortController();
   $('lieu').addEventListener('change',masquer,{signal:state.ecouteLieu.signal});
   masquer()
 }
 function niveaux(){
   const a=consoleSon?.prendre()||{};return Object.keys(a).length?{son:a}:{}
 }
 return {nuances,pupitre,respiration,sonsAir,phraser,bascule,tableSon,chargerSon,niveaux,chargerLecture,archiveLecture,noterLecture,lectureModifiee,
   manque,leger:()=>!!state.cap?.leger,lecture:lire,charge:()=>!!state.chargements||!!state.sortie,ajout,maj,init,expr,depot,nettoyer,son,cacher,masquer,sources,options:()=>({imports:sources(rows()),conseils:$('preset').value!=='core'&&$('plus-jeu').checked})};
};
