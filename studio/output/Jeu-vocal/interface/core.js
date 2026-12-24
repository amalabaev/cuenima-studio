'use strict';
/* Keep Studio's French keys when reading a line exported with the English SDK. */
window.coreCuenima=function({$,set,create,field,input,select,btn,update,stopVoices}){
 const aliases={neutral:'conversation',smile:'sourire',knowing:'complice',anger:'agacement',
   impatience:'impatient',hushed:'confidence',secret:'secret',choked_up:'fragile',
   disappointment:'decu',tenderness:'tendre',dry_irony:'ironique',surprise:'surprise',
   calling:'appel',hesitation:'doute',fear:'peur',relief:'soulagement',fatigue:'fatigue',
   embarrassment:'excuse',cold:'froid',restrained_anger:'contenu',enthusiasm:'enthousiasme',
   rushed:'bouscule',laugh:'rire',sob:'sanglot',panic:'panique',icy:'glace'};
 const direction=k=>Object.hasOwn(aliases,k)?aliases[k]:k;
 function expression(v){
   if(typeof v==='string')v={debut:v};
   return v?{...v,debut:direction(v.debut),fin:direction(v.fin)}:v
 }
 const en=r=>['en','english'].includes(String(r.language||'fr').toLowerCase());
 const normal=t=>t.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'').replaceAll('’',"'");
 function position(text,word){
   const escaped=normal(word).replace(/[.*+?^$()|[\]\\]/g,'\\$&');
   const found=[...normal(text).matchAll(new RegExp("(?<![\\p{L}\\d_]')(?<![\\p{L}\\d_])"+escaped+"(?![\\p{L}\\d_])(?!'[\\p{L}\\d_])","gu"))];
   return found.length===1?found[0].index:-1
 }
 // Mirror short_lines.eligible/enabled. Contractions count as one word in both languages.
 function shortEligible(r){
   const d=expression(r.expression);
   if(!d||!d.debut||['conversation','rire','sanglot'].includes(d.debut)||
      (d.fin&&d.fin!==d.debut)||(d.dose??68)<25||d.accent||d.pivot||d.dose_fin!=null||
      r.accent||r.core_takes||r.core_retake!=null)return false;
   const text=r.text.trim().replace(/\s+/gu,' ').normalize('NFC');
   if(Array.from(text).length>44||/[.?!…;:][\s\S]*[\p{L}\p{N}_]/u.test(text))return false;
   const words=text.match(/[\p{L}\p{N}]+(?:['’][\p{L}\p{N}]+)*/gu);
   return !!words&&words.length<=5
 }
 function count(r){
   if(r.core_short!==false&&shortEligible(r))return 4;
   return 1+(r.core_takes||0)+Number(r.core_retake!=null)
 }
 function signature(r){
   const d=expression(r.expression);
   return JSON.stringify([en(r),en(r)?r.direction_bank||'en':'fr',r.core_voice||'',r.core_seed??null,r.core_takes||0,
     r.core_retake??null,d?.accent||'',d?.dose_fin??null,r.core_short===false&&shortEligible(r)])
 }
 const alignmentReasons={
   missing:'Le modèle facultatif de calage anglais est absent.',
   unavailable:'Le modèle de calage anglais n’a pas pu être chargé.',
   unsupported:'Le texte contient des signes que le modèle ne sait pas caler.',
   omission:'Un mot semble manquer dans la transcription.',
   weak:'Le son et le texte concordent trop peu pour retenir le calage.',
   silence:'Le calage aurait placé un mot dans un silence.',
   inference:'L’analyse de cette prise n’a pas abouti.'
 };
 const checks={
   signal:'niveau du signal',unchecked:'transcription indisponible pour cette prise',portrait:'voix de référence',onset:'bruit au départ',
   click:'bruit en fin de prise',repetition:'répétition possible',
   lead:'délai avant les premiers mots',tail:'fin de la prise',gap:'silence entre les mots',
   duration:'durée',timbre:'timbre',text:'mots prononcés',pace:'débit',register:'hauteur de la voix',
   omission:'mot possiblement absent',silence:'son pendant une pause'
 };
 function selectedLabel(meta){
   if(!meta.selected)return '';
   return meta.short&&meta.review?.score===null?'Original conservé':'Choix de Core'
 }
 function review(box,t,row,describe){
   const meta=t.core;
   const english=meta&&(en(row)||meta.alignment==='en-ctc'||meta.alignment==='en-estimate');
   box.replaceChildren();
   box.hidden=!english&&!meta?.short;
   if(box.hidden)return;
   const summary=create('summary'),content=create('div','aide');
   if(meta.short){
     summary.append(create('span','core-badge','Réplique courte'));
     const score=meta.review?.score;
     const flags=meta.review?.flags||[];
     if(meta.performance?.expression)content.append(create('p','','Jeu demandé au moteur · '+describe(meta.performance.expression).replace('.',',')));
     const issues=[...new Set(flags.map(k=>Object.hasOwn(checks,k)?checks[k]:'qualité du son'))];
     if(issues.length)content.append(create('p','core-alert','À vérifier à l’oreille · '+issues.join(', ')+'.'));
     if(Number.isFinite(score)){
       content.append(create('p','','Indice de sélection · '+score.toFixed(2).replace('.',',')+
         '. Compare cet indice uniquement entre les prises de cette réplique. Il tient compte du rythme, de l’intonation et du timbre. Écoute le dialogue pour juger du jeu.'));
     }else content.append(create('p','','Indice indisponible. La prise reste disponible à l’écoute.'));
   }
   if(english){
     const aligned=meta.alignment==='en-ctc';
     summary.append(create('span','core-badge '+(aligned?'core-aligned':'core-estimated'),
       aligned?'Repères anglais calés sur le son':'Repères anglais estimés'));
     const reason=meta.alignment_reason;
     const note=Object.hasOwn(alignmentReasons,reason)?alignmentReasons[reason]+' ':'';
     content.append(create('p','',aligned?
       'Le modèle de calage a retrouvé les mots dans le son. Vérifie les mouvements de bouche dans le montage.':
       note+'Écoute les débuts de mots et les pauses avant de valider les bouches dans Blender.'));
   }
   box.append(summary,content)
 }
 function takeDetails(t){
   const meta=t.core;
   if(!meta)return [];
   const trace=meta.trace||{},voice=meta.voice;
   const seconds=value=>value.toFixed(2).replace('.',',')+' s';
   return [
     meta.label,voice&&'Voix de '+voice[0].toUpperCase()+voice.slice(1),
     selectedLabel(meta),!t.warnings?.includes(meta.warning)?meta.warning:'',
     meta.preserved_samples?'Début conservé sur '+seconds(meta.preserved_samples/24000):'',
     t.expression?.accent?'Appui sur « '+t.expression.accent+' »':'',
     t.expression?.dose_fin!=null?'Réaction à '+t.expression.dose_fin+' %':'',
     trace.pivot&&Number.isFinite(trace.passage_s)?'Passage estimé sur « '+trace.pivot+' » à '+seconds(trace.passage_s)+' dans la prise brute':''
   ]
 }
 function attach(bloc,row,{panel,voix,echantillons,reinit,ouvert}){
   const language=select({fr:'Français',en:'Anglais'},en(row)?'en':'fr');
   language.setAttribute('aria-label','Langue de la réplique');
   language.className='core-lang';
   bloc.querySelector('.bloc-tete .ligne').append(language);
   const enabled=()=>language.value==='en';
   const bank=select({en:'Standard','en-wry':'Ironie sèche'},row.direction_bank==='en-wry'?'en-wry':'en');
   const portraits={ben:'Ben',june:'June',leo:'Leo',ada:'Ada',maya:'Maya'};
   const voice=select(portraits,row.core_voice,'Voix de la distribution');
   const casting=create('div','core-casting');
   const demo=$('apercu-voix'),feedback=create('p','aide');
   const stop=()=>{if(demo.coreSource===preview)stopVoices()};
   const preview=btn('▷ Écouter',()=>{
     if(!Object.hasOwn(portraits,voice.value))return;
     const playing=demo.coreSource===preview&&!demo.paused;
     stopVoices();
     if(playing)return;
     demo.dataset.id='core';demo.coreSource=preview;
     demo.src='interface/audio/en-'+voice.value+'.wav';
     demo.onended=stop;demo.onerror=()=>{stop();set(feedback,'Extrait indisponible. Vérifie les fichiers audio du Studio.')};
     set(preview,'Ⅱ Pause');
     demo.play().catch(e=>{if(e.name!=='AbortError')demo.onerror?.()})
   },'Écouter ce portrait anglais','second petit');
   preview.disabled=!voice.value;
   voice.addEventListener('change',()=>{stop();update()});
   casting.append(field('Voix anglaise',voice),preview);
   const accent=input(row.expression?.accent,'Ex. Bold',40);
   const takes=select({0:'Sans témoin',2:'2 prises + témoin',4:'4 prises + témoin',6:'6 prises + témoin'},row.core_takes||0);
   const short=select({auto:'4 prises',single:'1 seule prise'},row.core_short===false?'single':'auto');
   const shortBox=create('div','core-short');
   const summary=create('p','aide');
   let explicit=typeof row.core_short==='boolean';
   shortBox.hidden=true;
   shortBox.append(field('Réplique courte',short),summary);
   panel.before(shortBox);
   short.addEventListener('change',()=>{explicit=true;update()});
   function amount(value,max,placeholder){
     const u=create('input');u.type='number';u.step=max===100?'0.01':'1';
     u.min=0;u.max=max;u.placeholder=placeholder;u.value=value??'';
     return u
   }
   const last=amount(row.expression?.dose_fin,100,'Comme au départ');
   const retake=amount(row.core_retake,100,'Sans reprise');
   const seed=amount(row.core_seed,2147483647,'42 par défaut');
   const wrap=create('div','core-settings'),grid=create('div','core-grid');
   const hint=create('p','aide'),warning=create('p','core-alert');
   warning.setAttribute('role','status');
   const title=create('div','core-heading');
   const example=btn('Ironie → gêne',()=>{
     const text=bloc.elements.text.value;
     const pivot=text.match(/\b(wait|oh|oops|sorry|actually)\b/i);
     const guess=text.slice(0,pivot?.index).match(/[\p{L}]+(?:['’][\p{L}]+)*/u)?.[0];
     const cue=pivot&&pivot.index>0?pivot[0]:'';
     bloc.affect({debut:'ironique',fin:'excuse',pivot:cue,dose:70});
     bank.value='en-wry';accent.value=guess&&position(text,guess)>=0?guess:'';
     last.value=retake.value='';takes.value='0';
     update();if(!cue)bloc.querySelector('.sel-pivot').focus()
   },'Préparer une bascule de l’ironie à la gêne','raccourci');
   title.append(create('strong','','Direction anglaise'),example);
   const profile=field('Profil',bank),word=field('Mot à appuyer',accent);
   const alternatives=field('Audition',takes),target=field('Gêne (%)',last);
   const redo=field('Rejouer la fin (%)',retake),random=field('Graine',seed);
   const settings=bloc.querySelector(':scope > details .grille');
   grid.append(profile,word,alternatives,target,redo,random);
   wrap.append(title,casting,feedback,grid,hint,warning);
   panel.insertBefore(wrap,echantillons);
   const spoken=bloc.elements.text;
   const data=()=>{
     const d=bloc.emotion(),irony=d?.debut==='ironique'&&d.dose>0;
     const pivot=irony&&d.fin==='excuse'&&!!d.pivot;
     const audition=irony&&(d.fin==='ironique'||pivot);
     return {d,irony,pivot,audition}
   };
   function direct(r){
     if($('preset').value==='core'&&seed.value!=='')r.core_seed=seed.valueAsNumber;
     if(!enabled())return;
     const {irony,pivot,audition}=data();
     r.language='en';r.direction_bank=bank.value;
     if(voice.value)r.core_voice=voice.value;
     if(irony&&accent.value.trim())r.expression.accent=accent.value.trim();
     if(audition&&Number(takes.value))r.core_takes=Number(takes.value);
     if(pivot&&last.value!=='')r.expression.dose_fin=last.valueAsNumber;
     if(pivot&&retake.value!=='')r.core_retake=retake.valueAsNumber
   }
   function write(r){
     direct(r);
     // Preserve an opt-out while a longer draft temporarily hides the control.
     if(!explicit||$('preset').value!=='core')return;
     if(short.value==='single')r.core_short=false;
     else if(shortEligible(r))r.core_short=true
   }
   function issue(){
     if(!seed.disabled&&!seed.validity.valid)return 'La graine doit être un entier de 0 à 2 147 483 647.';
     if(!enabled())return '';
     const {d,irony,pivot,audition}=data();
     const text=spoken.value.trim().replace(/\s+/g,' '),word=accent.value.trim();
     const change=d?.pivot?position(text,d.pivot):null;
     if(change===-1)return 'Le mot de bascule doit apparaître une seule fois dans la réplique.';
     if(irony&&word){
       const index=position(text,word);
       if(index<0||/\s/.test(word))return 'Choisis un seul mot à appuyer, prononcé une seule fois.';
       if(change!=null&&index>=change)return 'Place l’appui avant la bascule.'
     }
     if(audition&&Number(takes.value)&&(!word||bank.value!=='en-wry'))return 'Choisis le profil « Ironie sèche » et un mot à appuyer pour comparer plusieurs prises.';
     if(pivot&&retake.value!==''&&retake.valueAsNumber===(last.value===''?d.dose:last.valueAsNumber))
       return 'Pour rejouer la fin, choisis une intensité différente de la première réaction.';
     if([last,retake].some(c=>!c.disabled&&!c.validity.valid))return 'L’intensité doit être comprise entre 0 et 100.';
     return ''
   }
   function sync(core){
     const english=enabled();
     preview.disabled=!voice.value;
     if(english)set(feedback,voice.value?'Pour cette réplique, '+portraits[voice.value]+' remplace la voix du rôle.':'La voix du rôle peut avoir un accent français. Choisis un portrait anglais pour cette réplique.');
     else stop();
     spoken.lang=language.value;
     bloc.dataset.language=language.value;
     wrap.hidden=!english;
     voix.el.hidden=echantillons.hidden=core;
     const {d,irony,pivot,audition}=data();
     const current={text:spoken.value,expression:d,accent:english?'':bloc.elements.accent.value.trim()};
     direct(current);
     const brief=core&&shortEligible(current);
     shortBox.hidden=short.disabled=!brief;
     if(brief)set(summary,short.value==='auto'?
       'Core propose une lecture parmi l’originale et trois variantes. Compare-les au montage.':
       'Seule la prise d’origine sera générée.');
     const show=(label,control,visible)=>{label.hidden=control.disabled=!visible};
     show(word,accent,english&&irony);show(alternatives,takes,english&&audition&&!brief);
     show(target,last,english&&pivot);show(redo,retake,english&&pivot);
     if(english&&random.parentNode!==grid)grid.append(random);
     if(!english&&random.parentNode!==settings)settings.append(random);
     seed.disabled=random.hidden=!core;
     bank.disabled=!english;
     if(!english)return;
     const guide=brief?(irony?'Pour auditionner avec un témoin neutre, indique un mot à appuyer.':''):
       !irony?'Pour comparer plusieurs interprétations, choisis « Ironie sèche » au départ.':
       !audition?'Pour auditionner plusieurs prises, garde l’ironie ou passe à la gêne sur un mot unique.':
       Number(takes.value)?'Le témoin est neutre. Core recommande une prise. Tu peux toutes les comparer au montage.':
       'Pour une audition, choisis le profil « Ironie sèche » et un mot à appuyer.';
     set(hint,guide+(pivot?' « Rejouer la fin » tente une autre réaction après la pause et conserve aussi l’original.':''));
     hint.hidden=!hint.textContent;
     set(warning,issue());warning.hidden=!warning.textContent;
     if(warning.textContent&&panel.hidden){panel.hidden=false;ouvert()}
   }
   function open(){
     if(enabled()){panel.hidden=false;ouvert()}
   }
   language.addEventListener('change',()=>{open();update()});
   takes.addEventListener('change',()=>{if(Number(takes.value))bank.value='en-wry';update()});
   reinit.addEventListener('click',()=>{
     accent.value=last.value=retake.value='';takes.value='0';bank.value='en';
     explicit=false;short.value='auto';update()
   });
   wrap.addEventListener('input',update);
   for(const control of [spoken,bloc.elements.accent,seed]){
     control.addEventListener('input',()=>{if($('preset').value==='core')update()})
   }
   open();
   return {enabled,write,issue,sync,stop,configured:()=>explicit||seed.value!=='',
     ownVoice:()=>enabled()&&!!voice.value}
 }
 return {attach,expression,en,signature,takeDetails,count,review,selectedLabel}
};
