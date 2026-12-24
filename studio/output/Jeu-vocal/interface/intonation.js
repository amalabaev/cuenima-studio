'use strict';
/* Les mots, les mesures et le lecteur partagent l'origine de la réplique audible. */
window.courbeCuenima=function courbeCuenima({charger,lire}){
 const el=(nom,classe,texte)=>{
   const n=document.createElement(nom);
   if(classe)n.className='pi-'+classe;
   if(texte!=null)n.textContent=texte;
   return n
 };
 const span=(classe,texte)=>el('span',classe,texte);
 const bouton=(classe,texte,action)=>{
   const b=el('button',classe,texte);b.type='button';b.addEventListener('click',action);return b
 };
 const noeud=el('details'),titre=el('summary','titre','Voir l’intonation'),corps=el('div','corps');
 noeud.className='ps-intonation';noeud.append(titre,corps);
 const temps=t=>t.toFixed(2).replace('.',',')+' s',valide=Number.isFinite;
 const lib=x=>typeof x==='string'?x.trim():'';
 const tab=x=>Array.isArray(x)?x:[];
 const mediane=a=>{
   const b=a.slice().sort((x,y)=>x-y),m=b.length>>1;
   return b.length%2?b[m]:(b[m-1]+b[m])/2
 };
 let serie=0,lecture=0,termine=false,horloge=null,placer=null;
 const actuel=id=>!termine&&noeud.open&&id===serie;

 // Ne pas relier deux fragments de hauteur séparés par une absence de mesure.
 // Pour les flèches, comparer les médianes de trois parties du mot, sans combler les lacunes.
 function contour(mot,points){
   const debut=mot.a,longueur=mot.b-debut;
   const tiers=[[],[],[]];let dernier=null;
   for(const p of points){
     if(p.t<debut||p.t>=mot.b||p.h===null)continue;
     if(dernier!==null&&p.t-dernier>.105)return null;
     dernier=p.t;
     tiers[Math.min(2,Math.floor((p.t-debut)*3/longueur))].push(p.h)
   }
   if(longueur<.09||tiers.some(t=>t.length<3))return null;
   const [a,m,b]=tiers.map(mediane),d=b-a;
   if(m-Math.max(a,b)>=1.25)return ['↗↘','la voix monte puis redescend'];
   if(Math.min(a,b)-m>=1.25)return ['↘↗','la voix descend puis remonte'];
   if(Math.abs(d)<1)return ['→','hauteur proche au début et à la fin'];
   const ecart=Math.abs(d).toFixed(1).replace('.',',');
   return [d>0?'↗':'↘',(d>0?'la voix monte':'la voix descend')+' d’environ '+ecart+
     (Math.abs(d)>=2?' demi-tons':' demi-ton')]
 }
 function preparer(d){
   if(!d||!valide(d.duree)||d.duree<=0||!valide(d.pas)||d.pas<=0||!valide(d.offset))throw Error();
   const duree=d.duree,limite=x=>Math.max(0,Math.min(x,duree));
   const hauteur=tab(d.hauteur),niveau=tab(d.niveau),points=[];
   let maximum=0,serieVoisee=0,stable=false,volumes=0;
   for(let j=0;j<Math.max(hauteur.length,niveau.length);j++){
     const t=d.offset+j*d.pas;
     if(t<0||t>duree)continue;
     const h=valide(hauteur[j])?hauteur[j]:null;
     const v=valide(niveau[j])?Math.min(0,Math.max(-35,niveau[j])):null;
     if(h!==null){
       maximum=Math.max(maximum,Math.abs(h));
       if(++serieVoisee>=3)stable=true
     }else serieVoisee=0;
     if(v!==null)volumes++;
     points.push({t,h,v})
   }
   const mots=tab(d.mots).filter(m=>Array.isArray(m)&&lib(m[0])&&valide(m[1])&&valide(m[2]))
     .map(([mot,a,b])=>({mot:lib(mot),a:limite(a),b:limite(b)})).filter(m=>m.b>m.a).sort((a,b)=>a.a-b.a);
   const reperes=tab(d.reperes).filter(r=>r&&['appui','bascule'].includes(r.type)&&valide(r.t)&&r.t>=0&&r.t<=duree);
   for(const [i,m]of mots.entries()){
     m.trait=contour(m,points);
     const suivant=mots[i+1];
     if(!suivant||suivant.a-m.b<.16)continue;
     // Seul un niveau bas et continu entre deux mots justifie le repère de creux.
     let bas=0,max=0;
     for(const p of points)if(p.t>=m.b&&p.t<suivant.a){
       bas=p.v!==null&&p.v<=-26?bas+1:0;max=Math.max(max,bas)
     }
     if(max*d.pas>=.16)m.creux=Math.round(1000*Math.min(max*d.pas,suivant.a-m.b))
   }
   return {duree,limite,mots,reperes,points,echelle:Math.max(3,3*Math.ceil(maximum/3)),
     voix:stable,volume:volumes>0}
 }

 function dessiner(d,id){
   const {duree,limite,mots,reperes,points,echelle,voix,volume}=preparer(d);
   const pct=t=>100*limite(t)/duree+'%';
   const zone=el('div','vue'),entete=el('div','entete'),legende=el('div','legende');
   const nom=[Number.isInteger(d.i)?'Réplique '+d.i:'',lib(d.nom)].filter(Boolean).join(' · ');
   if(nom)entete.append(el('strong','nom',nom));
   if(voix){
     legende.append(span('melodie','Hauteur en demi-tons'));
     legende.append(span('centre',valide(d.hz)&&d.hz>0?'Médiane '+Math.round(d.hz)+' Hz':'Médiane à 0'))
   }
   if(volume)legende.append(span('niveau','Niveau sonore'));
   entete.append(legende);zone.append(entete);
   const erreur=el('div','erreur');erreur.setAttribute('role','status');
   const info=el('div','info'),indices=el('div','indices'),phrase=el('div','phrase');
   const aide=mots.length?'Écoute un mot avec un peu de contexte.':'Les mots ne sont pas calés sur cette prise.';
   info.textContent=aide;
   const choix=span('choix'),curseur=span('lecture');
   choix.hidden=curseur.hidden=true;
   let selection=null,survol=null,courant=null;
   const motA=t=>mots.find(m=>t>=m.a&&t<m.b)||null;
   function detail(m){
     const s=['« '+m.mot+' »',temps(m.a)+' – '+temps(m.b)];
     if(m.trait)s.push(m.trait[1]);
     else if(voix)s.push('trop peu de mesures pour indiquer le mouvement');
     if(m.creux)s.push('niveau bas pendant '+m.creux+' ms avant le mot suivant');
     return s.join(' · ')
   }
   function montrer(){
     const m=survol||selection;
     info.textContent=m?detail(m):aide;
     choix.hidden=!m;
     if(m){choix.style.left=pct(m.a);choix.style.width=pct(m.b-m.a)}
     for(const w of mots)w.bouton.classList.toggle('pi-vise',m===w)
   }
   function choisir(m){
     if(!actuel(id))return;
     selection=m;survol=null;montrer()
   }
   async function jouer(a,b,m=null){
     if(!actuel(id))return;
     const ticket=++lecture;
     choisir(m);erreur.textContent='';
     try{await lire(limite(a),limite(b))}
     catch(e){
       if(actuel(id)&&lecture===ticket&&e?.name!=='AbortError')
         erreur.textContent='Lecture interrompue. Relance le passage.'
     }
   }
   function ecouter(m){
     if(!m)return jouer(0,duree);
     return jouer(m.a-.25,m.b+Math.min(.55,Math.max(.25,(m.creux||0)/1000+.12)),m)
   }
   function navigation(e,m){
     if(!mots.length||e.altKey||e.ctrlKey||e.metaKey)return;
     let j=mots.indexOf(m);
     if(e.key==='ArrowRight')j++;
     else if(e.key==='ArrowLeft')j=m?j-1:mots.length-1;
     else if(e.key==='Home')j=0;
     else if(e.key==='End')j=mots.length-1;
     else return;
     e.preventDefault();mots[Math.max(0,Math.min(j,mots.length-1))].bouton.focus()
   }

   if(voix||volume){
     const grille=el('div','grille'),axe=el('div','axe'),graduations=el('div','temps');
     grille.classList.toggle('pi-sans-hauteur',!voix);
     axe.setAttribute('aria-hidden','true');
     for(const marque of (voix?['+'+echelle,'0','−'+echelle]:['0 dB','−35']))axe.append(span('',marque));
     const zoneTemps=e=>{
       const box=trace.getBoundingClientRect();
       return box.width>0?limite((e.clientX-box.left)*duree/box.width):0
     };
     const proche=t=>motA(t)||mots.reduce((m,w)=>{
       const dist=x=>Math.min(Math.abs(t-x.a),Math.abs(t-x.b));
       return !m||dist(w)<dist(m)?w:m
     },null);
     const trace=bouton('trace',null,e=>ecouter(e.detail?proche(zoneTemps(e)):null));
     trace.setAttribute('aria-label',mots.length?'Écouter la réplique. Utilise les flèches pour rejoindre un mot.':'Écouter la réplique');
     trace.addEventListener('keydown',e=>navigation(e,selection));
     trace.addEventListener('pointermove',e=>{
       if(e.pointerType==='touch'||!mots.length)return;
       const w=proche(zoneTemps(e));
       if(w!==survol){survol=w;montrer()}
     });
     trace.addEventListener('pointerleave',()=>{survol=null;montrer()});
     const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
     svg.setAttribute('viewBox','0 0 1000 144');svg.setAttribute('preserveAspectRatio','none');
     svg.setAttribute('aria-hidden','true');
     function chemin(classe,donnees){
       if(!donnees)return;
       const ligne=document.createElementNS(svg.namespaceURI,'path');
       ligne.setAttribute('d',donnees);ligne.setAttribute('class','pi-'+classe);
       ligne.setAttribute('vector-effect','non-scaling-stroke');svg.append(ligne)
     }
     const x=t=>(1000*t/duree).toFixed(2);
     let traits='',ombre='',front='',melodie='',relier=false;
     for(const m of mots)traits+='M'+x(m.a)+' 0V144';
     chemin('departs',traits);
     if(voix)chemin('mediane','M0 55H1000');
     const finir=()=>{
       if(ombre)chemin('volume',ombre+'L'+front+' 140Z');
       ombre=''
     };
     for(const p of points){
       const u=x(p.t);
       if(p.v===null)finir();
       else{
         if(!ombre)ombre='M'+u+' 140';
         ombre+='L'+u+' '+(140-(35+p.v)*(voix?28:126)/35).toFixed(2);
         front=u
       }
       if(p.h!==null)melodie+=(relier?'L':'M')+u+' '+(55-45*p.h/echelle).toFixed(2);
       relier=p.h!==null
     }
     finir();
     if(voix)chemin('hauteur',melodie);
     trace.append(choix,svg);
     for(const r of reperes){
       const rep=span('jalon');rep.classList.add('pi-'+r.type);
       rep.style.left=pct(r.t);rep.setAttribute('aria-hidden','true');trace.append(rep)
     }
     trace.append(curseur);
     graduations.append(span('','0 s'),span('',temps(duree/2)),span('',temps(duree)));
     grille.append(axe,trace,graduations);zone.append(grille)
   }
   if(!voix)zone.append(el('p','precision',volume?
     'Pas assez de hauteur stable. Le tracé montre seulement le niveau sonore.':
     'Aucune mesure stable sur cette prise. Tu peux tout de même l’écouter.'));
   if(mots.length){
     phrase.setAttribute('role','group');phrase.setAttribute('aria-label','Écouter chaque mot en contexte');
     for(const m of mots){
       const b=bouton('mot',m.mot,()=>ecouter(m));m.bouton=b;
       b.setAttribute('aria-label','Écouter '+detail(m));b.title=detail(m);
       if(m.trait){const fleche=span('fleche',m.trait[0]);fleche.setAttribute('aria-hidden','true');b.append(fleche)}
       if(m.creux){const creux=span('creux','· · ·');creux.setAttribute('aria-hidden','true');b.append(creux)}
       b.addEventListener('focus',()=>choisir(m));
       b.addEventListener('pointerenter',e=>{if(e.pointerType!=='touch'){survol=m;montrer()}});
       b.addEventListener('pointerleave',()=>{survol=null;montrer()});
       b.addEventListener('keydown',e=>navigation(e,m));
       phrase.append(b)
     }
     zone.append(phrase,info)
   }else{
     if(lib(d.texte))zone.append(el('p','texte',lib(d.texte)));
     zone.append(info)
   }
   for(const r of reperes){
     const nom=r.type==='appui'?'Appui':'Bascule visée';
     const mot=lib(r.mot),texte=nom+(mot?' sur « '+mot+' »':'')+' · '+temps(r.t);
     const b=bouton('indice',texte,()=>{
       const m=motA(r.t);
       jouer(Math.min(r.t-.35,m?m.a-.2:r.t),Math.max(r.t+.45,m?m.b+.2:r.t),m)
     });
     b.classList.add('pi-'+r.type);b.setAttribute('aria-label','Écouter le passage. '+texte);indices.append(b)
   }
   indices.append(bouton('entier','Écouter la réplique',()=>ecouter(null)));
   zone.append(indices,erreur);corps.replaceChildren(zone);
   placer=t=>{
     const visible=valide(t)&&t>=0&&t<=duree;
     curseur.hidden=!visible;
     if(visible)curseur.style.left=pct(t);
     const m=visible?motA(t):null;
     if(courant!==m){
       courant?.bouton.classList.remove('pi-entendu');courant=m;
       courant?.bouton.classList.add('pi-entendu')
     }
   };
   placer(horloge)
 }

 function position(t){
   if(termine)return;
   horloge=valide(t)?t:null;placer?.(horloge)
 }
 async function actualiser(){
   if(termine)return;
   const id=++serie;
   placer=null;lecture++;corps.replaceChildren();
   if(!noeud.open)return;
   const statut=el('div','statut','Préparation de la courbe…');
   statut.setAttribute('role','status');corps.append(statut);
   try{
     const d=await charger();
     if(actuel(id))dessiner(d,id)
   }catch(e){
     if(!actuel(id))return;
     statut.textContent='La courbe n’est pas disponible pour cette prise.';
     corps.replaceChildren(statut,bouton('reessayer','Réessayer',actualiser))
   }
 }
 function vider(){horloge=null;return actualiser()}
 function detruire(){
   if(termine)return;
   termine=true;serie++;lecture++;placer=null;horloge=null;
   noeud.removeEventListener('toggle',actualiser);corps.replaceChildren();noeud.remove()
 }
 noeud.addEventListener('toggle',actualiser);
 return {noeud,vider,position,detruire}
};
