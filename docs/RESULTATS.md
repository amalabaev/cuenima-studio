# Que mesurent les essais d’écoute ?

[English](RESULTS.md) · [Données agrégées](results.csv)

**Travaux de développement des 21 et 22 décembre 2026.** Sur de courtes répliques françaises, les agents ont généralement repéré la lecture la plus rapide (35 paires sur 36 avec le nouveau réglage). Quand ils devaient retrouver la consigne de jeu parmi 26 possibilités, ils n’ont donné le libellé exact que pour 36 prises sur 156. Ces tâches posent des questions très différentes. Une réplique peut sembler naturelle et évoquer une autre intention que celle demandée.

Tous les jugements d’écoute ci-dessous proviennent **d’agents IA utilisant le même modèle**. Aucun panel indépendant de francophones n’a évalué ces prises. Les agents peuvent partager les mêmes biais. Ces observations décrivent des versions de recherche et des échantillons précis. Elles ne permettent de prédire ni les préférences du public, ni la fiabilité en production, ni les performances d’une nouvelle installation de cette version alpha.

## Comment lire les résultats

Les essais de synthèse expressive reposaient sur Qwen3-TTS Base 1.7B et trois voix françaises de fiction, Inès, Léo et Mamie. Certaines commandes utilisaient des contrastes issus de VoiceDesign. Les résultats ne se généralisent pas automatiquement à d’autres voix, aux autres moteurs, aux enregistrements importés ou à la préécoute sur processeur.

- Les écoutes masquaient le nom de la méthode ou l’intention cible. Les extraits étaient mélangés et leurs niveaux généralement rapprochés. L’ordre A/B variait selon les paires. Certaines tâches indiquaient le texte, les mots candidats ou la transition souhaitée. Dans les tâches de reconnaissance, l’intention à retrouver restait cachée.
- Chaque élément recevait trois avis. Deux réponses concordantes décidaient du résultat. Sans majorité, on comptait une indécision ou une égalité, conservée au dénominateur. Les témoins A/B identiques étaient comptés séparément. L’unité est une prise, une paire ou une position cible. Trois avis ne représentent pas trois personnes indépendantes.
- Le naturel et l’adéquation au partenaire sont des moyennes arithmétiques distinctes, sur cinq. Pour le naturel, 1 indique un son dégradé ou robotique, 3 une prise utilisable où la synthèse reste perceptible et 5 une réplique spontanée. Les avis de clarté signalent que les agents ont cru entendre tous les mots. Des défauts brefs peuvent leur échapper.
- Les textes, les rôles et parfois les sons sources reviennent plusieurs fois. Ces essais ont orienté des réglages ultérieurs. Garder le rôle et la graine limite les variations, mais les tirages successifs du générateur peuvent diverger. Additionner les études ou traiter les avis comme indépendants masquerait ces liens.

## L’intention demandée est-elle reconnaissable ?

### Quatre intentions sur des textes réservés

Chaque série comprenait deux nouvelles phrases × trois rôles × quatre intentions (sourire, agacement, confidence, voix fragile). Les agents entendaient 24 prises sélectionnées par méthode, en ordre mélangé, avec possibilité de s’abstenir. La comparaison englobe le choix des prises et la synthèse. Les réglages ont évolué entre les séries, en particulier pour la troisième confrontation avec l’ancien mode mixte.

| Série | Libellé exact, mixte → dirigé | Indécisions, mixte → dirigé | Naturel sur 5, mixte → dirigé |
| --- | ---: | ---: | ---: |
| `reserve01` | 4/24 → 12/24 | 18 → 10 | 3,92 → 4,22 |
| `reserve02` | 8/24 → 14/24 | 13 → 9 | 4,01 → 3,93 |
| `reserve03` | 5/24 → 22/24 | 19 → 2 | 3,99 → 3,72 |

La dernière série utilisait « Tu peux fermer la fenêtre ? » et « Il nous reste encore dix minutes. » La forte progression de la reconnaissance s’accompagne d’une baisse du naturel. Chaque série ne porte que sur deux textes.

### Les mêmes mots sous 26 consignes

Dans `pal01`, chaque voix disait « C’est toi qui as fait ça ? » et « Je viens d’écouter ton message. » sous chacune des 26 consignes. L’intensité était nulle pour le jeu neutre. Pour les autres intentions, elle valait 68 sur la question et 72 sur l’affirmation, avec une température de 0,87 et une graine fixe par voix et par texte. Une troisième phrase écrite pour chaque intention a été exclue de cette écoute. Après rapprochement des niveaux, les prises ont été réparties au hasard en deux blocs de 78 originaux avec six répétitions masquées par bloc.

| Mesure | Résultat | Décompte |
| --- | ---: | --- |
| Libellé exact | 36/156 | La majorité a choisi le bon code. Il y a eu 17 indécisions. |
| Famille | 67/156 | Chaque vote est converti en famille **avant** le calcul de la majorité. |
| Naturel | 4,44/5 | 2 078 points pour 468 avis, hors répétitions. |
| Accord sur les répétitions | 25/36 | Même code donné deux fois par le même agent, sur 12 répétitions × trois avis. |

