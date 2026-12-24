"""Lire un échange, y compris les reprises du même rôle et les signes d'écoute."""
from __future__ import annotations

from dataclasses import dataclass, replace
import re

from .indices import Adresses, Ecrit, MOT, contient, demande, lire_jeu, mots, simple
from .palette import LECTURES, PAR_TON, RYTHMES


@dataclass
class Echange:
    relation: str = ""
    nieur: str = ""
    preuve: bool = False
    origine: int = 0

    def oublier(self):
        self.nieur, self.preuve = "", False


@dataclass(frozen=True)
class Fiche:
    i: int
    p: str
    partenaire: str | None
    precedente: int | None
    relation: str
    intention: str
    but: str
    consigne: str
    debut: str
    fin: str
    pivot: str
    charniere: int
    jeu_debut: str
    jeu_fin: str
    ton: str
    rythme: str
    ecrit: Ecrit
    libre: bool
    priorite: int

    def public(self):
        return dict(i=self.i, p=self.p, partenaire=self.partenaire, precedente=self.precedente,
                    relation=self.relation, intention=self.intention, but=self.but, consigne=self.consigne,
                    courbe=dict(debut=self.debut, fin=self.fin, pivot=self.pivot))


PIEGE = (r"pieg\w*|se trahi\w*|se denonc\w*|se vend\w*|vend la meche|gaffe|"
         r"demasqu\w*|devoil\w*|mentir|mensonge\w*|il ment|elle ment|nie|pris en faute|"
         r"flagrant delit|cache (?:quelque chose|un secret)|grill[e]\w*")
ACCUSATION = r"c'est (?:toi|vous) qui|qu'as-tu fait|qui a|pourquoi (?:t'as|tu as|vous avez)|tu m'as menti|tu mens|tu te moques"
DENI = (r"pas moi|(?:j'ai|je n'ai) rien (?:fait|dit|pris|touche|ouvert|casse|envoye|vole)|"
        r"j'y suis pour rien|je n'y suis pour rien|je (?:n')?y etais pas|je nie|c'est faux|absolument pas")
CONTRADICTION = r"pourtant|alors pourquoi|comment (?:tu expliques|vous expliquez)|t'es sur|tu es sur|sur (?:ta|ton|tes|toi)|(?:je|on) t'a(?:i)? vu|c'est ecrit|c'est marque|tu viens de|tu n'as pas vu"
GAFFE = r"mince|zut|oups|merde|flute|la boulette|je suis (?:fait|grille)\w*|tu m'as eu\w*|touche|bien vu|j'avoue|c'est vrai|ah (?:ben |bah )?oui|oh non|ah non"
MAUVAISE = (r"rat[e]\w*|foutu\w*|perdu\w*|tombe\w* en panne|en (?:retard|panne)|"
            r"casse\w*|oublie\w*|bloque\w*|coince\w*|annule\w*|abime\w*|renverse\w*|"
            r"manque\w*|recal[e]\w*|rate|plante\w*|incident|(?:plus|pas) de|ne marche (?:plus|pas)|"
            r"il pleut|s'est trompe\w*|me suis trompe\w*|on a loupe|encore (?:une|un|en)|"
            r"marche pas|fonctionne pas|mauvais\w*|inonde\w*|vole\w*")
BONNE = (r"reussi\w*|gagne\w*|retrouve\w*|sauve\w*|accepte\w*|obtenu\w*|admis\w*|"
         r"embauche\w*|ca y est|bonne nouvelle|bonne sante|va bien|on s'en sort|il est sain et sauf")
