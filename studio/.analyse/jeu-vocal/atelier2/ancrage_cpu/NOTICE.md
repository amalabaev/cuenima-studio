# Les bouches de la maquette

Lors d’un export rapide, le studio utilise le son isolé de chaque nouvelle voix Pocket pour estimer la place des syllabes. Le modèle travaille sur le processeur, sans connexion. Il laisse le mix, les pauses, les voix importées et les prises conservées intacts.

## Lire le résultat

Dans `Reperes.json`, la rubrique `calage_cpu` regroupe les numéros de réplique.

| Liste | Ce qu’elle indique |
| --- | --- |
| `alignees` | Le studio a estimé les repères de bouche à partir du son et du texte. |
| `a_verifier` | Une écoute est conseillée, par exemple quand l’attaque d’un P est difficile à situer. Ces répliques figurent aussi dans la liste précédente. |
| `repli` | Le solveur répartit les lettres entre les silences faute d’indications suffisantes. |
| `ignorees` | Les autres origines, dont les pistes importées, conservent leur traitement habituel. |

Dans `Bouches/timeline.json`, une réplique estimée porte la source `appuis_cpu`. Les colonnes historiques `ctc_s` des rapports de fermetures y désignent cette estimation. Les valeurs `a_verifier` restent indicatives. Un son de bouche, une liaison, un rire ou une syllabe avalée peuvent déplacer la pose même en l’absence d’alerte. Vérifier à vitesse réelle la fermeture des lèvres juste avant « p », « b » ou « m ».

Ces repères supposent que le texte est prononcé. Ils ne permettent ni de transcrire une voix libre ni de garantir la présence de tous les mots. Les nombres et certaines abréviations suivent leur prononciation. Le texte affiché reste celui de l’auteur.

## Essai séparé

Trente phrases françaises inédites et cinq voix Pocket ont servi à un dernier essai sur 52,2 secondes de répliques. Elles contiennent volontairement beaucoup de P, B et M, ainsi que des liaisons. Aucun enregistrement Pocket n’a servi à entraîner les deux réseaux. Les deux méthodes utilisent les mêmes sons, le même dictionnaire de poses et les mêmes pauses.

| Indicateur | Lettres réparties régulièrement | Appuis dans le son |
| --- | ---: | ---: |
| Écart médian des 103 repères P/B/M au CTC | 70,6 ms | 12,5 ms |
| Fermetures à ±40 ms de la cible à 24 i/s | 35 sur 103 | 98 sur 103 |
| Fermetures à ±40 ms de la cible à 30 i/s | 35 sur 103 | 99 sur 103 |
| Images avec la même pose sur les voyelles tenues à 24 i/s | 93 sur 204 | 177 sur 204 |
| Images de pause avec bouche au repos à 24 i/s | 29 sur 29 | 29 sur 29 |

Le repère de comparaison vient du calage forcé Wav2Vec2 du studio sur le même son. La cible d’animation l’anticipe de 27 ms pour P/B et 17 ms pour M. Une voyelle est comptée comme tenue si la pose de référence dure au moins 120 ms. Le test compare les données d’animation avant rendu. Aucune vidéo d’un visage humain ne fournit ici de vérité terrain. Le score d’accord peut donc rester élevé même si les deux méthodes se trompent au même endroit.

## Origine et format

Deux réseaux temporels compacts ont appris sur le processeur à reproduire des positions relevées sur 648 prises Qwen, réparties entre 108 textes et les trois rôles de synthèse du studio. Leurs entrées sont des spectres courts et le niveau sonore. Le décodeur consulte la prononciation prévue, cherche les appuis dans leur ordre et tient compte des ponctuations. En cas de P incertain, il recherche aussi une remontée d’énergie après l’occlusion.

`appuis.npz` contient les coefficients des réseaux et des durées, sans audio ni texte de démonstration. Il occupe 592 502 octets. Le chargement vérifie l’empreinte du fichier avant de lire les tableaux NumPy.

SHA-256 `c7976883fb3a77b7ec14e5ccea70bd5e205343d48c2e69ee613d838beb548d43`.
