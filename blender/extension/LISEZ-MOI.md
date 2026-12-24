# Cuenima Studio pour Blender

Avec **Cuenima Studio 1.2.0** pour Blender 4.5 LTS, tu peux montrer les personnages ensemble ou passer d’un visage à l’autre. Le mix, les lèvres et les repères de jeu partent ensemble. Tu peux ensuite régler le regard, le buste et les bras, et retoucher les plans dans Blender. Tout fonctionne hors connexion.

## Essayer Les clés du vélo

Dans le dossier source `blender/example`, garde ensemble `Mix.wav`, `Reperes.json`, `Scene.json` et le dossier `Bouches`. Installe l’extension et ouvre `example/Bouches/timeline.json` depuis ce dossier Blender. Les fichiers de dialogue sont distribués séparément du ZIP installable.

Clique sur **Nouveau plateau papier**. La scène verticale de 257 images à 24 i/s joue sept répliques. Place le pointeur dans la vue 3D et appuie sur **Espace**. Si la vue a changé, passe en caméra avec **Pavé numérique 0** puis choisis l’aperçu des matériaux avec **Z**. Enregistre ton projet sous le nom de ton choix.

## Installer et ouvrir une création

1. Dans **Édition → Préférences → Extensions** (*Edit → Preferences → Get Extensions*), ouvre le menu en haut à droite puis **Installer depuis le disque** (*Install from Disk*).
2. Choisis **cuenima_studio-1.2.0.zip** sans le décompresser. Vérifie que **Cuenima Studio** est activé dans les modules complémentaires.
3. Dans la vue 3D, appuie sur **N**. Ouvre l’onglet **Cuenima Studio** puis **Ouvrir une création**. La commande figure aussi dans **Fichier → Importer**.
4. Choisis **Bouches/timeline.json** dans le dossier de la création. Pour un plan à 30 images/s, privilégie **Bouches/timeline-30.json** si le studio l’a fourni. Tu peux aussi choisir directement **Mix.wav** ou **Reperes.json** pour charger la chronologie principale.

Ouvrir ou relire la création prépare les rôles et conserve le montage en place. Le panneau agit sur les pistes au moment où tu crées le plateau ou appliques le calage.

## Choisir qui reste à l’image

Ouvre `example/Bouches/timeline.json` pour essayer deux cadrages du même dialogue. Sous **Décor**, règle **Alterner les portraits** avant de cliquer sur **Nouveau plateau papier**. Dans les deux cas, le film reste vertical.

| Pour voir… | Réglage | Effet sur le jeu |
|---|---|---|
| Inès parler et Léo réagir en même temps | Laisse **Alterner les portraits** décoché, comme par défaut. | En duo ou en trio, les personnages occupent des cadres superposés. |
| Le visage de Léo en grand avant sa réponse | Coche **Alterner les portraits**. | La caméra montre un rôle à la fois et peut passer à celui qui écoute avant qu’il parle. |

Le découpage automatique commence par un plan large. La caméra peut se rapprocher pendant un plan puis passer franchement à un autre visage. Elle laisse parfois une réponse courte hors champ. Même en solo, elle peut resserrer le cadre sur une réaction. Les voix et les bouches continuent de jouer pendant les coupes.

### Retoucher une coupe

1. Dans la chronologie, repère le début du plan, par exemple **Plan 02**. Vérifie l’image juste avant et celle de la coupe. Le marqueur indique une date, les clés commandent la caméra.
2. Dans l’éditeur de courbes, cherche **Caméra · déplacements** sur l’objet caméra et **Caméra · cadrages** sur ses données. La première action déplace la caméra, la seconde règle son échelle orthographique.
3. Pour décaler une coupe, déplace ensemble les clés de position et d’échelle qui la bordent. Garde la dernière clé du plan précédent en interpolation **Constante**, une image avant le nouveau plan. Déplace aussi le marqueur pour retrouver la coupe.

**Recaler cette scène** et **Retirer le calage** conservent les plans et leurs marqueurs. Si tu changes la durée d’une réplique, vérifie les coupes suivantes. Pour repartir d’un découpage automatique, crée un nouveau plateau avec **Alterner les portraits** coché.

## Choisir le décor et les dessins

Garde **Lieu du studio** ou choisis un fond dans **Décor**, puis clique sur **Nouveau plateau papier**. Une scène distincte s’ouvre avec caméra, son, repères, bouches et personnages. La scène de départ reste dans le sélecteur de scènes. Les trois découpes disponibles sont celles d’Inès, Léo et Mamie. Les noms affichés proviennent de la création. Pour changer le dessin d’un rôle, règle **Découpe** dans **Mes personnages** avant de créer le plateau.