GRAVE = r"deces|(?:est|sont) mort\w*|maladie|cancer|accident grave|deuil|hospitalis\w*|perdu (?:mon|ma|son|sa) (?:pere|mere|bebe|fils|fille)"
FELICITATION = r"genial\w*|super|formidable|magnifique|bravo|parfait\w*|merveilleux|quelle chance|impeccable|chouette|trop bien|tres fort|splendide|excellent\w*|ca tombe bien|fantastique|bien joue|quel talent"
INTIME = r"je t'aime|j't'aime|tu me manques|tu vas me manquer|je tiens a toi|je pensais a toi|je suis fier\w* de toi|moi aussi je t'aime"
SOUTIEN = r"t'en fais pas|ne t'en fais pas|t'inquiete|ne t'inquiete pas|tout va bien|ca va aller|ca va s'arranger|je suis la pour toi|je reste avec toi|c'est pas grave"
ENTENDU = r"(?:m+h*m*|h+m+|hum|mm+|mh+m+|ouais ouais|han han)"
REPRISE = r"enfin|ou plutot|je veux dire|non attends?|pardon|excuse[- ]moi|non en fait|en fait non|non je"
LANCEMENT = r"^(?:ah|oh|ben|bah|euh|heu|bon|non|ouais|oui)\b"
NU = re.compile(r"[^\w]+", re.UNICODE)


def _nu(s):
    return NU.sub(" ", s).strip()


def _ennui(phrase):
    return (contient(phrase, MAUVAISE)
            and not contient(phrase, r"pas (?:perdu|oublie|casse|rate|en retard)|plus en panne|aucun souci|pas de probleme|pas de souci"))


def _ressenti(t):
    """Repérer ce que la personne dit ressentir elle-même, hors citations."""
    if re.search(r'[«»"]', t) or demande(t):
        return ""
    if contient(t, r"j'ai (?:un peu |tres |tellement |si |vraiment )?peur|j'ai la trouille|je panique|je tremble de peur"):
        return "peur"
    if contient(t, r"j'ai (?:un peu |tellement |si |vraiment )?honte|je sais plus ou me mettre"):
        return "embarras"
    if contient(t, r"j'en ai marre|j'en peux plus|je n'en peux plus"):
        return "impatience"
    m = re.search(r"\b(?:je suis|j'suis|je me sens|nous sommes|on est)\s+"
                  r"(?:(?:un peu|trop|tres|tellement|vraiment|si|super|completement)\s+)*"
                  r"(aux anges|en colere|en rage|mal a l'aise|furieu\w*|joyeu\w*|heureu\w*|"
                  r"ravi(?:e|es|s)?|content(?:e|es|s)?|inquiet\w*|soulag\w*|panique\w*|terrifi\w*|"
                  r"decu\w*|triste\w*|gene(?:e|es|s)?|desole\w*)\b", t)
    if not m:
        return ""
    humeur = m[1]
    if contient(humeur, r"desole\w*"):
        return "embarras"
    return lire_jeu(humeur).intention


