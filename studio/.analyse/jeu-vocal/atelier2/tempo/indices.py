"""Décrire le jeu à partir d'indices locaux. Aucune prise n'est chargée.

Les indices liés au contexte doivent converger sur une seule réplique. Une
interjection isolée, une question ou la seule fin du dialogue ne suffisent pas.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import unicodedata


def simple(texte):
    chaine = unicodedata.normalize("NFKD", (texte or "").casefold().replace("œ", "oe"))
    chaine = "".join(c for c in chaine if not unicodedata.combining(c))
    return " ".join(re.sub(r"[’'\-‐‑–—]", " ", chaine).split())


def motif(expression):
    return re.compile(r"\b(?:" + expression + r")\b").search


# Une indication de jeu décrit parfois l'attente du partenaire, parfois la
# vitesse de la parole une fois celle-ci lancée. On distingue les deux.
VITE = motif(r"du tac au tac|aussitot|repond (?:tres )?vite|dans la foulee|"
             r"immediat\w*|instantane\w*|sans (?:plus )?(?:attendre|hesiter|pause|temps mort)|"
             r"tout de suite|au quart de tour|rebondit|s?enchain\w*|pas de (?:pause|blanc|silence)")
NON_VITE = motif(r"(?:pas|jamais) (?:\w+ ){0,2}(?:tout de suite|immediat\w*|aussitot|du tac au tac)|"
                 r"sans (?:se presser|precipitation|s empresser)")
COUPE = motif(r"interromp\w*|interruption|chevauch\w*|par dessus (?:lui|elle|sa voix)|"
              r"sans (?:lui )?(?:la |le |les )?laisser (?:finir|terminer)|"
              r"coupe (?:presque |brusquement |net )?(?:la parole|sa phrase|la phrase)|"
              r"(?:la|le|lui) coupe (?:net|court)|coupe net")
NON_COUPE = motif(r"(?:ne |n )?(?:l |lui |la |le )?(?:coupe|interrompt) (?:surtout )?(?:pas|jamais)|"
                  r"sans (?:l |lui |le |la )?(?:couper|interrompre|chevaucher)|"
                  r"(?:pas d |aucune |sans )interruption|laisse (?:l autre )?finir|"
                  r"s interromp\w*|(?:est|etre|se fait) interromp\w*")
BAS = motif(r"chuchot\w*|murmur\w*|confidence\w*|a mi voix|tout bas|a voix basse|"
            r"baisse (?:un peu )?(?:la voix|le ton)|a l oreille|en aparte|confi\w* (?:un|son) secret")
NON_BAS = motif(r"(?:chuchote|murmure|baisse) (?:surtout )?(?:pas|jamais)|"
                r"sans (?:chuchoter|murmurer|baisser la voix)|pas de confidence")
HESITE = motif(r"hesit\w*|tatonn\w*|cherch\w* (?:ses|les) mots|n ose\w*|"
               r"ne sait (?:plus |pas )?(?:que|quoi|comment) (?:dire|repondre)|begai\w*")
NON_HESITE = motif(r"(?:n )?hesite (?:surtout )?(?:pas|jamais)|sans (?:aucune )?hesitation|aucune hesitation")
PAUSE = motif(r"(?:un |petit |bref |court |leger )+(?:temps|silence|blanc|battement)|"
              r"(?:petite |courte |breve |legere |une )pause|pause avant|prend son temps|reflechit")
LONG = motif(r"(?:long\w*|gros\w*|lourd\w*|grand\w*|vrai\w*) (?:pause|silence|blanc|temps)|"
             r"(?:silence|pause|blanc) (?:gen\w*|pesant\w*|lourd\w*|prolonge\w*|interminable\w*|comique)|"
             r"apres (?:un|le|ce) (?:silence|blanc)|personne ne repond|meuble (?:le|un) (?:silence|blanc)|"
             r"(?:brise|fait durer) (?:le|un) (?:silence|blanc)|(?:elle|il|l autre) ne (?:lui )?repond pas")
NON_PAUSE = motif(r"(?:sans|pas de|aucun\w*) (?:\w+ ){0,2}(?:blanc|pause|silence|temps mort)|"
                  r"ne (?:laisse|marque) pas (?:\w+ ){0,2}(?:pause|blanc|temps)")
APRES = motif(r"(?:laisse|donne) (?:\w+ ){0,4}(?:le temps de (?:comprendre|realiser|reagir|reflechir|digerer)|"
              r"(?:sa|la) question en suspens|(?:un |le )?(?:silence|blanc) (?:apres|s installer))|"
              r"(?:silence|temps|pause|blanc) (?:apres|ensuite|a la fin)")
REACTION = motif(r"pr(?:is|ise) (?:de court|au piege)|encaisse|reste (?:bouche bee|interdi\w*|sans voix)|"
                 r"tombe des nues|sidere\w*|stupefai\w*|sous le choc|interloque\w*|consterne\w*")
DECLIC = motif(r"(?:se |s en |me |m en )?rend(?:s|ent)? compte|prise de conscience|"
               r"(?:prend|prennent) conscience|percute\w*|tilte\w*|declic|fait le (?:lien|rapprochement)|"
               r"compren(?:d|ds|nent)|(?:vien[st] de|fini[st] par) (?:comprendre|realiser)|"
               r"(?:a|ai) (?:enfin )?compris|(?:secondes?|temps|instant) (?:pour|a) (?:realiser|comprendre)|"
               r"realise(?:nt)?(?=\s*(?:[.,!?;:]|$|(?:\w+ ){0,3}(?:qu|que|son erreur|sa gaffe|tard|enfin|soudain|alors)\b))|"
               r"se trahi\w*|vient de (?:se trahir|faire une gaffe)|se fait (?:avoir|prendre|pieger)")
RETARD = motif(r"(?:trop |un (?:peu|instant) |bien |plus )?tard(?:ivement)?|"
               r"apres coup|apres (?:un|quelques) (?:instant\w*|seconde\w*|temps)|"
               r"met (?:\w+ ){0,3}(?:temps|seconde\w*|instant\w*)|enfin|finit par|a retardement|"
               r"(?:avec|de) retard|seulement a la fin|apres le public")
NON_DECLIC = motif(r"(?:ne |n )?(?:se |s en )?(?:rend\w*|comprend\w*|realise\w*|percute\w*) "
                   r"(?:(?:toujours|encore|vraiment) )?(?:pas|rien|jamais)|"
                   r"(?:sans|loin de|essaie de|cherche a) (?:se |s en )?(?:rendre compte|realiser|comprendre)|"
                   r"(?:realise|comprend) (?:un|une|deux|trois|plusieurs|des) (?!peu|instant|seconde)\w+|"
                   r"ne se rend compte de rien")
CHUTE = motif(r"chute (?:drole|comique|finale)|(?:avant|marque|pose|place|menage) (?:la|sa) chute|"
              r"punchline|pointe comique|contre pied|effet comique")
PINCEMENT = motif(r"pince sans rire|laconique|impassible|de marbre|ton sec|a froid|sans sourciller")
GAG = motif(r"chute|(?:un|le) gag|quiproquo|blague|effet comique|contre pied|comique|retournement|ironie")
MUET = motif(r"se tai\w*|garde\w* le silence|refuse\w* de repondre")
PRIVE = motif(r"secret\w*|entre nous|chut|discret\w*|personne ne doit|oreille")
DOUX = motif(r"presque|a peine|legerement")
AVANT = motif(r"avant (?:de |la )?(?:repondre|parler|reponse)")
DEBUT = re.compile(r"^(?:ah+|oh+|ho+|hein|quoi|comment|tiens|attends?|oups|zut|mince|aie|oulah?|ouille|flute|puree)\b")
REMPLI = re.compile(r"^(?:e+u+h+|heu+|hum+|mm+h+|hm+)\b")
SUSPENS = re.compile(r"\.{2,}")
REPRISE = re.compile(r"^(\w+)\s*(?:\.{2,}|,)\s*\1\b")
MOTS_COURANTS = frozenset("encore pourquoi comment quand alors voila toujours jamais notre votre "
                          "leurs aussi merci vraiment seulement avant apres".split())


def direction(ligne):
    """Conserver les axes manuels, puis la régie. Secours local pour l'esquisse."""
    indique = ligne.get("direction") or {}
    jeu = simple(ligne.get("jeu"))
    texte = simple(ligne["text"])

    def axe(cle, defaut):
        for obj in (ligne, indique):
            valeur = obj.get(cle)
            if isinstance(valeur, str) and valeur not in ("", "auto"):
                return valeur
        return defaut

    bas = bool(BAS(jeu) and not NON_BAS(jeu))
    ton = axe("ton", "confidence" if bas else "conversation")
    coupe = bool(COUPE(jeu) and not NON_COUPE(jeu))
    long = bool(LONG(jeu) and not (APRES(jeu) or NON_PAUSE(jeu)))
    rapide = bool(coupe or (VITE(jeu) and not NON_VITE(jeu)))
    hesite = HESITE(jeu) and not NON_HESITE(jeu)
    attente = (PAUSE(jeu) or hesite) and not (rapide or APRES(jeu) or NON_PAUSE(jeu))
    info = ligne.get("rythme")
    genre = info.get("type") if isinstance(info, dict) else None
    entree = axe("entree", genre or ("interruption" if coupe else "suspendu" if long
                 else "attente" if attente else "enchaîné"))
    rythme = axe("rythme", "vif" if rapide else "hésitant" if hesite or SUSPENS.search(texte) else "coulé")
    return ton, rythme, entree


