"""Décision limitée aux désaccords plausibles du reconnaisseur principal.

Le texte attendu ne sert qu'après la transcription indépendante. La comparaison
préserve tous les mots et n'applique pas de tolérance d'édition au second texte.
"""
from __future__ import annotations
import math
import re
import unicodedata
from difflib import SequenceMatcher

_NEG = frozenset(("ne","n","non","pas","jamais","plus","rien","personne",
                  "guère","ni","sans","aucun","aucune","nul","nulle","aucuns"))
_CHIFFRES = "zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize".split()
_CARDINAUX = {str(n):(s,) for n,s in enumerate(_CHIFFRES)}
_CARDINAUX.update({"20":("vingt",),"30":("trente",),"40":("quarante",),
                    "50":("cinquante",),"60":("soixante",),"100":("cent",),"1000":("mille",)})
_CARDINAUX.update({str(n*100):(_CHIFFRES[n],"cents") for n in range(2,10)})
_FAMILLE = {"taty":"tatie","tati":"tatie","mamie":"mamie","mamy":"mamie",
            "papy":"papi","allo":"allô"}
_UNITES = {"h":("heure","heures"),"kg":("kilo","kilos"),"km":("kilomètre","kilomètres"),
           "min":("minute","minutes"),"m":("mètre","mètres")}

def _mots(s):
    s=unicodedata.normalize("NFC",s.casefold())
    # Le découpage distingue « n'a » de « a », « de » de « d' » et « peux » de « peut ».
    return tuple(re.findall(r"[^\W\d_]+|\d+",s))

def _canonique(s):
    u=_mots(s)
    ret=[]
    for j,m in enumerate(u):
        if m in _CARDINAUX:
            ret.extend(_CARDINAUX[m])
        elif m in _UNITES and j and u[j-1] in _CARDINAUX:
            ret.append(_UNITES[m][int(int(u[j-1])>1)])
        else:
            ret.append(_FAMILLE.get(m,m))
    return tuple(ret)

def _appui(s):
    # Comparaison technique du CTC, sans valeur phonétique.
    return re.sub("[^a-z0-9]","",unicodedata.normalize("NFD",s.casefold().replace("œ","oe")))

def accord(s,lu):
    """Graphies proches autorisées pour les prénoms et les unités non ambiguës."""
    if not s or not lu or re.search(r"\d\s*[,.:/]\s*\d",lu):
        return ""
    u,v=_mots(s),_mots(lu)
    if u==v:
        return 'strict'
    a,b=_canonique(s),_canonique(lu)
    if len(a)!=len(b):
        return ""
    # Certaines graphies de prénoms fréquemment désaccentués par la dictée.
    noms={"léo":"leo","léa":"lea","inès":"ines","chloé":"chloe","émile":"emile"}
    for p,q in zip(a,b):
        if p!=q and not (p in noms and noms[p]==q):
            return ""
    return "graphie"

def _rejet_mots(texte,lu):
    """Ne pas annuler une insertion ou une omission signalée par le CTC."""
    p,q=_mots(texte),_mots(lu)
    if any(a==b for a,b in zip(p,p[1:])):
        return "répétition dans le texte"
    if tuple(m for m in p if m in _NEG) != tuple(m for m in q if m in _NEG):
        return "négation"
    nombres=set(x[0] for x in _CARDINAUX.values() if len(x)==1)-{"un"}
    if tuple(m for m in p if m in nombres)!=tuple(m for m in q if m in nombres):
        return "nombre modifié"
    if any(t.isdigit() for t in p+q):
        return "chiffre à vérifier"
    u,v=tuple(_appui(t) for t in p),tuple(_appui(t) for t in q)
    for a,b in ((u,v),(v,u)):
        if any(t==s and t in b and b.count(t)<a.count(t) for t,s in zip(a,a[1:])):
            return "mot répété"
        for j in range(len(a)):
            if "".join(a[:j]+a[j+1:])=="".join(b):
                return "mot supplémentaire ou absent"
    # Le CTC peut lier des mots. Un groupe supplémentaire ou manquant reste
    # suspect, même si la seconde reconnaissance reconstitue la phrase écrite.
    ncrits=0
    for code,i,j,k,l in SequenceMatcher(None,u,v,autojunk=False).get_opcodes():
        if code in ("insert","delete"):
            return "mot supplémentaire ou absent"
        if code=="equal":
            ncrits+=j-i
        elif code=="replace":
            x,y="".join(u[i:j]),"".join(v[k:l])
            if not i and j==1 and l-k>1:
                return "attaque à vérifier"
            if max(len(x),len(y))>max(13,.46*len(_appui(texte))):
                return "groupe non résolu"
            if (min(len(x),len(y))>=5 and
                 (len(x)>len(y)+3 or len(y)>len(x)+4)):
                return "groupe trop différent"
    # Au moins un mot d'appui et des lettres reconnaissables sur la phrase.
    if not ncrits or SequenceMatcher(None,_appui(texte),_appui(lu),autojunk=False).ratio()<.675:
        return "appuis insuffisants"
    return ""

