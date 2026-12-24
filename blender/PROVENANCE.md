# Sources and verification

[English setup](README.md) · [Installation en français](README.fr.md)

## Local source archives

| Input | SHA-256 |
|---|---|
| `petites_scenes-1.2.0.zip` | `a6587cdb018b99b4e53059c42891508ebb5af3ebf64568cce335ffe81fae0322` |
| `Les-cles-du-velo-portraits-Blender.zip` | `126cbd849ed9df447e2bb0aa38ff12c039e0eceaa05f3ef88b550b031602173c` |

### Extension

The original 1.2.0 archive was installed offline in an isolated Blender 4.5.9 LTS profile. Its installation report records opening a creation, creating a stage, removing the timing setup and disabling the extension. This validation applies to the original archive.

Cuenima Studio updates the extension identifier, operators, labels, render prefix and guide. The scene property `ps_atelier`, the timeline format and rig bindings are retained. The license, artwork catalog and 46 PNGs match the input archive byte for byte. The build uses fixed ZIP metadata.

The artwork comes from the original *Petites scènes* project, including the episode 14 cutouts, Mamie’s kitchen and seven other season-one settings. The manifest declares GPL-3.0-or-later for the code. See [the notice](extension/NOTICE) for the CC BY 4.0 art credit and [component terms](../LICENSING.md) for the example mix and dialogue. Both credits apply when reusing the excerpt.

### Dialogue

The `example/` files come from the `Exemple/` directory of the second archive. The source Blender file and the original production report are excluded. This example generates fresh camera shots from the dialogue. Its automatic cuts can differ from the manually edited film.

- `Mix.wav` and `Dialogue.srt` are unchanged. The 48 kHz stereo mix has SHA-256 `e9566d14210f774422a85ad9435e871ccf92d0a4934caf00cc0a4bc8a3021bf8`.
- Both timelines retain every original timing value, track and line. The public identifier is `les-cles-du-velo`. The two hashes in `Bouches/Partenaire.json` match the distributed JSON bytes.
- `Scene.json` and `Reperes.json` keep the dialogue, acting directions and timing information needed for this scene. Private take references, casting presets and production diagnostics were omitted.

## Rebuilt extension check

A separate offline Blender 4.5.9 LTS test installed this tree's rebuilt extension through the extension manager in an isolated profile. The ZIP had SHA-256 `bddb6e2a2abe77373cb24ab9f0332f9a2aac9babe939252516df30b1447863fa`. All 66 files matched the sources, including the two new artwork license and attribution files. Both the 24 fps two-shot (257 frames) and 30 fps alternating portraits (321 frames) loaded seven lines, two characters, the hall and the mix. The test checked five playhead positions, recalibration, mouth isolation and removal. It exercised the scene in background mode without a final render, interactive playback or listening test.

### Saved scene compatibility

A 24 fps scene was saved as a local Blender file with the earlier 1.2.0 build. In a fresh Blender process, Cuenima Studio opened the file, found both linked roles and the packed soundtrack, recalibrated the dialogue, isolated the mouth animation and removed the timing setup. Custom scripts must use the new operator prefix.

## Résumé en français

Les deux archives locales sont identifiées par leurs empreintes ci-dessus. Le nom de l’extension, les opérateurs, les libellés, le préfixe des rendus et le guide ont été adaptés à Cuenima Studio. La propriété de scène `ps_atelier`, les liaisons et le format des chronologies ont été conservés. La licence, le catalogue et les 46 dessins sont inchangés. Le ZIP d’origine et le ZIP reconstruit ont chacun été testés dans Blender 4.5.9 LTS. Les deux scènes issues de la nouvelle archive ont passé les contrôles à 24 et 30 images par seconde. Le dernier contrôle porte sur la création et le recalage des scènes en arrière-plan, sans rendu ni lecture sonore.

Une scène à 24 i/s enregistrée avec l’ancienne extension a aussi été rouverte avec Cuenima Studio. Le test a retrouvé les deux rôles et le mix intégré, puis vérifié le recalage, l’isolation des bouches et le retrait du calage.

Le mix et les sous-titres des *Clés du vélo* sont inchangés. Les deux chronologies conservent les mots, les pistes et les temps d’origine sous un identifiant public. Les empreintes du fichier partenaire ont été recalculées. Les informations de travail, le projet Blender d’origine et son rapport de montage sont exclus. La caméra recrée ses plans à partir des répliques.

La licence du code et les conditions des illustrations et des voix sont distinctes. Les dessins, les textes et le mix distribués ici sont sous CC BY 4.0 dans la limite des droits des contributeurs. Conserve les crédits correspondants.