def _declic(t):
    return None if NON_DECLIC(t) or APRES(t) else DECLIC(t)


def _reagit(ligne):
    t = simple(ligne["text"])
    return bool(len(t.split()) <= 9 and (DEBUT.match(t) or _declic(t)
                                         or (SUSPENS.search(t[:16]) and len(t.split()) <= 4)))


def _situation(texte):
    """Rattacher la négation et la vitesse à la bonne proposition."""
    indices = []
    for partie in re.finditer(r"[^.!?,;:]+", texte):
        t = partie.group()
        signal = _declic(t)
        if signal and not (VITE(t) and not NON_VITE(t)):
            indices.append((bool(RETARD(t)), partie.start() + signal.start()))
    return max(indices) if indices else (False, None)


def _echo(avant, t):
    if "?" not in t and not SUSPENS.search(t):
        return False
    mots = set(re.findall(r"\b\w{5,}\b", t)) - MOTS_COURANTS
    return bool(mots.intersection(re.findall(r"\w+", simple(avant["text"]))[-5:]))


def contexte(scene):
    """Localiser au plus un indice de situation, y compris sans consigne de jeu."""
    texte = simple(scene.get("context"))
    if not texte:
        return None
    tours = [l for l in scene["lines"] if not l.get("ecoute")]
    if len(tours) < 2:
        return None
    # Ne jamais reporter sur une autre réponse un effet déjà localisé par l'auteur.
    if any(_declic(simple(l.get("jeu"))) or APRES(simple(l.get("jeu"))) for l in tours):
        return None
    tard, position = _situation(texte)
    signal = position is not None
    silence = (LONG(texte) or MUET(texte)) and not NON_PAUSE(texte)
    aparte = BAS(texte) and not NON_BAS(texte)
    gag = GAG(texte)
    if not (signal or silence or gag or aparte):
        return None
    if not signal and VITE(texte) and not NON_VITE(texte):
        return None
    # Une attribution nominative ne vaut que juste devant le verbe concerné.
    cible = None
    if signal:
        avant = texte[:position]
        noms = {l["p"]: l["name"] for l in tours if l.get("name")}
        noms.update(scene.get("personnages") or {})
        for role, nom in noms.items():
            if nom and re.search(r"\b" + re.escape(simple(nom)) + r"\s+(?:(?:enfin|puis|soudain) )?$", avant):
                cible = role
    candidats = []
    for j, (a, b) in enumerate(zip(tours, tours[1:]), 1):
        if cible and b["p"] != cible:
            continue
        t = simple(b["text"])
        jeu = simple(b.get("jeu"))
        fin = len(tours) - 1 - j
        court = len(t.split()) <= 5
        echo = signal and court and _echo(a, t)
        if signal and a["p"] != b["p"] and (_reagit(b) or REACTION(jeu) or echo):
            # À indices locaux comparables, un retournement tardif est plus
            # plausible à la fin. La position seule ne déclenche aucun conseil.
            score = 3 * bool(_declic(t) or REACTION(jeu)) + 2 * bool(DEBUT.match(t) or echo)
            score += court + (fin == 0) + (fin <= 1) + bool(cible)
            if score >= 3:
                candidats.append((score, j, "retard" if tard else "declic"))
        elif silence and (REACTION(jeu) or a["p"] == b["p"] and "?" in a["text"]):
            candidats.append((3 + bool(REACTION(jeu)), j, "silence"))
        elif aparte and PRIVE(t) and not PRIVE(simple(a["text"])):
            candidats.append((2, j, "confidence"))
        elif gag and fin == 0 and court and (PINCEMENT(jeu) or direction(b)[0] == "ironique"):
            candidats.append((2, j, "chute"))
    if not candidats:
        return None
    candidats.sort(reverse=True)
    if len(candidats) > 1 and candidats[0][0] == candidats[1][0]:
        return None
    score, j, cle = candidats[0]
    return tours[j].get("i", j + 1), cle, score


