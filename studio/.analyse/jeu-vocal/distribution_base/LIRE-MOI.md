# Préparer le studio vocal sous Windows

Cet utilitaire facultatif du projet vérifie les modèles et bibliothèques du studio. **Sans option d’installation ou de téléchargement, il reste hors ligne et en lecture seule.** Il n’importe ni PyTorch ni les moteurs vocaux. Il ne sollicite aucun GPU, ne modifie aucun pilote et ne génère aucune voix.

Le [relevé technique](INVENTAIRE.md) détaille les versions, les volumes et les licences. Le code du studio, ses voix synthétiques, ses réglages, ses adaptateurs, ses ressources de prosodie et ses exemples audio font partie des livrables du projet. Leur présence et leur qualité demandent des contrôles séparés.

## Vérifier une copie locale

Ouvrir PowerShell à la racine qui contient `.analyse` et `output`. Utiliser un interpréteur **CPython 3.11 x64 pour Windows** installé et de confiance. Les exemples utilisent le lanceur `py`. Si ce lanceur est absent, remplacer `py -3.11` par `& 'E:\Python311\python.exe'` en adaptant le chemin.

```powershell
$outil = '.analyse\jeu-vocal\distribution_base\preparer.py'
py -3.11 -I -S -B -X utf8 $outil verifier --express
py -3.11 -I -S -B -X utf8 $outil verifier --profil studio
```

Les deux contrôles vérifient également les trois catalogues et les listes d’installation. Le premier relève les tailles des fichiers des modèles, l’architecture du lanceur virtuel et les versions des paquets. Le second compare aussi les SHA-256 des modèles, des fichiers de provenance et des bibliothèques installées. Prévoir plusieurs minutes de lecture. Lancer le script sans argument revient au second contrôle. Les options `-I -S -B` empêchent notamment l’activation des paquets de l’utilisateur, des fichiers `.pth` et la création de caches `.pyc` pendant l’audit.

| Besoin | Paramètres après `$outil` | Poids et configurations |
| --- | --- | ---: |
| Synthèse Qwen et calage français | `verifier --profil rapide` | 5,81 Go |
| Synthèse Qwen et calage en français et en anglais | `verifier --profil bilingue` | 6,18 Go |
| Synthèse Qwen, régie et calage | `verifier --profil qwen` | 9,89 Go |
| Studio avec les deux moteurs de synthèse | `verifier --profil studio` | 14,85 Go |
| Tous les modèles, y compris VoiceDesign et les deux calages | `verifier --profil tout` | 19,06 Go |
| Vérifier certains modèles seulement | `verifier --modeles-seuls --modeles vox ctc` | 6,22 Go |
| Vérifier uniquement les bibliothèques | `verifier --paquets-seuls` | aucune lecture de poids |

Les volumes sont décimaux. Chaque profil contrôle aussi les mêmes 59 paquets, soit 6,31 Go de fichiers vérifiés en plus. Les noms des profils désignent les lots de fichiers de cet utilitaire. Les modes `voix`, `vox` et `complet` de `atelier.py` correspondent au profil `studio` pour les modèles de base. L’adaptateur de lecture de VoxCPM2 est fourni dans le kit. `--modeles` sélectionne des dépôts isolés parmi `qwen`, `regie`, `vox`, `ctc`, `ctc_en` et `design`. Le lot `design` utilise le codec de `qwen` et le sélectionne automatiquement. Pour la chaîne VoxCPM2 du studio, préférer `--profil studio` car elle utilise aussi le contrôle du timbre de Qwen, la régie et le calage.

Le code de sortie vaut `0` pour un contrôle conforme ou une simulation terminée, `1` si des éléments manquent ou diffèrent, `2` pour une erreur ou un refus et `130` pour une interruption au clavier. Dans une copie sans poids, le code `1` est normal.

## Préparer une nouvelle copie

