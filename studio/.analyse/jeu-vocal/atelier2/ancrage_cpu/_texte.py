"""Positions et types des lettres qui déclenchent une pose du dictionnaire Blender."""
from __future__ import annotations

from typing import NamedTuple
import re
import unicodedata

CODES="aeiuonlsjfvrtdkNmpb"


class Son(NamedTuple):
    position: int
    code: str
    avant: int
    apres: int
    debut: bool
    fin: bool
    pause: float


def _code(pose, lettre):
    if pose=="b":
        return lettre if lettre in "pmb" else "b"
    if pose=="d":
        if lettre=="n":
            return "N"
        if lettre in "cqkg":
            return "k"
        return "t" if lettre=="t" else "d"
    if pose=="f":
        return "v" if lettre=="v" else "f"
    return pose


def analyser(texte):
    from calage_blender.francais import transcribe
    if not isinstance(texte,str) or not 1<=len(texte)<=320:
        raise ValueError("Longueur de réplique inattendue.")
    t=unicodedata.normalize("NFC",texte.lower().replace("’","'").replace("‑","-"))
    x="".join(c if c.isalpha() or c in "-'" else "|" for c in t)
    lettres="|".join(m for m in re.split(r"\|+",x) if any(c.isalpha() for c in m))
    groupes=list(re.finditer(r"[^|'-]+",lettres))
    segments=[m for m in re.finditer(r"[^|'-]+",x)]
    sons=[]
    for j,mot in enumerate(groupes):
        w=mot.group()
        suivant=groupes[j+1].group() if j+1<len(groupes) else ""
        seq=transcribe(w,suivant)
        entre=t[segments[j-1].end():segments[j].start()] if j else ""
        poids=(1. if "…" in entre or "..." in entre else .76 if any(c in ".!?:;" for c in entre) else
               .60 if "," in entre else .34 if " " in entre else .12)
        idx=[j for j,s in enumerate(seq) if s!="."]
        for pos,i in enumerate(idx):
            code=_code(seq[i],w[i])
            if code not in CODES:
                raise ValueError("Pose inconnue dans le lexique.")
            avant=i-idx[pos-1]-1 if pos else i
            apres=(idx[pos+1] if pos+1<len(idx) else len(seq))-i-1
            sons.append(Son(mot.start()+i,code,avant,apres,pos==0,pos+1==len(idx),poids if pos==0 else 0.))
    return lettres,sons