@dataclass(frozen=True, slots=True)
class Indice:
    motif: str
    cible: int
    confiance: float
    raison: str
    avancer: bool = False


def lire(avant, ligne, repere, conseil, pause_jouee):
    """Un seul motif par entrée. Les seuils de confiance sont éditoriaux."""
    jeu = simple(ligne.get("jeu"))
    dernier = simple(avant.get("jeu"))
    texte = simple(ligne["text"])
    ton, debit, entree = direction(ligne)
    priorite = ligne.get("entree")
    indice = repere[1] if repere and repere[0] == ligne["i"] else None
    meme = avant["p"] == ligne["p"]
    coupe = COUPE(jeu) and not NON_COUPE(jeu)
    vite = VITE(jeu) and not NON_VITE(jeu)
    attente = not (APRES(jeu) or NON_PAUSE(jeu))
    fin = _declic(jeu)
    bref = len(texte.split()) <= 6
    commence_bas = ton == "confidence" or (BAS(jeu) and "ton" not in ligne)
    rempli = REMPLI.match(texte) or REPRISE.match(texte)

    # Un délai explicitement décrit prime sur une reprise parlée très vite.
    if priorite == "suspendu" or (attente and LONG(jeu) and priorite != "interruption"):
        return Indice("silence", 1020 if conseil else 860, .93, "Laisser le silence demandé s’installer.")
    if (not meme and (entree == "interruption" or coupe) and not NON_COUPE(jeu)
            and priorite not in ("attente", "enchaîné")):
        attenue = DOUX(jeu) or not (coupe or priorite)
        cible = -32 if attenue else (-63 if conseil else -46)
        return Indice("interruption", cible, .89 if coupe or priorite else .65,
                      "Avancer l’entrée en ménageant le dernier mot.", True)
    if vite and priorite not in ("attente", "interruption"):
        return Indice("repartie", 68 if conseil else 100, .88, "Resserrer la réponse du tac au tac.", True)
    if entree == "suspendu" and attente:
        return Indice("silence", 950 if conseil else 820, .79, "Conserver un vrai temps de suspension.")
    if attente and (fin or APRES(dernier) or (REACTION(jeu) and (bref or _reagit(ligne)))):
        tard = RETARD(jeu) or RETARD(dernier) and APRES(dernier)
        if tard:
            return Indice("declic", 760 if conseil else 585, .90, "Laisser au personnage le temps de comprendre.")
        if APRES(dernier):
            return Indice("declic", 585 if conseil else 435, .86, "Laisser la question précédente faire son effet.")
        if fin and not (_reagit(ligne) or bref or RETARD(jeu) or REACTION(jeu)):
            if not conseil:
                return None
            return Indice("declic", 315, .55, "Essayer un temps de réflexion avant la réponse.")
        return Indice("declic", 540 if conseil else 405, .82, "Marquer le temps que prend la réaction.")
    if attente and indice in ("retard", "declic") and not NON_DECLIC(jeu):
        fort = indice == "retard" and repere[2] >= 4
        if fort or conseil:
            return Indice("declic", (745 if conseil else 495) if fort else 430,
                          .77 if fort else .56, "La situation suggère un déclic avant cette réaction.")
    if conseil and attente and DEBUT.match(texte) and _declic(texte) and "?" not in texte:
        return Indice("declic", 370, .56, "Essayer un temps avant la réaction annoncée à voix haute.")
    if attente and indice == "silence" and conseil:
        return Indice("silence", 760, .62, "Essayer un blanc pour faire sentir l’absence de réponse.")
    if attente and CHUTE(jeu):
        return Indice("chute", 525 if conseil else 370, .82, "Détacher la chute de sa préparation.")
    if conseil and (indice == "chute" or (bref and PINCEMENT(jeu) and ton == "ironique")):
        return Indice("chute", 335, .57, "Essayer un temps avant cette réplique sèche.")
    if attente and PAUSE(jeu):
        return Indice("pause", 345 if conseil else 275, .82, "Marquer le bref temps demandé.")
    if (attente and (commence_bas or (conseil and indice == "confidence" and not ligne.get("ton")))
            and not NON_BAS(jeu) and direction(avant)[0] != "confidence"
            and ligne.get("_dernier_ton") != "confidence"):
        if ton == "confidence" and not BAS(jeu) and not ligne.get("ton") and not conseil:
            return None
        return Indice("confidence", (390 if meme else 310) if conseil else (325 if meme else 240),
                      .83 if BAS(jeu) or ligne.get("ton") else .60, "Marquer le passage à la confidence.")
    if rempli or (pause_jouee and (debit == "hésitant" or HESITE(jeu))):
        if meme or (not pause_jouee and not SUSPENS.search(texte[:18]) and not HESITE(jeu) and not conseil):
            return None
        return Indice("hesitation_jouee", 155 if conseil else 220, .86 if pause_jouee else .71,
                      "Éviter de doubler l’hésitation déjà audible." if pause_jouee else
                      "Laisser l’hésitation commencer avec les mots.", True)
    if attente and not NON_HESITE(jeu) and (HESITE(jeu) or (conseil and ligne.get("rythme") == "hésitant")):
        if SUSPENS.search(texte[5:]) and not AVANT(jeu):
            return None
        return Indice("hesitation", 350 if conseil else 265, .81 if HESITE(jeu) else .57,
                      "Ménager un temps pour chercher ses mots.")
    return None
