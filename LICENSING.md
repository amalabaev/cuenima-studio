# Cuenima Studio · reuse guide

You may use Cuenima Studio commercially. [Apache 2.0](LICENSE) is the default license for original code, technical documentation, web interfaces, build tools, tests and research scripts. Retain the [notice](NOTICE), applicable credits and license texts. Mark modified files. The exceptions below travel with their own files.

## Software and parameters

Here `J/` means `studio/.analyse/jeu-vocal/`. See the [source inventory](docs/ATTRIBUTIONS.md) for authors, source editions, transformations and links.

| Paths or components | SPDX identifier | What to keep |
| --- | --- | --- |
| Original software, embedded Core code, original tracking coefficients and Cuenima's rights in the six Studio NPZ files | Apache-2.0 | [License](LICENSE), [Core credits](core/cuenima_core/NOTICE.md) and applicable notices. These compact controls are separate from upstream models. |
| Cuenima's rights in `core/cuenima_core/{nuances.npz,nuances_en.npz,irony_en.npz,irony_wry.npz,audition_en.npy}` | Apache-2.0 | Keep the [Core license](core/LICENSE), [notice](core/NOTICE) and [source credits](core/cuenima_core/NOTICE.md). These files contain French and English directions, two optional English irony variants and the English take selection coefficients. |
| Python files under `blender/extension/`, extension manifest and `J/calage_blender/import_blender.py` | GPL-3.0-or-later | Supply the corresponding source, [GPL](blender/extension/LICENSE) and [change notices](blender/extension/NOTICE). Keep the license file exported with the standalone importer. The independent timeline writer and standalone utilities use Apache-2.0. |
| `J/ecoute_active/kit/{poids,frequence,decision}.json`, `J/timing/models/rythme-fr.json`, `J/prosodie/{poids_debit,poids_rythme,profil_appuis}.json` and `core/cuenima_core/poids_debit.json` | [CC-BY-SA-4.0](LICENSES/CC-BY-SA-4.0.txt) | Retain [SUMM-RE credits](docs/ATTRIBUTIONS.md), source and license links, and change information. Share adaptations of those profiles under the same terms. |
| `J/prosodie/profil_focus.json` | [CC-BY-4.0](LICENSES/CC-BY-4.0.txt) | Preserve [SIWIS credits and transformation notes](studio/.analyse/jeu-vocal/prosodie/NOTICE.md). |
| `J/entrainement/runs/voix-fr/step-00072/lora_weights.safetensors` | [CC-BY-4.0](LICENSES/CC-BY-4.0.txt) | Cuenima's grant for the locally fitted matrices. Retain [adapter credits](studio/.analyse/jeu-vocal/entrainement/runs/voix-fr/CREDITS.md), source links, license and changes. The VoxCPM2 base model has its own terms. |
| `J/calage_blender/cmudict/cmudict.dict` | [LicenseRef-CMUdict](studio/.analyse/jeu-vocal/calage_blender/cmudict/LICENSE) | The local identifier refers to Carnegie Mellon University's [original terms](https://github.com/cmusphinx/cmudict/blob/74790861f652b15e4ac49015a90074ad62a27690/LICENSE). Keep the copyright notice, conditions and disclaimer with source copies. Reproduce them in the documentation or other materials supplied with binaries. |
| Optional English alignment model `facebook/wav2vec2-base-960h` (`ctc_en`) | Apache-2.0, as declared by the [model provider](https://huggingface.co/facebook/wav2vec2-base-960h/tree/22aad52d435eb6dbaf354bdad9b0da84ce7d6156) | Studio includes a [download record](studio/.analyse/jeu-vocal/distribution_base/modeles.json) with file hashes. The weights require a separate, explicit download. |
| Third-party license and notice files, referenced components and separately installed models | As identified by their respective providers | Keep the original texts. See [Studio credits](studio/CREDITS.md) and the [download inventory](studio/.analyse/jeu-vocal/distribution_base/INVENTAIRE.md). |

## Included creative material

The following project media are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) to the extent of the contributors' rights. Give credit, link the license, retain applicable source details and indicate changes. This does not license third-party marks, publicity or privacy rights, or authorize impersonation.

| Files | Suggested credit and source |
| --- | --- |
| `studio/output/Jeu-vocal/interface/audio/en-*.wav`, spoken lines and example scripts | **Cuenima contributors — Cuenima Core listening demo**. See [English voice credits](studio/CREDITS.md). |
| `demo/reel/` MP4s, WAVs, cover, dialogue and script | **Cuenima contributors — Cuenima Studio demo**. Keep the [additional credits and changes](demo/README.md#studio-02-reel) for the artwork and synthetic voices. |
| `demo/audio/`, spoken lines, waveform data, original player illustrations, cover and showcase film | **Cuenima contributors — Cuenima Studio demo**. See [demo credits](demo/README.md). |
| `blender/extension/papier/`, including the 46 drawings and catalog | **Cuenima contributors — Cuenima Studio paper artwork**. Keep the [art credit](blender/extension/NOTICE) for shared renders that use it. |
| `blender/example/`, including the dialogue, mix, subtitles, timeline and cues | **Cuenima contributors — Les clés du vélo**. See [provenance](blender/PROVENANCE.md). |
| `studio/Exemple.json`, `studio/Exemple-jeu.json`, synthetic WAV and MP3 files, the associated fictional lines, gesture bank, performance and preview data under `J/takes/`, `J/atelier2/expressions_courtes/` and `studio/output/Jeu-vocal/interface/` | **Cuenima contributors — Cuenima Studio voice examples**. Keep [voice credits](studio/CREDITS.md). The code that reads or displays these data remains Apache-2.0. |

**Your own work.** You choose the terms for your original content subject to the rights in the inputs, any included assets and your chosen model. A GPL importer does not itself impose the GPL on your film. Cuenima names and logos are reserved as marks. Accurate attribution and descriptive references are welcome. No endorsement is implied.

## En français

Le code original et nos droits sur les contrôles NPZ et les coefficients de sélection de prises en anglais (`audition_en.npy`) relèvent d’Apache 2.0, avec les exceptions ci-dessus. L’extension et l’importeur Blender sont sous GPL-3.0-or-later. Les profils de conversation issus de SUMM-RE restent sous CC BY-SA 4.0. Les médias indiqués, le profil SIWIS et les matrices locales de lecture sont sous CC BY 4.0. Le dictionnaire de prononciation anglais [CMUdict](studio/.analyse/jeu-vocal/calage_blender/cmudict/LICENSE) conserve sa licence d’origine. Le modèle de calage anglais est proposé en téléchargement séparé. Conserve les crédits et les conditions propres à chaque composant. La marque Cuenima reste réservée.