**Lieu du studio** reprend le lieu du mix dans `Reperes.json`. Si nécessaire, l’extension consulte aussi le fichier `Scene.json` correspondant aux répliques. Le panneau indique le fond retenu. Tu peux choisir la cuisine, la chambre de nuit, la gare, le wagon, le bureau, le café, le jardin et le hall. Les prises en voix seules utilisent le **Studio de couleur**. Sans lieu reconnu, la cuisine reste proposée.

Dans la **Chambre de nuit**, si les deux rôles partagent l’écran, le fond se resserre sur la fenêtre pour la voix au téléphone. Dans *L’autre mot*, Inès garde la lampe de chevet à sa gauche et la lune apparaît à droite de Léo. En portraits alternés, chaque rôle retrouve le décor vertical complet avant le mouvement de caméra.

Le choix du décor s’applique au **prochain plateau**. Pour essayer un autre lieu en gardant tes retouches dans la scène actuelle, crée un nouveau plateau. **Recaler cette scène** conserve le fond en place.

Le plateau accueille un à trois rôles. Les pistes de chaque bouche restent indépendantes pendant les interruptions. Les calques et leurs pivots sont rangés par personnage dans l’organisateur. Déplace le parent **Personnage** pour cadrer tout son corps ensemble.

## Régler le regard et les réactions

**Jeu du visage** et **Réactions du partenaire** sont cochés par défaut. Les deux yeux se dirigent ensemble. La tête et les sourcils accompagnent la voix. Pour essayer une seule modification sur le plateau actuel, change une case puis clique sur **Recaler cette scène** dans **Calage dans cette scène**.

| Sous **Jeu du visage** | Quand l’utiliser |
|---|---|
| **Accentuer le regard** | Pour rendre une hésitation plus lisible, par exemple. Les yeux changent de cible, les sourcils peuvent se décaler l’un par rapport à l’autre et la tête suit. Certaines intentions restent visibles dans le silence. Les lèvres et le corps gardent leur mouvement. |
| **Jeu du corps** | Pour faire participer le buste et les bras et marquer les mots d’appui choisis au studio. |
| **Réactions du partenaire** | Pour voir celui qui écoute réagir en silence. Décoche la case pour garder seulement les gestes de parole. |
| **Nuancer aussi les lèvres** | Pour choisir un sourire ou une moue sur la bouche papier réglée sur **Du calage**. Le son prononcé et l’ouverture restent identiques. |

Le regard accentué, le corps et les nuances de lèvres sont désactivés au départ. Pour comparer le regard seul, garde les autres réglages identiques et recale avec puis sans **Accentuer le regard**. Pour voir les deux personnages pendant cette comparaison, garde les cadres superposés.

## Donner du mouvement au corps

Sous **Jeu du visage**, coche **Jeu du corps** avant de créer le plateau. Cette option est désactivée par défaut. Le personnage peut prendre une inspiration dans un silence, se pencher pour parler à voix basse ou reculer à une surprise. Le jeu suit les appuis de la voix, les changements d’émotion et les bruitages indiqués dans la création. Pour retirer les réponses d’écoute tout en conservant les gestes de parole, décoche **Réactions du partenaire**.

Si tu as choisi un mot ou un groupe de mots à souligner dans le studio, les sourcils se relèvent légèrement à son début. La tête et le buste suivent en un seul mouvement. Le geste s’atténue près d’une prise de parole, d’une bascule ou d’un autre geste. Un appui ambigu est ignoré.

Le buste pivote autour de la taille et les bras tournent aux épaules. En solo ou en portraits alternés, les coudes et les poignets suivent aussi le geste. Les mains peuvent sortir du cadre, surtout en gros plan. En duo ou en trio avec cadres superposés, seuls le buste et le haut des bras sont animés sous la tête. Les bruitages guident le jeu sans ajouter d’accessoire à l’image.

Dans **Lecture et reprise**, **Isoler les bouches** suspend les gestes du visage et du corps. **Rétablir les gestes** les réactive. Ces commandes fonctionnent même si le dossier de la création est inaccessible. Le son, les poses de bouche et les mouvements de caméra restent identiques. Pour enlever durablement les gestes du corps, décoche **Jeu du corps** puis clique sur **Recaler cette scène**.