Choisir un répertoire local court, par exemple `E:\StudioVocal`. Conserver les sous-dossiers du projet tels quels. Sous Windows, les chemins longs et la présence de jonctions peuvent compliquer une installation. Pour le studio, réserver environ 30 Gio libres, ou 35 Gio avec les cinq modèles, en plus des projets et rendus. Ce sont des marges indicatives. L’installation des paquets exige à elle seule au moins 12 Gio libres, pour les fichiers décompressés et temporaires. La synthèse nécessite une carte et un pilote NVIDIA compatibles avec [CUDA 12.8](https://docs.nvidia.com/cuda/archive/12.8.0/cuda-toolkit-release-notes/index.html). Le programme `nvidia-smi` fourni avec le pilote doit être accessible au studio. La compatibilité de la carte, la mémoire vidéo et la température relèvent des contrôles du studio.

### Simuler sans réseau

```powershell
$outil = '.analyse\jeu-vocal\distribution_base\preparer.py'
py -3.11 -I -S -B -X utf8 $outil paquets
py -3.11 -I -S -B -X utf8 $outil modeles --profil studio
```

La première commande d’audit des paquets vérifie les quatre listes d’installation. La seconde lit les empreintes des fichiers de modèles existants et affiche un volume maximal à récupérer. Une différence de taille ou de contenu interrompt la préparation des modèles. Une simulation réussie ne prouve ni la disponibilité des serveurs ni la compatibilité du poste.

### Installer les paquets sur demande

**Étape avec accès réseau.** Exécuter uniquement dans une nouvelle copie dont `.analyse/voix-locales/env` et `.analyse/qwen-tts/lib` sont vides ou absents. [Python recommande de recréer un environnement virtuel dans son chemin définitif](https://docs.python.org/3.11/library/venv.html).

```powershell
py -3.11 -I -S -B -X utf8 $outil paquets --installer
```

Le volume prévu est de 3,44 Go depuis les hébergeurs de PyPI et PyTorch. Le script crée l’environnement virtuel du studio, y prépare les outils de construction et les bibliothèques communes, puis ajoute les modules Qwen dans leur sous-dossier. Il utilise les URL directes et la [vérification des empreintes de pip](https://pip.pypa.io/en/stable/topics/secure-installs/) avec `--no-deps --no-index --require-hashes`. Les caches de pip sont désactivés. Les fichiers temporaires sont dirigés vers `.analyse/jeu-vocal/temp/installation` sur le disque du projet. L’interpréteur système, les pilotes et les services de Windows restent gérés par le poste.

La seule archive Python livrée en sources est [sox 1.5.0](https://pypi.org/project/sox/1.5.0/). L’option `--installer` autorise aussi l’exécution de sa procédure de construction avec les outils préparés. Le programme externe `sox.exe` reste hors du lot. Le script refuse de compléter un environnement déjà peuplé. En cas d’interruption de cette étape, conserver les diagnostics de pip et repartir dans une copie propre. Aucun effacement ni retour arrière automatique n’est prévu.

### Télécharger les modèles sur demande

**Étape expérimentale avec accès réseau.** Choisir un seul profil ou une liste explicite de dépôts. Pour le studio complet avec deux moteurs, exécuter la commande suivante.

```powershell
py -3.11 -I -S -B -X utf8 $outil modeles --profil studio --telecharger
```

Pour se limiter à Qwen Base et au calage, remplacer `--profil studio` par `--profil rapide`. Pour récupérer le seul modèle de calage, choisir `--modeles ctc`. Chaque sélection a besoin de `--telecharger` pour autoriser le réseau.

Les requêtes HTTPS ciblent les révisions exactes des dépôts publics Hugging Face. Aucun jeton de compte n’est demandé. Chaque fichier est écrit par blocs, contrôlé par taille et SHA-256, puis renommé sur place. Les éléments déjà conformes sont conservés. Les fichiers `source.json` de VoxCPM2 et du calage sont reconstruits localement et contrôlés. Les liens et jonctions dans les chemins de destination sont refusés.

En cas d’interruption, relancer exactement la même commande. La reprise des fichiers `.part-…` exige une réponse HTTP partielle cohérente. Si la reprise échoue ou si une empreinte diffère, le script garde la copie incomplète et signale l’erreur. Vérifier le fichier concerné et le mettre à l’écart avant de réessayer. Les fichiers finaux existants ne sont jamais remplacés. L’estimation d’espace est prudente et compte un fichier partiel en entier.

### Confirmer le résultat

```powershell
py -3.11 -I -S -B -X utf8 $outil verifier --profil studio
```

Reprendre le profil effectivement choisi. Un résultat conforme permet de passer aux essais de synthèse du studio. Il reste à vérifier que l’interpréteur de base est disponible, que le pilote charge les bibliothèques, que les ressources du projet sont présentes et que le résultat à l’écoute convient.

Le mode de jeu dirigé de la V2 utilise le profil `rapide`. La préécoute CPU et les diagnostics facultatifs sont décrits dans le [guide V2](../../../README.md).

## Essais de la première édition

Le contrôle complet a été exécuté sur le poste de référence pour les 44 fichiers des cinq dépôts, deux fichiers locaux de provenance et les 59 paquets. Les 18 essais unitaires utilisent des données factices et interdisent les connexions réseau et le lancement de sous-processus. Ils couvrent les options explicites, les répertoires vides, les listes d’installation, l’encodage des commandes, les redirections, les reprises et les refus d’écrasement. Leur dossier éphémère se trouve dans `distribution_base/tmp`.

```powershell
py -3.11 -I -S -B -X utf8 .analyse\jeu-vocal\distribution_base\test_hors_ligne.py
```

**Installation à neuf.** La commande `paquets --installer` a été testée depuis une extraction vierge sur Windows 11 x64 avec CPython 3.11.3 déjà disponible. Les archives ont été téléchargées depuis les sources officielles. Leurs empreintes ont été contrôlées, le module sox a été construit sur place et les 21 749 fichiers des 59 bibliothèques correspondent au relevé. L’installateur impose UTF-8 aux sous-processus pour prendre en charge les chemins accentués et masque la barre de progression de pip lorsque la sortie est redirigée.

**Rendu en conditions réelles.** Une copie indépendante a produit deux répliques en français avec trois prises par moteur et par réplique. Le montage a retenu une prise VoxCPM2 avec l’adaptateur de lecture et une prise Qwen Base. Les voix sèches, le mix stéréo à 48 kHz, les sous-titres et les repères à 24 et 30 images par seconde ont été contrôlés.

**Deux avertissements observés.** Le module Python `sox` cherche parfois l’exécutable externe et indique « SoX could not be found ». VoxCPM2 peut signaler une différence entre `VoxCPM2Tokenizer` et `LlamaTokenizerFast`. Sur le profil testé avec Qwen 12 Hz et VoxCPM2 2.0.3, les deux moteurs ont terminé le rendu malgré ces messages. En cas d’échec, consulter la dernière erreur du journal de l’étape concernée.

**Limites.** Cet essai concerne un seul poste. Pour les modèles, le contrôle a utilisé les poids existants. Un téléchargement complet par `modeles --telecharger` reste à tester. Les empreintes détectent les écarts avec la copie de référence. Elles ne constituent ni une signature de provenance du script ni une analyse de sécurité. Voir les [limites du périmètre Python et des licences](INVENTAIRE.md#périmètre-python).
