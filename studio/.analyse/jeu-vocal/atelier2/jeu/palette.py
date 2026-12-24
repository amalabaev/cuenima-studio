"""Indications de cabine. Seule l'amorce est une phrase de répétition à découper.

Les buts et les consignes ne quittent jamais la fiche. Le champ « couleur » sert
à VoxCPM2 sans guide audio. Il ne reçoit ni le scénario ni le texte libre du jeu.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Lecture:
    ton: str
    rythme: str
    titre: str
    but: str
    consigne: str
    amorce: str = ""
    couleur: str = ""


LECTURES = {
    "dire": Lecture(
        "conversation", "coulé", "Dire simplement",
        "Mettre {nom} au courant.",
        "Va droit au fait, à hauteur de voix."),
    "repondre": Lecture(
        "conversation", "coulé", "Répondre simplement",
        "Donner à {nom} la réponse attendue.",
        "Réponds d’un seul mouvement."),
    "accepter": Lecture(
        "conversation", "coulé", "Donner son accord",
        "Faire comprendre à {nom} que tu acceptes.",
        "Dis oui de ta voix habituelle."),
    "refuser": Lecture(
        "conversation", "coulé", "Dire non",
        "Répondre franchement à {nom}.",
        "Ferme la réponse sans durcir le ton."),
    "remercier": Lecture(
        "conversation", "coulé", "Remercier",
        "Remercier {nom} au passage.",
        "Dis-le comme ça te vient."),
    "accueillir": Lecture(
        "conversation", "coulé", "Prendre contact",
        "Attirer l’attention de {nom}.",
        "Cherche une réponse dans la voix de l’autre."),
    "preciser": Lecture(
        "conversation", "coulé", "Préciser",
        "Donner à {nom} le détail qui manque.",
        "Détache juste le détail nouveau."),
    "continuer": Lecture(
        "conversation", "coulé", "Poursuivre",
        "Garder l’attention de {nom} pour la suite.",
        "Continue sur le même souffle."),
    "ecouter": Lecture(
        "conversation", "coulé", "Laisser continuer",
        "Montrer à {nom} que tu suis.",
        "Réagis à peine, garde la voix en retrait."),
    "demander": Lecture(
        "conversation", "coulé", "Poser la question",
        "Inviter {nom} à répondre.",
        "Pose une vraie question, sans annoncer la réponse."),
    "verifier": Lecture(
        "doute", "coulé", "Vérifier un détail",
        "Amener {nom} à préciser sa réponse.",
        "Reprends le détail qui t’étonne, puis écoute."),
    "sonder": Lecture(
        "conversation", "coulé", "Jouer l’innocence",
        "Faire parler {nom} sans éveiller de soupçon.",
        "Demande ça comme un renseignement banal.",
        "Tiens, à propos.", "question anodine, voix détendue et régulière"),
    "nier": Lecture(
        "conversation", "vif", "Nier d’instinct",
        "Écarter le soupçon de {nom}.",
        "Réponds par réflexe, sans te justifier.",
        "Mais pourquoi donc ?", "réponse spontanée, ton direct, fin nette"),
    "preuve": Lecture(
        "retenue", "coulé", "Poser le fait",
        "Laisser {nom} découvrir la contradiction.",
        "Constate le fait. Laisse descendre la fin.",
        "Ah oui, tiens.", "constat tranquille, voix droite, fin descendante"),
    "innocence": Lecture(
        "conversation", "coulé", "Rester au premier degré",
        "Répondre à {nom} sans voir le piège.",
        "Reste sur le détail pratique, très simplement."),
    "conclure": Lecture(
        "retenue", "coulé", "Fermer la réplique",
        "Laisser {nom} tirer la conclusion.",
        "Termine à plat, le sourire attendra.",
        "C’est pourtant simple.", "pince-sans-rire, ton égal, fin courte et descendante"),
    "declic": Lecture(
        "retenue", "posé", "Accuser le coup",
        "Retrouver contenance devant {nom}.",
        "Le premier son t’échappe. Ravale le reste.",
        "Et voilà… ça se voit.", "gêne soudaine, départ surpris, fin basse et serrée"),
    "embarras": Lecture(
        "retenue", "hésitant", "Cacher la gêne",
        "Sauver la face devant {nom}.",
        "Cherche le premier mot, puis raccourcis la fin.",
        "Ben… comment dire ?", "gêne contenue, légère hésitation, voix qui se resserre"),
    "esquiver": Lecture(
        "doute", "hésitant", "Gagner du temps",
        "Éviter de répondre franchement à {nom}.",
        "Commence sans savoir comment finir.",
        "Alors, justement…", "hésitation spontanée, voix en suspens"),
    "rectifier": Lecture(
        "retenue", "vif", "Se reprendre",
        "Corriger ce que {nom} vient d’entendre.",
        "Repars plus vite, comme si le mot t’avait échappé.",
        "Non, c’est pas ça.", "reprise nerveuse, mots liés, fin nette"),
    # La variante b1 du ton « ironique » demande un petit rire. Sur une
    # antiphrase sèche, la retenue offre un témoin plus proche du but.
    "ironie": Lecture(
        "retenue", "coulé", "Garder son sérieux",
        "Faire sentir à {nom} le contraire de tes mots.",
        "Dis-le très sérieusement. Laisse tomber la fin.",
        "On en a de la chance.", "ironie discrète, voix très sérieuse, fin descendante"),
    "taquiner": Lecture(
        "ironique", "coulé", "Taquiner",
        "Chercher la complicité de {nom}.",
        "Garde la pique légère, le sourire à peine audible.",
        "Tu me connais.", "taquinerie affectueuse, sourire discret dans la voix"),
    "retenir_rire": Lecture(
        "retenue", "coulé", "Retenir un rire",
        "Garder ton sérieux devant {nom}.",
        "Le sourire passe dans le souffle, la voix reste droite.",
        "Oh, c’est pas drôle.", "sourire contenu, souffle léger, diction naturelle"),
    "sourire": Lecture(
        "sourire", "coulé", "Laisser passer la joie",
        "Partager ton plaisir avec {nom}.",
        "Ouvre la voix sur le mot qui te réjouit.",
        "Ah, ça me plaît.", "sourire dans la voix, élan léger"),
    "joie": Lecture(
        "sourire", "vif", "Laisser éclater la joie",
        "Partager ta joie avec {nom}.",
        "Laisse la voix s’ouvrir d’un coup, garde les mots nets.",
        "Mais c’est formidable !", "joie franche et spontanée, sourire éclatant"),
    "eclat": Lecture(
        "sourire", "vif", "Laisser partir le rire",
        "Entraîner {nom} dans ton rire.",
        "Le rire te prend en parlant. Garde les mots clairs.",
        "Oh, j’y crois pas !", "rire de joie au milieu des mots, articulation claire"),
    "soulagement": Lecture(
        "tendre", "coulé", "Relâcher la tension",
        "Faire entendre à {nom} que la peur est passée.",
        "Relâche la mâchoire. La fin respire enfin.",
        "Oh, tant mieux.", "soulagement audible, voix qui se détend, fin souple"),
    "protester": Lecture(
        "agacement", "vif", "Se défendre",
        "Repousser le reproche de {nom}.",
        "Défends-toi d’un trait, sur le premier élan.",
        "Mais attends un peu !", "protestation spontanée, attaque vive, mots liés"),
    "impatience": Lecture(
        "agacement", "vif", "Insister",
        "Obtenir enfin une réaction de {nom}.",
        "Reprends le mot important avec plus de mordant.",
        "Ça fait combien de fois ?", "impatience croissante, consonnes plus franches"),
    "colere": Lecture(
        "agacement", "vif", "Lâcher la colère",
        "Faire comprendre à {nom} que la limite est atteinte.",
        "Attaque franchement, porte la colère jusqu’au bout.",
        "Là, ça suffit !", "colère franche, attaque forte, reproche très net"),
    "contenir": Lecture(
        "retenue", "posé", "Contenir la colère",
        "Poser une limite à {nom} en gardant ton calme.",
        "Serre les consonnes. Le volume reste le même.",
        "Bon, très bien.", "colère rentrée, voix calme et serrée, articulation nette"),
    "donner_change": Lecture(
        "retenue", "coulé", "Donner le change",
        "Cacher ton trouble à {nom}.",
        "Garde le sourire. La voix se serre sur la fin.",
        "Mais bien sûr, ça va.", "sourire de façade, voix aimable un peu serrée"),
    "alerte": Lecture(
        "doute", "vif", "Chercher à savoir",
        "Obtenir de {nom} un signe rassurant.",
        "L’inquiétude te presse, garde la question claire.",
        "Qu’est-ce qui se passe ?", "inquiétude sincère, question pressante, souffle court"),
    "peur": Lecture(
        "fragile", "vif", "Laisser monter la peur",
        "Faire réagir {nom} au danger.",
        "Le souffle raccourcit, les mots se bousculent.",
        "Oh non, pas maintenant.", "peur soudaine, souffle court et voix légèrement tremblante"),
    "surprise": Lecture(
        "surprise", "coulé", "Découvrir",
        "Faire confirmer à {nom} ce que tu viens d’entendre.",
        "Laisse échapper le début, puis cherche à comprendre.",
        "Attends, quoi ?", "surprise spontanée, léger décrochage au début"),
    "deception": Lecture(
        "retenue", "posé", "Encaisser",
        "Épargner ta déception à {nom}.",
        "Tente une réponse normale, l’élan tombe à la fin.",
        "Ah… je vois.", "déception retenue, voix qui perd son élan"),
    "fragile": Lecture(
        "fragile", "posé", "Tenir malgré l’émotion",
        "Finir ta phrase devant {nom} malgré l’émotion.",
        "La gorge se serre. Va jusqu’au dernier mot.",
        "J’arrive pas à le dire.", "voix émue et fragile, gorge serrée, fin délicate"),
    "sanglot": Lecture(
        "fragile", "hésitant", "Parler dans les larmes",
        "Faire entendre à {nom} ce que tu n’arrives plus à cacher.",
        "Parle à travers les larmes, articule jusqu’au bout.",
        "Oh, j’y arrive plus.", "pleurs audibles, voix brisée, mots encore distincts"),
    "avouer": Lecture(
        "tendre", "hésitant", "Oser le dire",
        "Confier à {nom} ce que tu gardais pour toi.",
        "Cherche le courage au début. Dis la fin tout simplement.",
        "Je voulais te le dire.", "tendresse pudique, hésitation puis voix plus assurée"),
    "rassurer": Lecture(
        "tendre", "coulé", "Rassurer",
        "Apaiser {nom}.",
        "Adresse chaque mot doucement, sans perdre la voix.",
        "Tout va bien.", "voix chaleureuse et rassurante, débit souple"),
    "tendre": Lecture(
        "tendre", "coulé", "Se rapprocher",
        "Faire sentir ton affection à {nom}.",
        "Adoucis la fin, comme pour une seule personne.",
        "Oh, tu sais…", "tendresse sincère, voix souple et chaleureuse"),
    "secret": Lecture(
        "confidence", "coulé", "Garder le secret",
        "Parler à {nom} sans être entendu autour.",
        "Souffle les mots à l’oreille, garde les consonnes claires.",
        "Chut, approche.", "chuchotement proche et intelligible, souffle doux"),
    "appeler": Lecture(
        "appel", "vif", "Porter la voix",
        "Te faire entendre de {nom} à distance.",
        "Projette le début, articule jusqu’au bout.",
        "Hé, par ici !", "appel franc au loin, voix portée et claire"),
    "courtoisie": Lecture(
        "professionnel", "coulé", "Rester courtois",
        "Garder un échange professionnel avec {nom}.",
        "Parle à une personne, d’une voix polie et simple.",
        "Bien sûr, je comprends.", "voix courtoise et attentive, conversation naturelle"),
    "maitrise": Lecture(
        "retenue", "posé", "Garder contenance",
        "Ne rien laisser paraître devant {nom}.",
        "Garde la voix égale, referme doucement la fin.",
        "Bon, entendu.", "voix contenue, ton égal, fin courte"),
}

# Repli pour une commande manuelle. Le personnage et le timbre ne sont jamais
# déduits des lettres I, L ou M.
PAR_TON = {
    "conversation": "dire", "confidence": "secret", "tendre": "tendre",
    "ironique": "ironie", "sourire": "sourire", "doute": "verifier",
    "agacement": "impatience", "appel": "appeler", "fragile": "fragile",
    "retenue": "maitrise", "professionnel": "courtoisie", "surprise": "surprise",
}
RYTHMES = ("coulé", "vif", "posé", "hésitant")