Un plateau créé avec la version 1.2.0 possède déjà les attaches nécessaires, même si la case était décochée à sa création. Pour essayer les gestes depuis un ancien fichier sans ces attaches, ouvre la création et clique sur **Nouveau plateau papier**. La scène précédente reste disponible. Les rigs personnels conservent leurs propres gestes. Si une animation de bras ou une modification des attaches empêche le recalage, décoche **Jeu du corps** pour garder ta pose.

## Faire changer le jeu au moment d’un mot

Sur le plateau des *Clés du vélo*, coche **Jeu du visage**, **Réactions du partenaire** et **Nuancer aussi les lèvres**. Clique sur **Recaler cette scène**. Dans **Lecture et reprise**, parcours les trois repères **Bascule**. Pour voir tous les regards, garde les cadres superposés.

| Image à 24 i/s | Image à 30 i/s | Mot et intention |
|---|---|---|
| 79 | 98 | Au premier « Et », Inès passe de la surprise à l’hésitation. |
| 157 | 197 | Au deuxième « Et », sa colère retenue devient ironique. |
| 195 | 243 | Sur « coffre », Léo passe de l’hésitation à la peur. |

Le studio peut indiquer une émotion de départ, une émotion d’arrivée et une intensité de 0 à 100. À zéro, l’expression redevient neutre. L’appui naturel de la phrase et le clignement des yeux restent possibles. **Réactions du partenaire** peut être décoché indépendamment. Applique le calage après chaque modification.

- Un mot ou groupe de mots unique donne l’instant de bascule. L’extension utilise le début du premier mot aligné, en secondes du mix. Si les secondes manquent, elle utilise les images des mots de la chronologie. Les apostrophes typographiques, les accents et les traits d’union sont acceptés.
- Un pourcentage place la bascule entre le début et la fin de la réplique. Si le mot est absent ou répété, le panneau signale le repli sur la position prévue, ou 50 % par défaut.
- Les rotations des sourcils et de la tête commencent un peu avant la bascule et la traversent en douceur. Les lèvres changent de rangée sur l’image du repère uniquement si **Nuancer aussi les lèvres** est coché avec l’expression **Du calage**. Le phonème et le degré d’ouverture restent les mêmes.
- Le partenaire répond en silence, par le regard puis par une petite variation des sourcils et de la tête. Un regard déjà proposé ou une réplique en cours a priorité. À trois, seul le prochain interlocuteur peut réagir automatiquement à une bascule. Dans un duo, un appui vocal très marqué peut aussi provoquer une réaction sans changement d’émotion.
- Pour tester une autre dose ou changer le mot, corrige la direction dans le studio puis rouvre la création. Si les fichiers ont été remplacés au même endroit, clique sur **Relire**. Le panneau repère la modification même si la chronologie des lèvres reste identique.

Les indications sont lues par ordre de priorité dans `Reperes.json`, `Scene.json`, puis la chronologie. Chaque réplique peut avoir un champ `expression` avec `debut`, `fin`, `dose` et soit `pivot`, soit `centre`. Sans expression, le ton de `direction.ton` guide le visage. Le panneau vérifie l’identifiant et les répliques de la scène avant de reprendre ses indications. Les marqueurs de bascule restent disponibles sur les rigs personnels. Le jeu des yeux et des sourcils est réservé au plateau papier.

### Retrouver un souffle ou un rire

Après avoir ajouté un geste dans le studio et enregistré le montage, ouvre sa nouvelle chronologie dans Blender. Dans **Lecture et reprise**, les flèches **Souffles et rires** mènent au début du geste. Sa durée et son emplacement suivent le son, y compris avant le premier mot ou après le dernier. Si le studio a renoncé au geste faute de silence, ce repère reste absent.

L’ouverture de la bouche suit le son avec les mêmes poses que le dialogue. Sur le plateau papier, le corps accompagne l’inspiration ou le soupir. Le regard et la tête peuvent marquer les éclats de rire. Avec tes propres personnages, utilise le repère pour animer toi-même les épaules et les yeux.

## Animer mes propres personnages

Dans ta scène, ouvre la création et développe **Mes personnages**. Pour chaque rôle à montrer, sélectionne l’objet voulu, puis clique sur **Lier l’actif**. Les rôles décochés restent dans le mix et n’animent pas de bouche. Déplie le nom de la commande pour ajuster les liens. Dans **Calage dans cette scène**, choisis l’image de départ ou clique sur **Ici**, puis sur **Animer les rôles cochés**.

### Ajouter une bouche dessinée

