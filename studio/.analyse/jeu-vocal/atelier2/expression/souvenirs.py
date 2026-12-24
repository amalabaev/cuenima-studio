"""Exemples de jeu tirés des seules voix synthétiques du studio, jamais des WAV déposés."""
from __future__ import annotations
import hashlib

PORTRAITS={
    'joie_L':("f434f96fd67b1ae6738d0831a5807d0d7717aeb4d81b097a6ddc84234f1a22c7","Je croyais que t’étais parti. T’es vraiment resté ?","portraits/essai_L_d1"),
    'rire_L':("1e350fa160dad60a247802b58d2b4a43d3bacccffdf1a28b1e9015082bb2d1e7","Ah oui, je vois ce que tu veux dire.","portraits/essai_L_d1"),
    'fragile_L':("1c8ee4d7c52390e4c6fdd87413d160bada219a9a5a34ea90d3794f1468958084","Je te rassure, je vais très bien. Enfin, je vais bien.","portraits/essai_L_d1"),
    'rire_M':("37f53fd6990d838f17ef616c59445f7b2cf2a988f4bb4e4b448b5201d96f52d4","On va pouvoir rentrer, alors.","age/mamie_07_v"),
    'fragile_M':("ea64e64c74ca8884550e574c5b8b89cdfd6d41fcd164dfe502792f8589f68503","On va pouvoir rentrer, alors.","age/mamie_07_v"),
    'joie_M':("6e26a4bca62b3dbdbe97f23c1942edea294ed109349052986985722fdd9fb2a1","On va pouvoir rentrer, alors.","age/mamie_07_v"),
    'fragile_I':("42aeeb9e87a163208918377848c0577802fcf94cd14fe6c8196da3da28b59e41","Je te rassure, je vais très bien. Enfin, je vais bien.","portraits/essai_I_v1"),
    'joie_I':("4a2eb68b6c9fe60516836d23728c8790935310990430d16dd28ef95ab9ee340a","J'avais jamais vu ça de ma vie.","portraits/essai_I_v1"),
    'rire_I':("c535ab4b49cd35597aad9dbcf6343c4ebf44dd760e767f563073dfbb0142ffe0","On va pouvoir rentrer, alors.","portraits/essai_I_v1"),
    'panique_I':("4d1e26f0d86006f6bfb8bf8f32f37457a9eabf26162b045b7e35e4a6e853ab42","On va pouvoir rentrer, alors.","portraits/essai_I_v1"),
    'colere_I':("21b94909a275bac3dca83d61131c6869e4e1b1ceea04b49785ee335266845e30","J'avais jamais vu ça de ma vie.","portraits/essai_I_v1"),
    'orage_I':("f23dfd8d841f9503d4b09fa4b324242c136db7262227e54b1e65768d6576807d","Fais comme chez toi. Et surtout, touche pas à ça !","portraits/essai_I_v1"),
    'colere_L':("66df277cc87482eb27bc3f3f1a2d1ef8d40ce87cc9f5f9d9b77ca7534ec62600","J'avais jamais vu ça de ma vie.","portraits/essai_L_d1"),
    'colere_M':("ba4ed0f4dbbc38e393eaa290942e1983bdfc65abde44b66085644ad13f7ebb23","Attends, c'est quoi, ce truc ?","age/mamie_07_v"),
    'sourit_I':("3693027bec52e7e871d171853c9640d1f754a0ae53db089613d3f27c1f9f3507","Bah oui, on a dit qu'on le ferait ensemble.","portraits/essai_I_v1"),
    'sourit_L':("692f01c885dfd718608664b021b112023e86f631cf303bba41ddaf5a5d186a04","On va pouvoir rentrer, alors.","portraits/essai_L_d1"),
    'sourit_M':("ea3a90f4f285e9a2a3ca85219cff3259d0ef8eef9d62f396f967d40de26502ce","Bah oui, on a dit qu'on le ferait ensemble.","age/mamie_07_v"),
    'reproche_I':("d7f85e50be7f8f1f59981c281ebaf20f6d8e8613b7eebd69324c4acf319109d3","C’est pas ce que je t’ai demandé.","portraits/essai_I_v1"),
    'reproche_L':("778fe5cd80684c2b25d786d1ab9c8a74ec4eca96dfd214b112373d5706dd7665","C’est pas ce que je t’ai demandé !","portraits/essai_L_d1"),
    'reproche_M':("567e32647813c38cd3829b87bf636a12e9e75b6d7a35aaf63d302d853ad70750","Tu devais attendre que je revienne.","age/mamie_07_v"),
    'peine_I':("e69133867d25e69acad80434da46f055f511c899aa2deddf62e79b5397cea170","Bah oui, on a dit qu'on le ferait ensemble.","portraits/essai_I_v1"),
    'peine_L':("125e2e32af16b3ff9d0f8a62b4e2dba7a8b8468f909e883c8c2235c62b62f0dc","Ah oui, je vois ce que tu veux dire.","portraits/essai_L_d1"),
    'peine_M':("0af11e349fcdc1698b29b1a96abe16efc54b168d54e58dd9c8b022086223ca30","Bah oui, on a dit qu'on le ferait ensemble.","age/mamie_07_v"),
    'affole_I':("88b3d8cb9472bdb8e8591b1ffddd8be5d29f3dab27f4f952d2ef07ce5644fe5c","Bah oui, on a dit qu'on le ferait ensemble.","portraits/essai_I_v1"),
    'affole_L':("f90ec12e8986939874cd05ce6be007970c1c17f57a2d410da5ce72622730d4f4","Attends, c'est quoi, ce truc ?","portraits/essai_L_d1"),
    'affole_M':("d5fb05bccca0435b84742f807568c6e5337763376c4f5bb082ba74e8f4e1704f","Attends, c'est quoi, ce truc ?","age/mamie_07_v"),
}
INTENTIONS={
    'portraits/essai_I_v1':{'sourire':'joie_I','rire':'rire_I','sanglot':'fragile_I',
      'panique':'panique_I','agacement':'colere_I'},
    'portraits/essai_L_d1':{'agacement':'colere_L','sourire':'joie_L','rire':'rire_L','fragile':'fragile_L','sanglot':'fragile_L'},
    'age/mamie_07_v':{'agacement':'colere_M','sourire':'joie_M','rire':'rire_M','fragile':'fragile_M','sanglot':'fragile_M'}}

