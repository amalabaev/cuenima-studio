"""Lecture prudente des didascalies et des changements d'adresse en français."""
from __future__ import annotations

from dataclasses import dataclass
import re
import unicodedata


def simple(s: str) -> str:
    """Clé de lecture seulement. Ne sert jamais à fabriquer le texte vocal."""
    s = s.casefold().replace("’", "'").replace("œ", "oe").replace("‑", "-")
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


MOT = re.compile(r"[^\W_]+(?:[-'’‑][^\W_]+)*")


def mots(texte):
    return MOT.findall(texte)


def contient(s, regex):
    return bool(re.search(r"\b(?:" + regex + r")\b", s))


def demande(s):
    return bool(re.search(r"\?[!?…»'\".\s]*$", s))


def _affirme(s, motif):
    """Retirer les mentions explicitement niées, sans annuler la proposition suivante."""
    for m in re.finditer(r"\b(?:" + motif + r")\b", s):
        avant = re.split(r"[,.;!?]|\b(?:mais|puis|pourtant|enfin)\b", s[:m.start()])[-1]
        # « Elle ne crie pas », « sans aucun rire », « pas d'ironie ».
        if re.search(r"\b(?:ne|n')\s*$", avant) and re.match(r"\s+(?:(?:vraiment|surtout|presque|absolument)\s+)?(?:pas|jamais|plus)\b", s[m.end():]):
            continue
        if re.search(r"\b(?:sans|ni|pas|aucun\w*|evite\w*|interdit\w*|jamais)"
                     r"(?:\s+(?:un|une|le|la|de|du|des|se|avoir|etre|aucun\w*|petit\w*|"
                     r"moindre|soupcon|ombre|trop|vraiment|laisser|paraitre|du tout|en|plus|aussi|parler|dire|a))*(?:\s+| [dls]')$", avant):
            continue
        return True
    return False


_CHUCHOTER = (r"chuchot\w*|murmur\w*|tout bas|a l'oreille|a peine un souffle|en confidence|"
              r"voix tres basse|en secret|couvrant le micro|confiait un secret")
