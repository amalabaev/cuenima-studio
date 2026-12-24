"""Repères acoustiques pour les prises rapides. Les pistes ne sont jamais modifiées."""
from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import math
from pathlib import Path

__all__=("appliquer","reperer","disponible")
FICHIER=Path(__file__).with_name("appuis.npz")
SHA="c7976883fb3a77b7ec14e5ccea70bd5e205343d48c2e69ee613d838beb548d43"


@lru_cache(maxsize=1)
def _charger():
    import numpy as np
    if FICHIER.stat().st_size>3*1024**2:
        raise ValueError("Fichier d’appuis invalide.")
    brut=FICHIER.read_bytes()
    if sha256(brut).hexdigest()!=SHA:
        raise ValueError("Le modèle d’appuis ne correspond pas à cette version.")
    with np.load(BytesIO(brut),allow_pickle=False) as z:
        durees=z["duree"]
        blocs=[{k[2:]:z[k] for k in z.files if k.startswith(prefix)}
               for prefix in ("a_","b_") if prefix+"d" in z.files]
    if not blocs:
        raise ValueError("Poids d’appuis absents.")
    return blocs,durees


def disponible():
    try:
        _charger()
        return True
    except (OSError,ValueError,KeyError,ImportError):
        return False


def _mots(marques,a,b):
    groupes=[]
    courant=[]
    for c,t in [*marques,("|",b)]:
        if c!="|":
            courant.append((c,t))
        elif courant:
            groupes.append(("".join(c for c,_ in courant),courant[0][1],courant[-1][1]))
            courant=[]
    mots=[]
    for j,(mot,t,u) in enumerate(groupes):
        v=max(a,t-.050,(t+groupes[j-1][2])*.5) if j else a
        w=min(b,u+.070,(u+groupes[j+1][1])*.5) if j+1<len(groupes) else b
        if w<=v:
            raise ValueError("Bords de mot indiscernables.")
        mots.append([mot,round(v,6),round(w,6)])
    return mots


def reperer(son,sr,texte,*,debut=0.,fin=None,pauses=()):
    """Retourne des repères en secondes locales à partir du son mono et du texte.

    Le résultat indique des positions probables. Il ne vérifie jamais les mots.
    Le niveau des pics n’est pas une probabilité de bonne synchronisation.
    """
    import numpy as np
    from ._spectre import mesurer
    from ._texte import analyser
    from ._alignement import axe,energie,viser,completer
    from ._reseau import estimer
    from ..calage import ajuster
    if not isinstance(texte,str) or not 1<=len(texte)<=320:
        raise ValueError("Réplique trop longue ou illisible.")
    features=mesurer(son,sr)
    a=float(debut)
    b=float(fin) if fin is not None else len(son)/sr
    if not (0.<=a<b<=len(son)/sr+.00001):
        raise ValueError("Bords de voix hors prise.")
    if not isinstance(pauses,(tuple,list)) or len(pauses)>170:
        raise ValueError("Liste de silences invalide.")
    silences=[]
    dernier=a
    for u,v in pauses:
        u,v=float(u),float(v)
        if not (dernier-.00001<=u<v<=b+.00001):
            raise ValueError("Silences hors prise ou superposés.")
        silences.append((u,v))
        dernier=v
    lettres,sons=analyser(texte)
    t,valides=axe(len(features),0.,a,b,silences)
    if not sons or len(sons)>240 or len(sons)*1.65>int(valides.sum()):
        raise ValueError("Trop peu de son pour le texte.")
    modeles,duree=_charger()
    prediction=np.mean([estimer(features,m) for m in modeles],axis=0)
    p=energie(prediction[valides])
    controle={}
    cibles,points=viser(lettres,sons,t[valides],p,duree,
                         signal=(features,valides),controle=controle)
    if not np.isfinite(points).all():
        raise ValueError("Aucun ancrage stable.")
    marq=completer(lettres,sons,cibles,t[valides])
    mots=_mots(marq,a,b)
    resultat=ajuster(dict(start=a,end=b,marks=marq,words=mots,pauses=silences),son,sr)
    # Une interjection assure moins d’appuis observables qu’une phrase.
    seuil=.15 if len(mots)<=2 else .23
    prudent=(controle.get("decalage_ms",0)>50 or
             len(sons)>2 and (float(np.mean(points))<seuil or float(np.mean(points<.08))>.44))
    return dict(marks=marq,words=resultat["words"],source_calage="appuis_cpu",
                appuis=dict(version=2,nb=len(sons),a_verifier=bool(prudent),**controle))


def _appliquer(ligne,e,sr):
    from ..esquisse.parole import graphie
    origine=float(ligne["dry_start"])
    if (ligne["p"]!=e["speaker"] or abs(float(e["start"])-origine)>.00001
        or not math.isfinite(origine)):
        raise ValueError("La voix a changé d’emplacement.")
    # Les nombres, les heures et les abréviations suivent leur forme orale.
    texte=graphie(ligne["text"])
    # L’horloge du mix est à la microseconde. La soustraction en flottant
    # seule peut faire franchir une borne de trame à une même prise déplacée.
    def local(t):
        return round(t-origine,6)
    z=reperer(e["audio"],sr,texte,debut=max(0.,local(ligne["start"])),
              fin=local(ligne["end"]),
              pauses=[(local(a),local(b)) for a,b in ligne.get("pauses",())])
    def marque(t):
        return round(max(ligne["start"],min(ligne["end"],t+origine)),6)
    z["marks"]=[[w,marque(t)] for w,t in z["marks"]]
    z["words"]=[[w,marque(a),marque(b)] for w,a,b in z["words"]]
    if ligne.get("repere_jeu",{}).get("source")=="repli" and ligne.get("expression"):
        from ..expression import repere_jeu
        rep=repere_jeu(dict(ligne,**z))
        if rep and rep["source"]=="mot":
            z["repere_jeu"]=rep
    ligne.update(z)
    return z["appuis"]["a_verifier"]


def appliquer(tl,events,prises):
    """Ajouter les appuis à la chronologie déjà montée, juste avant l’export.

    Les WAV déposés, les prises conservées et les repères manuels sont ignorés.
    En cas d’indisponibilité, le solveur Blender garde son interpolation habituelle.
    """
    resultat={"alignees":[],"repli":[],"a_verifier":[],"ignorees":[]}
    lignes=tl["lines"]
    if len(lignes)!=len(events) or len(events)!=len(prises):
        raise ValueError("Désaccord entre les prises et les événements.")
    for ligne,e,p in zip(lignes,events,prises):
        i=ligne["i"]
        if (p.get("importe") or p.get("gardee") or ligne.get("marks") or ligne.get("words")
            or p.get("voix") not in ("estelle","paul","caro_davy","anna","marius")
            or p.get("i")!=i or p.get("p")!=ligne["p"] or p.get("text")!=ligne["text"]
            or p.get("file")!=ligne.get("prise")):
            resultat["ignorees"].append(i)
            continue
        try:
            doute=_appliquer(ligne,e,tl["sr"])
        except (OSError,ValueError,ArithmeticError,KeyError,IndexError,TypeError,RuntimeError,ImportError,MemoryError):
            resultat["repli"].append(i)
        else:
            resultat["alignees"].append(i)
            if doute:
                resultat["a_verifier"].append(i)
    return resultat
