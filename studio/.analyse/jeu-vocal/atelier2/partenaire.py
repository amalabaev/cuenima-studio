"""Proposer plusieurs façons de donner la réplique à une voix de fiction.

L'écoute n'emploie que la prise sèche retenue du partenaire, après les coupes.
Pas d'identification, d'inférence sur les WAV personnels ni de stockage. Les
mots servent à distinguer une question d'une affirmation dans la réponse.
Les suggestions sont des partis pris de mise en scène, toujours modifiables.
"""
from __future__ import annotations
from .perception import ACTEURS
from .expression import NOMS
from .expression.registre import AXES,normaliser

LIBELLES={
    'J':'Un sourire dans la voix',
    'C':'Une voix très basse',
    'T':'Une voix qui vacille',
    'A':'Une voix qui se tend',
}
BASES={'I':210.,'L':109.,'M':217.}


def entendre(y,sr,role,*,classification=True):
    """Indications acoustiques. Renvoyer une abstention sur les cas ambigus."""
    if role not in BASES:return '?'
    from .indices._signal import extraire
    from .perception import calculer
    s=extraire((y,sr))
    m=s.mesures
    if s.onde is None or (m.get('duree_s') or 0)<.45 or (m.get('noyaux')or 0)<2:return '?'
    p,u,f=(m.get(k)for k in ('periodicite','part_voisee','aigus_graves_db'))
    if None not in (p,u,f) and p<.60 and u<.45 and f>-8:
        # Un cri peut lui aussi devenir bruité. Si des harmoniques subsistent
        # nettement au-dessus de la tessiture, ne pas proposer une confidence.
        frequence=m.get('f0_hz')
        if frequence and frequence>BASES[role]*2.**(2/12):return '?'
        return 'C'
    # La confidence garde souvent les voyelles et une hauteur mesurable.
    # Vérifier aussi l'air autour des harmoniques dans le cœur des voyelles.
    frequence=m.get('f0_hz')
    if frequence and frequence<=BASES[role]*2.**(2/12):
        from .perception.air import indice
        if indice(s)>=.95:return 'C'
    if not classification:return '?'
    from .indices._ced import evaluer,FICHIER
    # Sans le module d'écoute, préférer une lecture explicitement choisie.
    if not FICHIER.is_file():return '?'
    try:
        indices=calculer(s,evaluer(s),role).get('indices',{})
    except (ImportError,OSError,ValueError):
        return '?'
    if len(indices)<2:return '?'
    a,b=sorted(indices,key=indices.get,reverse=True)[:2]
    if a in ('J','T','A') and round(indices[a]-indices[b],3)>=.12:return a
    return '?'


def reagir(couleur,texte):
    """Une proposition d'accord et deux autres jeux pour la même situation.

    Les délais sont une intention en ms. La régie garde la main sur les
    chevauchements, les prises de souffle et les changements du monteur.
    """
    q='?'in texte
    if couleur=='J':
        accord=('Entrer dans son jeu','sourire',70,12,3,12,115) if q else (
                'Entrer dans son jeu','complice',71,9,7,14,100)
        choix=(accord,('Partager le fou rire','rire',71,0,-8,8,155),
               ('Garder son sérieux','ironique',56,-12,-14,-12,315))
    elif couleur=='T':
        choix=(('Prendre soin de l’autre','tendre',74,-11,-40,-23,370),
               ('Laisser la voix se briser','fragile',64,-6,-24,-14,285),
               ('Relancer doucement','tendre',54,5,-14,13,175))
    elif couleur=='C':
        choix=(('Répondre à voix basse','confidence',70,0,0,0,145),
               ('Rassurer','tendre',65,-8,-38,-13,245),
               ('Rompre le silence','surprise',60,6,13,20,110))
    elif couleur=='A':
        amortir=('Résister sans crier','contenu',58,-6,10,20,135)
        excuse=('Chercher ses mots','excuse',67,6,-5,30,85)
        choix=((amortir,excuse) if q else (excuse,amortir))+(('Garder son calme','froid',59,-14,-15,-19,340),)
    else:return []
    return [dict(titre=nom,jeu=NOMS[style],expression=dict(debut=style,fin=style,dose=dose),
                 inflexions=normaliser(dict(zip(AXES,(h,v,r)))),delai=ms)
            for nom,style,dose,h,v,r,ms in choix]