def souvenir(ref,params):
    """Seule la première interprétation peut s'appuyer sur une autre phrase du même timbre."""
    from garde import ROOT as X
    if params['dose']<57 or ref not in INTENTIONS:return ''
    intention=params['debut']
    # Conserver le portrait de conversation pour les changements de registre.
    if params['fin']!=intention:return ''
    if intention in {'peur','panique'} and (intention!='panique' or ref!='portraits/essai_I_v1'):
        role={'portraits/essai_I_v1':'I','portraits/essai_L_d1':'L','age/mamie_07_v':'M'}[ref]
        return 'nuances/'+role+'_06_jeu'
    nom=INTENTIONS[ref].get(intention)
    if nom=='colere_I' and params['dose']>=85:nom='orage_I'
    if nom=='joie_I' and params['dose']<72:return ''
    if nom=='rire_I' and params['dose']<68:nom='joie_I'
    return verifier(ref,nom)

def verifier(ref,nom):
    from garde import ROOT as X
    if not nom or nom not in PORTRAITS:return ''
    f=X/'takes/jeu2'/(nom+'.wav')
    if f.is_file() and f.stat().st_size<1_500_000 and f.with_suffix('.json').is_file():
        sig,libelle,parent=PORTRAITS[nom]
        if parent==ref and hashlib.sha256(f.read_bytes()).hexdigest()==sig:
            from regie import read
            data=read(f.with_suffix('.json'))
            if data.get('model')=='qwen' and data.get('ref')==ref and data.get('text')==libelle:
                return 'jeu2/'+nom
    return ''

def distribuer(ref,exp,variante):
    """Dissocier l'intensité choisie de l'amplitude propre à chaque interprète.

    Les niveaux indiqués sont la force voulue par l'auteur. Une même poussée
    sur les couches du synthétiseur peut porter Léo plus d'une octave au-dessus
    de sa voix de repos. La première variante conserve son jeu appuyé, la seconde
    peut suivre une autre référence du même rôle. Aucun nouveau personnage,
    aucun fichier fourni par l'utilisateur et aucun timbre inventé ne l'emploie.
    """
    titre=exp['debut'];d=exp['dose']
    if (ref not in INTENTIONS or d<57 or exp['fin']!=titre or variante not in (12,13)):
        return '',None
    p={'portraits/essai_I_v1':'I','portraits/essai_L_d1':'L','age/mamie_07_v':'M'}[ref]
    # Premier choix. Les valeurs correspondent aux prises d'écoute de la série em17v.
    principal={
        ('M','rire'):('sourit',.86),
        ('L','agacement'):('reproche',.815),
        ('M','agacement'):('reproche',.743),
        ('I','sanglot'):('peine',.948),
        ('L','panique'):('affole',.89),
        ('M','panique'):('affole',.804),
    }
    if variante==12:
        if (p,titre) in principal:
            nom,f=principal[p,titre]
            g=verifier(ref,nom+'_'+p)
            if g:return g,round(min(96.,d*f),2)
        return souvenir(ref,exp),None
    if d<66:return '',None
    # Deuxième chemin seulement quand on demande une intention franche.
    autres={
        ('I','rire'):('sourit',.82), ('M','rire'):('rire',.78), ('L','rire'):('sourit',.74),
        ('I','agacement'):('reproche',.78),
        ('L','agacement'):('colere',.65),
        ('I','sanglot'):('fragile',.78), ('M','sanglot'):('peine',.75), ('L','sanglot'):('peine',.73),
        ('I','panique'):('affole',.78),
    }
    if (p,titre) not in autres:return '',None
    nom,f=autres[p,titre]
    g=verifier(ref,nom+'_'+p)
    return (g,round(min(82.,d*f),2)) if g else ('',None)
