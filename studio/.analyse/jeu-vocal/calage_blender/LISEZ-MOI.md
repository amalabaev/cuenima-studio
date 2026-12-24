# Repères de bouche pour Blender

Le son reste le maître du temps. Chaque personnage reçoit une piste complète. Deux bouches peuvent donc bouger dans la même image, y compris au milieu d’un plan de réaction.

## Choisir un fichier

- `timeline.json` suit la cadence demandée, 24 images/s par défaut.
- `timeline-30.json` convient à la chaîne de l’épisode 14. Le calcul repart des secondes du mix. Si la cadence demandée est déjà de 30 images/s, utiliser directement `timeline.json`.
- `reperes.csv` indique chaque image couverte par une réplique et la case de bouche retenue. `bilabiales.csv` aide à relire les fermetures P, B et M.
- `rapport.json` compte les chevauchements, les sources d’énergie, les fermetures et les points à revoir.

## Voir les courbes dans Blender

Dans la console Python de Blender, remplacer le dossier ci-dessous par celui de l’export.

```python
from pathlib import Path
import runpy
dossier = Path(r"E:\chemin\vers\le\calage")
importer = runpy.run_path(str(dossier / "import_blender.py"))["importer"]
scene = importer(dossier / "timeline.json", mots=False)
```

Sélectionner ensuite la nouvelle scène **Repères**. Chaque objet vide porte des clés sur `viseme`, `replique`, `atlas`, `u`, `v`, `ouverture` et `rms`. Les poses et les coordonnées UV changent par paliers. L’ouverture et l’énergie sont interpolées linéairement. L’option `mots=True` ajoute les débuts de mots aux marqueurs de répliques.

Le script attend un appel explicite. Il laisse intactes la scène de départ et ses ressources. Il ne charge ni son, ni personnages, ni textures. Aucun rendu ni enregistrement automatique.

## Réutiliser le plateau en papier découpé

Sur une **copie déjà calée** du découpage, la commande suivante crée un plateau supplémentaire sans changer les sources.

```powershell
python recaler_plateau.py plateau.json timeline-30.json plateau-recale.json
```

Elle exige la même longueur et la même cadence. Seule la case de bouche des clés visibles change. Le sourire du plan est conservé et les réactions hors dialogue sont préservées par défaut. L’option `--fermer-hors-voix` efface ces réactions sur les personnages suivis. Le programme refuse d’écraser une destination existante. Vérifier que le plateau et le dialogue racontent la même scène. Une bouche hors champ ne devient pas visible.

Pour adapter son propre moteur JavaScript à une scène, charger `bouches.cjs` et remplacer le choix de la case de bouche dans le code de génération du plan. L’index `frame` doit être global.

```js
const { bouche } = require('./bouches.cjs')
// À l’endroit où le moteur choisit la bouche dans chaque visage
let mp = bouche(timeline, k, frame, sm, amp, mouthIdx)
         ?? lipShape(k, talk, sm, amp, reaction)
```

Les lignes historiques seules suivent le personnage principal du plan. L’adaptateur consulte chaque piste, même pendant une interruption. Le cadrage, les gestes et le montage restent à régler selon la scène.

## Lire le format

Les champs `a` et `z` représentent l’intervalle d’images **[a, z)** en partant de zéro. L’image Blender correspondante est `frame + 1`. Les marques CTC sont arrondies une seule fois pour `lines[].marks`. Les champs `words` et `pauses` de la **sortie** sont aussi en images globales. Les temps `start`, `end`, `ctc` et `target` restent en secondes.

Chaque entrée `tracks[p]` contient la pose `ph`, l’ouverture `open`, le niveau `rms`, la case `atlas` et le numéro de réplique `i` pour chaque image. Le numéro 0 indique une absence de réplique. Le rapport distingue les images partagées entre plusieurs répliques (`overlap_frames`) et la durée réellement commune hors pauses déclarées (`overlap_s`). Les indices de l’atlas commencent à 0. Le dessin neutre utilise le sourire 0,075 du jeu à 235 cases, sur 17 colonnes et 14 rangées. `x` est le repos, `b` la fermeture P/B/M, `h` un souffle. `x` et `b` ont une ouverture nulle. Les formes sont des dessins stylisés. Pour le nœud UV `Pose` des matériaux de l’épisode 14, `u` et `v` donnent les deux composantes de translation. Elles figurent aussi dans le CSV.

Le calage utilise les repères CTC de la prise, quelques règles de prononciation du français, les durées des poses et le niveau du WAV individuel. Sans WAV, `rms_source=estimated` signale une amplitude fixe. Sans lettres, le système répartit les poses dans les mots, puis dans le texte hors pauses si nécessaire. Une même bouche ne peut jouer deux prises concurrentes. En pareil cas, les deux lignes persistent. Le rapport signale l’arbitrage dans la piste et le nombre de fermetures masquées par l’autre prise.

Le contrôle des fermetures compare les poses aux repères du texte aligné. Une fermeture peut commencer avant le son. `ecart_ctc_ms` mesure l’écart signé entre le centre de l’image retenue et la lettre, tandis que `ecart_cible_ms` inclut l’anticipation voulue. Un délai négatif indique une avance visuelle. `boundary` signale une limite d’image, `pause` une lettre au milieu d’un silence, `missing` une fermeture sans correspondance proche. Ces contrôles internes ne mesurent pas la qualité perçue du rendu.

## Que fait le partenaire pendant la réplique ?

Quand le studio fournit aussi `Partenaire.json`, l’importateur accepte `importer(chemin, partenaire=True)`. Il ajoute des marques de **suggestion** à la nouvelle scène. La version ordinaire continue de fonctionner telle quelle. Le fichier de la chronologie est vérifié par son empreinte. Une chronologie modifiée, déplacée sans le fichier associé ou provenant d’une autre scène ne peut pas recevoir les suggestions par erreur.

`Partenaire.csv` se consulte sans Blender. Une ligne « regard » propose un instant où le partenaire pourrait réagir des yeux. Une ligne « pause » indique un espace possible pour un très bref « mm ». La durée en millisecondes sert de plafond de travail. On peut saisir le mot et le délai dans les réglages de la réaction, puis vérifier à l’écoute le résultat du nouveau montage. En présence de trois rôles, le personnage qui répond est présumé à l’écoute. Vérifier au scénario qui est réellement présent et qui entend la conversation.

Chaque ligne est une possibilité indépendante. Plusieurs suggestions peuvent concerner le même moment. Aucun son ni mouvement n’est ajouté. Il est courant qu’une scène entière n’ait aucun emplacement vocal. Les repères reposent sur les mots et pauses recalés du montage, sans garantie de silence réel. Les modèles ont été calibrés sur les annotations de SUMM-RE. Les crédits et conditions de ces paramètres figurent dans `ecoute_active/kit/NOTICE.md` du studio.

## Réutilisation des outils

L’importeur Python pour Blender est sous GPL-3.0-or-later. Le guide et les deux utilitaires autonomes sont sous Apache-2.0. Garde [les licences](LICENCES-CUENIMA.txt) avec les sources si tu les redistribues. Chaque projet garde ses propres conditions pour les voix, les textes et les dessins.
