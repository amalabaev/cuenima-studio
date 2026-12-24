'use strict';
/* L'auteur choisit une lecture et décide séparément de lancer la synthèse. */
window.repliqueCuenima=function({etat,propositions,preparer,jouer}){
 const el=(tag,cls='',texte='')=>{
   const n=document.createElement(tag);if(cls)n.className='pr-'+cls;
   if(texte)n.textContent=texte;
   return n
 };
 const de=n=>(/^[aeiouyàâäéèêëîïôöùûüœæ]/i.test(n.trim())?'d’':'de ')+n;
 const bouton=(cls,texte,action)=>{
   const n=el('button',cls,texte);n.type='button';n.addEventListener('click',action);return n
 };
 const noeud=el('details','partenaire'),titre=el('summary'),corps=el('div','corps');
 noeud.append(titre,corps);noeud.hidden=true;
 let jeton=0,instant=null,detruit=false,jeu=null;
 function valide(k){return !detruit&&jeton===k&&noeud.open}
 function remplir(d,k){
   const replique=el('p','texte','« '+d.texte+' »');
   const retour=el('div','resultat');
   retour.setAttribute('role','status');
   const ecouter=bouton('ecouter','▷ Écouter '+d.nom,async()=>{
     try{await jouer(d.precedente)}
     catch(e){if(valide(k))retour.textContent=e.message}
   });
   const haut=el('div','haut');haut.append(replique,ecouter);
   const ton=d.lectures[d.entendu]?.titre;
   const borne=d.zone?'À partir de « '+d.zone+' », ':'';
   let repere=d.zone?'Le studio écoute la fin à partir de « '+d.zone+' ». ':'';
   if(d.raison==='court')repere=borne+'la fin est trop courte pour proposer un ton.';
   else if(d.raison==='position')repere='Le changement de ton n’est pas situé sur un mot précis. Écoute la fin de la phrase.';
   else if(d.raison==='ecart'&&ton&&d.ecrit)
      repere=borne+(borne?'la':'La')+' prise évoque « '+ton.toLowerCase()+' ». La consigne était « '+d.ecrit.toLowerCase()+' ». Choisis à l’oreille.';
   else repere+=d.code==='?'?'Choisis à l’oreille. Aucune direction ne se dégage clairement.':'Voici une piste à vérifier à l’oreille. Tu peux choisir une autre lecture.';
   const note=el('p',d.raison==='ecart'?'ecart':'precision',repere);
   const lecture=el('select','lecture');
   if(d.code==='?')lecture.add(new Option('Choisir à l’oreille…',''));
   for(const [cle,v] of Object.entries(d.lectures))lecture.add(new Option(v.titre,cle));
   lecture.value=d.code==='?'?'':d.code;
   const label=el('label','label','Dans la voix '+de(d.nom));label.append(lecture);
   const groupe=el('div','options'),delais=el('label','delai'),delai=el('input');
   delai.type='checkbox';
   delais.append(delai,' Essayer aussi le délai proposé dans le montage');
   const aide=el('p','precision','Un choix règle le départ, l’intensité et le phrasé de la réponse. Écoute le montage avant de lancer la nouvelle interprétation.');
   function montrer(){
     if(!valide(k))return;
     const v=d.lectures[lecture.value];
     groupe.replaceChildren();retour.textContent='';jeu=null;
     groupe.hidden=delais.hidden=aide.hidden=!v;
     if(!v)return;
     for(const opt of v.choix){
       const b=bouton('choix','',()=>{
         if(!valide(k))return;
         const oui=delai.checked;
         const suite=preparer(opt,oui);
         if(!valide(k))return;
         for(const c of groupe.children)c.setAttribute('aria-pressed',String(c===b));
         jeu=b;
         retour.textContent='Réglages prêts. '+suite+' La voix actuelle reste en place jusqu’à la création de la copie.'
       });
       b.setAttribute('aria-pressed','false');
       b.append(el('strong','titre',opt.titre),el('span','indication',opt.jeu+' · '+opt.expression.dose+' %'),
                el('span','depart','Départ suggéré à +'+opt.delai+' ms'));
       groupe.append(b)
     }
   }
   delai.onchange=()=>{if(jeu){jeu.setAttribute('aria-pressed','false');jeu=null;retour.textContent='Choisis une direction pour essayer ce réglage.'}};
   lecture.onchange=montrer;
   corps.replaceChildren(haut,note,label,delais,groupe,aide,retour);montrer()
 }
 async function lire(){
   const k=++jeton;
   jeu=null;corps.replaceChildren();
   if(!valide(k)||!instant)return;
   if(instant.raison){corps.append(el('p','precision',instant.raison));return}
   const texte=el('p','precision','Écoute de la prise du partenaire…');
   texte.setAttribute('role','status');corps.append(texte);
   try{
     await Promise.resolve();
     if(!valide(k))return;
     const d=await propositions();
     if(valide(k)&&instant.i===d.i)remplir(d,k)
   }catch(e){
     if(valide(k))corps.replaceChildren(el('p','precision',e.message||'La prise est indisponible.'),bouton('ecouter','Réessayer',lire))
   }
 }
 function maj(){
   if(detruit)return;
   const avant=instant;instant=etat();
   noeud.hidden=!instant;
   if(!instant){noeud.open=false;jeton++;jeu=null;corps.replaceChildren();return}
   titre.textContent='Réagir à la voix '+de(instant.nom);
   if(!avant||avant.cle!==instant.cle)lire()
 }
 function retouche(){
   if(jeu){jeu.setAttribute('aria-pressed','false');jeu=null;
     const info=noeud.querySelector('.pr-resultat');if(info)info.textContent='Réglages personnalisés.'}
 }
 noeud.ontoggle=lire;
 return {noeud,maj,retouche,detruire(){jeton++;detruit=true;noeud.ontoggle=null;noeud.remove()}}
};