Le CSV conserve les codes d’origine. Chaque groupe forme une famille, sauf la dernière ligne qui énumère huit familles distinctes. Le code `?` indique une indécision et ne peut pas être une cible.

| Codes | Libellés dans l’ordre |
| --- | --- |
| `J U Y M` | Joie, complicité, enthousiasme, rire |
| `A G B` | Colère franche, agacement ou impatience, colère retenue |
| `C V` | Confidence à voix basse, chuchotement non voisé |
| `T D K` | Gorge nouée, déception, sanglot |
| `P O` | Peur, panique |
| `W Z` | Froid glacial, froideur |
| `Q E` | Hésitation ou doute, gêne |
| `L I H R F X S N` | Tendresse, ironie, appel au loin, soulagement, fatigue, précipitation, surprise, conversation |

Pour le sanglot (`K`), la famille a été retrouvée 6 fois sur 6 et le libellé précis 0 fois sur 6. La peur, la tendresse et l’ironie ont également obtenu chacune 0/6 en reconnaissance exacte. Six exemples par libellé ne suffisent pas pour généraliser. Le résultat par famille dépend du regroupement choisi.

## Les commandes produisent-elles une différence audible ?

| Essai | Question et échantillon | Résultat |
| --- | --- | --- |
| `reg02` | Huit textes × trois voix. Repérer, dans des paires distinctes, la voix la plus aiguë, la plus projetée ou la plus rapide. | Registre 20/24, portée 22/24, débit 18/24. Les six paires identiques ont donné des égalités. |
| `cad04` | Douze textes absents du réglage du débit × trois voix. Comparer le lent au rapide **pour chaque commande**, à texte, rôle, intention, graine et position dans le lot constants. | Ancienne 30/36, nouvelle 35/36. Six paires indécises ont progressé, une a régressé. Les six témoins identiques ont donné des égalités. |
| `ap04` | Douze textes × trois voix × deux positions d’appui. Choisir le mot accentué parmi deux mots affichés ou s’abstenir. | Énergie seule 38/72, avec ajout de la courbe mélodique apprise 66/72. Respectivement 9 et 2 indécisions. Naturel de 3,88 et 3,97. |

Dans `cad04`, les agents distinguaient deux vitesses. Ils ne choisissaient pas leur commande préférée. Le naturel des prises lentes passe de 4,14 à 3,98 et celui des rapides de 4,79 à 4,76. Deux avis signalent la même syllabe sur une prise de Mamie. Dans `ap04`, les deux positions cibles du témoin partageaient le même enregistrement source. Des attaques redoublées ont échappé au contrôle de clarté.

### Répondre à la voix précédente

`re02` croisait trois débuts de dialogue avec trois rôles et sept façons de les dire. Le prototype a proposé une réaction dans **30 cas sur 63** et s’est abstenu dans 33 cas. Seules ces 30 propositions ont été comparées dans `re03`. Les deux versions faisaient entendre exactement la même première réplique. La réponse gardait les mêmes mots et la même voix. Une consigne reposait sur le texte, l’autre tenait aussi compte du son précédent. Plusieurs aspects du phrasé pouvaient varier ensemble.

- Les agents ont préféré la réponse guidée par la voix dans **25 paires sur 30**, celle guidée par le texte dans 4 et les ont jugées à égalité dans 1. Les cinq témoins identiques ont donné des égalités.
- L’adéquation moyenne au partenaire passe de 3,52 à 4,43. Le naturel passe de 4,12 à 4,34. Chaque moyenne porte sur 90 notes.
- Le système a pris un sanglot pour un sourire. Le détecteur a évolué depuis. On ne peut extrapoler cette préférence conditionnelle aux 63 cas ni en déduire un temps de réponse en interaction.

## Moment de la commande et perception du jeu

Dans `at11`, douze nouvelles répliques × trois voix comportaient un mot de bascule. La minuterie donnait un instant estimé. Pour le suivi du mot, l’analyse ajoutait une latence supposée de 100 ms à l’instant enregistré de la commande. Chaque résultat était comparé au début du mot estimé par un aligneur automatique de parole. Dans `pv07`, les agents connaissaient la transition et le mot visés. Ils jugeaient les mêmes 36 paires sans connaître la méthode.

| Mesure | Minuterie | Suivi du mot | Égalités |
| --- | ---: | ---: | ---: |
| Écart absolu ≤ 160 ms | 6/36 | 25/36 | — |
| Écart absolu médian | 417 ms | 117,5 ms | — |
| Préférence de jeu | 14 | 22 | 0 |
| Préférence de naturel | 20 | 14 | 2 |

Une commande mieux placée ne garantit pas une prise plus naturelle. Le guidage de la voix changeait aussi. L’essai ne permet donc ni d’isoler l’effet du calage, ni de dater l’émotion entendue ou une fermeture des lèvres.

