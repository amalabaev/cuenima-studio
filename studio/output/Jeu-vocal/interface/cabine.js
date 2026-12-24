'use strict';
(()=>{
 if(location.hostname!=='127.0.0.1'||location.protocol!=='http:')return;
 const $=id=>document.getElementById('cab-'+id),body=document.getElementById('cabine'),one=$('a'),two=$('b'),piste=$('piste'),msg=$('msg'),retour=$('fiches');
 const texte=(tag,value)=>{const n=document.createElement(tag);n.textContent=value;return n};
 let data=[],loading=false,seq=0,ready=false;
 const info=id=>data.find(q=>q.id===id);
 const dire=t=>{msg.textContent=t};
 const param=()=>({a:info(one.value),b:info(two.value),piste:piste.value});
 const lib=q=>q.titre+' · '+q.type+' · '+q.date+' · '+q.id.slice(-4);
 const etat=()=>{
   const {a,b}=param(),vide=data.length<2,sec=a&&b&&a.sec&&b.sec;
   if(a&&b&&!sec)piste.value='Mix';
   piste.options[0].disabled=!sec;
   $('notice').textContent=piste.value==='Voix'?'Voix seules en mono. Les niveaux de parole sont rapprochés pour faciliter la comparaison.':
   (a&&b&&!sec?'Une ancienne version a conservé le mix uniquement. ':'')+'Mix en stéréo avec les ambiances, les silences et les niveaux enregistrés.';
   for(const e of [one,two,piste])e.disabled=loading||vide;
   $('maj').disabled=loading;
   $('creer').disabled=$('avis').disabled=loading||vide||!a||!b||a.id===b.id
 };
 const vider=()=>{
   ++seq;retour.replaceChildren();
   dire(data.length<2?'Produis deux montages ou exporte deux maquettes pour commencer.':one.value===two.value?'Sélectionne deux versions différentes.':'');
   etat()
 };
 async function demande(route,doc){
   let r;
   try{r=await fetch('api/'+route,doc?{method:'POST',headers:{'X-Atelier':'1','Content-Type':'application/json'},body:JSON.stringify(doc)}:{})}
   catch{throw Error('Impossible de joindre le studio local.')}
   if(!r.ok)throw Error((await r.json()).error||'Comparaison impossible.');
   return r
 }
 async function maj(){
   if(loading)return;
   loading=true;ready=false;etat();dire('Recherche des bandes enregistrées…');
   try{
     const d=await (await demande('montages')).json(),a=one.value||document.getElementById('liste').value,b=two.value;
     data=d.montages||[];
     for(const f of [one,two])f.replaceChildren(...data.map(q=>new Option(lib(q),q.id)));
     if(info(a))one.value=a;
     const select=info(one.value);
     const voisin=data.find(q=>q.id!==one.value&&q.titre===select?.titre)||data.find(q=>q.id!==one.value);
     two.value=info(b)&&b!==one.value?b:voisin?.id||'';
     ready=true;vider()
   }catch(e){data=[];one.replaceChildren();two.replaceChildren();retour.replaceChildren();dire(e.message)}
   finally{loading=false;etat()}
 }
 body.hidden=false;body.addEventListener('toggle',()=>{if(body.open&&!ready)maj()});
 $('maj').onclick=maj;
 for(const el of [one,two,piste])el.addEventListener('change',vider);
 $('creer').onclick=async()=>{
   if(loading)return;
   loading=true;etat();dire('Préparation de l’écoute hors ligne…');
   try{
     const rep=await demande('projection',param()),f=await rep.blob();
     const lien=document.createElement('a'),url=URL.createObjectURL(new Blob([f],{type:'text/html;charset=utf-8'}));
     lien.href=url;lien.download='ecoute.html';lien.click();
     setTimeout(()=>URL.revokeObjectURL(url),60000);
     dire('Page préparée · '+(f.size/1e6).toLocaleString('fr-FR',{maximumFractionDigits:1})+' Mo. Ouvre ecoute.html dans un navigateur. Garde ces deux versions et cette piste pour lire les avis.')
   }catch(e){dire(e.message)}
   finally{loading=false;etat()}
 };
 $('avis').onclick=()=>{$('fichiers').dataset.etape=String(seq);$('fichiers').click()};
 function montrer(lots){
   retour.replaceChildren();
   const ok=lots.filter(z=>!z.error),leg='Résultats · '+ok.length+' avis sur '+lots.length;
   const nom=mode=>mode==='a'?'Version 1':mode==='b'?'Version 2':'Indécis';
   if(ok.length){
     const h=texte('h3',leg);retour.append(h);
     const t=document.createElement('table'),head=t.createTHead().insertRow();
     for(const s of ['Critère','Version 1','Version 2','Indécis'])head.append(texte('th',s));
     const tb=t.createTBody();
     for(const [c,titre] of [['jeu','Jeu'],['naturel','Naturel'],['clarte','Clarté']]){
       const tr=tb.insertRow();tr.append(texte('th',titre));
       for(const v of ['a','b','indecis'])tr.append(texte('td',ok.filter(q=>q[c]===v).length))
     }
     retour.append(t,texte('p','Les lettres ci-dessous sont celles de chaque écoute. Les durées indiquent le temps de piste parcouru, sans compter les passages rejoués. Les fichiers ne permettent pas d’identifier les personnes.'))
   }
   for(const [i,q] of lots.entries()){
     if(q.error){retour.append(texte('p','Fichier '+(i+1)+' écarté · '+q.error));continue}
     const e=document.createElement('details');
     e.append(texte('summary','Avis '+(i+1)+' · '+['A','B'].map(k=>k+' = '+nom(q.ordre[k])+' ('+q.ecoute_s[k].toLocaleString('fr-FR')+' s)').join(' · ')));
     e.append(texte('p','Jeu · '+nom(q.jeu)+'     Naturel · '+nom(q.naturel)+'     Clarté · '+nom(q.clarte)));
     if(q.remarque){e.append(texte('blockquote',q.remarque));e.open=true}retour.append(e)
   }
   dire(leg+'. Les réponses identiques sont comptées une fois.')
 }
 $('fichiers').onchange=async e=>{
   const fichiers=Array.from(e.target.files);e.target.value='';
   if(!fichiers.length||loading||e.target.dataset.etape!==String(seq))return;
   loading=true;etat();dire('Lecture des avis sur cette machine…');retour.replaceChildren();
   try{
     if(fichiers.length>30||fichiers.some(q=>q.size>8192))throw Error('Choisis au plus 30 fichiers d’avis JSON de 8 Kio chacun.');
     const avis=await Promise.all(fichiers.map(async q=>{try{return JSON.parse((await q.text()).replace(/^\uFEFF/,''))}catch{return {}}}));
     const rep=await demande('depouiller',{...param(),avis});
     montrer((await rep.json()).avis)
   }catch(e){dire(e.message)}
   finally{loading=false;etat()}
 }
})();
