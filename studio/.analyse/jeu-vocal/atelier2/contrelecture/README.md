# Une seconde écoute pour les exclamations

Un rire, un souffle ou un cri peuvent perturber la première transcription. Sur une prise de la scène « L’autre mot », le reconnaisseur français hésite sur les mots qui suivent « Maman ». À l’écoute, « Je suis tatie ! » reste intelligible. Une seconde dictée, effectuée localement sans lui montrer le texte attendu, retrouve « Oh, Leo ! Maman, je suis Taty ! ». Les deux hypothèses sont conservées. La contre-lecture baisse le coût de ce désaccord pour le choix des prises. Elle ne déclare jamais un jeu réussi à la place de la personne qui monte la scène.

## Activer l’option

Le studio fonctionne aussi sans ce composant. L’installation facultative cible Windows x64 et Python 3.11, avec NumPy, SoundFile et tokenizers dans l’environnement du studio. Elle ajoute environ 218 Mo dans ce dossier. Lancer la commande suivante depuis la racine du moteur, avec le Python du studio déjà activé.

```powershell
python -IBX utf8 .\atelier2\contrelecture\installer.py base --telecharger
```

L’installateur récupère la roue binaire de CTranslate2 depuis PyPI et les fichiers du modèle depuis Hugging Face. Chaque téléchargement est contrôlé par taille ou empreinte SHA-256, avec une seconde vérification des fichiers du moteur après installation. Les versions et les empreintes sont enregistrées dans `installer.py`. Le composant ne modifie pas l’installation principale de Python. Une nouvelle vérification hors ligne s’effectue en relançant la commande sans `--telecharger`.

La sélection lance un processus local d’un seul fil CPU si une prise nécessite un arbitrage. Le processus reçoit uniquement les octets de la prise sèche. Il ne consulte ni le scénario ni le texte de référence. Il travaille sans réseau, sans GPU et sans compte. La transcription secondaire est gardée localement dans `cache` avec un identifiant dérivé du son, du moteur et du code de lecture. Le prochain passage peut réutiliser cette mesure. Les dossiers `cache`, `temp`, `cible` et `modeles` restent hors du kit partagé.

## Ce que décide le contrôle

- Un mot manifestement ajouté ou manquant, une négation modifiée, un nombre modifié ou un doute sur le calage entraînent une abstention. Les décisions de diction existantes sont prioritaires.
- L’option concerne les prises sèches Qwen vérifiées du studio. Les enregistrements déposés par un utilisateur, les montages, les voix VoxCPM2 et les fichiers de provenance incertaine sont exclus.
- Le contrôle intervient après les homophones déjà reconnus. Il traite des répliques de trois mots ou plus, entre 0,5 et 10 secondes, dont le taux brut d’erreur en caractères est compris entre 7,5 et 35 %. Les mots doivent être alignés.
- La nouvelle transcription doit reprendre tous les mots dans l’ordre. Quelques graphies précises sont tolérées, dont les unités, certains prénoms désaccentués et des noms familiers comme « Taty » pour « tatie ». Les nombres décimaux ambigus sont exclus. Le coût résiduel reste positif.
- Le taux brut, les mots reconnus initialement, les temps de bouche, les alertes, le timbre et les sons restent intacts. Une réplique à contre-écouter n’est pas automatiquement sélectionnée.
- Avec peu de mémoire, un poids absent ou une lecture interrompue, le choix habituel continue. Le lecteur prévoit une réserve de 1 240 Mio, augmentée d’une marge estimée avant calcul. D’autres applications peuvent faire varier la mémoire disponible pendant une opération.

## Interface Python

```python
from atelier2.contrelecture import Relecteur

with Relecteur() as lecteur:
    indication = lecteur.avis(ligne, row, vigilance)
```

Conserver un seul lecteur pour une sélection. `ligne` vient du plan, `row` de `selection.charger` et `vigilance` de `atelier2.diction.signal`. Les quatre champs de `homophones.avis` sont conservés. Les deux champs supplémentaires sont `etat` et `entendu`. La valeur `nature="contrelecture"` identifie un arbitrage favorable. Le champ `entendu` contient la seconde transcription dans ce seul cas. Le champ `cer_choix` sert au classement. Le rapport `row["q"]` reste la source du taux d’erreur brut.

