"""Contre-lecture indépendante et facultative, sur les seules pistes Qwen du studio.

    with Relecteur() as lecteur:
        a = lecteur.avis(ligne, row, vigilance)

L'absence d'un composant, d'une preuve d'origine ou d'une marge de mémoire
laisse la décision d'homophones.avis inchangée. Aucune modification de row ni
de son rapport CTC. Le texte n'est jamais transmis au second reconnaisseur.
"""
from __future__ import annotations
import hashlib
import json
import math
import os
import re
import secrets
import sys
from pathlib import Path
from ._avis import utile, departager, refus
from ..homophones import avis as homophones

__all__=["Relecteur","disponible"]
D=Path(__file__).resolve().parent
CACHE=D/"cache"
PROTOCOLE="base-fr-ct2-4.9.4-400-3-v1"
_LOT=re.compile(r"s\d{6}_\d{6}_[a-f0-9]{4}_qp/[A-Za-z0-9_]{1,96}")

def disponible():
    """Test rapide de présence sans lancer Whisper ni charger de bibliothèque native."""
    if (os.name!="nt" or sys.version_info[:2]!=(3,11) or sys.maxsize<2**40):
        return False
    try:
        from .installer import COMMUN,SOURCES
        return (all((D/"modeles"/"base"/f).stat().st_size==p[0] for f,p in
                    {**COMMUN,**SOURCES["base"][1]}.items()) and
                (D/"cible"/"ctranslate2"/"_ext.cp311-win_amd64.pyd").is_file())
    except Exception:
        return False

def _controle(ligne,row):
    """Réutiliser les vérifications des fiches du studio, exclure les archives importées."""
    from ..ecarts._origine import candidate,portrait,stable
    t=row["take"]
    nom=row.get("name")
    if (not isinstance(nom,str) or not _LOT.fullmatch(nom) or
        t.get("model")!="qwen" or t.get("continuite") or t.get("continuation") or
        t.get("p")!=ligne.get("p") or t.get("line")!=ligne.get("i")):
        return None
    ref=t["ref"]
    opt=dict(name=nom,modele=t["model"],ref=ref,guide=t.get("guide",""),take=t)
    if any(k in row for k in ("import","imports","wav","source_audio","origin","audio_prive")):
        return None
    prise=candidate(ligne,opt,ref,t.get("scene"))
    if (not prise or prise.source!=t.get("scene") or prise.ligne!=ligne["i"] or
        prise.frequence!=24000 or not portrait(ref)):
        return None
    q=row["q"]
    if (q["text"]!=ligne.get("text") or q["text"]!=t.get("original",t.get("text"))
            or abs(q["d"]-prise.duree)>.025):
        return None
    stable(prise)
    son=prise.chemin.read_bytes()
    stable(prise)
    if hashlib.sha256(son+q["text"].encode()).hexdigest()!=q.get("sig"):
        return None
    return son

def _empreinte():
    from .installer import moteur,dossier,SOURCES,EMPREINTE
    moteur()
    dossier("base")
    h=hashlib.sha256((PROTOCOLE+SOURCES["base"][0]+EMPREINTE).encode())
    for n in ("_session.py","_ecoute.py","_memoire.py","_isoler.py"):
        h.update((D/n).read_bytes())
    return h.hexdigest()

def _lecture_valide(r):
    return (isinstance(r,dict) and type(r.get("entendu")) is str and len(r["entendu"])<=550
            and all(type(r.get(k)) in (int,float) and math.isfinite(r[k]) for k in
                    ("score","vide","duree","jetons","temps"))
            and 0<=r["vide"]<=1 and .35<=r["duree"]<=10.1 and 0<=r["jetons"]<=130)

def _cache(cle):
    f=CACHE/cle[:2]/(cle[2:]+".json")
    if (f.resolve()!=f or f.is_symlink() or f.parent.is_symlink()
            or CACHE.is_symlink() or (f.exists() and f.stat().st_nlink!=1)):
        return None
    return f

def _sceau(cle,lec):
    b=json.dumps(lec,sort_keys=True,ensure_ascii=True,allow_nan=False).encode("ascii")
    return hashlib.sha256(cle.encode("ascii")+b).hexdigest()

def _lecture(cle):
    try:
        f=_cache(cle)
        if f and f.is_file() and f.stat().st_size<=8192:
            d=json.loads(f.read_text("utf-8"))
            if (type(d)==dict and _lecture_valide(d.get("v"))
                    and d.get("sig")==_sceau(cle,d["v"])):
                return d["v"]
    except (ValueError,OSError,TypeError):
        pass
    return None

def _memoriser(cle,lec):
    try:
        if not _lecture_valide(lec):
            return
        f=_cache(cle)
        if f:
            f.parent.mkdir(exist_ok=True,parents=True)
            t=f.with_suffix("."+secrets.token_hex(6)+".part")
            with t.open("x",encoding="utf-8") as out:
                json.dump(dict(v=lec,sig=_sceau(cle,lec)),out,ensure_ascii=False,allow_nan=False)
            t.replace(f)
    except (ValueError,OSError,TypeError):
        pass

class Relecteur:
    """Un sous-processus par sélection, démarré si une prise admissible en a besoin."""
    def __init__(self,*,limite=80):
        self.libre=min(150,max(0,int(limite)))
        self.motif=""
        self.version=""
        self.session=None
        self.calculs=0
        self.memos=0
        self.pic_mio=0
        self.ferme=False

    def __enter__(self):
        return self

    def __exit__(self,*exc):
        self.fermer()

    def fermer(self):
        self.ferme=True
        if self.session:
            try:
                self.session.fermer()
            except Exception:
                pass
            self.session=None

    def avis(self,ligne,row,vigilance):
        q=row.get("q") if isinstance(row,dict) else None
        if not isinstance(q,dict) or not isinstance(ligne,dict) or not isinstance(vigilance,dict):
            return refus(q,"données incomplètes")
        repli=homophones(ligne,dict(q=q,parasite=vigilance))
        repli.update(etat="homophone" if repli["admissible"] else "",entendu="")
        if repli["admissible"]:
            return repli
        try:
            raison=utile(q,vigilance)
            if raison:
                return dict(repli,etat=raison)
            if self.ferme or self.motif or self.libre<=0:
                return dict(repli,etat=self.motif or "écoute terminée")
            if not disponible():
                self.motif="module facultatif absent"
                return dict(repli,etat=self.motif)
            son=_controle(ligne,row)
            if son is None:
                return dict(repli,etat="prise hors périmètre")
        except Exception:
            return dict(repli,etat="données non vérifiées")
        try:
            if not self.version:
                self.version=_empreinte()
            cle=hashlib.sha256(self.version.encode("ascii")+son).hexdigest()
            # Compter les entrées du cache aussi, pour que le plafond reste stable.
            self.libre-=1
            r=_lecture(cle)
            if r is None:
                if not self.session:
                    from ._isoler import Session
                    self.session=Session()
                r=self.session.transcrire(son)
                self.calculs+=1
                self.pic_mio=self.session.pic
                _memoriser(cle,r)
            else:
                self.memos+=1
            if not _lecture_valide(r) or abs(q["d"]-r["duree"])>.02:
                return dict(repli,etat="lecture non vérifiée")
            return departager(q,vigilance,r)
        except MemoryError:
            self.motif="mémoire indisponible"
        except Exception:
            self.motif="contrôle facultatif indisponible"
        self.fermer()
        return dict(repli,etat=self.motif)
