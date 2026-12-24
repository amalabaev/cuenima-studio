# Cuenima Studio · Studio de voix pour l’animation

**[Core 0.2 · Dialogues en français et en anglais](../docs/CORE-STUDIO.fr.md)** · [Ouvrir la scène anglaise](output/Jeu-vocal/studio.html#haircut). Pour produire les voix dans ce mode, conserve le dossier frère `core` et utilise le Studio GPU.

Commence par [Le gâteau de secours](output/Jeu-vocal/studio.html#gateau). Inès avertit son frère à mi-voix, puis s’affole sur « Cache ». Léo répond du tac au tac. Mamie attend 780 millisecondes avant de révéler qu’elle a tout entendu.

Sans installation, ouvre [l’éditeur](output/Jeu-vocal/studio.html) dans un navigateur, déplie **Distribution** et écoute les dix portraits. Utilise **Ouvrir un texte** pour charger [Exemple-jeu.json](Exemple-jeu.json) ou [Exemple.json](Exemple.json). Tu peux modifier les mots et les intentions, puis **Enregistrer le texte**. Pour entendre tes propres répliques, prépare le studio local.

## Un premier dialogue sur le processeur

Sur Windows 11 x64, extrais **toute** l’archive dans un dossier local court et définitif, par exemple `E:\Studio`. Installe CPython 3.11 x64 avec le lanceur `py`. Pour vérifier le contenu de l’archive, suis les instructions de contrôle hors ligne plus bas.

1. Ouvre [Demarrer la maquette.cmd](Demarrer%20la%20maquette.cmd) à la racine. Prévois 3 Gio libres et 540,4 Mo de téléchargement au premier démarrage. Les fichiers installés occupent environ 801 Mo. Garde la fenêtre de commande ouverte.
2. Dans **Reprendre un exemple**, choisis **Le gâteau de secours**. Clique sur **Écoute rapide**. Ramène la pause de Mamie à 200 ms et écoute l’effet sur la chute.
3. Utilise **Exporter la maquette** pour retrouver le mixage, les voix séparées, les sous-titres et les repères de bouche provisoires. Garde le dossier complet. Pour retrouver le texte et les voix de travail, utilise **Ouvrir un texte** avec `Scene.json`.

Après une fermeture, **Retrouver une écoute récente** donne accès aux 24 dernières séances terminées encore en cache. Choisis la date, écoute le mix au casque et clique sur **Exporter cette écoute** pour le conserver. **Rouvrir le texte** restaure les mots et la distribution de travail. Un WAV importé ou une prise de production déjà utilisée reste audible dans le mix d’origine. Le texte seul ne recharge aucun enregistrement.

Les cinq voix Pocket servent à vérifier les mots et les entrées sur scène. Tu peux aussi écouter les exemples d’émotion préenregistrés. Pour jouer tes propres répliques avec les nuances Qwen, suis les étapes de production ci-dessous. La [notice de la maquette](.analyse/jeu-vocal/atelier2/legere/GUIDE.md) explique le contrôle hors connexion et l’installation depuis des fichiers locaux.

## Choisir quoi installer

| Objectif | Préparation | Matériel |
| --- | --- | --- |
| Écrire, exporter le texte et écouter les portraits | Extraire toute l’archive | Navigateur |
| Essayer le rythme et exporter une scène sur CPU | Lancer la maquette autonome | Windows 11 x64, Python 3.11 x64 |
| Obtenir des suggestions de jeu et de tempo, importer des WAV | Installer les paquets du studio | Windows 11 x64, Python 3.11 x64 |
| Ajouter les cinq voix au studio de production | Ajouter la préécoute française à ces paquets | Processeur, cinq timbres de travail |
| Rendre les voix et préparer le calage | Ajouter les modèles correspondant au mode choisi | GPU NVIDIA compatible BF16 et CUDA 12.8 |

Le ZIP contient les scripts, les références de fiction, l’adaptateur de lecture Vox et les directions de jeu. Les paquets Python, les modèles de base et les pilotes s’obtiennent séparément. Les commandes d’installation connectées sont indiquées ci-dessous. L’écriture et le calcul des scènes restent locaux.

### 1. Vérifier les fichiers hors ligne

Sous Windows 11 x64, installe CPython 3.11 x64 avec son lanceur `py`. Extrais le ZIP dans un dossier local **court et définitif**, par exemple `E:\StudioV2`. Garde les sous-dossiers `.analyse` et `output` ensemble. Ouvre PowerShell dans ce dossier. Exécute les commandes une par une, en vérifiant chaque résultat.

~~~powershell
py -3.11 -I -S -B -X utf8 controle_kit.py
py -3.11 -I -S -B -X utf8 controle_v2.py
$outil = '.analyse\jeu-vocal\distribution_base\preparer.py'
py -3.11 -I -S -B -X utf8 $outil paquets
py -3.11 -I -S -B -X utf8 $outil modeles --profil studio
~~~

Le premier contrôle compare les fichiers au manifeste. Le second vérifie la palette et les conseils sur les deux dialogues. Les deux dernières commandes simulent l’installation sans réseau. Les empreintes détectent les écarts de contenu avec le kit de départ. Elles ne certifient pas l’origine du ZIP.

### 2. Préparer les paquets de production

Lis la [notice de préparation](.analyse/jeu-vocal/distribution_base/LIRE-MOI.md) et les [versions et provenances](.analyse/jeu-vocal/distribution_base/INVENTAIRE.md). Prévois au moins 12 Gio libres pour l’installation seule et environ 30 Gio pour un studio complet, en plus de tes créations. Le lot commun sert aussi à la préécoute CPU. Il inclut PyTorch et ses bibliothèques CUDA.

La première commande **utilise Internet** pour récupérer environ 3,44 Go depuis PyPI et PyTorch et installer les paquets dans cette copie. La seconde vérifie l’installation hors ligne. N’utilise `--installer` que sur une extraction vierge.

~~~powershell
py -3.11 -I -S -B -X utf8 $outil paquets --installer
py -3.11 -I -S -B -X utf8 $outil verifier --paquets-seuls
~~~

Après installation, **[Demarrer le studio.cmd](Demarrer%20le%20studio.cmd)** ouvre le studio à une adresse locale. Garde la fenêtre de commande ouverte. Ferme le studio avant de préparer un complément ou de déplacer des fichiers.

### 3. Ajouter Pocket au studio de production

Cette étape est facultative. Pocket TTS utilise cinq profils français distincts des dix voix de production. Il aide à juger le texte, la longueur et les entrées. Les nuances du rendu Qwen et le placement précis des réactions sur les mots se vérifient sur le rendu final.

Depuis la racine du kit, la commande suivante estime le volume sans écrire ni se connecter. Le lancement en module depuis `.analyse\jeu-vocal` permet à Python de résoudre les imports.

~~~powershell
$studio = (Resolve-Path '.analyse\voix-locales\env\Scripts\python.exe').Path
Push-Location -LiteralPath '.analyse\jeu-vocal'
& $studio -B -X utf8 -m atelier2.esquisse.installer --telecharger --simuler
Pop-Location
~~~

Pour installer la préécoute, autorise **environ 265,6 Mo de téléchargement** depuis Kyutai et PyPI. Pocket TTS 4.0.1 et NumPy 2.2.6 restent dans le dossier privé de la préécoute. Le diagnostic final doit afficher `"pret": true` et `"integrite": true`.

~~~powershell
Push-Location -LiteralPath '.analyse\jeu-vocal'
& $studio -B -X utf8 -m atelier2.esquisse.installer --telecharger
& $studio -B -X utf8 -m atelier2.esquisse --diagnostic --complet
Pop-Location
~~~

Avec une copie locale complète du complément, remplace `--telecharger` par `--depuis 'E:\PocketFR'` en indiquant le dossier contenant les sept fichiers et le sous-dossier `lib`. Les empreintes restent contrôlées. Consulte les [crédits des cinq profils](.analyse/jeu-vocal/atelier2/esquisse/ORIGINES.md).

Rouvre le studio, choisis le texte du gâteau et lance la préécoute. Modifie le délai de Mamie et réécoute. Les répliques inchangées peuvent être réutilisées depuis le cache. Si chaque ligne possède déjà un WAV, la préécoute des voix enregistrées fonctionne sans Pocket.

### 4. Produire les voix et les fichiers d’animation

Le pilote NVIDIA doit fournir `nvidia-smi`. Le superviseur contrôle la mémoire, la température et le temps de calcul. Ne lance qu’un rendu à la fois sur ce poste. La première commande **utilise Internet** pour récupérer les poids et les configurations. La seconde contrôle les fichiers hors ligne. Choisis le même profil dans les deux commandes.

~~~powershell
py -3.11 -I -S -B -X utf8 $outil modeles --profil studio --telecharger
py -3.11 -I -S -B -X utf8 $outil verifier --profil studio
~~~

| Profil | Modes disponibles | Volume des modèles |
| --- | --- | ---: |
| `rapide` | Lecture rapide et jeu dirigé sur Qwen Base, calage français | 5,81 Go |
| `bilingue` | Qwen Base et calage français et anglais pour Core | 6,18 Go |
| `qwen` | Profil rapide et régie du dialogue | 9,89 Go |
| `studio` | Profil qwen, VoxCPM2 adapté, distribution mixte et répétition complète | 14,85 Go |
| `tout` | Tous les modèles, dont le calage anglais et VoiceDesign | 19,06 Go |

Pour un premier rendu, ouvre le studio et choisis **Exemple-jeu.json** en mode de jeu dirigé. Écoute le début et la fin de chaque réplique avant de comparer les nuances en contexte. Une émotion forte peut altérer les mots, le débit ou le timbre. Le point de bascule est estimé avant la génération. Ajuste l’intensité et recommence si le résultat sonne forcé. Le mode Vox seul ne prend pas en charge la palette de Qwen.

## Diriger et monter

### Reprendre le jeu sur un seul mot

Avec Inès en **Conversation**, saisis « Arrête de faire cette tête, regarde un peu ce que je t’ai ramené. »

1. Déplie le réglage du jeu. Utilise **Écouter les émotions** pour comparer deux intentions. Les 156 extraits font entendre 26 nuances sur les deux mêmes phrases et les trois mêmes rôles. Ce sont des exemples choisis. Le texte et le timbre changent le résultat.
2. Fais partir Inès sur l’agacement et termine sur la complicité. Dans **Sur quels mots ?**, écris **regarde**. Essaie une intensité de 60.
3. Coche **Changer de débit au repère**. Essaie **Accélérer**, puis **Ralentir**. La valeur zéro laisse le personnage trouver son rythme. Le curseur donne une indication de jeu, sans imposer une durée à l’enregistrement. Les mouvements extrêmes peuvent brouiller la voix. Le studio les atténue quand plusieurs sont combinés.
4. Utilise le mode **Jeu dirigé** pour entendre la scène. Dans **Prises et montage**, réécoute les deux moitiés de la réplique en contexte. Le moment du changement reste une estimation. Une alerte sur le timbre invite à vérifier la voix de chaque côté du repère. Si la diction ou le timbre changent trop, baisse l’intensité et rejoue cette réplique.

Le phrasé a été réglé sur trois voix, Conversation, Proximité et Mamie. Le champ **Jeu** en texte libre et les réglages de synthèse donnent des indications différentes. Une émotion peut être audible sans être nommée correctement. Compare avec la prise de départ et conserve celle qui fonctionne dans la scène.

### Faire réagir le partenaire

Dans le montage, sélectionne la réplique d’un autre personnage juste après une prise Qwen de l’un des trois rôles. Déplie **Rejouer** et le panneau de réaction. Écoute la fin de la réplique précédente. Le studio propose une lecture quand ses indices acoustiques sont assez nets. Tu peux choisir l’interprétation toi-même et essayer l’une des trois réponses, avec ou sans modification du délai. La suggestion prépare une nouvelle prise. Elle ne remplace aucun son en cours.

La voix peut trembler de rire ou d’inquiétude. Le studio peut confondre les deux. Les fichiers WAV personnels et les modèles de jeu personnels restent en dehors de cette analyse. Un changement de décor ne modifie pas l’intention demandée au synthétiseur.

### Faire hésiter Léo sans refaire sa voix

Dans **Prises et montage**, cherche une phrase à deux temps, par exemple « Euh… à Noël ? ». Ouvre **Souffle et rire**. Sélectionne **Soupir** puis **Dans une pause**. Écoute **Dans l’échange**, puis **Avant**. Si le soupir couvre la réponse de l’autre personnage, baisse son niveau ou déplace son entrée. Enregistre une copie pour conserver le résultat.

Le son appartient au personnage. Les cinq gestes viennent de courtes prises synthétiques du studio et restent réservés aux trois portraits Qwen. Chaque son n’existe qu’en un exemplaire par rôle. Une seule touche dans une scène fonctionne souvent mieux qu’un rire répété. Le studio laisse les mots intacts et utilise d’abord le silence disponible. Il indique un éventuel allongement ou prévient si la pause est trop courte ou trop bruyante. Dans ce cas, essaie **Avant les mots** ou **Après les mots**. Une écoute déjà superposée au mot d’un partenaire, un fichier importé et la maquette rapide ne reçoivent pas de geste.

### Ajouter une voix enregistrée

Choisis un fichier WAV par réplique avec les mots correspondants. Le studio accepte un WAV RIFF mono ou stéréo de 0,15 à 24 secondes, entre 8 et 96 kHz, jusqu’à 24 Mio. Utilise du PCM entier ou flottant et garde l’original à part. Le studio prépare une copie mono à 48 kHz et utilise cette voix au montage. Le texte exporté ne contient pas le son. Les WAV importés ne servent ni à fabriquer un timbre ni à entraîner un modèle. Même pour une scène entièrement enregistrée, le **rendu final** fait appel au calage français sur GPU.

### Comparer les prises

Dans **Réglages de jeu et d’espace**, choisir **Prise expressive Vox** pour ajouter une interprétation à une ligne. Avec **Monter en intensité**, l’influence de la consigne augmente pendant la phrase. Écouter cette prise avec les autres avant de la retenir. Ce réglage demande un mode avec VoxCPM2 et une réplique sans jeu mémorisé.

Pour faire entendre qu’une idée en entraîne une autre, écrire deux lignes pour le même personnage. Sur la seconde, dans **Même souffle**, sélectionner **Ajouter une prise continue**. Le studio garde aussi les lectures individuelles. Un creux dans le signal permet de retrouver les deux parties. Au montage, choisir une variante marquée « continue », puis **Lier les deux**. Sans délai explicite, le studio reprend la pause de la prise commune dans ses limites de montage. On peut remplacer une moitié et modifier le délai. Si le texte de l’une change, le studio renouvelle les deux parties.

Pour qu’un personnage acquiesce pendant la phrase d’un autre, écrire sa réaction sur la ligne suivante, par exemple « Ouais. ». Dans **Signe d’écoute après…**, saisir un mot ou un groupe de mots unique de la première phrase. Un décalage de 30 ms fait entrer la deuxième voix juste après ce repère. Si la réaction est trop longue ou le calage incertain, le studio la place après la phrase et signale ce choix au montage.

Dans chaque réplique, **Essais contrastés Vox** ajoute deux versions particulièrement expressives à écouter. Ces variantes ne sont jamais le choix automatique par défaut. Pour une émotion très marquée, vérifier la prononciation, les sons après la phrase, l’identité du rôle et la continuité avec la prise précédente. Le champ garde le texte du scénario. Une graphie de prononciation peut être utilisée pour le son « qui as fait ».

Après le premier enregistrement, **Réactions du partenaire** propose des instants possibles pour un regard ou un très bref « mm ». Avec **Dans un silence uniquement**, le studio mesure les variantes du signe et la pause réelle. Il peut choisir une autre variante si elle tient mieux, sans l’étirer. Les prises verrouillées restent prioritaires. Un indice d’écoute est une suggestion de mise en scène. Le système ignore ce que le personnage peut voir dans le plan.

Pour repérer un changement d’accent, écouter un seul rôle dans **Prises et montage**. **Avant** rejoue ses prises enregistrées et **Mes choix** rejoue les prises en cours. **Ajuster** cherche la réplique entendue. Les silences et les niveaux de ce contrôle diffèrent du montage. Réécouter le mix après avoir sauvegardé.

Pour départager deux montages, ouvre la comparaison à l’aveugle. **Créer la page d’écoute** produit un fichier HTML autonome. Il contient les deux bandes sonores, y compris toute voix importée qui y figure. Rien n’est envoyé automatiquement. **Lire les avis reçus** rassemble les fichiers de réponse JSON.

### Conserver un montage

Le montage en copie conserve la création de départ. Le studio réutilise les prises pour ajuster les délais, les niveaux ou le lieu. Pour rouvrir tes créations avec leurs prises, garde ensemble `.analyse`, `output` et tes enregistrements originaux. Avant d’essayer un autre kit, conserve cette copie de travail complète. Seul le texte est portable entre deux distributions disposant des mêmes timbres. Pour inventer un timbre, prépare le profil `tout`. Le studio conserve les voix personnelles dans le dossier de travail. Le serveur calcule la liste des personnages à l’ouverture. Le catalogue hors ligne reste intact.

Chaque création possède un dossier sous `output/Jeu-vocal/Creations`. Utilise `Mix.wav` comme horloge, `Voix.wav` pour la voix sèche, `Pistes` pour les rôles, `Dialogue.srt` pour les sous-titres et `Bouches` pour les repères de bouche. Le [guide Blender](.analyse/jeu-vocal/calage_blender/LISEZ-MOI.md) accompagne l’importateur. Vérifie le résultat sur tes personnages. Blender, les décors et les fichiers graphiques sont à fournir séparément.

## Contrôles d’écoute facultatifs

Avec les paquets du studio de production installés, ferme le studio et ouvre PowerShell à la racine du kit. La première commande donne la liste des éléments manquants. La deuxième les télécharge, jusqu’à 204,7 Mo au total. La troisième contrôle les fichiers hors connexion.

~~~powershell
$ecoute = '.analyse\jeu-vocal\atelier2\outils_ecoute\installer.py'
py -3.11 -IBS -X utf8 $ecoute --plan
py -3.11 -IBS -X utf8 $ecoute --installer
py -3.11 -IBS -X utf8 $ecoute --verifier
~~~

Pour limiter le choix, ajoute les noms voulus après chaque option, par exemple `--installer ced wespeaker`.

- **ced** ajoute des indices sur le rire et le chuchotement.
- **wespeaker** apporte un deuxième avis sur la proximité du timbre avec le rôle de fiction.
- **whisper** transcrit à nouveau certains mots incertains des prises Qwen sans le texte attendu.

Les trois contrôles fonctionnent sur le processeur. Les indices simples restent disponibles sans téléchargement. Une alerte peut venir d’une intention très marquée. Écoute le passage en contexte avant de l’écarter. Consulte les [conditions et détails de l’installation](.analyse/jeu-vocal/atelier2/outils_ecoute/GUIDE.md).

## Périmètre des contrôles

Les tests du préparateur et ceux du kit V2 sont distincts. Les essais historiques de la première édition ont employé des modèles déjà disponibles sur le poste. Les contrôles V2 hors ligne vérifient les fichiers et le fonctionnement sur des exemples. Ils ne valident ni le téléchargement intégral sur une autre machine ni la qualité artistique d’un rendu.

Après usage, ta copie peut contenir des créations, des imports, des journaux et des caches de voix. Conserve le ZIP de départ à part. Consulte les [crédits et conditions](CREDITS.md) avant toute redistribution.