## Résultats sur le poste de développement

| Lot | Prises examinées | Contre-lectures lancées | Nouvelles confirmations | Première passe | Lecture avec cache |
|---|---:|---:|---:|---:|---:|
| Essais initiaux | 153 | 14 | 6 | 2,67 s | 0,37 s |
| Autres phrases Qwen à transcription difficile | 67 | 20 | 8 | 3,54 s | 0,35 s |
| Contrôle VoxCPM2 | 49 | 0 | 0 | 0,03 s | 0,03 s |

Les 14 confirmations supplémentaires étaient conformes à une écoute de l’assistant IA. Les six intrusions connues et deux prononciations défectueuses de « Redis-le » sont restées sans remise. Les chiffres portent sur du texte retrouvé. Ils ne mesurent pas l’émotion reconnue, ni une préférence de spectateurs. Plusieurs prises reprennent le même texte. Les 67 prises supplémentaires correspondent à 25 textes distincts absents du premier lot. Les chronométrages incluent la lecture des rapports, les vérifications et les reconnaissances, sans le rendu des voix. Le pic du sous-processus de transcription était de 307 Mio.

À titre exploratoire, les 153 sons ont aussi été tous transcrits, y compris ceux que le studio exclut automatiquement. Avec une fenêtre d’au moins quatre secondes et trois hypothèses en recherche, le lot a pris 18,84 s. Une reconnaissance unique peut omettre une répétition audible ou inventer une boucle. Avec une autre fenêtre, Whisper escamote notamment la reprise de « Je vois ce que » sur une des six prises comportant des mots parasites. D’où le maintien du veto du premier contrôle.

Les tests sur 49 prises VoxCPM2 ont montré un risque différent. L’outil peut deviner des mots linguistiquement probables malgré une attaque ou une articulation réellement incorrecte. En changeant seulement le texte à vérifier, les règles exploratoires ont aussi accepté trois omissions simulées pour ce moteur. La fonction de production laisse donc VoxCPM2 hors périmètre.

Sur les deux lots Qwen, 5 547 mutations simulées du texte, avec retrait, répétition, ajout d’un nom ou de « pas », n’ont obtenu aucune réduction de coût. Les transcriptions audio étaient fixées. Pour cet essai de logique, on a fourni au texte modifié un taux d’erreur plausible et des repères artificiels réguliers. Il ne s’agit pas de 5 547 synthèses différentes. Ces cas ont servi à corriger les règles. Des omissions naturelles inédites, en particulier un petit mot avalé par les deux reconnaissances, restent possibles.

## Provenance et reproduction

La lecture utilise [Whisper Base multilingue d’OpenAI](https://github.com/openai/whisper) et [la conversion Systran épinglée](https://huggingface.co/Systran/faster-whisper-base/tree/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66). La fiche indique une [licence MIT](https://github.com/openai/whisper/blob/main/LICENSE). Les 80 bandes de fréquences sont calculées par NumPy avec les [paramètres du modèle](https://github.com/openai/whisper/blob/main/whisper/audio.py). L’inférence passe par [CTranslate2 4.9.4](https://pypi.org/project/ctranslate2/4.9.4/), [licence du moteur](https://github.com/OpenNMT/CTranslate2/blob/v4.9.4/LICENSE). Le moteur opère en int8 sur CPU au moyen de [l’interface Whisper de CTranslate2](https://opennmt.net/CTranslate2/python/ctranslate2.models.Whisper.html). Les poids et les binaires tiers sont installés sur demande et exclus de l’archive source.

La suite interne de transcription utilise des prises de travail exclues de ce dépôt. Pour contrôler les ressources installées, suivre le [guide des contrôles](../outils_ecoute/GUIDE.md). Les empreintes des fichiers ne permettent pas de prédire le taux d’erreur sur un nouveau dialogue.