def refus(q,etat):
    e=q.get("cer") if isinstance(q,dict) else None
    return dict(admissible=False,cer_choix=e if type(e) in (int,float) and math.isfinite(e) and e>=0 else 1.,
                nature="",raison="",entendu="",etat=etat)

def utile(q,vigilance):
    if not isinstance(q,dict) or not isinstance(vigilance,dict) or vigilance.get("niveau")!=0:
        return "ajout possible ou contrôle absent"
    t,r,c=q.get("text"),q.get("heard"),q.get("cer")
    if not all(type(s)==str and 0<len(s)<=420 for s in (t,r)):
        return "transcription absente"
    if type(c) not in (int,float) or not .075<=c<=.35:
        return "écart hors plage"
    if len(_mots(t))<3 or len(_appui(t))<10:
        return "phrase trop courte"
    if not isinstance(q.get("marks"),list) or not q["marks"]:
        return "calage absent"
    if type(q.get("d")) not in (int,float) or not .50<=q["d"]<=10.:
        return "durée hors plage"
    dernier=0.
    contenu=[]
    if len(q["marks"])>500:
        return "calage excessif"
    for couple in q["marks"]:
        if (not isinstance(couple,(list,tuple)) or len(couple)!=2 or
                not isinstance(couple[0],str) or len(couple[0])!=1 or
                type(couple[1]) not in (int,float) or not dernier<=couple[1]<=q["d"]+.01):
            return "calage incohérent"
        dernier=couple[1]
        contenu.append(couple[0])
    if _appui("".join(contenu))!=_appui(t):
        return "lettres non calées"
    if type(q.get("logp")) not in (int,float) or not -3.65<=q["logp"]<=.01:
        return "calage incertain"
    return _rejet_mots(t,r)

def departager(q,vigilance,lecture):
    """Une confirmation du lexique peut réduire le coût du CER, jamais l'effacer."""
    probleme=utile(q,vigilance)
    if probleme:
        return refus(q,probleme)
    if not isinstance(lecture,dict):
        return refus(q,"aucune contre-lecture")
    lu=lecture.get("entendu")
    score,vide=lecture.get("score"),lecture.get("vide")
    if (not isinstance(lu,str) or not 0<len(lu)<=500 or
        type(score) not in (int,float) or not -.92<=score<=.001 or
        type(vide) not in (int,float) or not 0<=vide<=.51):
        return refus(q,"lecture secondaire trop incertaine")
    nature=accord(q["text"],lu)
    if not nature:
        return refus(q,"désaccord des lectures")
    n=len(_appui(q["text"]))
    k=1. if nature=="strict" else 1.5
    indice=round(max(k/n,q["cer"]*.21),4)
    if indice>=q["cer"]-.005:
        return refus(q,"gain insuffisant")
    return dict(admissible=True,cer_choix=indice,nature="contrelecture",etat=nature,entendu=lu,
                raison="Le second passage retrouve tous les mots"+(" avec une autre graphie" if nature=="graphie" else "")+".")