_CRIER = r"cri(?:e|er|ee|ant|s)|interpell\w*|projet\w*|de loin|hausse la voix|appelle au loin|autre piece|a distance|depuis l'autre cote"
_RIRE = r"ri(?:t|re|ant|gol\w*)|souri\w*|amus\w*|joyeu\w*|joie|ravi(?:e|es|s)?|heureu\w*|enjou\w*|content(?:e|es|s)?"
_EXPLICITE = (
    ("sanglot", r"sanglot\w*|en larmes|fond en pleurs|pleure a chaudes larmes|eclate en pleurs"),
    ("fragile", r"gorge (?:se )?serr\w*|larmes|pleur\w*|chagrin|trist\w*|pincement|voix (?:fragile|brisee|tremblante|se brise|tremble)|au bord de craquer|essaie de ne pas pleurer"),
    ("peur", r"paniqu\w*|terrif\w*|terroris\w*|apeur\w*|effray\w*|peur|effroi|epouvante\w*|angoiss\w*"),
    ("retenir_rire", r"ret\w* (?:de |son |un |le |la |l'|une |petit )*(?:ri\w*|sourire)|(?:rire|sourire) (?:contenu|retenu|reprime|etouffe)|reprime (?:son|un) rire|a peine un sourire"),
    ("eclat", r"eclat\w* de rire|fou rire|rit aux eclats|rire (?:de joie|franc|lui echappe)|ne peut pas s'empecher de rire"),
    ("joie", r"(?:deborde|eclate|explose|saute|ivre) de joie|euphor\w*|joie (?:immense|franche|intense|eclatante|debordante)|aux anges|fou de joie|folle de joie|jubile"),
    ("soulagement", r"soulag\w*|rassuree?|reprend (?:son )?souffle|se detend|relach\w*"),
    ("declic", r"roug\w* (?:lui monte|de honte)|(?:compren\w*|realis\w*|percute) (?:trop tard|enfin|soudain|sa gaffe)|pris en (?:faute|flagrant delit)|vient de se trahir|grill[e]\w*"),
    ("embarras", r"gene(?:e|s|es)?|embarras\w*|mal a l'aise|maladroit\w*|perd (?:ses moyens|contenance)|ne sait pas repondre|fuit (?:son|le) regard|pris de court|rougit|honte"),
    ("esquiver", r"gagner du temps|esquiv\w*|meuble|cherche ses mots|se derobe|invent\w* (?:une |son )?excuse"),
    ("rectifier", r"se repren\w*|se ravise|se corrig\w*|se rattrap\w*"),
    ("preuve", r"souligne (?:le|un) detail|met (?:le|la|son|sa) \w+ devant le fait accompli|constate l'evidence"),
    ("conclure", r"fait le calcul|laisse \w+ (?:faire le calcul|comprendre|deviner)|chute seche|constat tres simple|triomphe discret"),
    ("sonder", r"tendre un piege|piege|faussement innocent\w*|mine de rien|fait mine de|feint\w* l'innocence"),
    ("innocence", r"premier degre|sans (?:aucun )?second degre|ne voit rien venir|sans se mefier|naive?|innocem\w*"),
    ("ironie", r"ironi\w*|pince[ -]sans[ -]rire|sarcas\w*|second degre|mordant\w*|pique|cyniqu\w*"),
    ("taquiner", r"taquin\w*|malic\w*|moqueu\w*|complice\w*|se moque"),
    ("contenir", r"colere (?:rentree|contenue|froide)|contient (?:son agacement|sa colere)|serre les dents|ravale sa colere|fulmine en silence"),
    ("colere", r"furieu\w*|furie|explo\w* de (?:colere|rage)|enrage\w*|hors de (?:lui|soi|ses gonds)|colere|rage"),
    ("protester", r"protest\w*|sur la defensive|outr\w*|se defend|reproche"),
    ("impatience", r"impatien\w*|agac\w*|enerv\w*|irrit\w*|excede\w*|exaspere\w*|perd patience|insiste"),
    ("deception", r"decu\w*|deception|depit\w*|desabus\w*|deconfit\w*|vexe\w*|encaisse|se degonfle|perd son sourire"),
    ("maitrise", r"se retient|contien\w*|retenu\w*|reprend contenance|froid\w*|glacial\w*|impassible|de marbre|sech[ee]?|ton sec|dissimule|garde son calme|se referme"),
    ("avouer", r"aveu|avoue|pud(?:ique|eur)|ose (?:enfin )?dire|courage a deux mains|se confie"),
    ("rassurer", r"reconfort\w*|rassur(?:er|ant\w*)|apaise\w*|consol\w*|precaution|epargne la suite"),
    ("alerte", r"inquiet\w*|se fait du souci|s'inquiete|craint\w*|preoccup\w*|anxieu\w*|nerveu\w*|stresse\w*"),
    ("surprise", r"surpris\w*|stupef\w*|incredul\w*|etonne\w*|choqu\w*|sursaute|n'en revient pas|deconcert\w*|interloqu\w*"),
    ("sourire", _RIRE),
    ("tendre", r"tendresse|tendre|doux|douce\w*|bienveill\w*|affect\w*|touche\w*|emu\w*|emotion|boulevers\w*|se rechauffe|se radoucit|s'adoucit"),
    ("courtoisie", r"profession\w*|politesse|poli(?:e|ment)?|courtois\w*|formel\w*"),
    ("verifier", r"hesit\w*|perplex\w*|doute|cherche a comprendre"),
    ("ecouter", r"suit le recit|laisse (?:\w+ )?parler|a l'ecoute|acquiesc\w*"),
    ("dire", r"factuel\w*|neutre|banal\w*|naturel\w*|ordinaire|concret\w*|expliqu\w*|premier degre|voix normale|se calme|revient au calme|sans (?:aucune? )?(?:ironie|emotion|effet)"),
)