def _action(texte, avant, ancien, meme, mot, contexte, echange, p, ecrit, suite):
    """Décrire l'action entre les interlocuteurs, avant de choisir le timbre de jeu."""
    court = len(mots(texte)) <= 5
    question = demande(texte)
    question_recue = demande(avant) and not meme
    nu = _nu(texte)
    surpris = contient(texte, GAFFE) or nu in {"ah", "oh", "eh ben", "ah d accord", "bon d accord"}
    soupcon = contient(contexte, PIEGE) and not contient(contexte, r"sans mentir|aucun piege|pas (?:un|de) piege")
    innocence = echange.nieur == p and echange.preuve
    complicite = echange.relation == "proches"
    intention = ecrit.intention
    if re.fullmatch(ENTENDU, nu):
        return "ecouter"
    if intention:
        # Une adresse ou un mode de voix explicites peuvent se superposer à une action.
        if intention == "dire":
            return "demander" if question else "repondre" if question_recue else "dire"
        if intention == "embarras" and surpris and not question:
            return "declic"
        return intention
    if contient(texte, r"chut|moins fort|baisse la voix|ils vont (?:nous|t')?entendre"):
        return "secret"
    if ancien == "secret" and contient(avant, r"chut|moins fort|baisse la voix") and not meme and court:
        return "secret"
    if contient(texte, INTIME):
        return "avouer" if contient(contexte, r"n'ose\w*|pud\w*|jamais su|mal a|honte|embarras\w*") else "tendre"
    if contient(texte, SOUTIEN) and not question:
        return "rassurer"
    if contient(texte, r"ouf|quel soulagement|heureusement|tant mieux") or (
            mot in {"peur", "alerte", "fragile"} and (ancien == "rassurer" or contient(avant, BONNE))
            and court and not question and contient(texte, r"ah|oh|merci|bon|bien")):
        return "soulagement"
    sentiment = _ressenti(texte)
    if sentiment:
        return sentiment
    if contient(texte, r"au secours|j'arrive (?:pas|plus) a respirer|on va (?:tous )?mourir"):
        return "peur"
    if question and contient(texte, r"tu (?:vas|te sens) bien|ca va|qu'est-ce (?:qu'il y a|qui se passe)|t'as mal|t'es ou|vous allez bien"):
        if (ancien in {"peur", "fragile", "sanglot", "deception"} or _ennui(avant)
                or contient(avant + " " + contexte, GRAVE + r"|peur|inquiet\w*|danger|urgence|dispar\w*")):
            return "alerte"
    if court and contient(texte, FELICITATION):
        if contient(avant, GRAVE):
            return "maitrise"
        if (_ennui(avant) or contient(texte, r"manquait plus que ca|vraiment malin|super encore")
                or contient(contexte, r"ironi\w*|sarcas\w*|pince[ -]sans[ -]rire")):
            return "ironie"
        if contient(avant, BONNE) or "!" in texte:
            return "sourire"
    if contient(texte, r"tres drole|t'es malin") and (ancien in {"ironie", "taquiner", "preuve"} or _ennui(avant)):
        return "taquiner" if complicite and not _ennui(avant) else "ironie"
    if contient(texte, r"arrete|ca suffit|j'en ai marre|laisse-moi|fous-moi la paix|tais-toi|depeche-toi") and "!" in texte:
        return "impatience"
    if court and surpris and not question and (innocence or (soupcon and not suite) or
            (ancien in {"preuve", "conclure", "rectifier"} and not meme)):
        return "declic"
    if contient(texte, DENI) or (question_recue and nu in {"non", "ben non", "moi non", "moi jamais", "mais non", "pas du tout", "jamais"}
                                and (contient(avant, ACCUSATION) or soupcon)):
        return "nier"
    if echange.nieur and echange.nieur != p and not meme:
        if not echange.preuve and (soupcon or contient(texte, CONTRADICTION)):
            return "preuve"
        if echange.preuve and court and (nu in {"de rien", "voila", "exactement", "je sais", "c est bien ca"}
                                      or (not suite and not question)):
            return "conclure"
    if innocence and court and (question or nu in {"merci", "d accord", "ah oui", "oui", "ok"}):
        return "innocence"
    if not meme and soupcon and question and not echange.nieur and (not avant or contient(texte, ACCUSATION)):
        return "sonder"
    if contient(texte, r"desol[e]\w*|excusez-moi|pardonne-moi|c'est ma faute|je me suis trompe\w*") and not question:
        return "embarras"
    if re.match(r"^(?:euh|heu|ben|bah)\b", texte) and ("…" in texte or "..." in texte or contient(texte, r"je sais pas|je voulais")):
        return "embarras" if ancien in {"preuve", "sonder", "impatience", "colere"} else "esquiver"
    if meme and re.match(r"^(?:" + REPRISE + r")\b", nu):
        return "rectifier"
    if contient(texte, r"j'ai (?:meme )?pas|j'y peux rien|j'ai rien|mais enfin|mais non") and "!" in texte:
        return "protester"
    if question and not meme and avant and (
            (_nu(avant) == nu and len(nu) > 4) or contient(texte, r"quoi|pardon|comment ca|c'est vrai|serieux|vraiment|tu plaisantes|t'es sur")):
        return "surprise" if contient(avant, BONNE) or "?!" in texte else "verifier"
    if not question and soupcon and not suite and echange.nieur and echange.nieur != p and court and avant:
        return "conclure"
    if not question and nu in {"oui", "oui oui", "ouais", "ok", "d accord", "bien sur", "entendu", "ca marche"}:
        return "accepter" if not question_recue or contient(avant, r"tu (?:peux|veux|viens)|vous (?:pouvez|voulez|venez)|on (?:se|va)") else "repondre"
    if not question and nu in {"non", "non non", "pas aujourd hui", "non merci", "pas cette fois"}:
        return "refuser"
    if not question and nu in {"merci", "merci bien", "merci beaucoup", "je te remercie"}:
        return "remercier"
    if nu in {"bonjour", "allo", "coucou", "salut", "bonsoir"}:
        return "accueillir"
    if meme:
        return "demander" if question else "continuer"
    if question:
        return "verifier" if avant and court and ancien in {"dire", "preciser", "repondre"} else "demander"
    if question_recue:
        return "preciser" if contient(avant, r"quoi|qui|comment|quand|quel\w*|ou|la|combien|pourquoi") else "repondre"
    if echange.relation in {"vouvoiement", "professionnel"} and contient(texte, r"bonjour|veuillez|je vous remercie|monsieur|madame"):
        return "courtoisie"
    return "dire"


