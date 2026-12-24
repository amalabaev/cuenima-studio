# Diriger un dialogue avec Core 0.2

[Répliques courtes](../studio/Exemple-Core-Reactions.json) · [Exemple anglais](../studio/Exemple-Core-EN.json) · [Exemple bilingue](../studio/Exemple-Core-Mixte.json) · [Guide du moteur](../core/README.fr.md) · [Installation de Studio](STUDIO.fr.md)

## Essai en deux répliques

1. Décompressez tout le projet. Pour le mode de production sur un nouveau poste Windows compatible, lancez `.\Start.cmd gpu --profile bilingue --fr`. Le kit charge ses modèles localement après installation. Le dossier `core` doit rester à côté de `studio`.
2. Dans **Reprendre un exemple**, choisissez **La coupe de cheveux**. Pour le dialogue bilingue, utilisez **Ouvrir un texte** puis `studio/Exemple-Core-Mixte.json`. L’ouverture directe de [studio.html](../studio/output/Jeu-vocal/studio.html#haircut) permet de modifier les réglages et d’écouter les portraits hors ligne.
3. Repérez **Core 0.2 · FR + EN** dans les modes de génération. Sur la première réplique, écoutez le portrait de Leo. Vous pouvez aussi garder la voix du rôle. Un portrait francophone peut conserver un accent marqué en anglais. Le portrait anglais choisi remplace la voix sur cette seule réplique.
4. Cliquez sur **Créer les voix**. Pour la première réplique du scénario anglais, la recette demande un témoin, quatre interprétations et une reprise. Le calcul est séquentiel. Pour aller plus vite, choisissez **Sans témoin** et videz **Rejouer la fin**.
5. Dans **Prises et montage**, comparez le témoin, le profil standard et la réaction reprise avec **Seule** et **En contexte**. Gardez celle qui convient au personnage. Modifier un choix de prise, le délai ou le gain permet de remonter sans relancer Qwen.

## Essayer une réaction courte

Choisissez **Tu savais ? · Répliques courtes** dans [l’éditeur](../studio/output/Jeu-vocal/studio.html#replies) ou ouvrez [le scénario](../studio/Exemple-Core-Reactions.json). Inès pose une question en français. June répond en anglais. En mode Core, les deux répliques donnent huit prises au total. Avec **Réplique courte → 1 seule prise**, vous économisez trois générations par ligne. Le compteur tient compte du choix.

La première prise conserve le texte, la direction et la graine d’origine. Les trois suivantes font varier le rythme, le jeu et l’intonation en gardant le même portrait. Une variante peut modifier la ponctuation finale transmise au moteur. Le scénario et les sous-titres conservent vos mots. Studio laisse la hauteur et la vitesse de l’enregistrement intactes.

Le tri tient compte des bruits parasites, des durées inhabituelles, des écarts de timbre et, si possible, des mots reconnus. Une question surprise et une excuse discrète appellent des contours de voix différents. La recommandation sert à commencer l’écoute. Comparez les autres prises, seules et en contexte. Sur un seul mot, une voix familière peut encore sonner faux.

Ce mode traite une seule intention à partir de 25 %, sur cinq mots et 44 caractères au maximum. Les phrases multiples, les bascules, les mots accentués, l’audition spécialisée et les reprises de fin gardent leurs propres réglages. Les modes naturel, rire et sanglot restent en lecture simple. Rouvrir un ancien montage conserve les prises déjà choisies.

Le choix automatique peut manquer une ironie ou préférer une prise trop sage. Écoutez en particulier la dernière syllabe des questions. Le tri tient compte de sa montée même si le début de la phrase est plus haut. Quand deux interprétations sont peu modulées et très proches, Studio privilégie la première. Si toutes les prises échouent aux contrôles, Studio indique **Original conservé** et demande une écoute.

**Suspendre** en mode Core termine et enregistre la réplique en cours. Les contrôles de sécurité restent actifs pendant le calcul. Pour comparer une autre lecture, sélectionnez-la dans **Prises et montage** puis cliquez sur **Actualiser ce montage**. Le mix et les repères de bouche suivent le nouveau WAV. Les fichiers audio des autres prises restent inchangés.

## Jouer le moment où le personnage se reprend

> Bold haircut. **Wait**, you did it yourself?

**Bold** porte la première intention. **Wait** marque le passage de l’ironie à la gêne. Les deux mots doivent être identifiables sans ambiguïté, l’accent avant le pivot. Le raccourci **Ironie → gêne** prépare les réglages, qui restent modifiables.

- **Profil** choisit les directions anglaises standard ou le profil spécialisé dans l’ironie sèche. Les 26 intentions de Core sont disponibles en lecture simple.
- **Audition** demande 2, 4 ou 6 interprétations en plus du témoin. Elle nécessite le profil d’ironie sèche, un mot à appuyer et une intensité d’ironie supérieure à zéro, constante ou suivie de gêne sur un mot. La sélection compare les prises brutes à la voix de départ et au témoin. Sans proposition admissible, le témoin reste sélectionné.
- **Gêne** change la dose de fin pendant la synthèse. **Rejouer la fin** demande en plus une seconde version de la réaction, à une autre intensité. Cette fonction exige un pivot suivi et une pause exploitable. Si le raccord est incertain, Studio conserve l’original et signale le refus. Une reprise réussie conserve exactement le début de la prise brute jusqu’au raccord. Les gains et effets du mix peuvent ensuite varier.
- **Graine** vaut 42 par défaut. La recette de sélection peut aussi utiliser la graine suivante. Chaque prise enregistre sa graine. Une graine seule ne garantit pas le même résultat sur deux configurations.

## Fichiers et limites

Dans `studio/output/Jeu-vocal/Creations/<id>`, retrouvez le mix, les voix, les prises d’écoute, les pistes séparées, le SRT et le dossier `Bouches`. Dans `Distribution.json`, chaque entrée `core` précise la recommandation initiale, le suivi du mot et, après une reprise, le nombre d’échantillons conservés. Le champ `pick` suit votre choix au montage. `Scene.json` conserve le texte et les réglages. Les WAV originaux et les rapports d’audition restent dans le dossier de travail local `studio/.analyse/jeu-vocal/takes/<id>_core`.

La maquette rapide sur processeur reste francophone. Le mode Core nécessite Qwen Base 1,7B sur GPU. Les répliques françaises utilisent aussi le calage CTC français. Pour une prise courte, `core.performance` décrit la consigne reçue par le moteur et `core.review` précise le résultat du tri. Un score nul au sens JSON (`null`) signale une prise écartée du classement. Les scores se comparent uniquement entre lectures d’une même ligne.

Le mode Core suspend certaines fonctions françaises, notamment les guides, les prises liées, la direction VoxCPM2 et les imports WAV. Les indications libres aident à préparer la scène. Les réglages structurés de la palette pilotent Qwen. L’intensité peut changer le timbre, surtout en fin de phrase. Les répliques très courtes demandent souvent un choix manuel.

## Bouches en anglais

Le profil `bilingue` complète `rapide` avec le [modèle anglais Wav2Vec2](https://huggingface.co/facebook/wav2vec2-base-960h/tree/22aad52d435eb6dbaf354bdad9b0da84ce7d6156), soit environ 378 Mo supplémentaires. Les poids restent hors de l’archive source. Pour ajouter ce seul modèle à un Studio installé, ouvrez PowerShell à la racine du dépôt. La première commande de préparation affiche le volume. La suivante télécharge les fichiers et la dernière les vérifie.

~~~powershell
$prep = '.\studio\.analyse\jeu-vocal\distribution_base\preparer.py'
python -IBS $prep modeles --modeles ctc_en
python -IBS $prep modeles --modeles ctc_en --telecharger
python -IBS $prep verifier --modeles-seuls --modeles ctc_en
~~~

Après la synthèse, Studio recale les lettres sur le son de la prise avec le processeur. [CMUdict](ATTRIBUTIONS.md) fournit les prononciations. Par exemple, « phone » appelle le contact de la lèvre et des dents, et « thumb » se termine par une fermeture unique. « 21 » peut se caler sur « twenty one ». Écrivez les dates, noms et nombres ambigus comme vous voulez les entendre.

Lorsqu’un code ou une heure n’a pas de lecture certaine, les intervalles numériques conservent le mouvement lié à l’énergie du signal, sans phonèmes supposés. Un mot manquant ou un silence au milieu d’un mot entraîne un retour au calage estimé. Vérifiez les lignes signalées, surtout sur les noms propres et les réactions d’un mot.

L’éditeur affiche la méthode employée pour chaque prise. Dans `Reperes.json`, `en-ctc` indique un calage sur le son et `en-estimate` une estimation. Un modèle absent, une écriture ambiguë ou une reconnaissance trop incertaine entraînent un repli. Les deux méthodes appliquent les règles de prononciation anglaises. Vérifiez les enchaînements rapides, les accents régionaux et les voix qui se chevauchent dans Blender.

### Recaler un ancien montage

Choisissez une création avec `Reperes.json`, `Mix.wav` et `Pistes`. À la racine du dépôt, remplacez `ID_SCENE` par le nom de la création. Le répertoire de sortie doit être neuf, dans un dossier existant.

~~~powershell
$python = '.\studio\.analyse\voix-locales\env\Scripts\python.exe'
& $python -B .\tools\realign.py '.\studio\output\Jeu-vocal\Creations\ID_SCENE' '.\Nouvelles-bouches' --fps 30
~~~

Importez `Nouvelles-bouches/Bouches/timeline.json` dans Blender. Le fichier `Recalage.json` donne le résultat ligne par ligne. L’outil crée une livraison d’animation séparée, en conservant le mix, les pistes et les repères déjà calés. La séance d’origine et les choix de montage restent intacts. Aucune voix n’est régénérée.

## Pour les développeurs

`language` se choisit par ligne, avec `fr` par défaut. Pour un dialogue anglais ou mixte, passez `--mode core` à `atelier.py`. Le schéma reprend [Plan.from_studio](../core/cuenima_core/_plan.py) et ajoute cinq champs facultatifs.

| Champ | Valeurs |
| --- | --- |
| `core_voice` | `ben`, `june`, `leo`, `ada`, `maya` en anglais. Omis pour la voix du rôle. |
| `core_short` | `false` pour une seule prise courte. Si omis ou à `true`, le mode automatique s’applique aux répliques admissibles. |
| `core_takes` | 0 pour désactiver l’audition spécialisée, ou 2, 4, 6 pour l’audition. |
| `core_retake` | 0 à 100, différent de la dose de fin. Omettre pour désactiver. |
| `core_seed` | Entier entre 0 et 2 147 483 647. |

Le lanceur peut définir `CUENIMA_MODEL_ROOT` avec le chemin absolu d’un projet local de confiance contenant `.analyse/qwen-tts/modele` et, pour le français, `.analyse/film70/calage`. Le modèle anglais est cherché dans `studio/.analyse/calage-en`, puis dans `.analyse/calage-en` à la racine partagée si le dossier local est absent. Le moteur Python et ses dépendances doivent déjà être installés. Les téléchargements et les nouveaux rendus restent propres au projet courant.
