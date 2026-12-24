"""Construction des prises initiale et dirigées du studio."""
from __future__ import annotations
import re,copy
from . import normaliser,direction,diagnostic

def preparer(plan,lot,*,automatique=False,leger=False):
    """Conserver les autres moteurs à l'identique et ajouter les essais par rôle."""
    from distribution import acteur
    from composer import seed
    if not any(z.get('model')=='qwen' for z in lot['takes']):return lot
    out=copy.deepcopy(lot)
    noms={r['id'] for r in out['takes']}
    for r in list(out['takes']):
        if r.get('model')!='qwen' or r['variant']!=1:continue
        l=plan['lines'][r['line']-1]
        opt=l.get('expression')
        if automatique and not opt and not l.get('modele_jeu') and not l.get('ecoute'):opt=l.get('expression_auto') or direction(l)
        from .appui import candidat
        accent=candidat(l) if automatique else ''
        inf=l.get('inflexions')
        if not opt and not accent and not inf:continue
        exp=normaliser(opt or dict(debut='conversation',dose=0),l['text'])
        if not accent and not inf and (not exp['dose'] or exp['debut']==exp['fin']=='conversation'):continue
        if not diagnostic()['pret']:raise ValueError('La palette de jeu est indisponible.')
        # Toutes les variantes expressives proviennent du portrait de ce rôle.
        ref=acteur(plan,l['p'])[1]
        text=l['text']
        if inf:
            from . import registre
            registre.verifier(ref,l)
        for v in ([12,13] if not leger and (inf or exp['dose']>=42) else [12]):
            ident=f"{plan['id']}_{l['i']:02d}_a{v}"
            if ident in noms:continue
            cfg=exp if v==12 else {**exp,'dose':round(exp['dose']*.70,2)}
            direct=dict(r,id=ident,ref=ref,text=text,original=text,texte_final=text,amorce='',variant=v,expression=cfg,
                temperature=.87,seed=seed('jeu1/'+ref+'/'+text+'/'+str(v)),stream=False)
            for k in ('guide','continuation','speaker_only'):direct.pop(k,None)
            if not l.get('modele_jeu'):
                from .souvenirs import distribuer
                guide,force=distribuer(ref,exp,v)
                if guide:direct['guide']=guide
                if force is not None:direct['intensite_interne']=force
                if v==12 and force is None and cfg['debut']==cfg['fin']=='agacement' and cfg['dose']>=68 and re.search(r"\w[.]?$",text):
                    # Sur la première prise seulement, appuyer la fin sans changer le script.
                    direct['appuyer_fin']=True
            if {cfg['debut'],cfg['fin']} & {'confidence','secret'}:direct['chuchotement']=2
            # Une prise d'appui et une variante plus sobre. En présence d'une
            # bascule, l'appui mélodique va sur la lecture la moins chargée.
            if accent:
                bascule=exp['debut']!=exp['fin'] and exp['dose']>=42 and not leger
                if v==(13 if bascule else 12):direct['appui_vocal']=accent
            elif v==13 and automatique and opt and l.get('expression') and not l.get('modele_jeu'):
                # Une commande de bascule explicite conserve aussi la prise simple
                # et celle à durée estimée. Jamais de substitution à la volée.
                from .duo import proposer
                proposer(direct,exp)
            if inf:
                reglage=registre.doser(inf,exp,v)
                direct['inflexions']=reglage
                if reglage.get('debit')or'debit_fin'in reglage:
                    direct['cadence_directe']=2 if v==13 or 'debit_fin'in reglage else 1
                if 'debit_fin'in reglage:
                    direct['cadence_fin']=reglage['debit_fin']
                    if exp.get('pivot'):direct['suivi_mot']=1
            out['takes'].append(direct)
            noms.add(ident)
    return out

def erreur(r):
    return r.get('cer_choix',r.get('cer',1))

def alerte(ligne,row):
    """Critères de prudence. Une différence au texte reconnu ne prouve pas une erreur."""
    noms=set(row.get('revoir') or [])
    pen=row.get('motifs') or {}
    n=len(re.sub(r'\W','',ligne['text']))
    if row.get('parasite',{}).get('niveau')==2:return row['parasite']['raison']
    if not row.get('entendu'):return 'Reconnaissance incertaine'
    if erreur(row)>(.40 if n<=4 else .22 if n<=10 else .16):
        return 'Vérifier les mots'
    if {'parole tronquée','calage impossible','ajout possible','fin brusque','début brusque','fragment après la fin','registre extrême'} & noms:
        return 'Vérifier la diction ou le registre'
    if pen.get('queue inattendue',0)>15 or pen.get('préambule inattendu',0)>18:
        return 'Vérifier le début et la fin'
    if row.get('couleur') is not None and row['couleur']<-.065:return 'Vérifier le timbre'
    return ''
def considerer(ligne,ranking,meta,strict=False):
    """L'intention choisie peut peser dans le premier montage, sans veto d'un classifieur."""
    cibles=[]
    for r in ranking:
        d=meta[r['name']]
        if d.get('expression'):
            r['expression']=d['expression']
            if d.get('inflexions'):r['inflexions']=d['inflexions']
            avert=alerte(ligne,r)
            if avert:
                if avert not in r['revoir']:r['revoir'].append(avert)
                r['motifs']['jeu à vérifier']=18
                r['cout']+=18
            else:cibles.append(r)
    if not cibles:return
    # Éviter qu'une émotion marquée soit écartée simplement parce qu'elle s'éloigne
    # du débit ou de la hauteur de la lecture neutre.
    from .evenements import appui
    cer=min(erreur(r) for r in ranking)
    for r in cibles:
        if erreur(r)>cer+(.20 if len(ligne['text'])<=6 else .095):continue
        poids=15 if ligne.get('expression') or r.get('inflexions') else 10
        # Une vraie détente, un rire ou un sanglot prennent parfois une demi-seconde.
        # Conserver une pénalité résiduelle pour la longueur, et le contrôle des mots.
        intention=r['expression']['debut']
        motifs=r['motifs']
        if intention in ('sourire','complice','fragile','peur','soulagement','rire','sanglot','panique') and erreur(r)<=cer+.05 and not r['revoir']:
            poids+=min(7.,.74*motifs.get('durée éloignée',0))
        if r['var']==13:poids*=.60 if ligne.get('expression') else .71
        if 'coupure intérieure' in r['revoir']:poids*=.53
        r['motifs']['jeu demandé']=-round(poids,3)
        relief=appui(ligne,r)
        if relief:r['motifs']['inflexion demandée']=-relief
        r['cout']=round(r['cout']-poids-relief,3)
    ranking.sort(key=lambda r:r['cout'])
