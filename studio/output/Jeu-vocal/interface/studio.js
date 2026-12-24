'use strict';
(()=>{
const $=id=>document.getElementById(id), set=(node,v)=>{node.textContent=v;return node}, create=(tag,cls='',txt='')=>{const n=document.createElement(tag);if(cls)n.className=cls;n.textContent=txt;return n};
const hosted=location.hostname==='127.0.0.1'&&location.protocol==='http:';
const defaults={I:'Inès',L:'Léo',M:'Mamie'},roles={...defaults}, exemple={title:'La prise',scene:'cuisine',context:'Inès cherche son téléphone pendant qu’elle parle à son frère.',lines:[
 {p:'I',text:'Attends… je trouve plus mon téléphone.',jeu:'elle vérifie ses poches, inquiète',rythme:'vif'},
 {p:'L',text:'Et là, tu me parles avec quoi ?',jeu:'amusé, il lui laisse le temps de comprendre',accent:'quoi'},
 {p:'I',text:'Ah oui. Bon, je te rappelle.',jeu:'un peu honteuse, elle raccroche'}]};
const tones=['conversation','confidence','tendre','ironique','sourire','doute','agacement','appel','fragile','retenue','professionnel','surprise'];
const timings=['coulé','vif','posé','hésitant'],modes=['enchaîné','interruption','attente','suspendu'];
const info={jeu:[3,'Une lecture directe et jusqu’à deux interprétations par réplique. Une amorce ou un jeu mémorisé ajoute sa propre prise. Choisis une émotion ou laisse la scène guider les voix.'],rapide:[1,'Une lecture Qwen par ligne, guidée par tes indications. Utile pour vérifier le texte.'],voix:[6,'Qwen et VoxCPM2 adapté sur les lectures françaises. Le studio alterne prises directes et prises préparées.'],qwen:[4,'Qwen3-TTS seul, avec lecture directe, jeu guidé et répétition.'],vox:[3,'VoxCPM2 avec l’adaptation en français. Particulièrement utile pour les respirations et les changements de ton.'],complet:[9,'Les deux moteurs et davantage de répétitions. Compte plusieurs minutes pour une courte scène.']};
info.core=[1,'Qwen avec Core 0.2. Choisis la langue et les émotions de chaque personnage sur sa réplique. Le texte de la scène reste modifiable.'];
let wavSauves='{}';let prior=null,preview='',playRevision=0;let chosen='',data=null,poll=0,saved='',busy=false,loadSignal=0,revision=0;
function warn(msg){set($('avertir'),msg||'').hidden=!msg;if(msg)$('avertir').scrollIntoView({block:'nearest'})}
function fail(e){warn(e.message||String(e))}
function btn(txt,action,desc,cls=''){let b=create('button',cls,txt);b.type='button';b.addEventListener('click',action);if(desc){b.title=desc;b.setAttribute('aria-label',desc)}return b}
function select(values,v,placeholder=null){
 let n=create('select');
 if(placeholder)n.add(new Option(placeholder,''));
 if(Array.isArray(values))for(const o of values)n.add(new Option(o.charAt(0).toUpperCase()+o.slice(1),o));
 else for(const [v,name]of Object.entries(values))n.add(new Option(name,v));
 n.value=v??'';if(n.selectedIndex<0)n.selectedIndex=0;return n
}
function input(val='',pl='',max=165){const n=create('input');n.type='text';n.maxLength=max;n.value=val;n.placeholder=pl;return n}
function num(val,a,b,step='.01',pl='Auto'){
 const n=create('input');n.type='number';n.min=a;n.max=b;n.step=step;n.value=val??'';if(n.validity.stepMismatch)n.step='any';n.placeholder=pl;return n
}
function field(lbl,n,extra=''){const l=create('label','champ '+extra,lbl);l.append(n);return l}
const bank=window.COMEDIENS,castRows={};let repertoire={};
function optionsJeu(row,choix){
 const g=row.elements.modele_jeu;if(!g)return;
 const qui=row.elements.p.value,actor=castRows[qui]?.pick.value,previous=choix||g.value;
 g.replaceChildren(new Option('Jeu du personnage',''));
 for(const [key,u] of Object.entries(repertoire)){
    if(u.voix!==actor)continue;
    const opt=new Option(u.nom,key);opt.title=u.texte;g.add(opt)
 }
 if(!hosted&&previous&&!Object.hasOwn(repertoire,previous))g.add(new Option('Choix enregistré',previous));
 g.value=previous;if(g.selectedIndex<0)g.selectedIndex=0;
 g.disabled=g.options.length===1;
}
function synchroniserGuides(){for(const l of $('repliques').children)optionsJeu(l);update()}

function stopVoices(){
  const demo=$('apercu-voix');
  if(demo.coreSource){set(demo.coreSource,'▷ Écouter');demo.coreSource=null}
  $('apercu-voix').pause();for(const b of $('fab-auditions').querySelectorAll('button.second'))set(b,'▷ Écouter');for(const r of Object.values(castRows))set(r.sample,'▷ Écouter');
}
function casting(d){
  const container=$('profils');container.replaceChildren();stopVoices();
  set($('nbvoix'),' · '+Object.keys(bank.voices).length+' voix de fiction');
  for(const [id,n] of Object.entries(defaults)){
    const row=create('div','acteur');row.dataset.role=id;
    const name=input(d.personnages?.[id]||n,'Prénom',26);name.required=true;roles[id]=name.value;
    const pick=select(Object.fromEntries(Object.entries(bank.voices).map(([key,v])=>[key,v.label])),d.casting?.[id]||bank.preset[id]);
    const sample=btn('▷ Écouter',()=>{
       const a=$('apercu-voix'),wasActive=!a.paused&&a.dataset.id===id;
       stopVoices();if(wasActive)return;
       a.src=bank.voices[pick.value].example;a.dataset.id=id;
       a.onended=stopVoices;a.onerror=()=>warn('Extrait vocal indisponible. Vérifie le dossier interface.');
       set(sample,'Ⅱ Pause');a.play().catch(e=>{if(e.name!=='AbortError')fail(e)})
    },'Écouter la voix du rôle '+id,'second');
    name.oninput=()=>{
      roles[id]=name.value.trim()||n;
      for(const a of $('repliques').children){
        const e=Array.from(a.elements.p.options).find(q=>q.value===id);if(e)e.textContent=roles[id]
      }
    };
    pick.onchange=()=>{stopVoices();synchroniserGuides()};
    castRows[id]={name,pick,sample};
    row.append(field('Rôle '+id,name),field('Voix de départ',pick),sample);container.append(row)
  }
}
function castData(){
 const personnages={},casting={};for(const [id,item] of Object.entries(castRows)){personnages[id]=item.name.value.trim();casting[id]=item.pick.value}
 return {personnages,casting}
}

let fabTimer=0,fabKey='',fabActive='',fabSelect='',fabRendered='',fabHistory=[],fabRevision=0;
function syncRoles(){
  for(const op of $('fab-role').options)op.textContent=op.value+' · '+(roles[op.value]||defaults[op.value]);
}
function addBank(b){
  if(!b?.voices)return;
  let changed=false;
  for(const [k,v] of Object.entries(b.voices)){
    if(Object.hasOwn(bank.voices,k))continue;
    bank.voices[k]=v;changed=true
  }
  if(changed)casting(castData())
}
function resetAnswers(){
  for(const d of $('fab-auditions').children){
    const yes=d.dataset.item===fabSelect;
    d.classList.toggle('actif',yes);
    const b=d.querySelector('.lien');b.setAttribute('aria-pressed',String(yes));b.textContent=yes?'Sélectionnée':'Choisir'
  }
  $('fab-ok').disabled=!fabSelect
}
function showVoices(row){
  if(!row||!row.essais){$('fab-contenu').hidden=true;fabRendered='';return}
  $('fab-contenu').hidden=false;
  if(row.id===fabRendered)return;
  fabRendered=row.id;$('fab-contenu').dataset.key=row.id;fabSelect='';
  const parent=$('fab-auditions');parent.replaceChildren();
  set($('fab-phrase'),'« '+row.phrase+' »');
  for(const v of row.essais){
    const line=create('div');line.dataset.item=v.id;
    const name=(v.model==='design'?'Qwen':'VoxCPM2')+' '+(v.id.endsWith('1')||v.id.endsWith('3')?'A':'B');
    const start=btn('▷ Écouter',()=>{
       const a=$('apercu-voix'),playing=a.dataset.id===v.id&&!a.paused;
       stopVoices();if(playing)return;
       a.dataset.id=v.id;a.src=v.preview;a.onended=stopVoices;a.onerror=()=>warn('Écoute impossible. Vérifie le dossier Voix.');
       set(start,'Ⅱ Pause');a.play().catch(e=>{if(e.name!=='AbortError')fail(e)})
    },'Écouter '+name,'second');
    const choose=btn('Choisir',()=>{fabSelect=v.id;resetAnswers()},'Sélectionner '+name,'lien');
    line.append(create('strong','',name),start,choose);
    if(v.warning.length)line.append(create('small','',v.warning.join(' · ')));
    parent.append(line)
  }
  resetAnswers()
}
async function refreshFactory(id=null,load=false){
  if(!hosted)return;
  clearTimeout(fabTimer);const seq=++fabRevision;
  const f=await api('portraits');if(seq!==fabRevision)return;
  addBank(f.bank);fabHistory=f.auditions;fabActive=f.running;
  let key=id||fabActive||fabKey||fabHistory[0]?.id||'';
  const list=$('fab-liste');list.replaceChildren();
  if(!fabHistory.length)list.add(new Option('Aucune audition',''));
  for(const row of fabHistory){
    const a=row.id.split('_');
    list.add(new Option(a[0].slice(-2)+'/'+a[0].slice(3,5)+' · '+a[1].slice(0,2)+' h '+a[1].slice(2,4)+' · '+row.p,row.id))
  }
  fabKey=key;list.value=key;list.disabled=!!fabActive;
  const row=fabHistory.find(x=>x.id===key),state=row?.state;
  const g=f.gpu;
  if((load||fabActive||!$('fab-note').dataset.init)&&row){$('fab-note').dataset.init='1';$('fab-note').value=row.description;$('fab-texte').value=row.phrase;$('fab-role').value=row.p}
  $('fab-pause').hidden=!fabActive;
  $('fab-reprise').hidden=!!fabActive||!row||!!row.essais;
  $('fab-go').disabled=!!fabActive||busy||!!seconde.manque('portrait');
  if(seconde.manque('portrait'))$('fab-reprise').disabled=true;
  $('fab-barre').hidden=!fabActive;$('fab-barre').value=state?.progress||0;
  const msg=state?.erreur||state?.detail||'';
  set($('fab-etat'),msg+(g?' · '+g.c+' °C':''));
  set($('fab-infos'),fabActive?' · '+Math.round(state.progress)+' %':' · sans enregistrement');
  showVoices(row);syncRoles();
  if(fabActive){
    busy=true;update();
    fabTimer=setTimeout(()=>refreshFactory(fabActive).catch(fail),2100)
  }else{
    if(busy)await reload();
    $('fab-go').disabled=busy||!!seconde.manque('portrait')
  }
}
async function createVoices(again=false){
  try{
   if(!hosted||busy||seconde.manque('portrait'))return;
   warn('');stopVoices();
   const payload=again?{id:fabKey}:{p:$('fab-role').value,description:$('fab-note').value.trim(),phrase:$('fab-texte').value.trim()};
   $('fab-go').disabled=true;$('fab-reprise').disabled=true;
   const {id}=await api('inventer',payload);
   busy=true;update();$('fab-pause').disabled=false;
   await refreshFactory(id,true)
  }catch(e){$('fab-go').disabled=false;fail(e)}
  finally{$('fab-reprise').disabled=false}
}
$('creervoix').ontoggle=()=>{if($('creervoix').open){syncRoles();refreshFactory().catch(fail)}};
$('fab-go').onclick=()=>createVoices();
$('fab-reprise').onclick=()=>createVoices(true);
$('fab-liste').onchange=()=>{stopVoices();refreshFactory($('fab-liste').value,true).catch(fail)};
$('fab-pause').onclick=()=>{$('fab-pause').disabled=true;api('pause-voix',{id:fabActive}).catch(fail)};
$('fab-ok').onclick=async()=>{
  const p=$('fab-role').value;
  try{
    $('fab-ok').disabled=true;
    const a=await api('adopter',{id:fabKey,take:fabSelect,label:$('fab-nom').value.trim()});
    addBank(a.bank);castRows[p].pick.value=a.voice;synchroniserGuides();
    warn('');document.querySelector('details.interpretes').open=true;
    set($('fab-etat'),'Voix attribuée à '+roles[p]+' · '+bank.voices[a.voice].label);
    $('profils').scrollIntoView({block:'nearest'})
  }catch(e){fail(e)}finally{$('fab-ok').disabled=false}
};
const courbesVox={nuance:[.5,.5],montee:[0,1],retombee:[1,0]};
function commandeVox(mode,origine){
 if(mode==='perso')return origine;
 const courbe=courbesVox[mode];
 return courbe?{debut:courbe[0],fin:courbe[1],centre:.95,largeur:.6,methode:'flux',france:false}:null
}
function menuVox(v){
 const noms={non:'Aucune',nuance:'Nuance constante',montee:'Monter en intensité',retombee:'Retomber en fin de phrase'};
 let mode=!v?'non':v===true?'nuance':Object.keys(courbesVox).find(k=>JSON.stringify(commandeVox(k))===JSON.stringify(v));
 if(!mode){mode='perso';noms.perso='Courbe personnalisée'}
 return select(noms,mode)
}
function paires(rows){
 const pair={};
 rows.forEach((r,i)=>{
  if(!r.lier)return;
  const j=i-(rows[i-1]?.ecoute?2:1);
  if(j>=0){pair[i]=j;pair[j]=i}
 });
 return pair
}
function reuse(){
 if(!prior||$('preset').value!==prior.mode||!$('garder').checked)return null;
 const now=castData();
 const lignes=Array.from($('repliques').children,a=>{
   if(!a.old||a.fresh.checked)return null;
   const row=a.get(),base=prior.scene.lines[a.old-1],actor=prior.scene.casting?.[base.p]||(base.p==='M'?'douceur':bank.preset[base.p]);
   if(actor!==now.casting[row.p]||a.importe)return null;
   const rep=e=>e?[e.debut,e.fin||e.debut,e.dose??68,e.pivot||'',e.centre??50]:null;
   if(JSON.stringify(rep(core.expression(row.expression)))!==JSON.stringify(rep(core.expression(base.expression))))return null;
   if(core.signature(row)!==core.signature(base))return null;
   if(['hauteur','portee','debit'].some(k=>(row.inflexions?.[k]||0)!==(base.inflexions?.[k]||0)))return null;
   if((row.inflexions?.debit_fin??null)!==(base.inflexions?.debit_fin??null))return null;
   if(['jeu','core'].includes(prior.mode)&&(row.accent||'')!==(base.accent||''))return null;
   if(JSON.stringify(row.pilotage_vox??null)!==JSON.stringify(base.pilotage_vox??null))return null;
   return ['p','text','jeu','ton','rythme','entree','amorce','modele_jeu','contraste'].every(k=>(row[k]||'')===(base[k]||''))?a.old:null
 });
 const linked=paires([...$('repliques').children].map(q=>q.get())),ancien=paires(prior.scene.lines);
 const keep=lignes.map((v,i)=>{
    if(v==null)return null;
    const j=linked[i],k=ancien[v-1];
    if(j==null&&k==null)return v;
    return k!=null&&j!=null&&lignes[j]===k+1&&(i<j)===(v-1<k)?v:null
 });
 return {id:prior.id,lignes:keep}
}
let controleContexte=0,delaiContexte=0,ancienContexte='';
function verifierReponses(list){
 const boite=$('raccords'),reprise=hosted&&$('preset').value==='jeu'&&!busy&&reuse();
 const scene=reprise?.lignes?.some(Boolean)&&current();
 const ident=scene?JSON.stringify([scene,reprise]):'';
 if(ident===ancienContexte)return;
 ancienContexte=ident;
 const generation=++controleContexte;
 clearTimeout(delaiContexte);boite.replaceChildren();boite.hidden=true;
 if(!ident||!scene.lines.every(l=>l.text))return;
 delaiContexte=setTimeout(async()=>{
   try{
     const {changements}=await api('raccords',{scene,reprendre:reprise});
     if(generation!==controleContexte||!changements.length)return;
     boite.append(create('strong','','Des réponses à revoir'),
       create('p','aide','La situation a changé. Chaque prise reste la même, sauf si tu choisis de la rejouer au prochain enregistrement.'));
     for(const c of changements){
       const bloc=list[c.i-1];if(!bloc?.fresh)continue;
       const texte=scene.lines[c.i-1].text;
       const ligne=create('div','desirs'),label=create('span','',c.i+' · « '+texte+' » · '+c.avant+' → '+c.apres);
       ligne.append(label,btn('Rejouer cette réponse',()=>{bloc.fresh.checked=true;update();bloc.fresh.closest('label')?.scrollIntoView({block:'nearest'})},'Prévoir de rejouer la réplique '+c.i,'petit second'));
       boite.append(ligne)
     }
     boite.hidden=false
   }catch(e){
     if(generation===controleContexte&&scene.title&&scene.lines.every(l=>l.text?.trim())){
       boite.hidden=false;set(boite,'Comparaison du contexte indisponible. '+e.message)
     }
   }
 },430)
}
// Restore the previous mode only after English and any explicit French Core settings are gone.
let autoCore=null;
function update(){
 const list=[...$('repliques').children];
 const english=list.some(b=>b.core.enabled()),preset=$('preset');
 if(english&&preset.value!=='core'){autoCore=preset.value;preset.value='core'}
 else if(!english&&autoCore&&!list.some(b=>b.core.configured())){preset.value=autoCore;autoCore=null}
 const coreMode=preset.value==='core';
 preset.disabled=english;
 $('formulaire').classList.toggle('core-mode',coreMode);
 $('plus-jeu-case').hidden=!hosted||coreMode;
 $('jeu-proposer').hidden=coreMode;
 if(coreMode)seconde.cacher();
 list.forEach((a,i)=>{
   set(a.querySelector('.numero'),String(i+1).padStart(2,'0'));
   a.querySelector('.up').disabled=i===0;a.querySelector('.down').disabled=i===list.length-1;
   a.querySelector('.suppr').disabled=list.length<2;
   const e=a.elements;e.ecoute.disabled=i===0||list[i-1].elements.p.value===e.p.value||!!list[i-1].elements.ecoute.value.trim()&&!list[i-1].elements.ecoute.disabled;
   const pendant=!e.ecoute.disabled&&e.ecoute.value.trim()!=='';
   e.ecoute.title=e.ecoute.disabled?'À placer après la voix d’une autre personne.':'Un mot ou groupe de mots unique de la réplique précédente.';
   e.pauseSeule.disabled=!pendant;e.decalage.disabled=!pendant;e.entree.disabled=i===0||pendant;e.gap.disabled=i===0||pendant;
   const prev=i-1-(i&&!list[i-1].elements.ecoute.disabled&&list[i-1].elements.ecoute.value.trim()?1:0);
   const mate=prev>=0&&list[prev].elements;
   e.gap.min=mate&&mate.p.value===e.p.value?'85':'-250';
   e.lier.disabled=!mate||pendant||mate.p.value!==e.p.value||(!mate.lier.disabled&&mate.lier.value==='oui');
   e.lier.title=e.lier.disabled?'Disponible après une réplique libre du même personnage.':'Générer une variante commune avec la réplique précédente.';
   e.gain.placeholder=pendant?'−4,3':'0';
   e.contraste.disabled=['rapide','qwen','jeu','core'].includes(preset.value);
   const extra=a.elements.pilotage_vox;
   extra.disabled=['rapide','qwen','jeu','core'].includes(preset.value)||!!a.elements.modele_jeu.value;
   extra.title=extra.disabled?'Disponible avec VoxCPM2 sans jeu mémorisé.':'Une prise de plus avec le même profil vocal.';
   for(const key of ['amorce','modele_jeu','pilotage_vox','contraste','lier','ecoute','pauseSeule','decalage'])
     e[key].closest('label').hidden=coreMode;
   e.accent.closest('label').hidden=a.core.enabled();
   if(coreMode){
     e.ecoute.disabled=e.lier.disabled=true;
     e.entree.disabled=e.gap.disabled=i===0;
     e.gap.min=i&&list[i-1].elements.p.value===e.p.value?'85':'-250'
   }
   a.core.sync(coreMode);
   if(a.dataset.coreMode!==String(coreMode)){
     a.dataset.coreMode=String(coreMode);
     const note=a.querySelector(':scope > details .aide');
     if(note){
       note.dataset.normal??=note.textContent;
       note.textContent=coreMode?'Les délais et les réglages de la pièce restent actifs. Le mode Core désactive les amorces, les modèles de jeu, le phrasé, les signes d’écoute et les prises liées.':note.dataset.normal
     }
     a.expose()
   }
 });
 const [takes,hint]=info[$('preset').value];set($('taille'),list.length+(list.length===1?' réplique':' répliques'));
 const gardees=reuse()?.lignes||[],retained=gardees.filter(v=>v!=null).length;
 const aCreer=list.filter((r,i)=>gardees[i]==null&&!r.importe);
 const contrastes=aCreer.filter(r=>!r.elements.contraste.disabled&&r.elements.contraste.value!=='non').length*2;
 const plus=contrastes+aCreer.filter(r=>!r.elements.pilotage_vox.disabled&&r.elements.pilotage_vox.value!=='non').length;
 const doubles=aCreer.filter(r=>!r.elements.lier.disabled&&r.elements.lier.value==='oui').length;
 const memoires=['rapide','jeu'].includes($('preset').value)?aCreer.reduce((n,l)=>{const d=l.get();return n+Number(!!d.modele_jeu)+Number(!!d.amorce)},0):0;
 const n=coreMode?aCreer.reduce((sum,b)=>sum+core.count(b.get()),0):
   aCreer.length*takes+plus+memoires+doubles*(['rapide','vox','qwen','jeu'].includes($('preset').value)?1:2);
 set($('essais'),n?n+' prise'+(n>1?'s':'')+' max.':'Montage seul');
 $('reprendre-choix').hidden=!prior;
 set($('resume-reprise'),prior&&$('preset').value!==prior.mode?'Le mode a changé. Toutes les voix seront recréées.':retained+' sur '+list.length+' répliques conservées. Toute modification du texte, de la voix ou du jeu relance la réplique. Les changements de lieu, de délai et de gain se font sans synthèse.');
 set($('note'),hint);$('ajouter').disabled=list.length>=50;
 $('fab-go').disabled=busy; $('go').disabled=busy||!list.length;set($('go'),busy?'Rendu en cours…':hosted?'Créer les voix':'Enregistrer la scène');
 verifierReponses(list);
 seconde.maj(list,busy,n,aCreer);
 const box=$('core-note');
 box.hidden=!coreMode;
 if(coreMode){
   const invalid=list.findIndex(b=>b.core.issue()),wav=list.some(b=>b.importe);
   if(english)$('pre-lire').disabled=true;
   const alerts=[english?'Core 0.2 · Anglais expérimental. Un modèle facultatif cale les mots anglais sur le son. En cas de doute, Studio estime leur position.':'Core 0.2 · Français avec Qwen.'];
   if(english)alerts.push(seconde.leger()?'Enregistre le texte et ouvre-le dans le studio GPU pour créer les voix.':'L’anglais nécessite le studio GPU avec Qwen. L’écoute rapide reste réservée au français.');
   else if(seconde.leger())alerts.push('La maquette sur processeur propose une seule lecture de travail. Enregistre le texte pour générer les variantes avec le studio GPU.');
   if(wav)alerts.push('Retire les WAV importés pour lancer ce mode.');
   const inactive=list.some(b=>{
     const e=b.elements;
     return e.amorce.value||e.modele_jeu.value||e.contraste.value!=='non'||e.lier.value==='oui'||
       e.pilotage_vox.value!=='non'||e.ecoute.value||b.core.enabled()&&e.accent.value||Object.keys(b.inflexions()).length
   });
   if(inactive)alerts.push('Des réglages français sont en pause et seront exclus du fichier enregistré en mode Core. Reviens au mode précédent pour les retrouver.');
   if(invalid>=0)alerts.push('Réplique '+(invalid+1)+' · '+list[invalid].core.issue());
   set(box,alerts.join(' '));
   if(hosted&&(invalid>=0||wav||english&&seconde.leger()))$('go').disabled=true
 }
 const profils=castData().casting;
 const erreurVoix=list.findIndex(b=>b.actuVoix?.(profils[b.elements.p.value]));
 if(erreurVoix>=0){
   for(const b of list)b.actuVoix?.(profils[b.elements.p.value]);
   set($('note'),'Réplique '+(erreurVoix+1)+' · Ouvre Phrasé pour consulter les réglages compatibles ou remettre les curseurs à zéro.');
   if(hosted&&!seconde.leger())$('go').disabled=true
 }
}
function add(r={},after=null,old=null,groupe=false){
 const root=$('repliques');if(root.children.length>=50){warn('Une scène peut contenir jusqu’à cinquante répliques.');return}
 const block=create('article');const person=r.p||(root.lastChild?.dataset.role==='I'?'L':'I');
 const nodes={
  p:select(roles,person),text:input(r.text,'Ce que le personnage dit'),jeu:input(r.jeu,'Qu’essaie-t-il de faire passer ?',240),
  ton:select(tones,r.ton,'À déterminer'),rythme:select(timings,r.rythme,'À déterminer'),entree:select(modes,r.entree,'À déterminer'),
  canal:select({direct:'Dans la pièce',telephone:'Au téléphone'},r.canal||'direct'),amorce:input(r.amorce,'Phrase de préparation facultative',48),accent:input(r.accent,'Un mot de la phrase',30),
  gap:num(r.gap!=null?Math.round(1000*r.gap):null,-250,3000,'1'),gain:num(r.gain,-6,6,'any','0'),
  modele_jeu:select({},'', 'Jeu du personnage'),geste:select({aucun:'Aucun',vibre:'Téléphone qui vibre',decroche:'Décrocher',fin:'Raccrocher après',tasse:'Poser une tasse',porte:'Frapper à la porte',pas:'Deux pas',clavier:'Quelques touches',virement:'Touches et confirmation',papier:'Échanger une feuille',cles:'Poser un trousseau',couvert:'Cuillère sur une assiette',chaise:'Tirer une chaise',bol:'Poser un bol à l’envers',cavalcade:'Petites pattes sous le bol'},r.geste||'aucun'),
  garder_pauses:select({auto:'Selon le jeu',garder:'Garder les silences'},r.garder_pauses?'garder':'auto'),
  lier:select({non:'Prises séparées',oui:'Ajouter une prise continue'},r.lier?'oui':'non'),
  contraste:select({non:'Aucun',sourire:'Éclat de rire',agacement:'Reproche vif',confidence:'À voix basse',fragile:'Gorge nouée'},r.contraste||'non'),
  pilotage_vox:menuVox(r.pilotage_vox),
  ecoute:input(r.ecoute?.mot||((typeof r.ecoute==='string')?r.ecoute:''),'Mot dans la phrase précédente',45),
  pauseSeule:select({non:'Après le mot, même sur la voix',oui:'Dans un silence uniquement'},r.ecoute?.dans_pause?'oui':'non'),
  decalage:num(r.ecoute?.decalage!=null?Math.round(r.ecoute.decalage*1000):null,-400,400,'1','35'),
  end_pan:num(r.espace?.end_pan,-.75,.75,'any','− gauche / + droite'),end_angle:num(r.espace?.end_angle,-110,110,1),occlusion:num(r.espace?.occlusion,0,.8,.01,'0 à 0,8'),end_occlusion:num(r.espace?.end_occlusion,0,.8,.01,'0 à 0,8'),
  pan:num(r.espace?.pan,-.75,.75,'any','− gauche / + droite'),distance:num(r.espace?.distance,.45,3.4),end_distance:num(r.espace?.end_distance,.45,3.4),angle:num(r.espace?.angle,-110,110,1)
 };
 block.elements=nodes;block.dataset.role=nodes.p.value;nodes.p.onchange=()=>{block.dataset.role=nodes.p.value;optionsJeu(block);update()};optionsJeu(block,r.modele_jeu);
 nodes.p.setAttribute('aria-label','Personnage');nodes.text.required=true;
 const head=create('div','bloc-tete'),label=create('div','ligne'),moves=create('div','outils');
 label.append(create('span','numero',''),nodes.p);
 moves.append(btn('↑',()=>{if(block.previousElementSibling)root.insertBefore(block,block.previousElementSibling);update()},'Monter la réplique','up'),
 btn('↓',()=>{if(block.nextElementSibling)root.insertBefore(block.nextElementSibling,block);update()},'Descendre la réplique','down'),
 btn('＋',()=>{add({p:nodes.p.value==='I'?'L':'I',language:block.core.enabled()?'en':'fr'},block)},'Insérer une réplique après celle-ci'),
 btn('×',()=>{if(root.children.length>1){block.core.stop();seconde.nettoyer(block,true);block.remove();update()}},'Supprimer la réplique','suppr'));
 head.append(label,moves);
 block.append(head,field('Dialogue',nodes.text,'texte'),field('Intention',nodes.jeu));
 const details=create('details'),g=create('div','grille');
 g.append(field('Ton',nodes.ton),field('Débit',nodes.rythme),field('Réponse',nodes.entree),
 field('Amorce hors champ',nodes.amorce,'large2'),field('Mot à souligner',nodes.accent),
 field('Délai avant (ms)',nodes.gap),field('Gain (dB)',nodes.gain),field('Pauses internes',nodes.garder_pauses),
 field('Voix entendue',nodes.canal),field('Geste sonore',nodes.geste,'large2'),
 field('Distance (m)',nodes.distance),field('Panoramique',nodes.pan),field('Angle (°)',nodes.angle),
 field('Arrivée (m)',nodes.end_distance),field('Pan. final',nodes.end_pan),field('Angle final (°)',nodes.end_angle),
 field('Obstacle au départ',nodes.occlusion),field('Obstacle à la fin',nodes.end_occlusion),field('Jeu mémorisé',nodes.modele_jeu));
 g.append(field('Prise expressive Vox',nodes.pilotage_vox,'large2'),field('Décalage du signe (ms)',nodes.decalage),field('Signe d’écoute après…',nodes.ecoute,'large2'),field('Placement du signe',nodes.pauseSeule,'large2'));
 g.append(field('Même souffle',nodes.lier),field('Essais contrastés Vox',nodes.contraste,'large2'));
 nodes.lier.onchange=nodes.contraste.onchange=update;
 nodes.ecoute.oninput=update;nodes.modele_jeu.onchange=update;nodes.pilotage_vox.onchange=update;
 const note=create('p','aide','Un délai négatif démarre avant la fin de la voix précédente. Pour un même personnage, laisse au moins 85 ms. Pour voiler une voix derrière une porte, augmente la valeur d’obstacle. Les gestes sonores précèdent la réplique, sauf le raccrochage. Pour essayer une prise mémorisée, choisis sa voix et un mode à plusieurs prises. Pour glisser un « mh » pendant sa phrase, indique un mot unique de la réplique précédente dans « Signe d’écoute ». Avec « Dans un silence uniquement », le studio cherche une prise brève dans le creux entre deux mots et ajuste le délai. Si la prise dépasse la place disponible, elle est jouée à la suite. La prise expressive ajoute une variante Vox. Son influence peut varier au cours de la phrase. « Même souffle » enregistre aussi deux répliques voisines du même rôle en une fois (201 caractères au total). Après la séparation, tu peux toujours remplacer chaque moitié. Les essais contrastés proposent deux variantes Vox en plus, à choisir toi-même pour la version finale. Un rire ou un cri peut couvrir des mots. Les champs vides restent automatiques.');
 block.old=old;
 const fresh=create('input');fresh.type='checkbox';block.fresh=fresh;
 if(old){const check=create('label','refaire');check.append(fresh,create('span','','Refaire uniquement les prises de cette ligne même si le texte est identique'));block.append(check)}
 details.append(create('summary','',r.amorce||r.ton||r.rythme||r.accent||r.pilotage_vox||r.contraste||r.ecoute||r.lier?'Réglages de jeu et d’espace · personnalisés':'Réglages de jeu et d’espace'),g,note);block.append(details);seconde.ajout(block,r);
 block.get=(archive=false)=>{
    const obj={p:nodes.p.value,text:nodes.text.value.trim(),jeu:nodes.jeu.value.trim()};
    for(const k of ['ton','rythme','entree','amorce','accent'])if(!nodes[k].disabled&&nodes[k].value)obj[k]=nodes[k].value.trim();
    if(!nodes.lier.disabled&&nodes.lier.value==='oui')obj.lier=true;
    if(nodes.modele_jeu.value)obj.modele_jeu=nodes.modele_jeu.value;
    const emotion=block.emotion();if(emotion)obj.expression=emotion;
    const nuances=block.inflexions();if(Object.keys(nuances).length)obj.inflexions=nuances;
    if(!nodes.ecoute.disabled&&nodes.ecoute.value.trim()){
     obj.ecoute={mot:nodes.ecoute.value.trim(),decalage:nodes.decalage.value!==''?nodes.decalage.valueAsNumber/1000:.035};
     if(nodes.pauseSeule.value==='oui')obj.ecoute.dans_pause=true
    }
    const air=block.lireAir?.();if(air&&!obj.ecoute&&!block.core.ownVoice())obj.jeu_air=air;
    if((archive||!nodes.contraste.disabled)&&nodes.contraste.value!=='non')obj.contraste=nodes.contraste.value;
    if((archive||!nodes.pilotage_vox.disabled)&&nodes.pilotage_vox.value!=='non')obj.pilotage_vox=commandeVox(nodes.pilotage_vox.value,block.vox||r.pilotage_vox);
    if(nodes.geste.value!=='aucun')obj.geste=nodes.geste.value;
    if(nodes.garder_pauses.value==='garder')obj.garder_pauses=true;
    if(nodes.canal.value!=='direct')obj.canal=nodes.canal.value;
    if(!nodes.gap.disabled&&nodes.gap.value!=='')obj.gap=nodes.gap.valueAsNumber/1000;
    if(nodes.gain.value!=='')obj.gain=nodes.gain.valueAsNumber;
    for(const k of ['pan','distance','end_distance','angle','end_pan','end_angle','occlusion','end_occlusion'])if(nodes[k].value!==''){obj.espace??={};obj.espace[k]=nodes[k].valueAsNumber}
    if($('preset').value==='core'){
      for(const k of ['amorce','modele_jeu','pilotage_vox','contraste','lier','ecoute','inflexions'])delete obj[k];
      if(block.core.enabled())delete obj.accent
    }
    block.core.write(obj);
    return obj;
 };
 if(after){after.after(block);nodes.text.focus()}else root.append(block);if(!groupe)update();return block
}
function current(archive=false){return {...castData(),...seconde.niveaux(),title:$('title').value.trim(),scene:$('lieu').value,context:$('context').value.trim(),lines:[...$('repliques').children].map(a=>a.get(archive))}}
function populate(s,preset=null,source=null){
 if(!s||!Array.isArray(s.lines)||!s.lines.length||s.lines.length>50||s.lines.some(c=>!roles[c.p]||typeof c.text!=='string'))throw Error('Le fichier doit contenir un titre, un lieu et une liste de répliques.');
 if(s.lines.some(r=>r.language!=null&&!['fr','french','en','english'].includes(String(r.language).toLowerCase())))throw Error('Langue inconnue. Le studio accepte le français et l’anglais.');
 if(s.lines.some(r=>'core_short' in r&&typeof r.core_short!=='boolean'))throw Error('Le réglage core_short attend true ou false.');
 if(!preset&&s.preset==='core')preset='core';
 const frenchCore=s.lines.some(r=>!core.en(r)&&('core_short' in r||'core_seed' in r));
 if(s.lines.some(r=>r.core_voice&&(!core.en(r)||!['ben','june','leo','ada','maya'].includes(r.core_voice))))throw Error('Portrait anglais inconnu. Choisis Ben, June, Leo, Ada ou Maya sur une réplique anglaise.');
 const absent=Object.values(s.casting||{}).find(c=>!Object.hasOwn(bank.voices,c));
 if(absent)throw Error('La voix « '+absent+' » manque à cette distribution. Utilise le studio qui a créé la voix ou change son identifiant dans le fichier.');
 prior=source?{id:source,mode:preset,scene:s}:null;$('garder').checked=true;$('plus-jeu').checked=!!(source&&data?.conseils);wavSauves='{}';casting(s);$('title').value=s.title||'Sans titre';$('lieu').value=s.scene||'cuisine';if(!$('lieu').value)$('lieu').value='cuisine';seconde.chargerSon(s.son);
 if(autoCore){$('preset').value=autoCore;autoCore=null}
 if(!preset&&frenchCore&&$('preset').value!=='core'){
   autoCore=$('preset').value;
   $('preset').value='core'
 }
 $('context').value=s.context||'';if(preset&&info[preset])$('preset').value=preset;
 seconde.cacher();seconde.masquer();seconde.chargerLecture(s.prelecture);
 for(const a of $('repliques').children)seconde.nettoyer(a,true);
 $('repliques').replaceChildren();s.lines.forEach((r,i)=>add(r,null,prior?i+1:null,true));warn('');update();saved=JSON.stringify(current())
}
function uploads(){return JSON.stringify(seconde.options().imports)}
function transfert(){if(!seconde.charge())return false;warn('Attends le chargement du WAV.');return true}
function discard(){
 if(transfert())return false;
 if(uploads()!==wavSauves&&uploads()!=='{}')return window.confirm('Remplacer le texte et les WAV temporaires qui ne sont pas enregistrés dans une scène ?');
 return !saved||(JSON.stringify(current())===saved&&!seconde.lectureModifiee())||window.confirm('Remplacer le texte en cours ? Les modifications non enregistrées seront perdues.')
}
function changerMontage(){
 if(transfert())return false;
 return !montage.dirty()||window.confirm('Quitter ce montage et perdre les retouches en cours ? Tu peux d’abord enregistrer une copie.')
}
function ouvrirProjet(id){
 if(!id||!changerMontage()){$('liste').value=chosen;return}
 return watch(id).catch(fail)
}
function save(){
 const s={...current(true),...seconde.archiveLecture()};
 // Preserve the choice for a French-only scene with no English line to trigger it.
 if($('preset').value==='core'&&!s.lines.some(core.en))s.preset='core';
 const link=create('a');link.href=URL.createObjectURL(new Blob([JSON.stringify(s,null,2)],{type:'application/json'}));
 link.download=(s.title||'scene').replace(/[^\p{L}\d -]/gu,'_').slice(0,65)+'.json';link.click();
 setTimeout(()=>URL.revokeObjectURL(link.href),1500);saved=JSON.stringify(current());seconde.noterLecture()
}
async function api(name,body){
 const opts=body?{method:'POST',headers:{'X-Atelier':'1','Content-Type':'application/json'},body:JSON.stringify(body)}:{};
 let r;try{r=await fetch('api/'+name,opts)}catch{throw Error('Le studio local est fermé. À la racine du kit, relance « Demarrer la maquette.cmd » pour la maquette CPU ou « Demarrer le studio.cmd » pour la production.')}
 const d=await r.json();if(!r.ok)throw Error(d.error||'Réponse invalide du studio.');return d;
}
function page(active){
 $('edition').hidden=!active;$('production').hidden=active;$('auteur').setAttribute('aria-selected',String(active));$('ecouter').setAttribute('aria-selected',String(!active));
 $('importer').hidden=$('sauver').hidden=!active;if(active){$('bande').pause();$('retouche').querySelector('audio')?.pause()}else{stopVoices();$('pre-bande').pause()}
}
let rappel=0;
async function reload(){
 clearTimeout(rappel);
 if(!hosted)return;
 const {jobs,running,audition}=await api('jobs');busy=!!running||!!audition;
 const m=$('liste');m.replaceChildren(new Option('Mes créations',''));
 for(const j of jobs){
   const k=j.id.split('_'),titre=j.title+' · '+k[0].slice(-2)+'/'+k[0].slice(-4,-2)+' '+k[1].slice(0,2)+' h '+k[1].slice(2,4);
   const q=new Option(titre+(j.bloque?' · fichier à vérifier':j.running?' …':j.failed?' · à revoir':''),j.id);
   if(j.bloque)q.title=j.bloque;
   m.add(q)
 }
 m.value=chosen;update();
 if(running&&running!==chosen||audition&&!fabActive)rappel=setTimeout(()=>reload().catch(fail),2050);
 return running||jobs[0]?.id
}
async function watch(id,reset=true){
 if(!id)return;
 const token=++loadSignal;clearTimeout(poll);poll=0;
 if(reset){montage.fermer();page(false);$('resultat').hidden=true;$('bande').pause();$('rouvrir').hidden=true;warn('');chosen=id;$('liste').value=id;
   $('reprise').hidden=$('suspendre').hidden=$('temperature').hidden=true;
   set($('nom-projet'),$('liste').selectedOptions[0]?.text||'Mes créations');set($('status'),'Ouverture du montage…');$('barre').value=0
 }
 let d;
 try{d=await api('etat/'+id)}
 catch(e){
   if(token!==loadSignal)return;
   set($('status'),'Ouverture interrompue. Vérifier le montage et les fichiers indiqués.');
   $('reprise').hidden=$('suspendre').hidden=$('rouvrir').hidden=true;
   warn(e.message);await reload();return
 }
 if(token!==loadSignal)return;
 data=d;const state=d.state;set($('nom-projet'),d.scene.title);set($('status'),state.detail||'Préparation');
 $('barre').value=state.progress||0;$('reprise').hidden=d.active||(!state.erreur&&state.fin);
 $('rouvrir').hidden=false;
 $('suspendre').hidden=!d.active||state.progress>=87;
 const pauseLabel=d.preset==='core'?'Suspendre après la réplique':'Suspendre après la prise';
 $('suspendre').disabled=!!d.pause;set($('suspendre'),d.pause?'Pause demandée…':pauseLabel);
 const g=d.gpu;
 set($('temperature'),g?'Carte graphique · '+g.c+' °C · '+(g.used/1024).toFixed(1).replace('.',',')+' / '+(g.total/1024).toFixed(1).replace('.',',')+' Gio utilisés sur la machine':'').hidden=!g;
 if(state.erreur)warn(state.erreur);
 if(d.active){busy=true;update();poll=setTimeout(()=>watch(id,false).catch(fail),1800);return}
 await reload();if(token!==loadSignal)return;
 if(d.distribution){revision++;renderResult(d);$('resultat').hidden=false}
}
// Écoute de continuité. Les changements de prise restent provisoires jusqu’au remontage.
let rail=[],activeClip=null;
function clearRail(){
 if(activeClip)activeClip.card.classList.remove('en-cours');
 rail=[];activeClip=null;$('suivi-solo').hidden=true;
}
function suivreSolo(){
 if(!rail.length)return;
 const el=$('bande'),n=el.currentTime,h=rail.findLast(r=>n>=r.debut)||rail[0];
 if(activeClip===h)return;
 if(activeClip)activeClip.card.classList.remove('en-cours');
 activeClip=h;h.card.classList.add('en-cours');
 set($('ligne-solo'),h.no+'  ·  '+h.texte);
 $('aller-solo').title='Afficher et modifier la réplique '+h.no;
}
$('bande').addEventListener('timeupdate',suivreSolo);
$('bande').addEventListener('seeked',suivreSolo);
$('aller-solo').onclick=()=>{
 if(!activeClip)return;
 $('bande').pause();
 activeClip.card.scrollIntoView({block:'center'});
 activeClip.card.querySelector('.controle-prise select').focus({preventScroll:true})
};
async function solo(avant=false){
 const p=$('solo-role').value;
 const list=Array.from($('prises').children);
 const route=list.flatMap((card,i)=>{
   if(card.dataset.role!==p)return [];
   const l=data.distribution.lines[i];
   const opt=avant?(l.options.find(k=>k.pick)||l.options[0]):card.courante();
   return [{card,no:i+1,file:opt.file,source:!avant&&card.fichier,texte:l.text}];
 });
 if(!route.length)return;
 const el=$('bande');el.pause();
 // Si on compare en cours de route, revenir au début de cette même réplique.
 const depart=activeClip?.card.dataset.role===p&&!el.ended?activeClip.no:null;
 stopPreview();const token=playRevision,sr=48000,decoder=new OfflineAudioContext(1,1,sr);
 const label=$('solo-role').selectedOptions[0].textContent+' · '+(avant?'Montage enregistré':'Prises choisies');
 const samples=[];let total=Math.round(sr*.115);
 for(const r of route){
    if(token!==playRevision)return;
    set($('entete-mix'),label+' · '+(samples.length+1)+' / '+route.length);
    const f=r.source||await fetch('Creations/'+chosen+'/Prises/'+r.file+'?v='+revision);
    if(!r.source&&!f.ok)throw Error('La prise '+r.no+' ne peut pas être relue.');
    const buffer=await decoder.decodeAudioData(await f.arrayBuffer());
    if(token!==playRevision)return;
    const x=buffer.getChannelData(0);
    if(buffer.numberOfChannels===2){
      const y=buffer.getChannelData(1);
      for(let j=0;j<x.length;j++)x[j]=(x[j]+y[j])*.5
    }
    if(r.source){
      let max=.01;for(const v of x)max=Math.max(max,Math.abs(v));
      for(let j=0;j<x.length;j++)x[j]*=.72/max
    }
    const {head,tail}=gate(x,sr);
    const a=Math.max(0,head-3600),b=Math.min(x.length,tail+4800);
    if(b<=a||!Number.isFinite(b))throw Error('Prise muette à la ligne '+r.no);
    const part=x.slice(a,b);
    for(let k=0;k<Math.min(240,Math.floor(part.length/2));k++){part[k]*=k/240;part[part.length-1-k]*=k/240}
    r.debut=total/sr;r.premier=total;samples.push(part);
    total+=part.length+Math.round(.174*sr);
    if(total>300*sr)throw Error('Plus de cinq minutes de voix. Écoute plutôt quelques répliques en contexte.');
 }
 if(token!==playRevision)return;
 const y=new Float32Array(total);
 for(let i=0;i<samples.length;i++)y.set(samples[i],route[i].premier);
 rail=route;
 preview=URL.createObjectURL(encode(y,sr));el.src=preview;el.load();
 const r=rail.find(z=>z.no===depart)||rail[0];
 el.currentTime=Math.max(0,r.debut-.05);
 $('suivi-solo').hidden=false;set($('entete-mix'),label);suivreSolo();
 await el.play();
}
for(const [id,avant] of [['solo-avant',true],['solo-apres',false]]){
 $(id).onclick=()=>solo(avant).catch(e=>{if(e.name!=='AbortError')fail(e)})
}
function stopPreview(){
 clearRail();
 playRevision++;if(preview){URL.revokeObjectURL(preview);preview=''}
}
function encode(pcm,rate){
 const buf=new ArrayBuffer(pcm.length*2+44),view=new DataView(buf);
 const s=(offset,text)=>[...text].forEach((c,j)=>view.setUint8(offset+j,c.charCodeAt(0)));
 const f=(offset,value)=>view.setUint32(offset,value,true),h=(offset,value)=>view.setUint16(offset,value,true);
 s(0,'RIFF');f(4,36+2*pcm.length);s(8,'WAVEfmt ');f(16,16);h(20,1);h(22,1);f(24,rate);f(28,rate*2);h(32,2);h(34,16);s(36,'data');f(40,2*pcm.length);
 let peak=.92;for(const v of pcm)peak=Math.max(peak,Math.abs(v));
 const mul=.92*32767/peak;
 for(let i=0;i<pcm.length;i++)view.setInt16(44+2*i,Math.round(pcm[i]*mul),true);
 return new Blob([buf],{type:'audio/wav'})
}
function gate(pcm,rate){
 const n=Math.round(rate*.005),rms=[];
 for(let i=0;i<pcm.length;i+=n){let a=0;for(let j=i;j<Math.min(i+n,pcm.length);j++)a+=pcm[j]*pcm[j];rms.push(Math.sqrt(a/n))}
 const sorted=rms.slice().sort((a,b)=>a-b),min=sorted[Math.floor(.975*sorted.length)]*.026;
 let left=rms.findIndex((v,i)=>v>min&&rms[i+1]>min);let last=rms.length-1;while(last>1&&!(rms[last]>min&&rms[last-1]>min))last--;
 return {head:Math.max(0,left)*n,tail:Math.min((last+1)*n,pcm.length)}
}
async function inContext(id,duo=0){
 if(montage.imports()||Array.from($('prises').children).some(c=>c.regie?.air))return montage.ici(id-1);
 stopPreview();const token=playRevision;
 const el=$('bande');el.pause();
 const list=[...$('prises').children],last=Math.min(list.length,duo?id-1+duo:id+1),sr=48000;
 let first=Math.max(0,duo?id-1:id-2);
 if(first&&list[first].playItem().ecoute?.place)first--;
 const decoder=new OfflineAudioContext(1,1,sr);
 const inputs=list.slice(first,last).map(c=>c.playItem());
 set($('entete-mix'),'Préparation de l’enchaînement…');
 const sources=await Promise.all(inputs.map(async t=>{
   const r=await fetch('Creations/'+chosen+'/Prises/'+t.file+'?v='+revision);
   if(!r.ok)throw Error('Impossible de relire la prise');
   const b=await decoder.decodeAudioData(await r.arrayBuffer()),x=b.getChannelData(0);
   return {...t,x,...gate(x,sr)}
 }));
 if(token!==playRevision)return;
 let start=sr/5;
 for(const [i,h] of sources.entries()){
   if(i&&h.ecoute?.place){
     const p=sources[i-1],u=(h.ecoute.position/Math.max(.01,h.ecoute.duree_mere));
     h.sample=Math.max(0,Math.round(p.sample+p.head+u*(p.tail-p.head))-h.head)
   }else{
     if(i)start+=Math.round(h.gap*sr);
     h.sample=Math.max(0,start-h.head);
     start=h.sample+h.tail;
   }
 }
 const y=new Float32Array(Math.round(sr*.15+Math.max(...sources.map(t=>t.sample+t.x.length))));
 for(const h of sources){
    const vol=10**(h.gain/20);
    for(let i=0;i<h.x.length;i++)y[h.sample+i]+=h.x[i]*vol
 }
 preview=URL.createObjectURL(encode(y,sr));el.src=preview;el.load();set($('entete-mix'),(inputs.some(t=>t.ecoute?.place)?'Écoute superposée indicative · ':'Essai à sec · ')+(first+1)+(first+1===last?'':' à '+last));await el.play()
}

function listen(file='Mix.wav',label='Mix de la scène',play=true){
 stopPreview();const el=$('bande');el.pause();el.src='Creations/'+chosen+'/'+file+'?v='+revision;el.load();
 set($('entete-mix'),label);
 if(play)el.play().catch(e=>{if(e.name!=="AbortError")fail(e)})
}
function jouerRepere(item,nom){
 const a=$('bande');
 const suffix='Creations/'+chosen+'/Mix.wav?v='+revision;
 if(!a.getAttribute('src')?.endsWith(suffix))listen(undefined,undefined,false);
 set($('entete-mix'),nom+' · vers '+item.t.toFixed(2).replace('.',',')+' s');
 a.currentTime=Math.max(0,item.t-1.4);a.play().catch(e=>{if(e.name!=="AbortError")fail(e)})
}
function remplirReactions(d,names){
 const choix=$('propositions'),panneau=$('partenaire');
 const points=d.distribution.partenaire?.items||[];
 choix.replaceChildren();panneau.hidden=!points.length;panneau.open=false;
 for(const k of points){
   const name=names[k.personnage]||defaults[k.personnage];
   const el=create('div','rep-propose');
   const position=k.t.toFixed(2).replace('.',',')+' s';
   const sub=k.type==='regard'?'Regard possible'+(k.mot?' sur « '+k.mot+' »':''):'Place pour '+Math.round(k.duree*1000)+' ms après « '+k.mot+' » · délai '+Math.round(1000*k.decalage)+' ms';
   const label='Ligne '+k.i+' · '+name;
   const descriptif=create('div');
   descriptif.append(create('strong','',label+' · '+position),create('div','aide',sub),create('small','','Image '+k.image24+' à 24 i/s · '+k.image30+' à 30 i/s'));
   const actions=create('div','actions');
   actions.append(btn('▷ Passage',()=>jouerRepere(k,name),'Relire le mix avant la réaction de '+name+' à '+position,'second'));
   if(d.preset!=='core'&&k.type==='pause'&&d.scene.lines.length<50&&!(d.scene.lines[k.i]?.ecoute)){
      const note=create('div','aide');
      const proposer=btn('Essayer un « mm »',()=>{
        if(chosen!==d.scene.id && d.scene.id)return;
        try{
         if([...$('prises').children].some(a=>a.modifie())){
           set(note,'Le montage a changé. Enregistre-le avant de créer une variante.');return
         }
         if(!discard())return;
         populate(d.scene,d.preset,chosen);page(true);
         const row=add({p:k.personnage,text:'Mmh.',ton:'retenue',gain:-4.3,jeu:'Il ou elle écoute, un seul son bref et discret.',ecoute:{mot:k.mot,decalage:k.decalage,dans_pause:true}},$('repliques').children[k.i-1]);
         row.querySelector('details').open=true;
         set(row.querySelector('details .aide'),'La pause repérée fait '+Math.round(k.duree*1000)+' ms. Vérifie que le « mm » laisse entendre les mots voisins. Tu peux toujours enlever cette ligne.');
         row.elements.text.focus();row.scrollIntoView({block:'center'})
        }catch(e){fail(e)}
      },'Préparer une nouvelle version du texte avec une réaction de '+name,'second ajouter-signe');
      actions.append(proposer,note)
   }
   el.append(descriptif,actions);choix.append(el)
 }
}
function renderResult(d){
 const soloRole=$('solo-role'),names=d.scene.personnages||defaults;
 remplirReactions(d,names);
 soloRole.replaceChildren();
 for(const role of new Set(d.distribution.lines.map(l=>l.p)))soloRole.add(new Option(names[role]||defaults[role],role));
 $('barre-solo').hidden=!d.distribution.lines.length;
 const items=$('prises');items.replaceChildren();listen(undefined,undefined,false);
 for(const l of d.distribution.lines){
    const card=create('article');card.dataset.role=l.p;
    const lib=create('div','legende');lib.append(create('strong','',l.i+' · '+(d.scene.personnages?.[l.p]||defaults[l.p])),create('span','',l.text));
    const controls=create('div','controle-prise'),drop=create('select');
    for(const [i,t]of l.options.entries()){
       const moniker=t.model==='vox'?'VoxCPM2':t.model==='import'?'WAV':'Qwen';
       drop.add(new Option(['Prise '+(i+1),moniker,t.core?[t.core.label,core.selectedLabel(t.core)].filter(Boolean).join(' · '):t.model==='import'?'importée':t.expression?seconde.expr(t.expression):t.jeu_fr?'autre jeu':t.contraste?'jeu contrasté':t.continuite?('continue '+t.continuite.partie+'/2'):t.pilotage_vox?'expressive':t.warmup?'préparée':'directe',t.reference?'jeu mémorisé':'',seconde.phraser(t.inflexions),seconde.bascule(t),t.appui_vocal?'appui sur « '+t.appui_vocal+' »':'',t.duration.toFixed(2).replace('.',',')+' s',t.pick?'en cours':''].filter(Boolean).join(' · '),t.key,false,t.pick))
    }
    drop.setAttribute('aria-label','Prise de la réplique '+l.i);
    const hear=()=>{const k=drop.selectedIndex;listen('Prises/'+l.options[k].file,'Réplique '+l.i+' · prise '+(k+1))};
    const alerts=create('div','alerte'),description=create('p','aide'),review=create('details','core-review');
    const refresh=()=>{
        const t=l.options[drop.selectedIndex];set(alerts,t.warnings?.length||t.core?.warning?'À réécouter':'' );alerts.hidden=!alerts.textContent;
        core.review(review,t,d.scene.lines[l.i-1],seconde.expr);
        set(description,[...core.takeDetails(t),t.model==='import'?'Enregistrement importé.':t.expression?seconde.expr(t.expression):'',seconde.phraser(t.inflexions),seconde.bascule(t),t.jeu_double?'Les deux intentions sont jouées en une seule prise.':'',t.appui_vocal?'Intonation dirigée sur « '+t.appui_vocal+' ».':'',t.contraste?'Jeu contrasté · à sélectionner à l’oreille. Vérifie le timbre et les syllabes.':'',t.continuite?'Même souffle · partie '+t.continuite.partie+' sur 2':'',l.ecoute?(l.ecoute.place?'Pendant la phrase '+l.ecoute.parent+' · après « '+l.ecoute.mot+' »':'À la suite · '+l.ecoute.raison):'',t.pilotage_vox?'Poids de la consigne de jeu '+Math.round(t.pilotage_vox.poids_debut*100)+' % → '+Math.round(t.pilotage_vox.poids_fin*100)+' %':'',t.warmup?'Amorce jouée hors champ · « '+t.warmup+' »':'',t.warnings?.length?'À vérifier · '+t.warnings.join(', '):'',t.heard&&(t.warnings?.length||t.second)?'Transcription automatique · « '+t.heard+' »':'',t.second?'Deuxième écoute automatique · « '+t.second+' »':''].filter(Boolean).join('  /  '));
    };
    card.courante=()=>l.options[drop.selectedIndex];
    card.activer=group=>{if(card.importe)return false;let z=l.options.findIndex(o=>o.continuite?.groupe===group);if(z<0)return false;drop.selectedIndex=z;refresh();return true};
    const grouper=btn('Lier les deux',()=>{
        const v=card.courante();if(!v.continuite)return;
        const ok=Array.from(items.children).some(x=>x!==card&&x.activer(v.continuite.groupe));
        if(!ok){set(description,'La seconde moitié du raccord a été écartée.');return}
        const related=[...items.children].filter(x=>x.courante()?.continuite?.groupe===v.continuite.groupe);
        const i=Array.from(items.children).indexOf(related[0]);
        montage.groupe(l.i-1);
        set(description,'Les deux parties sont sélectionnées. Vérifie le rythme avant de refaire le mix.');
        inContext(i+1,Math.max(2,Array.from(items.children).indexOf(related[1])-i+1)).catch(e=>{if(e.name!=="AbortError")fail(e)})
    },'Sélectionner les deux parties de cette prise et les écouter','raccourci duo');
    card.maj=()=>{grouper.hidden=!card.courante()?.continuite};
    const prevAct=card.activer;card.activer=g=>{const ok=prevAct(g);card.maj();return ok};
    drop.onchange=()=>{refresh();card.maj();hear()};refresh();card.maj();
    controls.append(drop,btn('▶ Seule',hear,'Écouter la prise','raccourci'),btn('▷ En contexte',()=>inContext(l.i).catch(e=>{if(e.name!=="AbortError")fail(e)}),'Écouter avec les prises voisines','raccourci enchaine'),alerts);
    card.append(lib,controls,grouper,description,review);
    const c=create('div','ligne');
    const row=d.scene.lines[l.i-1];
    const delay=num(row.gap!=null?Math.round(1000*row.gap):null,-250,3000,1);
    const ant=d.scene.lines[l.i-2];
    const reference=ant?.ecoute?d.scene.lines[l.i-3]:ant;
    delay.min=reference?.p===row.p?'85':'-250';
    delay.disabled=l.i===1||!!row.ecoute;const gain=num(row.gain,-6,6,'any','0');
    c.append(field('Délai (ms)',delay),field('Niveau (dB)',gain));
    const det=create('details');det.append(create('summary','',d.preset==='core'?'Délai et niveau':'Délai, niveau et modèle de jeu'),c);card.append(det);
    if(d.scene.casting&&d.preset!=='core'){
     const memo=create('div','ligne memoire'),titre=input('',"Ex. Doux, à bout de souffle",43);
     const confirm=create('p','aide');confirm.setAttribute('role','status');
     const keep=btn('Mémoriser la prise',async()=>{
       keep.disabled=true;
       try{
         const saved=await api('memoriser',{id:chosen,take:drop.value,name:titre.value.trim()||l.text.slice(0,39)});
         repertoire=saved.guides;synchroniserGuides();
         set(confirm,'« '+repertoire[saved.code].nom+' » est disponible dans Jeu mémorisé pour les futures répliques avec cette voix.')
       }catch(e){set(confirm,e.message)}finally{keep.disabled=false}
     },'Mémoriser cette interprétation','second');
     memo.append(field('Titre de la référence de jeu',titre),keep);
     det.append(memo,confirm);
     const gerer=card.maj;card.maj=()=>{gerer();memo.hidden=card.courante()?.model==='import'||!!card.importe};card.maj()
    }
    const temoin=[drop.value,delay.value,gain.value,'',row.jeu_air||null];
    card.regie={drop,delay,gain,temoin,air:row.jeu_air||null,refresh:()=>{refresh();card.maj()}};
    card.modifie=()=>!!card.importe||[drop.value,delay.value,gain.value].some((x,i)=>x!==temoin[i])||
        JSON.stringify(card.regie.air)!==JSON.stringify(temoin[4]);
    card.playItem=()=>({ecoute:l.ecoute,file:l.options[drop.selectedIndex].file,gap:delay.value===''?(l.gap??.18):Number(delay.value)/1000,gain:gain.valueAsNumber||0});
    card.value=()=>{
      if((!delay.disabled&&!delay.checkValidity())||!gain.checkValidity())throw Error('Délai ou gain invalide à la ligne '+l.i);
      const mouvement=card.regie.air||row.jeu_air?{jeu_air:card.regie.air}:{};
      return {i:l.i,k:drop.value,adj:{...mouvement,gap:(!delay.disabled&&delay.value!=='')?Number(delay.value)/1000:null,gain:gain.value===''?null:Number(gain.value)}}
    };items.append(card)
 }
 montage.installer(d,chosen,revision).catch(fail)
}
async function renderTask(action,payload){
 if(busy)throw Error('Une création est déjà en cours.')
 if(transfert()||action==='lancer'&&!changerMontage())return;
 busy=true;update();warn('');$('exporter').disabled=true;$('bande').pause();
 const previous=$('barre').value,detail=$('status').textContent;
 $('barre').value=0;set($('status'),['copie','remonter'].includes(action)?'Nouveau montage en cours…':'Préparation des voix…');
 try{
   const res=await api(action,payload);if(action==='lancer'){saved=JSON.stringify(payload.scene);wavSauves=JSON.stringify(payload.imports||{})}
   await reload();await watch(res.id);
 }catch(e){$('barre').value=previous;set($('status'),detail);throw e}finally{
   $('exporter').disabled=false;
   if(!poll){busy=false;update()}
 }
}
$('formulaire').addEventListener('submit',e=>{
 e.preventDefault();if(!hosted){save();return}if($('go').disabled)return;
 if(seconde.leger()){seconde.lecture();return}stopVoices()
 renderTask('lancer',{scene:current(),mode:$('preset').value,reprendre:reuse(),...seconde.options()}).catch(e=>{busy=false;update();fail(e)})
});
$('formulaire').addEventListener('invalid',e=>{const has=e.target.closest('details');if(has)has.open=true},true);
$('formulaire').addEventListener('input',()=>{if(prior)update()});
$('formulaire').addEventListener('change',update);
$('ajouter').onclick=()=>add({language:$('repliques').lastElementChild?.core.enabled()?'en':'fr'})?.elements.text.focus();
$('preset').onchange=()=>{autoCore=null;update()};
$('sauver').onclick=save;$('exemple').onclick=()=>{if(discard())populate(exemple)};
$('effacer').onclick=()=>{if(discard()){populate({title:'Nouvelle scène',lines:[{p:'I',text:''}]});$('title').select()}};
$('importer').onclick=()=>$('source').click();
function importerTexte(plain,title){
 const clean=s=>s.trim().toLocaleLowerCase('fr').normalize('NFD').replace(/[\u0300-\u036f]/g,'');
 const sep=/^\s*([\p{L}][\p{L}'’ .-]{0,31}?)(?:\s*[:·–—]\s*|\s+-\s+)(.+?)\s*$/u;
 const compact=/^\s*([\p{L}][\p{L}'’ .]{0,31}?)\s*-\s*(.+?)\s*$/u;
 const lireNom=s=>s.match(sep)||s.match(compact);
 const src=plain.replace(/\r\n?/g,'\n').trim().split('\n'),codes=['I','L','M'];
 if(!src.length)throw Error('Fichier vide.');
 let start=0,context='';
 if(!src[1]?.trim()&&src[2]?.trim()&&src[3]?.trim()===''&&lireNom(src[4]||'')){
    title=src[0].trim();context=src[2].trim();start=4
 }else if(!src[1]?.trim()&&lireNom(src[2]||'')){title=src[0].trim();start=2}
 if(title.length>95||context.length>650)throw Error('Le titre ou la situation sont trop longs.');
 const phrases=[];
 for(let i=start;i<src.length;i++){
    if(!src[i].trim())continue;
    const m=lireNom(src[i]);
    if(!m)throw Error('Ligne '+(i+1)+' du texte · chaque réplique commence par le prénom, puis un tiret.');
    phrases.push({nom:m[1].trim(),text:m[2].trim()})
 }
 if(!phrases.length)throw Error('Ce fichier ne contient aucune réplique.');
 const exemple=Object.values(window.SCENARIOS||{}).find(p=>p.title===title);
 const choix=Object.fromEntries(codes.flatMap(z=>[[clean(z),z],[clean(defaults[z]),z],...(exemple?.personnages?.[z]?[[clean(exemple.personnages[z]),z]]:[])]));
 const connus=new Set(phrases.map(t=>choix[clean(t.nom)]).filter(Boolean));
 const libres=codes.filter(z=>!connus.has(z));
 const noms={...defaults};
 const lines=phrases.map(t=>{
   const id=clean(t.nom);
   if(!Object.hasOwn(choix,id))choix[id]=libres.shift();
   const p=choix[id];
   if(!codes.includes(p))throw Error('Ce studio accepte trois personnages par scène.');
   if(t.nom.length>1)noms[p]=t.nom;
   return {p,text:t.text}
 });
 return {title,scene:exemple?.scene||'cuisine',personnages:noms,context,lines}
}
$('source').onchange=async()=>{
 const file=$('source').files[0];if(!file)return;
 try{
    if(file.size>140000)throw Error('Fichier trop volumineux.');
    const plain=(await file.text()).replace(/^\uFEFF/,'');
    let s;
    if(file.name.toLowerCase().endsWith('.txt')){
       s=importerTexte(plain,file.name.slice(0,-4));
    }else s=JSON.parse(plain);
    if(s.lines?.some(t=>String(t.text).length>165))throw Error('Réplique de plus de 165 caractères. Découpe-la sur deux lignes.');
    if(hosted&&s.lines?.some(l=>l.modele_jeu&&!Object.hasOwn(repertoire,l.modele_jeu)))throw Error('Ce fichier fait appel à une prise mémorisée sur une autre machine.');
    if(s.casting)for(const k of Object.values(s.casting))if(!Object.hasOwn(bank.voices,k))throw Error('Une voix manque sur cette machine. Rétablis-la dans la distribution du studio avant d’ouvrir cette scène.');
    if(discard()){populate(s);page(true)}
 }catch(e){fail(e)}finally{$('source').value=''}
};
$('auteur').onclick=()=>page(true);
$('ecouter').onclick=async()=>{try{if(chosen)page(false);else{const id=await reload();if(id)await watch(id);else page(false)}}catch(e){fail(e)}};
$('liste').onchange=()=>ouvrirProjet($('liste').value);
$('retour-mix').onclick=()=>listen();$('sec').onclick=()=>listen('Voix.wav','Piste de voix');
$('dossier').onclick=()=>api('dossier',{id:chosen}).catch(fail);
$('rouvrir').onclick=()=>{if(data&&discard()){populate(data.scene,data.preset,data.distribution?chosen:null);page(true)}};
$('suspendre').onclick=async()=>{
 try{$('suspendre').disabled=true;await api('pause',{id:chosen});set($('suspendre'),'Pause demandée…')}
 catch(e){$('suspendre').disabled=false;fail(e)}
};
$('reprise').onclick=()=>renderTask('reprendre',{id:chosen}).catch(e=>{busy=false;update();fail(e)});
$('exporter').onclick=async()=>{
   try{if(montage.imports())return await montage.copier();
   const payload={id:chosen,picks:{},changes:{},version:data?.version};
   for(const card of $('prises').children){const {i,k,adj}=card.value();payload.picks[i]=k;payload.changes[i]=adj}
   await renderTask('remonter',payload)}
   catch(e){busy=false;update();fail(e)}
};
$('stop').onclick=async()=>{
 try{if(!discard()||!changerMontage())return;await api('fermer',{});stopVoices();montage.fermer();set($('mode'),'Session fermée');clearTimeout(poll);clearTimeout(rappel);clearTimeout(fabTimer);$('menu').hidden=$('production').hidden=$('stop').hidden=$('edition').hidden=true;
    set($('fichier'),'Studio fermé. Les créations restent enregistrées dans le projet. Tu peux fermer cet onglet.').hidden=false;
    $('bande').pause()
 }catch(e){fail(e)}
};
const core=window.coreCuenima({$,set,create,select,input,field,btn,update,stopVoices});
const seconde=window.conduiteCuenima({$,set,create,select,input,field,btn,core,api,current,reuse,update,hosted,fail,stopVoices,arreter:stopPreview,
 rouvrir:(s)=>{if(!discard())return false;populate(s);page(true);return true},
 pilotage:(b,v)=>{const u=menuVox(v),e=b.elements.pilotage_vox,mode=u.value;e.replaceChildren(...u.options);e.value=mode||'perso';b.vox=v}});
const montage=window.montageCuenima({$,set,create,btn,field,api,renderTask,watch:ouvrirProjet,gate,encode,defaults,seconde,selectedLabel:core.selectedLabel,fail,occupe:()=>busy});
const projets=window.SCENARIOS||{},idTexte=location.hash.slice(1);
$('core-demo').onclick=()=>{
 if(!discard())return;
 populate(projets.haircut);
 $('core-note').scrollIntoView({block:'start'})
};
populate(exemple);seconde.init();
if(Object.keys(projets).length){
 const choix=select(Object.fromEntries(Object.entries(projets).map(([id,v])=>[id,v.title])),idTexte,'Reprendre un exemple…');
 choix.id='choisir-scenario';choix.setAttribute('aria-label','Reprendre un exemple');
 $('importer').before(choix);
 choix.onchange=()=>{if(choix.value&&discard()){populate(projets[choix.value]);choix.value=''}else choix.value=''};
 if(Object.hasOwn(projets,idTexte))try{populate(projets[idTexte]);choix.value=''}catch(e){fail(e)}
}
$('fichier').hidden=hosted;$('menu').hidden=!hosted;$('stop').hidden=!hosted;
if(hosted){
 api('interpretations').then(q=>{repertoire=q;synchroniserGuides()}).catch(fail);
 $('creervoix').hidden=false;refreshFactory().then(()=>{if(fabActive)$('creervoix').open=true}).catch(fail);set($('mode'),'Local · moteur connecté');reload().then(id=>{if(busy&&id&&!fabActive)api('jobs').then(s=>{if(s.running)watch(s.running).catch(fail)}).catch(fail)}).catch(fail)
}else $('intro').textContent='Prépare le dialogue dans ce fichier, ou ouvre le studio pour écrire, créer les voix et refaire le montage au même endroit.';
})();
