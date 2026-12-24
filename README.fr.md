# Cuenima Studio

[English](README.md) · `cuenima-studio` · **0.2.0-alpha.2** · Dialogues en français et en anglais et animation en papier découpé · [Conditions de diffusion](LICENSING.md)

**« C’est toi qui as fait ça ? »** Selon la voix, on peut entendre une accusation, un compliment ou une blague. Fais varier l’intention au milieu d’une phrase, écoute comment le partenaire lui répond, puis exporte les pistes séparées, les sous-titres et les mouvements de bouche vers une scène Blender modifiable.

**[Participer au casting à l’aveugle](https://cuenima-casting.amalabaev.chatgpt.site/?lang=fr)** · Quelle prise choisirais-tu pour ton animation ? Écoute trois répliques en anglais, traduites à l’écran, puis découvre comment les prises ont été réalisées. Aucun compte requis. L’envoi des votes et du commentaire est facultatif.

**[Essayer Core 0.2 dans Studio](docs/CORE-STUDIO.fr.md)** · [Répliques courtes](studio/Exemple-Core-Reactions.json) · [Scène anglaise](studio/Exemple-Core-EN.json) · [Dialogue bilingue](studio/Exemple-Core-Mixte.json)

Choisis la langue de chaque réplique. Compare quatre lectures d’une réaction courte ou rejoue le passage de l’ironie à la gêne. Le modèle de calage anglais facultatif place les bouches sur la voix enregistrée. L’éditeur signale les repères qui restent estimés. Cinq voix anglaises de synthèse sont disponibles. La maquette CPU reste en français.

**[▶ Voir les scènes Blender et écouter les comparaisons](https://amalabaev.github.io/cuenima-studio/reel/?lang=fr)** · [16 extraits français et film de 42 s](https://amalabaev.github.io/cuenima-studio/?lang=fr) · [Télécharger l’alpha](https://github.com/amalabaev/cuenima-studio/releases/tag/v0.2.0-alpha.2)

[![The Part. June annonce à Leo le résultat de son casting. Comparer les deux lectures.](demo/reel/the-part.jpg)](https://amalabaev.github.io/cuenima-studio/reel/?lang=fr)

**The Part · 12 s** — Écoute June annoncer la nouvelle à Leo, puis la même scène avec les prises proposées par Studio. Choisis **Gros plan** pour comparer la bouche sur « phone » et « me » au ralenti. Ces exemples choisis utilisent des voix de synthèse. [Script](demo/reel/the-part.json) · [Méthode et crédits](demo/README.md#studio-02-reel)

**[Voir le film de 42 secondes](https://amalabaev.github.io/cuenima-studio/?lang=fr#film)** · [Voix de départ](demo/audio/base.wav) · [Sourire](demo/audio/smile.wav) · [Fragilité](demo/audio/fragile.wav) · [Origine des prises](demo/README.md)

## Installer avec pip

Sous Windows 11 avec Python 3.11 64 bits, choisis un dossier de travail neuf ou vide. Les commandes suivantes installent [Studio sur PyPI](https://pypi.org/project/cuenima-studio/), extraient les sources et les vérifient sans télécharger les modèles. Ouvre ensuite `Cuenima\Start.cmd`. Les [démos hors ligne](https://github.com/amalabaev/cuenima-studio/releases/download/v0.2.0-alpha.2/cuenima-studio-demos-0.2.0-alpha.2.zip) sont séparées.

```powershell
py -3.11 -m pip install "cuenima-studio==0.2.0a2"
py -3.11 -m cuenima_studio init .\Cuenima
py -3.11 -m cuenima_studio check --workspace .\Cuenima
```

## La première minute

1. Extrais tout le dossier. Ouvre [demo/index.html](demo/index.html#fr) **sur ton ordinateur** en français. Les 16 extraits fonctionnent sans compte, installation ni micro. Sur GitHub, télécharge d’abord l’archive.
2. Écoute la même phrase en six prises. Les trois dernières utilisent aussi un guide sonore. Compare ensuite les deux réponses à une partenaire qui chuchote.
3. Ouvre [Le gâteau de secours](studio/output/Jeu-vocal/studio.html#gateau) en local. L’éditeur en français permet d’écouter les exemples intégrés. Pour entendre ton propre texte, passe à la maquette CPU ou au studio GPU.

## Par où commencer ?

| Composant | Utilité | Premier essai |
| --- | --- | --- |
| [Studio](docs/STUDIO.fr.md) | Distribution, rythme, intention, placement dans la pièce et export | Sous Windows 11 x64, installe CPython 3.11 x64 avec le lanceur Python. Ouvre [Start.cmd](Start.cmd) ou lance `.\Start.cmd --fr`. |
| [Core](core/README.fr.md) | 26 intentions, placement du mot pivot et intervention facultative sur Qwen3-TTS 12Hz 1.7B Base | Depuis `core/`, lance `python -m cuenima_core --pivot Cache`. Python 3.11 ou plus suffit pour calculer la courbe. |
| [Blender](blender/README.fr.md) | Scène papier modifiable, bouches, regards, gestes | Avec Blender 4.5 LTS et Python 3.11 ou plus, lance `python blender/build.py --out-dir dist`, installe le ZIP et ouvre [la chronologie fournie](blender/example/Bouches/timeline.json). |
| [Recherche](research/README.md) | Calcul des vecteurs d’expression à partir de paires d’activations | Essaie les données fictives avec NumPy. Les données d’entraînement d’origine restent privées. |

Le mode Core utilise directement le SDK intégré. Les autres modes français gardent leur moteur habituel.

## Créer un dialogue

Conserve les dossiers ensemble dans un chemin court où tu peux écrire. Dans PowerShell à la racine du projet, lance ces commandes une par une.

```powershell
.\Start.cmd plan
.\Start.cmd cpu --fr
```

La première estime les volumes hors connexion. La seconde demande ton accord avant le premier téléchargement, puis ouvre la maquette Pocket TTS avec cinq voix françaises. Prévois **540 Mo à télécharger et 3 Gio libres**. Choisis **Le gâteau de secours**, remplace la pause de Mamie de 780 ms par 200 ms, puis clique sur **Écoute rapide** et **Exporter la maquette**. Les repères de cette maquette sont approximatifs.

Pour les bouches en anglais, lance `.\Start.cmd gpu --profile bilingue --fr`. Ce profil inclut Qwen et les deux modèles de calage, soit environ **6,18 Go de modèles**. [Ajouter uniquement le modèle anglais ou recaler un ancien projet](docs/CORE-STUDIO.fr.md#bouches-en-anglais).

Pour diriger les voix de Qwen, lance `.\Start.cmd gpu --profile rapide --fr`. Il faut un GPU NVIDIA compatible BF16 et un pilote compatible CUDA 12.8. La première installation télécharge environ **3,44 Go de paquets et 5,81 Go de modèles**. Le [guide complet](docs/STUDIO.md) détaille les profils VoxCPM2, la création de voix et l’alignement. Le rendu sonore de la maquette CPU diffère de celui de la démonstration.

## Jusqu’où peut-on lui faire confiance ?

Dans les essais exploratoires à l’aveugle, les évaluateurs IA ont reconnu la prise la plus rapide dans **35 paires sur 36** avec le nouveau réglage. Parmi 26 intentions de jeu, ils ont retrouvé le libellé exact pour **36 prises sur 156**. Plusieurs intentions se confondent à l’oreille. Les évaluateurs partageaient le même modèle et aucun panel humain indépendant n’a participé. Les extraits ont été sélectionnés dans des sessions du Studio.

Consulte les [résultats détaillés](docs/RESULTATS.md) et les [mesures](docs/results.csv). Avant de produire un épisode entier, essaie quelques répliques et vérifie la prononciation, le timbre, le bruit, le placement des intentions et la synchro des lèvres.

## Contribuer

Avec Python 3.11, lance `python -B tools/check.py`. Ajoute `--require-numpy` pour exiger les tests de recherche. Les contrôles s’exécutent hors connexion. Consulte les [conseils de contribution](CONTRIBUTING.md), les [précautions de confidentialité](SECURITY.md) et le [journal des changements](CHANGELOG.md).

Utilise des voix autorisées et signale les prestations de synthèse. Consulte les [crédits](docs/ATTRIBUTIONS.md) et les [conditions par composant](LICENSING.md). Le [code principal](LICENSE) relève d’Apache 2.0. L’extension et l’importeur Blender sont sous GPL-3.0-or-later. Les médias et profils sont sous CC BY 4.0 ou CC BY-SA 4.0 selon les fichiers.
