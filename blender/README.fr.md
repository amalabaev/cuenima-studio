# Cuenima Studio pour Blender 4.5 LTS

Désactive toute ancienne version de l’extension avant d’activer Cuenima Studio. Les scènes conservent leurs propriétés. Pour les scripts Blender, utilise `bpy.ops.cuenima_studio`.

[English](README.md) · [Guide détaillé du panneau](extension/LISEZ-MOI.md) · [Provenance](PROVENANCE.md)

L’exemple **Les clés du vélo** met en scène Inès et Léo dans le hall. Au fil des sept répliques, Léo dit deux fois « Je lui ai prêté mon vélo ». La première fois, il insiste sur le verbe. La seconde, il précise de quel véhicule il s’agit. Observe ses sourcils et son buste.

Le dossier [example](example/) contient déjà le mix stéréo, les deux chronologies et les sous-titres. Tu peux créer le plateau hors connexion, sans installer le studio vocal ni télécharger de modèle.

## Construire et installer l’extension

Dans le dossier `blender`, lance ces commandes avec Python 3.11 ou plus récent. La bibliothèque standard suffit.

```sh
python -B test_blender.py -v
python -B build.py
```

Par défaut, le ZIP se trouve dans `../../dist/cuenima_studio-1.2.0.zip` à partir du dossier `blender`. Pour choisir une destination, lance `python -B build.py --out-dir ./packages`. Une nouvelle construction remplace le ZIP du même nom. Garde le dossier `example` à côté des sources pour l’import.

Dans Blender, ouvre **Édition → Préférences → Extensions**, puis le menu en haut à droite. Choisis **Installer depuis le disque**, sélectionne le ZIP sans le décompresser et vérifie que **Cuenima Studio** est activé.

## Jouer la scène

1. Dans la vue 3D, appuie sur **N**. Dans **Cuenima Studio**, clique sur **Ouvrir une création** et choisis `example/Bouches/timeline.json`.
2. Garde **Lieu du studio** pour retrouver le hall. Coche **Jeu du corps** pour faire ressortir les mots d’appui. Laisse **Alterner les portraits** décoché pour voir les deux visages ensemble.
3. Clique sur **Nouveau plateau papier**. Une scène distincte s’ouvre. Appuie sur **Espace** pour lire, **Pavé numérique 0** pour la vue caméra et **Z** pour choisir l’aperçu des matériaux.
4. Pour essayer les coupes automatiques, coche **Alterner les portraits** et crée un deuxième plateau. La caméra montre un visage à la fois. Pour modifier le jeu du plateau actuel, essaie **Accentuer le regard** puis **Recaler cette scène**. Les clés de caméra gardent leurs dates.

| Repère à vérifier | À 24 i/s | À 30 i/s |
|---|---|---|
| Appui sur « prêté » | 43 | 54 |
| Appui sur « vélo » | 130 | 162 |
| Léo passe de l’hésitation à la peur sur « coffre » | 195 | 243 |

La scène à 24 i/s compte 257 images. Pour obtenir 321 images à 30 i/s sur le même mix, ouvre `example/Bouches/timeline-30.json` et crée un nouveau plateau. Enregistre le résultat dans Blender.

## Vérifier le composant

Le test portable utilise le lecteur de l’extension. Il contrôle le mix, les deux chronologies, les appuis, les bascules, les fermetures des lèvres et la durée couverte par les plans. Il construit aussi un ZIP temporaire et compare ses 66 fichiers aux sources. L’installation, la lecture dans la vue 3D et le rendu se vérifient dans Blender.

La [licence GPL-3.0-or-later](extension/LICENSE) couvre le code de l’extension. Les [dessins](extension/NOTICE), le [mix et le dialogue](../LICENSING.md) sont sous CC BY 4.0. Crédite les médias utilisés si tu diffuses ton rendu. Consulte la [provenance](PROVENANCE.md) avant toute redistribution.