`cad07` mesurait l’articulation de part et d’autre d’une bascule sur huit textes × trois voix. Entre les lectures qui accélèrent et celles qui ralentissent, les durées relatives allaient dans le sens attendu **des deux côtés** dans 20 cas sur 24. La mesure additionne les durées des mots alignés, plafonne chaque intervalle interne à 35 ms et exclut la pause de bascule. Il s’agit d’un contrôle acoustique.

## Essais écartés du fonctionnement par défaut

- Le mélange en mémoire des poids de deux variantes Qwen pouvait modifier le personnage ou exagérer le jeu.
- Un essai exploratoire sur Oréau utilisait 165 enregistrements de 19 personnes pour l’ajustement et 60 de six autres pour l’évaluation. Sur les 12 cas où le texte était aussi réservé, le modèle a classé l’intention cible devant le leurre six fois seulement. Aucune voix de ces personnes n’a été clonée. Le studio n’a pas retenu les directions apprises.
- Dans `stb01`, une correction de timbre sur les couches 9 et 17 a fait passer de 4/30 à 0/30 le nombre de prises dépassant de plus de neuf demi-tons la référence du rôle. Elle pouvait affadir l’urgence. Ces cas choisis pour leur difficulté ne mesurent pas la fréquence habituelle des accidents.

Deux pistes restaient à vérifier lors du bilan. Parmi les 114 amorces synthétiques de `chro01`, des références ont été retenues pour 55 des 57 couples rôle–intention. Sur 114 autres prises (`pal02`), aucune transcription automatique ne dépassait 16 % d’erreur sur les caractères. Pourtant, sept prises dépassaient la référence du rôle de plus de neuf demi-tons, dont six pour Léo. Le seuil d’alerte plus strict de huit demi-tons en signalait neuf. Aucun gain de transfert n’a été établi en comparaison masquée sur ces lots.

## Reprendre le protocole

[results.csv](results.csv) contient les décomptes agrégés des évaluations archivées. Diviser `numerator` par `denominator` donne une moyenne pour `rating_1_to_5`, une proportion dans les autres cas. Pour `pal01`, utiliser soit `all`, soit les codes individuels. Les additionner compterait deux fois les mêmes prises. Depuis la racine du dépôt, cet exemple Python reconstitue les totaux exacts et par famille.

```python
import csv
from pathlib import Path

with Path("docs/results.csv").open(encoding="utf-8", newline="") as source:
    rows = list(csv.DictReader(source))
for metric in ("exact", "family"):
    parts = [r for r in rows if r["study"] == "pal01"
             and r["metric"] == metric and len(r["condition"]) == 1]
    print(metric, sum(int(r["numerator"]) for r in parts),
          "/", sum(int(r["denominator"]) for r in parts))
```

Le dépôt ne fournit pas l’intégralité des sons d’origine, des clés de masquage, des bulletins individuels, de l’environnement de synthèse ni des scripts d’expérience. Le tableau permet de vérifier l’arithmétique. Il ne permet pas de reconstituer les jugements d’origine ni de recalculer les médianes à partir des horodatages bruts.

Deux volets sont accessibles sans enregistrement. L’[exemple de recherche](../research/README.md) calcule les différences d’activation sur des tableaux synthétiques. Depuis `core/`, une fois les dépendances installées, `python -m cuenima_core --json` donne sur processeur un aperçu de la consigne et de l’instant estimé de bascule. Pour synthétiser une nouvelle prise, l’[exemple Qwen local](../core/examples/qwen_local.py) attend un modèle déjà chargé et une référence vocale autorisée fournis par le programme appelant. Cet exemple ne reproduit à lui seul ni le studio complet ni l’évaluation historique.

**Exemple d’évaluation indépendante sur des voix de fiction**

1. Fixer deux réglages, douze textes français inédits et trois voix de fiction utilisables avec autorisation. Consigner la version du moteur, les références, les consignes, la graine, l’ordre des lots et les échecs. Réserver d’autres phrases à la mise au point.
2. Pour le débit, produire une prise lente et une rapide par réglage et par couple texte–rôle. On obtient 144 prises et 72 paires. Ajouter six paires identiques. Rapprocher les niveaux sans toucher au rythme. Mélanger les paires et l’ordre A/B avec une graine consignée. Garder la clé à part.
3. Faire évaluer chaque paire séparément par trois francophones. Demander « Qui parle plus vite, A, B ou aucune différence nette ? » Recueillir le naturel de chaque prise, les mots peu clairs et un bref indice sonore. Conserver une ligne par avis avec `pair_id,listener_id,choice,natural_a,natural_b,clear_a,clear_b,note`.
4. Figer les avis avant de dévoiler la clé. Présenter séparément les réussites majoritaires, les inversions, les égalités et les témoins, puis les notes et les erreurs de mots par rôle. Pour le dialogue, compter toutes les entrées admissibles et les abstentions avant d’évaluer les propositions. Séparer résultats humains et automatiques. Après ajustement, recommencer avec de nouveaux textes.