# L'intention écrite ne classe jamais le son. Elle sert à rendre un désaccord
# visible et à laisser l'auteur choisir, jamais à augmenter la confiance.
FAMILLE={t:k for k,noms in {
    'J':('rire','sourire','complice','enthousiasme'),
    'A':('agacement','impatient','contenu'),
    'C':('confidence','secret'),
    'T':('fragile','sanglot','decu'),
}.items()for t in noms}


def situer(meta,y,sr,role,demande):
    """Écouter le mouvement final après le mot visé s'il est utilisable."""
    from .expression import repere_jeu
    consigne=demande if demande and demande.get('dose') else {}
    fin=consigne.get('fin')or consigne.get('debut')
    rep=repere_jeu(dict(meta,expression=consigne))
    zone=None
    if rep and rep.get('source')=='mot':
        coupe=rep['t']
        # Au moins deux mots et 640 ms utiles. Sinon s'abstenir sur
        # les exclamations isolées après une longue proposition.
        assez=meta['end']-coupe>=.64 and sum(u>=coupe-.002 for _,u,_ in meta['words'])>=2
        zone=rep['mot']
        if not assez:
            return dict(code='?',entendu='?',ecrit=NOMS.get(fin),zone=zone,raison='court')
        debut=max(0,round((coupe-meta['dry_start']-.055)*sr))
        y=y[debut:]
    elif rep:
        # Repère en pourcentage ou mot impossible à situer après le montage.
        return dict(code='?',entendu='?',ecrit=NOMS.get(fin),zone=None,raison='position')
    entendu=entendre(y,sr,role)
    propose=entendu
    raison=''
    if entendu!='?' and fin:
        if FAMILLE.get(fin,entendu)!=entendu or fin in ('surprise','peur','panique'):
            propose='?'
            raison='ecart'
    return dict(code=propose,entendu=entendu,ecrit=NOMS.get(fin),zone=zone,raison=raison)


def preparer(doc):
    from .extrait import plan,_preparer
    from atelier import verifier
    from distribution import acteur
    from mixage import SR
    sel,options=plan(doc)
    j=doc['i']-1
    dest=sel['lines'][j]
    texte=doc.get('texte',dest['text'])
    verifier(type(texte)==str and 0<len(texte.strip())<=165,'Écris la réponse à jouer.')
    depots=doc.get('imports') or {}
    verifier(type(depots)==dict,'Prises personnelles non reconnues.')
    verifier(j>=1 and not dest.get('ecoute'),'Choisis une réponse après une autre voix.')
    source=sel['lines'][j-1]
    if source.get('ecoute') and j>=2:source=sel['lines'][j-2]
    verifier(source['p']!=dest['p'],'Il faut deux personnages distincts pour donner la réplique.')
    for item in (source,dest):
        verifier(str(item['i'])not in depots and item['choix'].get('modele')!='import',
                 'Les WAV personnels restent hors de cet essai. Tu peux régler le jeu à l’oreille.')
    choix=source['choix']
    role=next((p for p,r in ACTEURS.items() if r==choix.get('ref')),None)
    verifier(choix.get('modele')=='qwen' and role and not source.get('modele_jeu'),
             'Cette écoute demande une prise Qwen de l’une des trois voix de démonstration.')
    verifier(acteur(sel,dest['p'])[1]in ACTEURS.values(),
             'La réponse demande une voix étalonnée. Choisis Conversation, Proximité ou Mamie.')
    meta,y=_preparer(source,options.get(str(source['i']),{}),'jeu')
    avis=situer(meta,y,SR,role,choix.get('expression'))
    prenom=(sel.get('personnages')or{}).get(source['p'])or source['p']
    return dict(i=doc['i'],precedente=source['i'],nom=prenom,texte=source['text'],**avis,
                lectures={k:dict(titre=v,choix=reagir(k,texte))for k,v in LIBELLES.items()})


def lire(doc):
    from .extrait import VERROU
    with VERROU:return preparer(doc)