def _indication(s):
    if not s:
        return ""
    if contient(s, r"neutre|sans (?:aucune? )?(?:emotion|intention|effet)|au premier degre|sans (?:aucun )?second degre"):
        return "dire"
    if _affirme(s, _CHUCHOTER):
        return "secret"
    if _affirme(s, r"cri\w* de (?:rage|colere)|hurl\w* de (?:rage|colere)"):
        return "colere"
    if _affirme(s, _CRIER):
        return "appeler"
    if _affirme(s, r"voix basse") and contient(s, r"micro|oreille|cache|cacher|discret\w*|secret|complice|malici\w*|pour \w+ seul\w*"):
        return "secret"
    masque = contient(s, r"cach\w*|dissimul\w*|masqu\w*|raval\w*|retient|reprim\w*|ne laisse pas paraitre|"
                      r"sans (?:laisser (?:voir|paraitre)|trahir)|ne pas laisser (?:voir|paraitre)|ne le montre pas")
    if (_affirme(s, r"sourire (?:force|de facade|crispe)|feint (?:la joie|l'enthousiasme)|faussement joyeu\w*")
            or (masque and _affirme(s, r"derriere (?:un|son) sourire|en souriant|avec le sourire"))):
        return "donner_change"
    if masque and contient(s, r"colere|agacement|rage|irritation"):
        return "contenir"
    if masque and contient(s, r"peur|panique|joie|angoisse"):
        return "maitrise"
    if _affirme(s, r"colere|furi\w*|agac\w*|enerv\w*|exaspere\w*") and contient(s, r"sans (?:crier|elever la voix)|reten\w*|conten\w*|contien\w*|rentree|froide|garde son calme"):
        return "contenir"
    if _affirme(s, r"colere|irritation") and contient(s, r"un peu|leger\w*|un brin|une pointe"):
        return "impatience"
    if _affirme(s, r"gene\w*|embarras\w*|hesit\w*") and _affirme(s, r"tendresse|tout doucement|pudeur|ose enfin|avoue"):
        return "avouer"
    if _affirme(s, r"proteste\w*|sur la defensive") and contient(s, r"tout de suite|immediat\w*|vite|vivement"):
        return "protester"
    if _affirme(s, r"pique|ironi\w*|moqueu\w*") and _affirme(s, r"petit sourire|souri\w*|amuse\w*|petit rire"):
        return "taquiner"
    if _affirme(s, r"emu\w*|touch[e]\w*|tendresse") and _affirme(s, r"un petit rire|petit soupir|souri\w*|joie|complice") and not contient(s, r"eclate|soulage\w*"):
        return "tendre"
    for intention, motif in _EXPLICITE:
        if _affirme(s, motif):
            return intention
    if _affirme(s, r"voix basse|baisse la voix|a mi-voix|ton bas"):
        return "maitrise"
    if contient(s, r"(?:pas|sans|jamais|aucun\w*) (?:de |d'|aucun\w* )?(?:chuchot\w*|iron\w*|souri\w*|ri(?:re|t)|cri\w*|hurl\w*|colere|hesit\w*)|ne (?:chuchot\w*|cri\w*|ri\w*|souri\w*) pas"):
        return "dire"
    # Si l'émotion a été écartée explicitement, la détection plus sommaire
    # de la régie ne doit pas la réintroduire. Les indices positifs priment.
    if contient(s, r"ne|n'|pas|sans|jamais|aucun\w*|evite\w*|interdit\w*") and (
            contient(s, _CHUCHOTER) or contient(s, _CRIER) or
            any(contient(s, motif) for _, motif in _EXPLICITE) or
            contient(s, r"crier|hurler|sangloter|voix basse|rire|agacer")):
        return "dire"
    return ""


def _allure(s):
    if _affirme(s, r"lent\w*|calmement|prend son temps|posement|articul\w*|chaque mot|ralent\w*") or contient(s, r"sans se presser|pas trop vite"):
        return "posé"
    if _affirme(s, r"vif|vite|urgent\w*|d'un trait|precipit\w*|du tac au tac|se depech\w*|rapid\w*|press[e]\w*|acceler\w*|sur un elan|vivement|tout de suite|immediat\w*"):
        return "vif"
    if _affirme(s, r"hesit\w*|begai\w*|cherche ses mots|tatonne"):
        return "hésitant"
    if _affirme(s, r"fluid\w*|coule\w*|d'un seul souffle|sans s'arreter|sans hesiter|sans hesitation|ne pas hesiter"):
        return "coulé"
    return ""


@dataclass(frozen=True)
class Ecrit:
    intention: str
    depart: str
    allure: str


def lire_jeu(texte: str) -> Ecrit:
    s = simple(texte)
    parties = re.split(r"\b(?:puis|avant de|avant d'|vire a|bascule (?:vers|dans)|se change en|"
                       r"laisse place a|fait place a|tourne a|se transforme en|devient|suivi\w* de|(?:et )?finit par|"
                       r"(?:et )?finit|pour finir|et soudain|a la fin)\b", s, maxsplit=1)
    if len(parties) < 2 and " mais " in s and not contient(s, r"ne le montre pas|cache|dissimule|masque|n'en montre rien"):
        a, b = s.split(" mais ", 1)
        if _indication(a) and _indication(b) and _indication(b) != "dire":
            parties = [a, b]
    if len(parties) == 2:
        a, b = map(_indication, parties)
        if a and contient(parties[1], r"retombe|s'eteint|s'estompe|se dissipe|s'efface"):
            b = "dire"
        # « Elle commence normalement puis s'énerve » décrit un vrai changement.
        if b and a != b:
            return Ecrit(b, a or "dire", _allure(parties[1]) or _allure(parties[0]))
    cible = _indication(s)
    if cible and contient(s, r"retombe|s'eteint|s'estompe|se dissipe|se calme|s'efface|disparait|revient au calme"):
        return Ecrit("dire", cible, _allure(s))
    if cible and contient(s, r"monte|montee|grandit|apparait|revient|progressiv\w*|de plus en plus|peu a peu|petit a petit|a la fin|derniers mots"):
        return Ecrit(cible, "dire", _allure(s))
    return Ecrit(cible, "", _allure(s))