Place le curseur 3D au centre des lèvres, légèrement devant le visage. Sélectionne la tête, puis **Bouche au curseur**. Choisis une découpe, la largeur du calque et son orientation dans le repère du parent. **XY** convient à un visage vu du dessus et **XZ** à une vue de face. La nouvelle bouche est un objet enfant avec image intégrée. Déplace, tourne ou redimensionne cet objet pour le raccorder au dessin. Les touches **G**, **R** et **S** restent disponibles. La largeur du calque inclut sa marge transparente.

Si une bouche est déjà peinte dans le visage, prévois une tête sans lèvres ou un cache. L’extension ne retouche pas le dessin du visage.

### Utiliser des clés de forme

Sélectionne un maillage avec des **clés relatives**. Les noms simples et les préfixes courants comme `Viseme_A`, `Bouche_O` et `Mouth_U` sont reconnus. **Détecter les clés par leur nom** réinitialise les associations de ce seul rôle. Vérifie ensuite chaque ligne dans le sélecteur de clés.

Pour une bouche simple, renseigne uniquement **Ouverture** avec une clé réelle allant de 0, bouche fermée, à 1, bouche ouverte. Pour une bouche à poses, associe les formes disponibles selon le tableau. Tu peux partager une même forme entre plusieurs lettres. Une clé d’ouverture supplémentaire doit être distincte des poses.

| Code | Forme | Code | Forme | Code | Forme |
|---|---|---|---|---|---|
| x | Repos | b | P, B, M | f | F, V |
| s | S, Z | l | L | a | A |
| e | É, È | i | I | u | U, OU |
| o | O | r | R | n | Voyelle nasale |
| d | T, D, N | j | CH, J | h | Souffle |

Une pose commandée vaut 1 et les autres valent 0. L’ouverture varie de 0 à 1 selon le son, avec une amplitude réglable. Si `x` ou `b` n’ont pas de forme dédiée, les poses retombent à zéro. Choisis une base fermée pour que les P, B et M soient lisibles. **Rapprocher les poses absentes** emploie une forme voisine parmi celles disponibles. Le panneau signale les rapprochements. Désactive cette option pour laisser les poses absentes sans forme particulière.

### Utiliser la propriété d’un rig

Sélectionne l’objet ou l’os de pose qui pilote déjà les lèvres. Choisis **Propriété du rig**, puis saisis le nom exact d’une propriété personnalisée numérique. Le champ **Os de pose** vide vise l’objet.

| Valeur | Attendu par le contrôleur |
|---|---|
| Numéro de pose | Entier de 0 à 14 dans l’ordre `xbfslaeiuorndjh`. L’ordre et le premier numéro sont réglables. |
| Case de l’atlas | Entier de 0 à 234. Le premier numéro est réglable. |
| Ouverture | Nombre décimal de 0 à 1, fermé sur `x` et `b`. |

Cette propriété doit déjà commander les formes sur le personnage. L’extension n’invente pas de pilote. Si un pilote existe sur une clé, lie plutôt sa propriété d’entrée.

### Reprendre un atlas de la série

Sélectionne la découpe de bouche du personnage. **Atlas papier** anime un modificateur *UV Warp* nommé `Pose` ou le vecteur de décalage du nœud `Pose` du matériau actif. Ce dernier doit être un nœud *Vector Math* en mode *Add* avec sa deuxième entrée libre. Le nom est configurable.

Le plan doit déjà porter les UV d’une cellule de la grille 17 × 14. Les cinq séries de 47 dessins représentent cinq expressions. **Du calage** respecte les cases de la chronologie. **Du plan d’origine** relit l’expression de l’action active de l’ancien plateau, même après un premier recalage. Cette dernière option suppose une action UV simple et des poses par paliers. Si les poses d’origine sont déjà mélangées en NLA, choisis une expression fixe ou celle du calage. La caméra, le montage des plans et la visibilité des personnages restent à régler par l’animateur.

## Relire, modifier, revenir en arrière