def _depart_fin(ecrit, intention, texte):
    if ecrit.depart:
        return ecrit.depart, ecrit.intention
    if intention == "declic" and re.match(LANCEMENT, texte) and len(mots(texte)) > 1:
        return "surprise", intention
    if (intention in {"avouer", "deception", "embarras", "retenir_rire"} and len(mots(texte)) >= 5
            and re.search(r"[….!?]\s+\w|\b(?:mais|enfin|sauf|pourtant)\b", texte)):
        return ("esquiver" if intention == "avouer" else "dire"), intention
    # Une opposition dans les mots suffit seulement si la deuxième proposition
    # apporte une couleur identifiable. Aucun changement imposé à chaque virgule.
    if not ecrit.intention:
        moities = re.split(r"\b(?:mais|sauf que|pourtant)\b", texte, maxsplit=1)
        if len(moities) > 1 and len(mots(moities[0])) >= 2:
            a, b = moities
            premiere, seconde = _ressenti(a), _ressenti(b)
            if seconde:
                return premiere or ("rassurer" if contient(a, SOUTIEN) else "dire"), seconde
            if contient(b, r"j'ai peur|je m'inquiete|je ne suis pas rassure\w*"):
                return "rassurer" if contient(a, SOUTIEN) else "dire", "peur"
            if contient(b, r"ca suffit|j'en ai marre|y en a marre"):
                return "dire", "impatience"
            if contient(b, SOUTIEN):
                return premiere or "dire", "rassurer"
            if contient(b, INTIME):
                return "dire", "avouer"
            if _ennui(b) and contient(a, FELICITATION):
                return "sourire", "deception"
    return intention, intention


