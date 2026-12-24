# SPDX-License-Identifier: Apache-2.0
"""Durée d'articulation d'une réplique française. Inférence sans dépendance.

Le modèle décrit la répartition de durées de tours de parole dans SUMM-RE.
Il ne produit ni voix, ni étirement temporel, ni pause. Quantiles en secondes.
"""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
from collections import Counter
import json,re,math,unicodedata
D=Path(__file__).resolve().parent

# Lexique fixe de mots-outils et d'interjections. Les mots du corpus et les noms
# des participants ne sont pas stockés dans les coefficients.
COMMON=tuple(dict.fromkeys("""
à a ai assez aussi alors avec après avant ah au aux bah ben bien bon ça car ce ces cette chez comme comment contre
dans de des donc du d déjà dire dit doit elle elles en et est être euh eux enfin fait faire faut fin fois genre
hein ici il ils j je juste là la le les leur lui l mais même moi mes mon ne ni non nos nous notre on ou où
oui ouais ok par parce pas peut peut-être plus pour pourquoi quand que quel quelle qui quoi qu
rien sans sa sais se ses si son sont sur s tout tous toutes temps très toi tu ta te tes ton t trop un une
va vais vas veut voilà voir vos votre vous vraiment y
c'est c'était c'est-à-dire j'ai j'en j'aime j'sais qu'on qu'il qu'elle qu'ils qu'est-ce
d'accord du-coup est-ce c bonjour salut là-bas faut ça aujourd'hui maintenant
""".split()))
ALPHA=r"[a-zàâäéèêëîïôöùûüçÿœæñ]"
WORD=re.compile(ALPHA+r"+(?:['-]"+ALPHA+r"+)*")
VOWELS=set("aeiouyàâäéèêëîïôöùûüÿœæ")
PROCLITIC=r"\b(qu|puisqu|presqu|jusqu|lorsqu|[cdjlmnst])\s+"
def mots(texte):
    s=unicodedata.normalize('NFC',texte.casefold()).replace("’","'").replace('‐','-').replace('‑','-')
    s=re.sub(r"'\s+","'",s)
    # Les transcriptions orales distinguent parfois « qu on » et « qu'on ».
    s=re.sub(PROCLITIC+r"(?=[aeiouyàâäéèêëîïôöùûüÿœæh])",r"\1'",s)
    s=re.sub(r"\bdu\s+coup\b","du-coup",s)
    s=re.sub(r"\b(est|qu'est|qu est)\s+ce\b",lambda q:q.group(1).replace(' ',"'")+'-ce',s)
    return WORD.findall(s)
@lru_cache(maxsize=12000)
def morph(token):
    # Indices de complexité de prononciation. Aucun dictionnaire phonétique.
    w=token.replace("'","").replace('-','')
    v=w.replace('œ','oe')
    v=re.sub(r'qu|gu(?=[eiéè])','k',v)
    if len(v)>3:v=re.sub(r'es?$','',v)
    nv=sum(c in VOWELS for c in v)
    nuclei=max(1,len(re.findall('[aàâäeéèêiîoôöuùûy]+|[ïëüÿ]',v)))
    nasal=len(re.findall(r'(?:[aeiou]|ai|ei|oi|ou)[nm](?![aeiouynméèê])',v))
    fric=len(re.findall(r'ph|ch|[szfjvxç]',v))
    silent=int(len(w)>2 and w[-1] in 'stxdepzg')
    schwa=int(len(w)>2 and w.endswith(('e','es')))
    gem=len(re.findall(r'(.)\1',v))
    clusters=len(re.findall(r'[bcdfghjklmnpqrstvwxzç]{2,}',v))
    return (len(w),nv,len(v)-nv,nuclei,nasal,fric,silent,schwa,gem,clusters,
            int(len(w)<=2),int(nuclei>1),int(w.endswith('ment')),int(nuclei>2),int("'" in token))
MORPH=('lettres','voyelles','consonnes','groupes','nasales','fricatives','fin_muette','schwa','doubles','suite_consonnes',
       'tres_court','long','suffixe','tres_long','elide')
