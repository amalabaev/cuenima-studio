'use strict';
/* Un échange du montage, avec la piste de comparaison, l'historique et la copie. */
window.montageCuenima=function outils(a){
 const {$,set,create,btn,field,api,renderTask,watch,defaults,seconde,selectedLabel,fail,occupe}=a;
 const panel=$('retouche'),prendre=(t,c,v)=>create(t,c,v);
 const div=(c)=>prendre('div',c),p=(s='',c='aide')=>prendre('p',c,s);
 const range=(lo,hi,step=1)=>{const r=create('input');r.type='range';r.min=lo;r.max=hi;r.step=step;return r};
 const numero=i=>String(i).padStart(2,'0'),duree=x=>x.toFixed(2).replace('.',',')+' s';
 const garder=(n,t,c='')=>{n.hidden=!t;if(c)n.className=c;set(n,t||'')};
 const cut=(x,n)=>x.length>n?x.slice(0,n-1)+'…':x;
 let run=null,attente=0;
 function fermer(){
   attente++;
   if(run){run.dispose();run=null}
   panel.hidden=true;panel.replaceChildren()
 }
 async function installer(d,id,revision){
   fermer();const token=attente;
   let analyse;
   const patience=setTimeout(()=>{
     if(token!==attente)return;
     const statut=p('Préparation des comparaisons de voix. Sur un ancien montage, cette première analyse peut prendre un moment. Tu peux déjà écouter la scène.','aide patiente');
     statut.setAttribute('role','status');panel.hidden=false;panel.replaceChildren(statut)
   },470);
   try{analyse=await api('ecoute/'+id)}
   catch(e){analyse={lignes:{},tempo:[],reperes:{},alerte:e.message}}
   finally{clearTimeout(patience)}
   if(token!==attente)return;
   panel.replaceChildren();panel.hidden=true;
   const items=[...$('prises').children],lignes=d.distribution.lines,core=d.preset==='core';
   if(items.length!==lignes.length||!items.length)return;
   let pos=0,past=[],next=[],playing='',raf=0,stamp=0,controller=null,timer=0,fichier='',mustStay=false,lastMeta=null,lastSon=null,source='',after=null,actual=true;
   const who=v=>d.scene.personnages?.[v.p]||defaults[v.p]||v.p;
   const controle=k=>analyse.ecarts?.prises?.[k]||{};
   const pointDeJeu=k=>{
     const v=controle(k);
     if(v.decalage==='a_ecouter')return 'Timbre à vérifier';
     if(v.souffle==='present')return 'Vérifier le souffle';
     if(v.rire==='present')return 'Rire probable';
     if(v.aigu==='present')return 'Registre très haut';
     return ''
   };
   const rep=j=>analyse.lignes[String(j+1)]||{variantes:[],alertes:[]};
   const diff=j=>items[j].modifie(),url=()=>'Creations/'+id+'/Prises/';
   const refs=items.map(c=>c.regie.temoin);
   const capture=()=>items.map(({regie:r,importe})=>[r.drop.value,r.delay.value,r.gain.value,importe?.token||'',r.air||null]);
   const top=div('avant-montage'),heading=div('titre-retouche'),actions=div('edits');
   const h=prendre('h2','','Régler un échange'),nombre=prendre('span','pull');
   heading.append(h,nombre);
   const status=p('','etat-court');status.setAttribute('role','status');
   function action(texte,fn,title='',classe='second petit'){
     return btn(texte,()=>{try{Promise.resolve(fn()).catch(fail)}catch(e){fail(e)}},title||texte,classe)
   }
   const undo=action('Annuler',()=>tirer(past,next),'Annuler le dernier réglage'),
   redo=action('Rétablir',()=>tirer(next,past),'Rétablir le dernier réglage'),
   garderCopie=action('Enregistrer une copie',copier,'Créer une autre version en conservant ce montage','primary copie');
   actions.append(undo,redo,garderCopie);
   top.append(heading,actions);panel.append(top);
   if(d.parent)panel.append(action('← Montage d’origine',()=>watch(d.parent),'Rouvrir la version avant ces retouches','lien petit ancetre'));
   if(analyse.alerte)panel.append(p('Conseils indisponibles. '+analyse.alerte));
   const navigation=div('navigation'),numLigne=prendre('select','focus-choix');
   numLigne.setAttribute('aria-label','Réplique à régler');
   const prev=action('←',()=>aller(pos-1),'Réplique précédente','pas'),suiv=action('→',()=>aller(pos+1),'Réplique suivante','pas');
   const reperto=action('Toutes les prises',()=>items[pos].scrollIntoView({block:'center'}),'Rejoindre la réplique dans la liste complète','lien petit');
   navigation.append(prev,numLigne,suiv,reperto);panel.append(navigation);
   const passage=div('passage');panel.append(passage);
   const rail=div('onde'),cnv=prendre('canvas','signal'),cursor=div('curseur');
   cursor.hidden=true;cnv.setAttribute('aria-label','Tracé des voix et position de la lecture');
   const barre=range(0,1000);barre.className='scrub';barre.setAttribute('aria-label','Se déplacer dans l’échange');
   const cadre=div('couronne');
   rail.append(cnv,cursor,barre);cadre.append(rail);
   const player=prendre('audio','extrait'),transport=div('transport');
   player.preload='metadata';player.hidden=true;
   const before=action('▷ Avant',()=>jouer(true),'Jouer le dernier montage enregistré','compare avant'),
         now=action('▷ Mon essai',()=>jouer(false),'Jouer mes choix et mes réglages','compare apres');
   const compteur=prendre('output','compteur','0,00 s');
   const espaces=prendre('select','choix-lieu');
   for(const opt of $('lieu').options)espaces.add(new Option(opt.label,opt.value));
   espaces.value='sec';espaces.setAttribute('aria-label','Décor sonore de l’extrait');
   const modeLabel=field('Écoute',espaces,'scope');
   transport.append(before,now,compteur,modeLabel,player);cadre.append(transport);
   const remarque=p('','mesure-extrait');remarque.hidden=true;
   const sceneDuFilm=d.scene.scene;
   const nomsLieux=Object.fromEntries([...espaces.options].map(o=>[o.value,o.text]));
   const adopter=action('Copier dans ce décor',()=>copier(true),'Utiliser ce lieu pour toute la scène dans une nouvelle copie','second petit adopter');
   const comparer=prendre('input','ecouter-original');comparer.type='checkbox';
   const origine=prendre('label','retour-decor');
   origine.append(comparer,document.createTextNode('« Avant » dans le décor enregistré'));
   const avertLieu=p('','indication-lieu'),choixDecor=div('ecoute-decor');
   choixDecor.append(avertLieu,origine,adopter);choixDecor.hidden=true;
   const consoleLieu=seconde.tableSon(d.scene.son,()=>{etatLieu();programme(270)},true);
   consoleLieu.masquer(espaces.value==='sec');
   const etatLieu=()=>{
      consoleLieu.masquer(espaces.value==='sec');
      choixDecor.hidden=espaces.value===sceneDuFilm&&!consoleLieu.change();
      set(avertLieu,'Décor du montage · '+(nomsLieux[sceneDuFilm]||sceneDuFilm));
      set(adopter,'Copier la scène · '+(nomsLieux[espaces.value]||espaces.value));
      adopter.disabled=occupe()||items.some(c=>c.depotEnCours)
   };
   let finMot=null,vueAvant=false,vueCourbe='';
   const courbe=window.courbeCuenima({
     charger:()=>api('intonation',payload(vueAvant)),
     lire:async(debut,fin)=>{
       clearTimeout(timer);seconde.son(player);stop();
       await charger(vueAvant,true,[debut,fin])
     }
   });
   function dessinerCourbe(avant){
     vueAvant=avant;
     const pack=payload(avant),k=String(pack.i);
     // Un gain ou une réverbération différents ne modifient pas la voix sèche.
     const sig=JSON.stringify([pack.id,k,pack.version,pack.picks?.[k],pack.imports?.[k]]);
     if(sig!==vueCourbe){vueCourbe=sig;courbe.vider()}
   }
   panel.append(cadre,remarque,courbe.noeud,consoleLieu.noeud,choixDecor);
   const bal=div('calage'),info=div('delta'),entree=range(-250,3000,1),etiquette=prendre('output','temps-ms'),precision=prendre('input','nombre-ms');
   precision.type='number';precision.min=-250;precision.max=3000;precision.step=1;
   precision.setAttribute('aria-label','Délai voulu en millisecondes');
   entree.setAttribute('aria-label','Ajuster le délai avant la réponse');
   const timing=div('delai-reponse'),cad=div('positionner'),limites=div('limites'),choix=div('reglages-express'),help=p('');
   const auto=action('Auto',()=>modifier(()=>items[pos].regie.delay.value=''),'Laisser le moteur placer la réponse');
   const moins=action('−100',()=>nudge(-100),'Avancer de cent millisecondes'),plus=action('+100',()=>nudge(100),'Retarder de cent millisecondes');
   const reset=action('Réinitialiser',()=>modifier(()=>fix(pos,refs[pos])),'Reprendre les réglages et la prise du dernier mix','lien petit remettre');
   const titre=prendre('span','ouvrant','Délai avant la réponse');
   info.append(titre,etiquette);
   limites.append(prendre('span','','−250 ms'),prendre('span','','3 s'));
   timing.append(entree,limites);cad.append(timing,moins,precision,plus,auto);
   const conseil=action('',()=>modifier(()=>items[pos].regie.delay.value=analyse.tempo[pos].gap_ms),'Essayer cette durée, puis écouter','second petit appui');
   choix.append(conseil,help,reset);bal.append(info,cad,choix);panel.append(bal);
   let audition=null;
   const prise=div('variantes'),temoin=p(''),coherence=div('coherence');
   const respiration=seconde.respiration(null,x=>modifier(()=>{items[pos].regie.air=x}),()=>jouer(false).catch(fail));
   panel.append(respiration.el,prise,temoin,coherence,status);
   const retry=prendre('details','rejouer'),titreRejeu=prendre('summary',''),
         devis=div('ecriture-rejeu'),listeJeu=seconde.nuances,
         texteNeuf=prendre('textarea','nouvelle-phrase'),motFort=prendre('select','accent-rejeu'),
         premiere=prendre('select','attaque-jeu'),secondeInt=prendre('select','arrivee-jeu'),
         force=range(0,100),vol=prendre('output','dose'),bascule=prendre('input','mot-jeu'),place=range(5,95),
         avisRejeu=p('','aide'),brouillons=new Map();
   texteNeuf.rows=2;texteNeuf.maxLength=165;
   for(const [code,label] of Object.entries(listeJeu))premiere.add(new Option(label,code));
   secondeInt.add(new Option('Même émotion',''));
   for(const [code,label] of Object.entries(listeJeu))secondeInt.add(new Option(label,code));
   bascule.maxLength=40;bascule.placeholder='Facultatif, par ex. enfin';
   const cadreInt=field('Intensité',force,'force-jeu'),suiteInt=field('Sur quel mot ?',bascule),
         instant=field('Ou vers quelle position ?',place,'force-jeu'),pct=prendre('output','dose');
   const agirRejeu=action('Créer une nouvelle interprétation',lancerRejeu,'Rejouer cette seule réplique dans une copie','primary refabriquer');
   const retourRejeu=action('Repartir de la prise',()=>{brouillons.delete(pos);partenaire.retouche();chargerIntentions()},'Repartir de l’interprétation sélectionnée','lien petit');
   cadreInt.append(vol);instant.append(pct);
   const grp=div('jeu-ligne'),piv=div('jeu-ligne bascule'),ed=div('boutons-rejeu');
   grp.append(field('Départ',premiere),field('Arrivée',secondeInt),cadreInt);
   piv.append(suiteInt,instant);ed.append(agirRejeu,retourRejeu);
   const insistance=div('cible-appui'),aideAppui=p('','aide');
   insistance.append(field('Mot à souligner',motFort),aideAppui);
   const voixRejeu=seconde.pupitre({});
   const partenaire=window.repliqueCuenima({
     etat:()=>{
       const prec=lignes[pos-1],l=lignes[pos],c=items[pos];
       if(!pos||!prec||items[pos].regie.delay.disabled||l.p===prec.p)return null;
       const appel=items[pos-1],tx=texteNeuf.value.trim();
       const raison=!tx?'Écris d’abord ta réplique.':
         appel.importe||c.importe||c.courante().model==='import'||appel.courante().model==='import'?
         'Les WAV personnels restent en dehors de cette écoute. Tu peux régler la réponse à l’oreille.':'';
       const cle=JSON.stringify([pos,appel.courante().key,raison,tx.includes('?')]);
       return {i:pos+1,nom:who(prec),cle,raison}
     },
     propositions:()=>api('partenaire',{...payload(),texte:texteNeuf.value.trim()}),
     preparer:(opt,delai)=>{
       const fin=edition().inflexions?.debit_fin;
       premiere.value=opt.expression.debut;
       if(secondeInt.value===premiere.value)secondeInt.value='';
       const garder=fin!=null&&secondeInt.value&&Number(opt.expression.dose)>0;
       force.value=opt.expression.dose;
       voixRejeu.charger(garder?{...opt.inflexions,debit_fin:fin}:opt.inflexions);
       brouillons.set(pos,{...edition(),texte:texteNeuf.value});
       if(delai&&!items[pos].regie.delay.disabled)modifier(()=>{items[pos].regie.delay.value=opt.delai});
       etatRejeu();
       return (secondeInt.value?'La bascule vers « '+listeJeu[secondeInt.value]+' » est conservée. ':'')+
         (delai?'Départ proposé à +'+opt.delai+' ms.':'Délai inchangé.')
     },
     jouer:async i=>{
       clearTimeout(timer);seconde.son(player);stop();
       await charger(false,true,[0,Infinity],i)
     }
   });
   const exemples=action('▷ Écouter les émotions',()=>{
     const p=lignes[pos].p,depart=premiere.value,ici=pos;
     clearTimeout(timer);controller?.abort();stamp++;stop();seconde.son(player);
     window.cabineDeJeu({voix:d.scene.casting?.[p],p,depart,ton:depart,
       appliquer:(k,endroit)=>{
         if(ici!==pos||!retry.isConnected)return;
         const champ=endroit==='fin'?secondeInt:premiere;
         champ.value=k;if(secondeInt.value===premiere.value)secondeInt.value='';
         champ.dispatchEvent(new Event('input',{bubbles:true}))
       }})
   },'Comparer le naturel et les émotions avant de rejouer','gm-ouvrir');
   devis.append(field('Réplique',texteNeuf),partenaire.noeud,grp,piv,exemples,insistance,voixRejeu.el,avisRejeu,ed);
   function termes(cible){
     const nu=s=>s.toLocaleLowerCase('fr').replaceAll('’',"'").normalize('NFD').replace(/\p{M}/gu,'');
     const mots=texteNeuf.value.match(/[\p{L}\d]+(?:[’'\-][\p{L}\d]+)*/gu)||[];
     const uniques=mots.map(nu),dispo=mots.filter((w,i)=>w.length<=30&&uniques.indexOf(uniques[i])===uniques.lastIndexOf(uniques[i]));
     motFort.replaceChildren(new Option('Aucun mot en particulier',''));
     for(const w of dispo)motFort.add(new Option(w,w));
     if(cible&&!dispo.includes(cible)&&nu(texteNeuf.value).includes(nu(cible))&&cible.length<=30)
       motFort.add(new Option(cible,cible));
     motFort.value=cible||'';if(motFort.selectedIndex<0)motFort.selectedIndex=0
   }
   texteNeuf.addEventListener('input',()=>termes(motFort.value));
   retry.append(titreRejeu,devis);if(!core)panel.append(retry);
   function edition(){
     voixRejeu.contexte(secondeInt.value&&secondeInt.value!==premiere.value&&Number(force.value)>0,bascule.value);
     const expression={debut:premiere.value,dose:Number(force.value),fin:secondeInt.value||premiere.value};
     if(expression.fin!==expression.debut){
       const mot=bascule.value.trim();
       if(mot)expression.pivot=mot;
       else expression.centre=Number(place.value)
     }
     return {texte:texteNeuf.value.trim(),expression,accent:motFort.value,inflexions:voixRejeu.lire()}
   }
   function etatRejeu(){
     const l=lignes[pos],c=items[pos],form=edition();
     partenaire.maj();
     piv.hidden=form.expression.fin===form.expression.debut;
     vol.value=force.value+' %';place.disabled=!!bascule.value.trim();
     pct.value=place.disabled?'Mot repère':place.value+' %';
     set(titreRejeu,'Rejouer la réplique '+l.i+' · '+who(l));
     const poursuit=form.texte===l.text;
     const e=form.accent;
     if(!e)set(aideAppui,'Essaie deux lectures en déplaçant l’accent sur un autre mot.');
     else if(e.length<2||e.length>25||form.texte.indexOf(e)<2||e.includes(' '))set(aideAppui,'Le mixage souligne ce passage en ajustant le volume.');
     else set(aideAppui,'Qwen tente de faire ressortir « '+e+' » par l’intonation. Le mix ajuste aussi le volume.');
     const importe=!!c.importe;
     const inadapte=voixRejeu.etat(d.scene.casting?.[l.p]||'');
     const manque=inadapte?'Remets le phrasé à zéro ou choisis une voix étalonnée.':seconde.manque('jeu');
     agirRejeu.disabled=occupe()||importe||!!manque||!form.texte||items.some(x=>x.depotEnCours);
     const source=c.courante().model==='import'?'Le personnage utilise la voix de synthèse prévue. Le WAV reste privé. ':'';
     const note=importe?'Retire le WAV ajouté à cette réplique pour pouvoir la rejouer.':
       source+'Qwen crée jusqu’à trois prises dans une copie. '+(poursuit?'Tu pourras aussi reprendre celle que tu écoutes ici.':'Le texte actuel reste dans le montage d’origine.')+
       (lignes.length>1?' Les autres répliques gardent tes choix.':'');
     garder(avisRejeu,manque||note);
     set(retourRejeu,poursuit?'Repartir de la prise':'Annuler la réécriture')
   }
   function chargerIntentions(){
     const l=lignes[pos],c=items[pos],x=brouillons.get(pos),ton=l.direction?.ton||'conversation';
     const proposition=x?.expression||c.courante().expression||d.scene.lines[pos]?.expression||
       {debut:Object.hasOwn(listeJeu,ton)?ton:ton==='retenue'?'contenu':'conversation',dose:68};
     voixRejeu.charger(x?.inflexions??c.courante().inflexions??d.scene.lines[pos]?.inflexions??{});
     texteNeuf.value=x?.texte??l.text;termes(x?.accent??d.scene.lines[pos]?.accent??'');
     premiere.value=Object.hasOwn(listeJeu,proposition.debut)?proposition.debut:'conversation';
     secondeInt.value=proposition.fin!==premiere.value&&Object.hasOwn(listeJeu,proposition.fin)?proposition.fin:'';
     force.value=proposition.dose??68;bascule.value=proposition.pivot||'';place.value=proposition.centre??50;
     etatRejeu()
   }
   for(const ctrl of [premiere,secondeInt])ctrl.addEventListener('input',()=>{
     if(ctrl.value&&ctrl.value!=='conversation'&&Number(force.value)===0)force.value=68
   });
   devis.addEventListener('input',e=>{if(partenaire.noeud.contains(e.target))return;partenaire.retouche();brouillons.set(pos,{...edition(),texte:texteNeuf.value});etatRejeu()});
   async function lancerRejeu(){
     if(agirRejeu.disabled||occupe())return;
     const pack=payload();
     pack.reference=Object.fromEntries(refs.map(([k],j)=>[String(j+1),k]));
     delete pack.lieu;delete pack.son;pack.rejouer=edition();
     agirRejeu.disabled=true;player.pause();mustStay=true;
     try{await renderTask('rejouer',pack)}
     finally{mustStay=false;if(panel.isConnected&&token===attente){suivi();etatRejeu()}}
   }
   const titreAlt=(t,no)=>t.core?[t.core.label,selectedLabel(t.core)].filter(Boolean).join(' · '):t.model==='import'?'WAV importé':t.expression?[seconde.expr(t.expression),seconde.phraser(t.inflexions),t.appui_vocal?'Appui sur « '+t.appui_vocal+' »':'',seconde.bascule(t)].filter(Boolean).join(' · '):('Prise '+(no+1)+' · '+(t.model==='vox'?'Vox':'Qwen'));
   // Un choix peut porter sur les deux moitiés d'un même enregistrement.
   function fix(j,tab){
     const r=items[j].regie;
     if(tab){items[j].changerSon?.(tab[3]||'');r.drop.value=tab[0];r.delay.value=tab[1];r.gain.value=tab[2];r.air=tab[4]||null}
     if(!r.drop.value)r.drop.value=r.temoin[0];r.refresh();items[j].associer?.()
   }
   function modifSons(table){
     const pairs=Object.entries(table);
     if(pairs.some(([i])=>items[i-1].importe))throw Error('Retire ou enregistre d’abord le WAV ajouté.');
     for(const [i,k] of pairs){const r=items[i-1].regie;r.drop.value=k;fix(i-1)}
   }
   function tirer(dep,arr){
     if(!dep.length)return;
     const choix=dep.pop();arr.push({tab:capture(),j:pos});
     choix.tab.forEach((t,j)=>fix(j,t));after=capture();aller(choix.j)
   }
   function enregistrer(){
     const cour=capture();
     if(after&&JSON.stringify(cour)!==JSON.stringify(after)){
       past.push({tab:after,j:pos});
       if(past.length>90)past.shift();next=[]
     }
     after=cour;suivi()
   }
   function modifier(fn,listen=false){
     fn();enregistrer();montrer();if(!brouillons.has(pos))chargerIntentions();
     if(listen)jouer(false).catch(fail);else programme()
   }
   function nudge(delta){
     const v=Number(precision.value);
     modifier(()=>items[pos].regie.delay.value=Math.min(3000,Math.max(Number(entree.min),v+delta)))
   }
   function suivi(){
     const n=items.filter((x,i)=>diff(i)).length;
     undo.disabled=!past.length;redo.disabled=!next.length;
     const enCours=items.some(c=>c.depotEnCours);
     garderCopie.disabled=occupe()||!n||enCours;adopter.disabled=occupe()||enCours;
     if(texteNeuf.value)etatRejeu();
     $('exporter').disabled=occupe()||enCours;
     set($('exporter'),items.some(x=>x.importe)?'Créer une copie avec les WAV':'Actualiser ce montage');
     set(nombre,n?n+(n>1?' retouches':' retouche'):'Original');
     reset.hidden=!diff(pos);
     audition?.maj();
     for(const [i,o] of [...numLigne.options].entries())o.textContent=libLigne(i)
   }
   function libLigne(j){
     const l=lignes[j];
     return (diff(j)?'• ':'')+numero(l.i)+' · '+who(l)+'  —  '+cut(l.text,56)
   }
   function aller(j){
     if(j<0||j>=items.length)return;
     pos=j;numLigne.value=String(j);prev.disabled=!pos;suiv.disabled=pos===items.length-1;
     montrer();chargerIntentions();programme(0)
   }
   function montrer(){
     const l=lignes[pos],t=analyse.tempo[pos],c=items[pos],r=c.regie,
           lock=r.delay.disabled;
     respiration.charger(r.air);
     const vocal=d.scene.casting?.[l.p];
     respiration.etat(l.ecoute?'Cette réaction est déjà placée sur les mots du partenaire.':
        c.courante().core?.voice?'Les gestes enregistrés sont réservés aux voix françaises de référence.':
        c.importe||c.courante().model!=='qwen'?'Sélectionne une prise Qwen de la voix de référence.':
        vocal&&!['jour','malice','proche'].includes(vocal)?'Le geste demande Conversation, Proximité ou Mamie.':'');
     passage.replaceChildren();
     const left=Math.max(0,pos-1),right=Math.min(lignes.length,pos+2);
     for(let i=left;i<right;i++){
       const z=lignes[i],b=action('',()=>aller(i),'Régler la réplique '+z.i,'tour'+(i===pos?' foyer':''));
       b.dataset.i=z.i;b.dataset.role=z.p;b.setAttribute('aria-pressed',String(pos===i));
       b.append(prendre('span','interlocuteur',numero(z.i)+' · '+who(z)),prendre('span','mots',z.text));passage.append(b)
     }
     passage.style.setProperty('--nb',right-left);
     entree.min=precision.min=r.delay.min;
     limites.firstElementChild.textContent=Number(entree.min)===85?'85 ms':'−250 ms';
     courante();cad.hidden=lock;
     titre.textContent=lock?(pos?'Réaction calée sur un mot':'Départ de la scène'):'Délai avant la réponse';
     conseil.hidden=core||lock||!t||!t.delta_ms||t.protege;
     if(!conseil.hidden){
       conseil.title=t.raison;
       set(conseil,'Essayer '+t.gap_ms+' ms');conseil.classList.toggle('actuel',Number(r.delay.value)===t.gap_ms)
     }
     set(help,lock?(pos?'Pour modifier ce repère, reprends le texte.':'Sélectionne une réponse pour déplacer son départ.'):
        !conseil.hidden?t.raison:Number(entree.min)===85?'Même voix. Il faut laisser au moins 85 ms entre les deux répliques.':'Une valeur négative fait commencer la réponse avant la fin du partenaire.');
     const note=rep(pos),cles=new Set([r.temoin[0]]);
     prise.replaceChildren();garder(temoin,'');
     if(core)for(const v of l.options)cles.add(v.key);
     else for(const v of note.variantes||[])cles.add(v.key);
     if(!note.verrouillee){
       if(cles.size===1)for(const v of l.options.slice(0,3))cles.add(v.key);
       if(l.options.some(o=>o.expression)&&l.options.length<=4)for(const v of l.options)cles.add(v.key)
     }
     if(!cles.has(r.drop.value))cles.add(r.drop.value);
     if(d.rejouer?.i===pos+1&&d.rejouer.meme_texte)cles.add(d.rejouer.originale);
     for(const k of cles){
       const no=l.options.findIndex(u=>u.key===k);if(no<0)continue;
       const opt=l.options[no],v=note.variantes?.find(v=>v.key===k);
       const major=opt.key===r.temoin[0],actif=opt.key===r.drop.value&&!c.importe;
       const b=action('',()=>modifier(()=>modifSons(v?.choix||{[l.i]:opt.key}),true),
         'Choisir et écouter '+titreAlt(opt,no),'variante'+(actif?' active':''));
       b.disabled=!!c.importe;b.setAttribute('aria-pressed',String(actif));
       b.append(prendre('span','var-nom',titreAlt(opt,no)),prendre('span','var-indice',
          [major?'Montage':k===d.rejouer?.originale?'Prise précédente':v?.raison||'Autre lecture',duree(opt.duration),pointDeJeu(k),Object.keys(v?.choix||{}).length>1?'en duo':''].filter(Boolean).join(' · ')));
       prise.append(b)
     }
     prise.hidden=cles.size<=1&&!c.importe;
     const remarques=[];
     if(c.importe)remarques.push('Le WAV ajouté remplacera cette voix dans la copie.');
     else{
       const st=note.variantes?.find(v=>v.key===r.drop.value);
       for(const m of r.drop.value===r.temoin[0]?note.alertes||[]:st?.alertes||[])if(typeof m==='string')remarques.push(m);
       if(c.courante().core?.warning)remarques.push(c.courante().core.warning);
       if(c.courante().warnings?.length)remarques.push(...c.courante().warnings);
       const controles=controle(r.drop.value);
       if(controles.passage?.avis)remarques.push(controles.passage.avis+' Vérifie les deux parties dans « Voir l’intonation ».');
       else if(controles.decalage==='a_ecouter')remarques.push('Ce timbre paraît éloigné du portrait de départ. Écoute aussi une autre prise du même rôle.');
       for(const m of controles.alertes||[])if(typeof m==='string')remarques.push(m);
       if(controles.rire==='present')remarques.push('Un rire est probable. Vérifie si le personnage reste reconnaissable.')
     }
     garder(temoin,[...new Set(remarques)].join(' · '));
     suivi()
   }
   function courante(lecture){
     const e=items[pos].regie.delay,lock=e.disabled,vid=e.value==='',v=vid?(lecture??Math.round(1000*(analyse.reperes[String(pos+1)]?.gap??lignes[pos].gap??.18))):Number(e.value);
     entree.value=v;precision.value=v;
     set(etiquette,lock&&pos?'Sur le mot':((vid&&!lock?'Auto · ':'')+v+' ms'+(v<0?' · chevauchement':'')));
     auto.classList.toggle('actuel',vid);
   }
   function payload(avant=false){
     const pack={id,i:pos+1,version:d.version,lieu:espaces.value};
     if(avant){
       if(comparer.checked)pack.lieu=sceneDuFilm;
       if(d.rejouer?.i===pos+1&&d.rejouer.avant&&d.parent){
         pack.id=d.parent;pack.version=d.rejouer.avant
       }
       return pack
     }
     if(consoleLieu.change())pack.son=consoleLieu.prendre();
     pack.imports=seconde.sources(items);pack.picks={};pack.changes={};
     for(const item of items){
        const {i,k,adj}=item.value();
        pack.picks[i]=k;pack.changes[i]=adj
     }
     return pack
   }
   async function copier(decoration=false){
     if(occupe()||items.some(c=>c.depotEnCours))return;
     const pack=payload();
     pack.reference=Object.fromEntries(refs.map(([k],j)=>[String(j+1),k]));
     delete pack.i;
     if(!decoration){delete pack.lieu;delete pack.son}
     garderCopie.disabled=adopter.disabled=true;player.pause();mustStay=true;
     try{await renderTask('copie',pack)}
     finally{mustStay=false;suivi()}
   }
   function stop(){
     finMot=null;player.pause();playing='';set(before,'▷ Avant');set(now,'▷ Mon essai');
     for(const b of [before,now]){b.classList.remove('on');b.setAttribute('aria-pressed','false')}
     annule();avance()
   }
   function annule(){if(raf){cancelAnimationFrame(raf);raf=0}}
   function avance(){
     if(!lastMeta)return;
     const t=Math.max(0,player.currentTime)||0;
     if(finMot!==null && t>=finMot){stop();return}
     const repere=lastMeta.lignes.find(l=>l.i===pos+1);
     courbe.position(playing&&repere&&t>=repere.debut&&t<=repere.fin?t-repere.debut:null);
     const part=t/lastMeta.duree;
     cursor.style.left=100*Math.min(part,1)+'%';cursor.hidden=false;
     barre.value=Math.round(1000*part);barre.setAttribute('aria-valuetext',duree(t));
     set(compteur,duree(t)+' / '+duree(lastMeta.duree));
     for(const b of passage.children){
       const v=lastMeta.lignes.find(l=>l.i===Number(b.dataset.i));
       b.classList.toggle('parle',!!v&&t>=v.debut-.015&&t<v.fin+.025&&!!playing)
     }
     annule();if(!player.paused&&!player.ended)raf=requestAnimationFrame(avance)
   }
   player.onended=stop;
   player.onpause=()=>{if(playing&&player.paused)stop()};
   player.onplay=()=>{seconde.son(player);avance()};
   player.onseeked=avance;barre.oninput=()=>{
     if(!lastMeta||!player.src||!actual)return;
     finMot=null;player.currentTime=lastMeta.duree*barre.valueAsNumber/1000;avance()
   };
   function peindre(){
     if(!lastSon||!lastMeta||!cnv.isConnected)return;
     const ratio=Math.min(devicePixelRatio||1,2),w=cnv.clientWidth,h=cnv.clientHeight;
     if(w<1||h<1)return;
     const g=cnv.getContext('2d');cnv.width=Math.round(w*ratio);cnv.height=Math.round(h*ratio);g.scale(ratio,ratio);
     g.fillStyle='#102e32';g.fillRect(0,0,w,h);
     const q=w/lastMeta.duree,base=h*.62,zig=lastSon,raw=zig.length/w;
     const teintes={I:'#ffb789',M:'#ffd36f',L:'#8ce0d0'};
     const zones=lastMeta.lignes.map(x=>({...x,left:x.debut*q,right:x.fin*q,color:teintes[lignes[x.i-1].p]}));
     for(const z of zones){
       g.fillStyle=z.color+(z.i===pos+1?'25':'0c');g.fillRect(z.left,0,z.right-z.left,h);
       g.fillStyle=z.color;g.fillRect(z.left,0,1,h);
       if(z.i===pos+1)g.fillRect(z.left,0,z.right-z.left,3);
       const nom=who(lignes[z.i-1]);g.font='600 12px Segoe UI, system-ui';
       if(g.measureText(nom).width<z.right-z.left-10)g.fillText(nom,z.left+7,18);
       else if(z.right-z.left>22)g.fillText(String(z.i),z.left+4,17)
     }
     const key=zones.find(z=>z.i===pos+1);
     if(key&&key.ecart>0&&pos>0&&key.ecart*q/1000>46){
       const center=key.left-key.ecart*q*.0005;
       g.textAlign='center';g.fillStyle='#f0dfbe';g.font='11px Segoe UI';g.fillText(key.ecart+' ms',center,17);g.textAlign='start'
     }
     for(let x=0;x<w;x+=2){
       let mx=0;
       const fin=Math.min(zig.length,(x+2)*raw);
       for(let i=Math.floor(x*raw);i<fin;i++)mx=Math.max(mx,Math.abs(zig[i]));
       const z=zones.filter(k=>x>=k.left-1&&x<=k.right).sort((u,v)=>(v.i===pos+1)-(u.i===pos+1))[0];
       const n=Math.max(.45,Math.min(1,1.32*Math.pow(mx,.70))*(h*.33));
       g.fillStyle=z?z.color:'#86aaa5';g.fillRect(x,base-n,1.44,n*2)
     }
     for(const z of zones)if(z.air?.place){
         const x=z.air.debut*q,large=Math.max(2,(z.air.fin-z.air.debut)*q);
         g.save();g.fillStyle=z.color;g.globalAlpha=.2;g.fillRect(x,h*.29,large,h*.67);
         g.globalAlpha=1;g.fillRect(x,h-4,large,3);g.restore()
     }
     if(key?.appui){
       const b=key.appui;g.save();
       g.fillStyle='#feb767';g.globalAlpha=.21;
       g.fillRect(b.t*q,24,Math.max(2,(b.fin-b.t)*q),h-24);
       g.globalAlpha=1;g.fillRect(b.t*q,h-4,Math.max(2,(b.fin-b.t)*q),4);g.restore()
     }
     if(key?.bascule){
       const b=key.bascule,x=b.t*q;g.save();
       g.strokeStyle='#fff3ce';g.lineWidth=1.5;g.setLineDash([4,3]);
       g.beginPath();g.moveTo(x,24);g.lineTo(x,h);g.stroke();
       g.fillStyle='#fff3ce';g.beginPath();g.moveTo(x-4,24);g.lineTo(x+4,24);g.lineTo(x,30);g.closePath();g.fill();
       g.restore()
     }
   }
   const ro=new ResizeObserver(peindre);ro.observe(cnv);
   function programme(ms=165){
     clearTimeout(timer);controller?.abort();stamp++;stop();source='';actual=false;
     dessinerCourbe(false);rail.classList.add('attente');
     timer=setTimeout(()=>charger(false,false).catch(incident),ms)
   }
   function incident(e){
     if(e.name==='AbortError')return;
     rail.classList.remove('attente');source='';actual=false;
     garder(remarque,'');lastMeta=lastSon=null;cnv.width=1;cursor.hidden=true;
     set(compteur,'—');barre.disabled=true;stop();
     garder(status,e.message||String(e),'etat-court probleme')
   }
   async function jouer(avant){
     if(finMot===null&&actual&&source===JSON.stringify(payload(avant))&&playing===(avant?'avant':'actuel')){stop();return}
     clearTimeout(timer);seconde.son(player);stop();
     try{await charger(avant,true)}catch(e){incident(e)}
   }
   async function charger(avant,play,extrait=null,numeroExtrait=pos+1){
     if(token!==attente||!panel.isConnected)return;
     dessinerCourbe(avant);
     const body=JSON.stringify(payload(avant));
     const t=++stamp,compare=avant?before:now;
     const reprise=source===body&&actual;
     if(!reprise){
       controller?.abort();controller=new AbortController();
       garder(status,'Préparation de l’échange…','etat-court');
       const r=await fetch('api/extrait',{method:'POST',headers:{'X-Atelier':'1','Content-Type':'application/json'},body,signal:controller.signal});
       if(t!==stamp||token!==attente)return;
       if(!r.ok)throw Error((await r.json()).error||'Lecture interrompue.');
       const meta=JSON.parse(r.headers.get('X-Reperes')),buf=await r.arrayBuffer();
       if(t!==stamp||token!==attente)return;
       // Remettre le lecteur à zéro avant un nouveau passage.
       if(!meta?.lignes?.length)throw Error('L’échange est incomplet.');
       const dec=new OfflineAudioContext(1,1,24000);
       const sound=await dec.decodeAudioData(buf.slice(0));
       if(t!==stamp||token!==attente)return;
       if(fichier)URL.revokeObjectURL(fichier);
       fichier=URL.createObjectURL(new Blob([buf],{type:'audio/wav'}));lastSon=sound.getChannelData(0);
       lastMeta=meta;source=body;actual=true;barre.disabled=false;
       player.src=fichier;player.load();
       rail.classList.remove('attente');garder(status,'');
       const cur=meta.lignes.find(l=>l.i===pos+1);
       const secondes=meta.debut+cur.debut;
       const rmsg=[avant?(d.rejouer?.i===pos+1&&d.rejouer.avant?'Montage d’origine':'Avant'):'Mon essai','Départ à '+duree(secondes),'Scène de '+duree(meta.scene),nomsLieux[meta.lieu]||meta.lieu];
       if(cur.bascule){
         const q=cur.bascule;
         const place=q.source==='mot'?'sur « '+q.mot+' »':q.source==='repli'?'au milieu (mot introuvable)':'au pourcentage indiqué';
         rmsg.push('Bascule visée '+q.de+' → '+q.vers+' '+place+' · repère à '+duree(meta.debut+q.t)+' · à vérifier à l’écoute')
       }
       if(cur.demande&&!cur.bascule)rmsg.push('Prise sans bascule pilotée. La direction prévoit '+cur.demande.de+' → '+cur.demande.vers+'.');
       if(cur.appui)rmsg.push('Mot souligné « '+cur.appui.mot+' » à '+duree(meta.debut+cur.appui.t));
       if(cur.air){
         const g=cur.air;
         if(g.place){
           rmsg.push(seconde.sonsAir[g.nature]+' à '+duree(meta.debut+g.debut));
           if(g.position==='pause'){
             if(g.silence_repris>.0005)rmsg.push(Math.round(g.silence_repris*1000)+' ms prises sur le silence');
             rmsg.push(g.duree_ajoutee>.0005?'Pause allongée de '+Math.round(g.duree_ajoutee*1000)+' ms':'Durée de la pause conservée');
           }
         }else rmsg.push(g.raison)
       }
       if(cur.effet_air>0)rmsg.push('Entrée décalée de '+cur.effet_air+' ms pour laisser passer le geste.');
       else if(cur.ajuste)rmsg.push('Délai ajusté à '+cur.ecart+' ms pour préserver les mots.');
       if(meta.provisoire)rmsg.push('Le WAV ajouté sera calé sur les mots à l’enregistrement de la copie.');
       if(!avant)courante(cur.ecart);garder(remarque,rmsg.join(' · '));
       peindre();avance()
     }
     if(play&&t===stamp){
       if(extrait){
         const l=lastMeta.lignes.find(l=>l.i===numeroExtrait);
         if(!l)throw Error('Rouvre cette réplique pour en écouter un passage.');
         const a=Math.max(l.debut,l.debut+extrait[0]),b=Math.min(l.fin,l.debut+extrait[1]);
         if(!(b>a))throw Error('Cet intervalle est trop court.');
         player.currentTime=a;finMot=b
       }else if(!reprise||player.ended||player.currentTime>=lastMeta.duree-.04)player.currentTime=0;
       playing=avant?'avant':'actuel';set(compare,avant?'Ⅱ Avant':'Ⅱ Mon essai');
       compare.setAttribute('aria-pressed','true');compare.classList.add('on');
       try{await player.play();if(t===stamp)avance()}catch(e){if(t===stamp){stop();throw e}}
     }
   }
   entree.oninput=()=>{
     items[pos].regie.delay.value=entree.value;courante();suivi();programme(100)
   };
   entree.onchange=()=>{enregistrer();montrer();programme(0)};
   precision.onchange=()=>{
     if(precision.value===''||!precision.checkValidity()){courante();return}
     modifier(()=>items[pos].regie.delay.value=precision.value)
   };
   precision.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();precision.blur()}};
   espaces.onchange=()=>{etatLieu();programme(0)};
   comparer.onchange=()=>programme(0);
   numLigne.onchange=()=>aller(Number(numLigne.value));
   const parRole={};
   modeLabel.title='Choisir un décor pour l’extrait. Tu peux ensuite le reprendre pour toute la scène dans une copie.';
   for(const [j,item] of items.entries()){
     const line=lignes[j],r=item.regie,inf=rep(j);
     numLigne.add(new Option(libLigne(j),j));
     const opt=div('vers-retouche');
     const delai=action('Régler l’échange',()=>{aller(j);panel.scrollIntoView({block:'center'})},'Ajuster le départ avec les répliques voisines','raccourci ajuster');
     opt.append(delai);
     if(inf.repere&&lignes[inf.repere-1]?.p===line.p&&inf.repere!==j+1){
       const z=inf.repere-1;
       opt.append(action('Timbre · '+numero(z+1),()=>{
          const target=items[z].regie;target.drop.closest('article').querySelector('.controle-prise button')?.click()
       },'Écouter une autre réplique du même rôle','raccourci'))
     }
     if(!core)opt.append(seconde.depot(item,'＋ WAV'));
     item.append(opt);
     item.associer=()=>{item.maj();r.drop.disabled=!!item.importe;
       for(const b of item.querySelectorAll('.controle-prise button,.duo'))b.disabled=!!item.importe
     };
     item.attente=suivi;
     item.expose=()=>{item.associer();pos=j;enregistrer();aller(j)};
     for(const e of [r.drop,r.delay,r.gain]){
        e.addEventListener('change',()=>{
          pos=j;enregistrer();aller(j)
        })
     }
     const audit=controle(r.drop.value);
     if(inf.alertes?.length||item.courante().warnings?.length||audit.decalage==='a_ecouter'||audit.souffle==='present')(parRole[who(line)]??=[]).push(j);
   }
   if(!core&&analyse.proposition?.choix){
     const q=analyse.proposition;
     const b=action('Essayer le raccord',()=>modifier(()=>modifSons(q.choix),true),'Choisir ensemble les prises proposées','second petit');
     coherence.append(b,p('Suggestion de continuité pour les répliques '+Object.keys(q.choix).join(', ')+'. À vérifier à l’oreille.'))
   }
   for(const [nom,js] of Object.entries(parRole)){
     coherence.append(prendre('span','aide',nom+' à réécouter'));
     for(const j of js)coherence.append(action(numero(j+1),()=>aller(j),'Écouter la réplique '+(j+1),'raccourci rep-ecoute'))
   }
   coherence.hidden=!coherence.childElementCount;
   audition=window.auditionCuenima({creer:create,bouton:btn,lignes,items,rep,controle,nom:who,
     titre:titreAlt,requete:()=>payload(false),ligne:()=>pos,occupe,
     arreter:()=>{clearTimeout(timer);controller?.abort();stamp++;stop();seconde.son(player)},
     retour:j=>{if(token===attente)aller(j)},
     choisir:(j,k)=>{if(items[j].regie.drop.value!==k){pos=j;modifSons({[j+1]:k});enregistrer()}}
   });
   panel.insertBefore(audition.zone,prise);
   function dispose(){
     audition.detruire();courbe.detruire();partenaire.detruire();
     clearTimeout(timer);controller?.abort();stamp++;ro.disconnect();annule();
     player.pause();player.removeAttribute('src');player.load();
     if(fichier)URL.revokeObjectURL(fichier);
     for(const c of items)seconde.nettoyer(c,true);
     set($('exporter'),'Actualiser ce montage')
   }
   run={dispose,copier,imports:()=>items.some(c=>c.importe),
     group:j=>{pos=j;enregistrer();aller(j)},
     ici:async j=>{aller(j);panel.scrollIntoView({block:'center'});await jouer(false)},
     dirty:()=>items.some(c=>c.modifie())&&!mustStay
   };
   panel.hidden=false;after=capture();
   let depart=analyse.tempo.findIndex((v,i)=>i>0&&v.delta_ms&&!v.protege);
   if(depart<0)depart=lignes.findIndex((l,i)=>i>0&&(rep(i).alertes?.length||items[i].courante().warnings?.length));
   aller(d.rejouer?.i?d.rejouer.i-1:depart<0?Math.min(1,items.length-1):depart)
 }
 return {installer,fermer,ici:j=>run?.ici(j),groupe:j=>run?.group(j),dirty:()=>!!run?.dirty(),copier:()=>run?.copier(),imports:()=>!!run?.imports()};
};
