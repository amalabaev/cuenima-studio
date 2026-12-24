# Essayer un dialogue sous Windows

Pour entendre tes répliques, ouvre **Demarrer la maquette.cmd** à la racine du kit décompressé dans un dossier local court, par exemple `E:\Studio`. Garde le chemin après l’installation. Si Windows signale l’erreur 206, reprends le ZIP d’origine et extrais-le dans un dossier plus court. Garde la fenêtre ouverte pendant la séance. Sous Windows 11 x64, le lanceur utilise CPython 3.11 x64 avec la commande `py`.

Au premier lancement, compte **540,4 Mo de téléchargement**, puis environ **801 Mo sur disque**. Laisse au moins 3 Gio libres avant l’installation, dont 2 Gio pour la préécoute et les fichiers de travail. À chaque ouverture, le contrôle hors connexion relit les fichiers installés. Compte quelques secondes à environ une minute sur un disque lent ou occupé. Le calcul des voix et du mix reste local.

1. Ouvre le texte du gâteau, avance ou retarde la réponse de Mamie et choisis **Écoute rapide**.
2. Essaie une autre voix, puis une autre pause. Les prises inchangées restent disponibles dans le cache.
3. Exporte la maquette pour obtenir le mix, les pistes des personnages, les sous-titres et les bouches provisoires. Vérifie ces repères dans Blender. La position des lettres est estimée.

Les cinq voix de Pocket servent à juger le débit, l’intelligibilité et les enchaînements. Les voix et le jeu de production de Qwen et VoxCPM2 se préparent avec le [guide du studio](../../../../README.md). Les deux installations sont indépendantes. Ferme la première fenêtre avant d’utiliser l’autre studio sur les mêmes scènes.

## Commandes facultatives

Depuis la racine du kit dans PowerShell, exécute la commande adaptée. Le plan et le contrôle fonctionnent sans réseau.

~~~powershell
$outil = '.analyse\jeu-vocal\atelier2\legere\demarrer.py'
py -3.11 -IBS -X utf8 $outil --plan
py -3.11 -IBS -X utf8 $outil --installer
py -3.11 -IBS -X utf8 $outil --verifier
py -3.11 -IBS -X utf8 $outil
~~~

`--installer` prépare le dossier privé `cpu` puis ouvre le studio. Ajoute `--sans-lancer` pour t’arrêter après la vérification. Pour une installation depuis une copie locale, ajoute ensemble `--roues 'E:\Roues'` et `--pocket 'E:\PocketFR'`. Le premier dossier doit contenir les 31 roues vérifiées. Le second doit contenir le modèle, le tokenizer, les cinq profils et le sous-dossier `lib` avec Pocket et NumPy.

Une interruption de transfert n’écrase aucun environnement existant. Relance l’installation. En cas d’échec du contrôle de fichiers, extrais le kit dans un nouveau dossier court et relance la commande. Conserve tes scènes, tes WAV et tes exports avant de changer de dossier.

## Contenu et limites

- Le programme lit 30 entrées du [catalogue de paquets](../../distribution_base/paquets.json) et la roue [PyTorch 2.7.1 CPU sous Windows](https://download.pytorch.org/whl/cpu/torch/). Il extrait les bibliothèques nécessaires dans un environnement Python séparé, avec les notices de licence. Il omet les fichiers de développement C++ de PyTorch, les outils de compilation, une page de manuel Unix et un cache de compilation NumPy. Les versions, les empreintes des roues et celle de l’arbre installé sont vérifiées.
- L’installateur de la préécoute fournit [Pocket TTS 4.0.1](https://pypi.org/project/pocket-tts/4.0.1/), NumPy 2.2.6, le modèle français sans clonage et ses cinq profils. Consulte les [origines et crédits](../esquisse/ORIGINES.md). Les empreintes vérifient l’intégrité des ressources. Utilise une copie du kit dont tu connais la provenance.
- Le studio n’installe aucun pilote, environnement système ni serveur distant. Il ouvre une adresse locale temporaire sur cet ordinateur. La préécoute utilise le processeur. Son profil est limité à cette application. Les outils de compilation et le serveur de démonstration de Pocket ne sont pas installés.