- Avec **Lecture et reprise**, parcours les répliques, les écoutes et les fermetures P, B, M. Les flèches passent d’un repère à l’autre. Les répliques simultanées apparaissent ensemble. Un point d’interrogation indique une suggestion. Le panneau n’ajoute aucun son de réaction.
- Dans **Son, repères et réactions**, les marqueurs de mots et de fermetures sont facultatifs. Les flèches P, B, M restent disponibles même si les marqueurs de fermeture sont masqués.
- **Garder les réactions hors parole** rend la main à l’animation initiale en dehors des répliques de chaque rôle. Désactive cette option pour suivre la piste complète, repos compris.
- Après une correction au studio, ouvre la nouvelle création. Si elle remplace la chronologie au même endroit, clique sur **Relire**. Vérifie les rôles, conservés selon leur code, puis clique sur **Recaler cette scène**. Une nouvelle durée et un nouveau nombre de répliques sont acceptés. Si la distribution change, vérifie les liens avant d’appliquer. Un nouveau plateau permet de redistribuer les portraits.
- La cadence de la scène existante reste inchangée. En cas d’écart, le panneau adapte les poses aux instants des images de la scène et signale la conversion. Un nouveau plateau suit la durée du mix, même raccourci. Dans une scène existante, **Prolonger la scène au besoin** préserve sa durée initiale au minimum. **Terminer la scène avec le mix** permet aussi de la raccourcir.
- **Ctrl+Z** annule l’opération précédente dans la session de Blender. **Retirer le calage** détache les bandes NLA, le mix et les marqueurs du dialogue. Les objets, les liens, les plans de caméra et les animations d’origine restent disponibles, même après sauvegarde et réouverture. La bouche posée au curseur est un objet à part entière. Supprime-la comme tout autre objet si elle n’est plus utile.
- Lors d’un remplacement ou d’un retrait, une action générée dont les valeurs, les temps ou les interpolations des clés ont été retouchés est conservée sous **Reprise · …** dans l’éditeur d’actions. Elle reste hors lecture. Ses corrections ne sont pas reportées sur la nouvelle prise. Pour garder aussi un placement manuel de bande, des marqueurs modifiés ou une version complète, enregistre une variante du fichier avant de recaler.

## Essai rapide de reprise

Sur le plateau à 24 i/s, active **Jeu du corps** puis clique sur **Recaler cette scène**. Léo répète « Je lui ai prêté mon vélo ». Compare le début de « prêté » à l’image 43 et celui de « vélo » à l’image 130. Les appuis diffèrent même si les paroles sont identiques.

Pour comparer avec le montage à 30 i/s, ouvre `example/Bouches/timeline-30.json` puis crée un **Nouveau plateau papier**. Le son garde sa durée et les mêmes mots commencent aux images 54 et 162. Le nouveau plateau compte 321 images.

## Si le calage est refusé

Vérifie que la création contient sa chronologie et le bon **Mix.wav**. Le lecteur contrôle le format et la durée du WAV. Il ne peut pas distinguer deux mixages de même longueur par leur seule durée. **Reperes.json**, s’il est présent, doit reprendre les répliques, les temps et l’identifiant de la chronologie. **Partenaire.json** doit contenir l’empreinte de cette chronologie. Le panneau permet de désactiver **Son** ou **Suggestions du partenaire** si ces annexes sont exclues du travail.

Utilise des objets locaux, dans une seule scène. Les clés de forme et le matériau de l’ancien atlas doivent appartenir à un seul personnage. Si nécessaire, rends les données indépendantes avant la liaison. Quitte l’édition de bande NLA, désactive le mode solo des pistes et vérifie les pilotes. Une action d’origine qui anime les mêmes canaux peut être placée temporairement dans une piste **PS · Original**. Garde cette piste intacte pour pouvoir la restaurer. Une action qui utilise un mélange particulier doit d’abord être rangée dans la NLA.

Si le son est doublé, regarde les autres bandes du séquenceur. L’extension laisse les sons personnels en place. Sur un projet existant, vérifie les réglages du séquenceur et le codec audio avant l’export vidéo.

## Fichiers et provenance

L’extension lit des fichiers locaux de données au format `jeu-vocal/1`. Elle n’exécute aucun script joint à une création. Elle ne sauvegarde pas le projet à ta place et ne fait aucun appel réseau.

Les dessins reprennent les découpes du projet d’origine **Petites scènes**, épisode 14, la cuisine de Mamie et sept autres décors de la saison 1. Le code Python est sous [GPL-3.0-or-later](LICENSE). Les 46 dessins et le catalogue sont sous [CC BY 4.0](CC-BY-4.0.txt). Si tu les utilises dans une vidéo diffusée, conserve le crédit « Cuenima contributors — Cuenima Studio paper artwork », le [lien de licence](https://creativecommons.org/licenses/by/4.0/) et signale tes modifications. Voir [NOTICE](NOTICE) pour les origines. Les voix de l’exemple sont distribuées séparément.

