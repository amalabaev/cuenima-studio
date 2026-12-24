# Studio vocal · premier essai

[Notice française complète](../studio/README.md) · [Guide détaillé en anglais](STUDIO.md) · [Crédits et conditions](../studio/CREDITS.md)

À la racine du projet, `.\Start.cmd --fr` ouvre le menu en français dans PowerShell. Choisis **3** pour la maquette CPU, **4** pour Qwen sur GPU, **5** pour les contrôles hors connexion ou **6** pour estimer les téléchargements. Le tableau indique les accès directs si tu préfères les lanceurs natifs.

Pour une production en anglais, consulte le [guide de Core](CORE-STUDIO.fr.md). Le profil `.\Start.cmd gpu --profile bilingue --fr` prépare Qwen et les deux modèles de calage. Le mode maquette reste francophone.

## Choisir le bon point de départ

| Pour… | Ouvre dans le dossier `studio` |
| --- | --- |
| Écrire et écouter les exemples fournis, sans installation | [Le gâteau de secours](../studio/output/Jeu-vocal/studio.html#gateau) dans un navigateur |
| Entendre tes propres mots sur le processeur | `Demarrer la maquette.cmd` |
| Diriger les voix Qwen et VoxCPM2 ou monter les prises de production | `Demarrer le studio.cmd` après préparation des paquets et des modèles nécessaires |

**Les deux lanceurs natifs se trouvent directement dans `studio`**, à côté de `controle_kit.py`. L’interface est en français. La page HTML ouverte directement permet d’écouter les dix portraits dans **Distribution** et de modifier puis **Enregistrer le texte**. Pour une écoute de tes modifications, utilise l’onglet local ouvert par le lanceur.

## Essayer deux rythmes pour la chute

Sous Windows 11 x64, installe CPython 3.11 x64 avec le lanceur `py`. Extrais tout le projet dans un chemin local court et définitif, par exemple `E:\PS`. Garde `studio\.analyse` et `studio\output` ensemble. Pour la maquette, prévois 3 Gio libres, 540,4 Mo de téléchargement au premier lancement et environ 801 Mo installés.

1. Choisis la maquette dans le menu ou ouvre directement `studio\Demarrer la maquette.cmd`. Garde la fenêtre de commande ouverte. Dans l’onglet **Local · version légère**, choisis **Reprendre un exemple…** puis **Le gâteau de secours**. Tu peux aussi charger [Exemple-jeu.json](../studio/Exemple-jeu.json) avec **Ouvrir un texte**.
2. Lance **Écoute rapide**. Sur la troisième réplique, celle de Mamie, déplie **Réglages de jeu et d’espace**. Passe **Délai avant (ms)** de `780` à `200` et relance l’écoute. Entends-tu la différence avant « Le mien » ? Dans le fichier JSON, `gap` s’exprime en secondes, donc `0.2` pour 200 ms.
3. Clique sur **Exporter la maquette**, puis **Ouvrir le dossier**. Sous `studio/output/Jeu-vocal/Maquettes/`, conserve le dossier entier. Vérifie `Mix.wav`, les voix séparées dans `Pistes`, `Dialogue.srt` et les repères provisoires de `Bouches`. Le [guide Blender](../studio/.analyse/jeu-vocal/calage_blender/LISEZ-MOI.md) explique leur import.

**Retrouver une écoute récente** donne accès aux 24 dernières séances terminées encore en cache. **Exporter cette écoute** conserve le son. **Rouvrir le texte** ou l’ouverture de `Scene.json` restaure le texte et les réglages de lecture. Garde tes WAV originaux à part, le texte seul ne les contient pas.

## Commandes natives et contrôles

Dans PowerShell, pars de la racine du projet. Entre une seule fois dans `studio`. Ces contrôles et la simulation fonctionnent hors connexion.

~~~powershell
Set-Location -LiteralPath .\studio
py -3.11 -I -S -B -X utf8 controle_kit.py
py -3.11 -I -S -B -X utf8 controle_v2.py
$cpu = '.analyse\jeu-vocal\atelier2\legere\demarrer.py'
py -3.11 -I -S -B -X utf8 $cpu --plan
~~~

La première commande ci-dessous télécharge les composants de la maquette si nécessaire. La deuxième contrôle les fichiers installés. La dernière ouvre la séance. Le [guide de la maquette](../studio/.analyse/jeu-vocal/atelier2/legere/GUIDE.md) décrit aussi l’installation depuis des fichiers locaux.

~~~powershell
py -3.11 -I -S -B -X utf8 $cpu --installer --sans-lancer
py -3.11 -I -S -B -X utf8 $cpu --verifier
py -3.11 -I -S -B -X utf8 $cpu
~~~

## Passer au jeu dirigé

Les cinq voix Pocket servent à juger les mots et les entrées. Pour entendre le changement d’intention sur « Cache », utilise le rendu **Jeu dirigé · Qwen**. Ferme d’abord la maquette avec **Fermer le studio**. Les deux installations sont indépendantes.

Depuis `studio`, ces deux simulations hors connexion donnent le volume des paquets et du profil minimal pour ce rendu.

~~~powershell
$prep = '.analyse\jeu-vocal\distribution_base\preparer.py'
py -3.11 -I -S -B -X utf8 $prep paquets
py -3.11 -I -S -B -X utf8 $prep modeles --profil rapide
~~~

Pour préparer ce profil avec l’assistant, lance `.\Start.cmd gpu --profile rapide --fr` depuis la **racine du projet**. L’assistant utilise `--profile` et le préparateur natif `--profil`. Pour les étapes manuelles, suis la [préparation de la production](../studio/.analyse/jeu-vocal/distribution_base/LIRE-MOI.md). Les paquets communs représentent environ 3,44 Go à télécharger. Le profil `rapide` ajoute 5,81 Go de modèles. Choisis `studio` pour VoxCPM2 et la distribution mixte, `tout` pour inventer une voix. Le rendu demande un GPU NVIDIA compatible BF16, un pilote compatible CUDA 12.8 et `nvidia-smi`. Relance `Demarrer le studio.cmd`, ouvre `Exemple-jeu.json`, choisis **Jeu dirigé · Qwen** puis **Créer les voix**. Écoute les mots autour de « Cache » dans **Prises et montage**. **Enregistrer une copie** préserve le montage de départ. Les productions sont sous `studio/output/Jeu-vocal/Creations/`.

## Si l’essai bloque

- **Erreur Windows 206 ou dossier déplacé.** Sauvegarde tes créations et tes WAV, puis repars d’une extraction neuve dans un chemin plus court. Évite de déplacer un environnement Python installé.
- **Export indisponible.** Relance **Écoute rapide** après toute modification, puis exporte la version entendue.
- **Studio en installation partielle.** Vérifie le profil effectivement installé. La préécoute Pocket dans le studio de production se prépare séparément. Avec un WAV sur chaque ligne, la préécoute fonctionne sans Pocket. Le rendu final exige encore le calage français sur GPU.
- **Paquets de production déjà présents.** Réserve `paquets --installer` à un environnement de production vierge. Après une installation interrompue, conserve les journaux et recommence dans une copie propre. Pour les modèles, tu peux relancer la même commande de téléchargement.

Dans cette version, le serveur compose la distribution en mémoire. Pour retrouver une voix que tu as créée, utilise le studio local. L’éditeur HTML ouvert directement conserve ses portraits d’origine.

La [notice du studio](../studio/README.md) détaille les émotions, les réactions du partenaire, les respirations, les prises continues, les imports WAV et les [contrôles d’écoute facultatifs](../studio/.analyse/jeu-vocal/atelier2/outils_ecoute/GUIDE.md).