FAMILLE = r"freres?|soeurs?|pere|mere|papa|maman|papi|mamie|grand-mere|grand-pere|fils|fille|mari|femme|enfant|couple"
PROCHES = (r"freres|soeurs|en famille|(?:son|sa|leur|mon|ma|ton|ta) (?:" + FAMILLE + r")|"
           r"en couple|un couple|deux ami(?:e)?s|ami(?:e)?s? d'enfance|amis|amies|potes?|proches?|complices?|en amoureux")
VOUS = r"vous|votre|vos|madame|monsieur|mademoiselle"
TU = r"tu|t'|toi|te|ta|ton|tes"


class Adresses:
    """Retrouver l'interlocuteur sans attribuer une parenté au profil d'une voix."""

    def __init__(self, scene):
        self.noms = {"I": "Inès", "L": "Léo", "M": "Mamie", **(scene.get("personnages") or {})}
        self.context = simple(scene.get("context", ""))
        self.roles = {l["p"] for l in scene["lines"]}
        self.ouverture = {}
        self.famille = {}
        for p in sorted(self.roles):
            nom = re.escape(simple(self.noms[p]))
            for m in re.finditer(r"\b(" + FAMILLE + r")\s+" + nom + r"\b", self.context):
                self.famille[m[1]] = p
            self.ouverture[p] = self._humeur(nom, len(scene["lines"]) == 1)

    def _humeur(self, nom, unique):
        """Une émotion attribuée au sujet nommé, seulement à son premier tour.

        Une didascalie de scène décrivant l'issue ne doit pas annoncer la
        chute dès le premier mot. Les émotions d'un autre rôle restent à lui.
        """
        sujet = (r"\b" + nom + r"\s+(?:est|reste|a peur|se sent|a honte|se retient|"
                 r"s'inquiete|s'enerve|rougit|jubile|panique|eclate|pleure|sanglote|sourit|"
                 r"tremble|a la gorge|fait semblant|ravale|retient|cache sa|reprime)\b")
        for phrase in re.split(r"[.!?;]\s*", self.context):
            m = re.search(sujet, phrase)
            if not m:
                continue
            if not unique and contient(phrase[:m.start()], r"finalement|puis|a la fin|soudain|enfin|quand|lorsque|apres quoi"):
                continue
            debut = re.match(nom, phrase[m.start():]).end()
            portion = re.split(r"\b(?:qui|que|de voir|en voyant)\b", phrase[m.start() + debut:])[0]
            if not unique:
                portion = re.split(r",|\b(?:puis|mais|avant de|quand|lorsque|parce que|jusqu'a)\b", portion)[0]
            for autre in sorted(self.roles):
                autre_nom = re.escape(simple(self.noms[autre]))
                if autre_nom != nom:
                    portion = re.split(r"\b" + autre_nom + r"\b", portion)[0]
            jeu = lire_jeu(portion)
            if jeu.intention and jeu.intention not in ("dire", "ecouter", "innocence"):
                return jeu
        return None

    def destinataire(self, lignes, n, avant, ancien):
        l = lignes[n]
        p, t, j = l["p"], simple(l["text"]), simple(l.get("jeu", ""))
        for r, nom in self.noms.items():
            if r == p:
                continue
            nom = re.escape(simple(nom))
            if re.search(r"(?:^|[,!.?…]\s*)" + nom + r"\s*[,!?.…]", t) or re.search(r"\b(?:a|vers|pour) " + nom + r"\b", j):
                return r
        for mot, r in self.famille.items():
            if r != p and (contient(j, rf"(?:a|vers|pour) (?:son|sa|leur) {mot}") or
                           re.search(r"(?:^|,\s*)" + {"pere": "papa", "mere": "maman"}.get(mot, mot) + r"\s*[,!?.…]", t)):
                return r
        if avant:
            if avant["p"] != p:
                return avant["p"]
            if ancien:
                return ancien
        return next((z["p"] for z in lignes[n + 1:] if z["p"] != p), None)

    def lien(self, p, destinataire, t, j, existant):
        if contient(t, VOUS) and not contient(t, TU):
            return "vouvoiement"
        if contient(j, r"complice\w*|taquin\w*|en famille") or re.search(r"(?:^|,\s*)(?:papa|maman|mamie|papi|frerot|ma puce|mon coeur)\s*[,!?.…]", t):
            return "proches"
        if len(self.roles) == 2 or destinataire in self.famille.values() or p in self.famille.values():
            if contient(self.context, PROCHES):
                return "proches"
            if contient(self.context, r"patron\w*|client\w*|hierarch\w*|superieur\w*|entretien d'embauche|directeur|directrice") and not contient(t, TU):
                return "professionnel"
        if contient(t, TU):
            return "tutoiement"
        return existant or "indetermine"