def _pivot(texte, jeu, accent):
    groupes = list(MOT.finditer(texte))
    if len(groupes) < 2:
        return "", 0
    repere = re.search(r'\b(?:sur|au mot|des le mot|a partir de)\s+(?:le mot )?[«“"]([^»”"]{1,36})[»”"]', jeu)
    consigne = repere[1] if repere else accent
    if consigne and not contient(jeu, r"sans appuyer|pas appuyer|sans insister|pas insister"):
        cible = mots(simple(consigne))
        sequence = [simple(g[0]) for g in groupes]
        indices = [k for k in range(len(sequence)) if sequence[k:k + len(cible)] == cible]
        if cible and len(indices) == 1:
            k = indices[0]
            debut, fin = groupes[k].start(), groupes[k + len(cible) - 1].end()
            return texte[debut:fin], debut
    # On garde le mot avec ses propres apostrophes, accents et majuscules.
    lieux = []
    for k, mot in enumerate(groupes[1:], 1):
        ponctuation = texte[groupes[k - 1].end():mot.start()]
        charniere = simple(mot[0]) in {"mais", "enfin", "sauf", "pourtant", "finalement", "pardon"}
        poids = (5 if "…" in ponctuation or "..." in ponctuation else
                 4 if charniere and k >= 2 else 3 if re.search(r"[.?!—]", ponctuation) else
                 1 if "," in ponctuation or charniere else 0)
        if poids:
            lieux.append((poids, -abs(2 * k - len(groupes)), -k))
    if contient(jeu, r"dernier mot") and not contient(jeu, r"sans appuyer|pas appuyer"):
        cible = groupes[-1]
    elif contient(jeu, r"derniers mots|a la fin|sur la fin"):
        cible = groupes[-2 if len(groupes) > 4 else -1]
    elif lieux:
        cible = groupes[-max(lieux)[2]]
    elif len(groupes) >= 5:
        cible = groupes[len(groupes) // 2]
    else:
        return "", 0
    return cible[0], cible.start()


def _fonder(intention, nom, relation, ancien, partenaire):
    lecture = LECTURES[intention]
    but, consigne = lecture.but, lecture.consigne
    if relation in {"professionnel", "vouvoiement"}:
        but = {
            "embarras": "Sauver la face devant {nom} sans perdre les formes.",
            "ironie": "Faire sentir ton désaccord à {nom} en restant courtois.",
            "declic": "Rester digne devant {nom} après ta gaffe.",
            "repondre": "Donner à {nom} une réponse claire et polie.",
            "demander": "Obtenir une réponse précise de {nom} avec tact.",
        }.get(intention, but)
        if intention in {"declic", "embarras"}:
            consigne = "Garde un ton poli. Seule la fin vacille."
    elif relation == "proches":
        but = {
            "ironie": "Faire sourire {nom} de votre mésaventure.",
            "embarras": "Oser répondre à {nom} malgré la gêne.",
            "demander": "Faire parler {nom} en confiance.",
            "tendre": "Rester proche de {nom} avec des mots ordinaires.",
        }.get(intention, but)
    if intention == "rassurer" and ancien in {"peur", "alerte", "fragile"}:
        but = "Aider {nom} à retrouver son calme."
    elif intention == "protester" and ancien in {"preuve", "sonder", "ironie", "taquiner"}:
        but = "Retourner le reproche à {nom}."
    elif intention == "repondre" and ancien == "demander" and relation == "proches":
        but = "Répondre à {nom} comme d’habitude."
    elif intention == "preciser" and ancien == "verifier":
        but = "Lever le doute de {nom}."
    elif intention == "dire" and ancien == "ecouter":
        but = "Reprendre ton récit devant {nom}."
    if not partenaire:
        nom = "l’autre"
    but = but.format(nom=nom)
    return re.sub(r"\bde (?=[AEIOUYÉÈÊËÀÂÎÏÔÛÙaeiouyéèêëàâîïôûù])", "d’", but), consigne


def _priorite(intention, depart, arrivee, texte, explicite):
    if depart != arrivee and len(mots(texte)) >= 3:
        return 5
    if intention in {"declic", "colere", "contenir", "donner_change", "eclat", "sanglot", "retenir_rire", "peur", "joie"}:
        return 4
    if intention in {"ironie", "preuve", "embarras", "avouer", "fragile", "soulagement", "deception"}:
        return 3
    if explicite and intention in {"protester", "taquiner", "alerte", "impatience", "surprise"}:
        return 2
    return 0


def analyser(scene):
    if not isinstance(scene, dict) or not isinstance(scene.get("lines"), list):
        raise ValueError("Une scène avec une liste de répliques est attendue.")
    lignes = scene["lines"]
    for i, l in enumerate(lignes, 1):
        if (not isinstance(l, dict) or l.get("p") not in ("I", "L", "M") or
                not isinstance(l.get("text"), str) or not l["text"].strip() or
                not isinstance(l.get("jeu", ""), str) or l.get("i", i) != i):
            raise ValueError(f"Réplique {i} illisible ou mal numérotée.")
    adresses = Adresses(scene)
    resultats, memoire, personnes, deja_parle = [], {}, {}, set()
    avant = derniere = None
    audition = contient(adresses.context, r"essais independants|repliques independantes|lectures independantes")
    for i, l in enumerate(lignes, 1):
        p = l["p"]
        if audition:
            avant = derniere = None
            memoire.clear()
            personnes.clear()
        partenaire = None if audition else adresses.destinataire(
            lignes, i - 1, avant, derniere.partenaire if derniere else None)
        pivot = frozenset((p, partenaire))
        etat = memoire.setdefault(pivot, Echange())
        if etat.nieur and i - etat.origine > 7:
            etat.oublier()
        texte = simple(l["text"])
        jeu = simple(l.get("jeu", ""))
        etat.relation = adresses.lien(p, partenaire, texte, jeu, etat.relation)
        ecrit = lire_jeu(jeu)
        ton = l.get("ton") if l.get("ton") in PAR_TON else ""
        rythme = l.get("rythme") if l.get("rythme") in RYTHMES else ""
        precedent = simple(avant["text"]) if avant else ""
        ancien = derniere.intention if derniere else ""
        meme = bool(avant and p == avant["p"])
        moi = personnes.get((pivot, p))
        reaction = bool(l.get("ecoute"))
        if moi and i - moi.i > 5:
            moi = None
        if (not audition and not (jeu or reaction) and p not in deja_parle and
                adresses.ouverture[p] and not contient(texte, r"chut|moins fort")):
            ecrit = adresses.ouverture[p]
        if (not ton and ((moi and moi.ton == "confidence") or ancien == "secret") and
                ecrit.intention in ("", "maitrise") and
                contient(jeu, r"toujours a voix basse|discretement|encore a voix basse") and
                not contient(jeu, r"ne \w+ pas|sans|pas de")):
            ecrit = replace(ecrit, intention="secret")
        cle = "ecouter" if reaction else _action(
            texte, precedent, ancien, meme, moi.intention if moi else "", adresses.context,
            etat, p, ecrit, i < len(lignes))
        if (moi and not reaction and len(mots(texte)) >= 2 and
                _nu(texte) == _nu(simple(lignes[moi.i - 1]["text"])) and
                "!" in texte and "!" not in lignes[moi.i - 1]["text"] and
                not (ton or jeu or audition or moi.ton == "confidence")):
            cle = "impatience"
        # Une commande positive écrite prime sur la lecture du contexte. Un jeu
        # libre non reconnu est laissé à la régie existante sans l'interpréter.
        libre = bool(jeu and not (ecrit.intention or ecrit.allure or ton))
        if libre and l.get("direction", {}).get("ton") in PAR_TON:
            cle = PAR_TON[l["direction"]["ton"]]
        depart, arrivee = _depart_fin(ecrit, cle, texte)
        if reaction:
            depart = arrivee = "ecouter"
        if len(mots(texte)) < 2 and depart != arrivee:
            depart = arrivee = cle
        if ton and ton not in {LECTURES[depart].ton, LECTURES[arrivee].ton} and not reaction:
            if not (ecrit.intention and (ton, cle) in {
                    ("agacement", "contenir"), ("sourire", "retenir_rire"),
                    ("sourire", "donner_change"), ("professionnel", "donner_change"),
                    ("tendre", "embarras"), ("conversation", "innocence"),
                    ("retenue", "ironie"), ("doute", "embarras")}):
                depart = arrivee = PAR_TON[ton]
        cle = arrivee if arrivee != "dire" or depart == "dire" else depart
        lecture = LECTURES[cle]
        defaut = l.get("direction", {})
        effectif = ton or lecture.ton
        cadence = rythme or ecrit.allure or lecture.rythme
        if libre:
            effectif = ton or defaut.get("ton", effectif)
            cadence = rythme or defaut.get("rythme", cadence)
        but, consigne = _fonder(cle, adresses.noms.get(partenaire, ""), etat.relation, ancien, partenaire)
        mot, charniere = _pivot(l["text"], jeu, l.get("accent")) if depart != arrivee else ("", 0)
        a, b = LECTURES[depart].ton, LECTURES[arrivee].ton
        if a == b:
            a = b = effectif
        if depart != arrivee and cle != "declic":
            consigne = _transition(depart, arrivee, mot)
        elif (rythme or ecrit.allure) and cadence != lecture.rythme:
            if lecture.rythme == "hésitant" and cadence in ("vif", "coulé"):
                consigne = {
                    "embarras": "Parle d’un trait, la gêne serre juste la voix.",
                    "esquiver": "Enchaîne les mots pour éviter de répondre.",
                    "avouer": "Laisse sortir l’aveu d’un seul souffle.",
                }.get(cle, consigne)
            if lecture.rythme == "vif" and cadence in ("posé", "hésitant"):
                consigne = {
                    "peur": "Garde ton débit. Ta voix tremble un peu.",
                    "alerte": "L’inquiétude passe dans la voix, mot après mot.",
                    "rectifier": "Reprends le mot avec précaution.",
                    "protester": "Détache le reproche en gardant la voix ferme.",
                    "nier": "Dis-le comme une évidence.",
                }.get(cle, consigne)
        priorite = 0 if libre or reaction else _priorite(cle, depart, arrivee, texte, ecrit.intention == cle)
        fiche = Fiche(i=i, p=p, partenaire=partenaire, precedente=derniere.i if derniere else None,
                      relation=etat.relation, intention=cle, but=but, consigne=consigne,
                      debut=a, fin=b, pivot=mot, charniere=charniere, jeu_debut=depart, jeu_fin=arrivee,
                      ton=effectif, rythme=cadence, ecrit=ecrit, libre=libre, priorite=priorite)
        resultats.append(fiche)
        if reaction:
            continue
        deja_parle.add(p)
        if cle == "nier":
            etat.nieur, etat.origine, etat.preuve = p, i, False
        elif cle == "preuve":
            etat.preuve = True
        elif cle == "declic":
            etat.oublier()
        avant, derniere = l, fiche
        personnes[pivot, p] = fiche
    return resultats


GESTES = {
    "conversation": "voix naturelle", "sourire": "sourire audible", "retenue": "voix contenue",
    "surprise": "surprise", "doute": "hésitation", "ironique": "pointe d’ironie",
    "agacement": "impatience", "fragile": "voix fragile", "tendre": "douceur",
    "professionnel": "ton poli", "confidence": "chuchotement", "appel": "voix projetée",
}
NUANCES = {
    "peur": "peur dans le souffle", "alerte": "inquiétude", "sanglot": "larmes dans la voix",
    "declic": "gêne soudaine", "embarras": "gêne contenue", "deception": "déception",
    "soulagement": "soulagement", "colere": "colère franche", "contenir": "colère rentrée",
    "retenir_rire": "rire retenu", "avouer": "tendresse pudique", "eclat": "rire spontané",
    "joie": "joie franche", "ironie": "ironie discrète",
    "donner_change": "sourire de façade",
}


def nuance(cle):
    return NUANCES.get(cle, GESTES[LECTURES[cle].ton])


def _transition(debut, fin, mot):
    lieu = f" sur « {mot} »" if mot and len(mot) <= 21 else ""
    return f"{nuance(debut).capitalize()}, puis {nuance(fin)}{lieu}."
