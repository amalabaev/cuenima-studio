"""Contrôles facultatifs du jeu, limités aux interprétations fictives du studio.

Chaque mémo est invalidé quand le fichier lu, sa direction, les portraits de la
scène, le calcul des indices ou un modèle local change. Le dépôt WAV ne passe
jamais dans la comparaison de timbre. Un contrôle indisponible ne bloque rien.
"""
from __future__ import annotations
import json,hashlib,os,secrets
from .ecarts import Controle,_options
from .ecarts._origine import portrait,option_possible
from .ecarts._choix import intention
from pathlib import Path

ICI=Path(__file__).resolve().parent
CACHE=ICI.parent/'temp/jeu-mesure'
def version():
    d=hashlib.sha256()
    for lib in ('ecarts','indices','timbre_externe','perception'):
        x=ICI/lib
        for f in sorted(x.glob('*.py')):d.update(f.read_bytes())
        for f in sorted((x/'modele').glob('*.onnx')):
            s=f.stat()
            d.update(f'{f.name}-{s.st_size}-{s.st_mtime_ns}'.encode('utf8'))
    for f in sorted((ICI/'perception').glob('*.npz')):
        s=f.stat()
        d.update(f'{f.name}-{s.st_size}-{s.st_mtime_ns}'.encode('utf8'))
    return d.hexdigest()

class Ecoute(Controle):
    def __init__(self,plan):
        super().__init__(plan)
        self.raccourci=None
    def _cle(self,ligne,opt):
        paire=self._piste(ligne,opt)
        if not paire:return None
        if self.raccourci is None:
            ancrages=[(p,nom,hz,a.empreinte if (a:=portrait(nom)) else None)
                    for p,(nom,hz) in sorted(self.voix.items())]
            self.raccourci=(version(),ancrages)
        a,b=paire
        from .ecarts._passage import cle as cle_passage
        params=json.dumps([self.raccourci,intention(ligne,opt),ligne['p'],a.cle,a.empreinte,
                           b.empreinte,cle_passage(a,opt)],separators=(',',':'))
        return hashlib.sha256(params.encode('utf8')).hexdigest()
    def _analyse(self,ligne,option):
        try:cle=self._cle(ligne,option)
        except Exception:return None
        if not cle:return None
        f=CACHE/cle[:2]/(cle[2:]+'.json')
        if f.is_file() and not f.is_symlink():
            try:
                if f.stat().st_size<8192:
                    valeurs=json.loads(f.read_text('utf8'))
                    r=valeurs['v']
                    if (valeurs.get('cle')==cle and type(r)==dict and 'garde' in r and
                        all(r.get(k) in ('coherent','incertain','a_ecouter') for k in ('etat','decalage','timbre'))
                        and all(isinstance(r.get(k),list) for k in ('alertes','motifs'))):
                        for m in valeurs.get('limites',[]):self._note(m)
                        return r
            except (ValueError,KeyError,TypeError,OSError):pass
        v=super()._analyse(ligne,option)
        if v:
            try:
                from .ecarts._passage import completer
                completer(self,ligne,option,v)
            except Exception:self._note('Changement de jeu impossible à vérifier sur certaines prises.')
        if v and not self._arrete and not self.limites and not any(
            m in ('Mesure indisponible.','Contrôle déjà en cours.') for m in v.get('motifs',[])):
            t=f.with_suffix('.'+secrets.token_hex(6)+'.part')
            try:
                f.parent.mkdir(exist_ok=True,parents=True)
                t.write_text(json.dumps(dict(cle=cle,v=v,limites=self.limites),ensure_ascii=False,allow_nan=False),encoding='utf8')
                t.replace(f)
            except (OSError,ValueError,TypeError):pass
        return v

def proteger(ctrl,ligne,classement):
    """Une prise explicite ou déjà conservée ne passe jamais ici."""
    try:
        if not ctrl or not any(v.get('expression') for v in classement):return
        penalites=ctrl.garde(ligne,classement)
        alertes={}
        for v in classement:
            if not v.get('expression'):continue
            # Aucun calcul sur un import, une paire verrouillée ou une reprise.
            if not ctrl._courante(ligne,v):continue
            e=ctrl.evaluer(ligne,v)
            try:
                from .perception import appuyer
                bonus=appuyer(ligne,v,e)
            except Exception:bonus=0.
            if bonus:
                v['motifs']['jeu audible']=-bonus
                v['cout']=round(v['cout']-bonus,3)
            aigu=e.get('aigu')=='present'
            passage=e.get('passage')or{}
            if passage.get('solide'):
                alertes[v['name']]=passage['avis']
            elif e.get('decalage')=='a_ecouter' and aigu:
                alertes[v['name']]='Vérifier le timbre dans les aigus'
            elif e.get('souffle')=='present' and v.get('cer',0)>.12:
                alertes[v['name']]='Vérifier les mots entre les respirations'
        repli=any(not z.get('revoir') and z['name'] not in alertes and z.get('cer',1)<=.08
                   and not z.get('continuite') for z in classement)
        for v in classement:
            nom=v['name'];cout=penalites.get(nom,0)
            if nom in alertes:
                message=alertes[nom]
                if message not in v['revoir']:v['revoir'].append(message)
                if repli:cout=max(cout,14.)
            if cout:
                v['motifs']['registre à vérifier']=cout
                v['cout']=round(v['cout']+cout,3)
    except Exception:
        return
def rapport(selection,limite=150):
    r=dict(version=1,prises={},limites=[])
    try:
        ctrl=Ecoute(selection)
        if not ctrl.voix:return r
        for ligne,opt in _options(selection):
            if not option_possible(ligne,opt) or opt['name'] in r['prises']:continue
            if len(r['prises'])>=limite:
                ctrl._note('Contrôle limité aux premières prises de cette scène.');break
            v=ctrl._analyse(ligne,opt)
            if v is not None:r['prises'][opt['name']]=v
            if ctrl._arrete:break
        r['limites']=ctrl.limites
    except Exception:r['limites'].append('Les indices de jeu sont momentanément indisponibles.')
    return r