BASIC=('biais','mots','racine_mots','repete','tres_bref','filler_fin','filler_debut','filler_int','premier_long','dernier_long',
       'premier_lettres','dernier_lettres','fin_fermee','debut_voyelle','finale_fonction','finale_accent')
NAMES=BASIC+MORPH+tuple('mot_'+k for k in COMMON)
FILL={'euh','hein','bah','ben','hum','ah','heu'}
def features(tokens):
    if not tokens:raise ValueError('Au moins un mot prononçable est requis.')
    cols=[morph(w) for w in tokens];n=len(cols)
    seq=Counter(tokens)
    v=[1.,n,math.sqrt(n),sum(a==b for a,b in zip(tokens,tokens[1:])),int(n<=3),int(tokens[-1] in FILL),
       int(tokens[0] in FILL),sum(k in FILL for k in tokens[1:-1]),cols[0][3],cols[-1][3],
       cols[0][0],cols[-1][0],int(tokens[-1][-1] not in VOWELS),int(tokens[0][0] in VOWELS),
       int(tokens[-1] in COMMON),int(tokens[-1].endswith(('é','ée','er','ir','oir','on','an')))]
    v.extend(sum(col) for col in zip(*cols))
    v.extend(seq[w] for w in COMMON)
    return v

def groupe(n):
    return '2-3' if n<=3 else '4-6' if n<=6 else '7-11' if n<=11 else '12+'
def point(tokens,modele):
    x=features(tokens)
    if len(x)!=len(modele['poids']):raise RuntimeError('Nombre de descripteurs incohérent.')
    return max(.15,sum(a*b for a,b in zip(x,modele['poids'])))
@lru_cache(maxsize=1)
def charger():
    model=json.loads((D/'poids_debit.json').read_text('utf8'))
    if tuple(model['variables'])!=NAMES:raise RuntimeError('Version du modèle incompatible.')
    return model

def estimer(texte,duree_s=None,pauses_s=0.):
    """Renvoie une estimation descriptive de durée parlée et un intervalle à 80 %.

    duree_s comprend la parole et les pauses internes, sans blancs de début/fin.
    pauses_s = durée cumulée des pauses internes d'au moins 150 ms.
    ratio_duree = temps de parole observé / médiane de référence.
    Une valeur supérieure à un correspond à une interprétation plus lente.
    """
    if not isinstance(texte,str):raise TypeError('Une réplique textuelle est requise.')
    if not math.isfinite(pauses_s) or pauses_s<0:raise ValueError('Durée des pauses invalide.')
    if duree_s is not None and (not math.isfinite(duree_s) or duree_s<=pauses_s):raise ValueError('Durée parlée positive requise.')
    if len(texte)>2500:raise ValueError('Découper le texte en répliques courtes.')
    tokens=mots(texte)
    n=len(tokens);alerts=[]
    if n<2 or n>28:alerts.append('nombre de mots hors apprentissage')
    if re.search(r"\d|[+/&%€$]|\b[A-ZÀÂÉÈÊÔÎÙ]{2,}\b",texte):alerts.append('écrire les chiffres et les sigles comme ils sont prononcés')
    if not n:return dict(mots=0,mediane_s=None,bas_s=None,haut_s=None,ratio_duree=None,alerte=None,limites=alerts)
    model=charger();ref=point(tokens,model)
    lo,med,hi=model['intervalles'][groupe(n)]
    a,b,c=ref*lo,ref*med,ref*hi
    ratio=None;alert=None
    if duree_s is not None:
        speech=duree_s-pauses_s
        ratio=speech/b
        if not alerts:
            if speech<a:alert='débit rapide'
            elif speech>c:alert='débit lent'
    return dict(mots=n,mediane_s=round(b,4),bas_s=round(a,4),haut_s=round(c,4),
                ratio_duree=None if ratio is None else round(ratio,4),alerte=alert,limites=alerts)
