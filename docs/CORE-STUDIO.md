# Core 0.2 in Studio

[Short replies](../studio/Exemple-Core-Reactions.json) · [English scene](../studio/Exemple-Core-EN.json) · [Two-language scene](../studio/Exemple-Core-Mixte.json) · [French guide](CORE-STUDIO.fr.md) · [Production setup](STUDIO.md)

Open the complete checkout. The new **Core 0.2 · FR + EN** production mode uses the bundled Python library in `core/`. Keep it next to `studio/`. No separate Core installation is required.

1. On a supported Windows setup run `.\Start.cmd gpu --profile bilingue`. To explore the editor without synthesis, open [the scene locally](../studio/output/Jeu-vocal/studio.html#haircut).
2. In **Reprendre un exemple**, choose **La coupe de cheveux**. To try English and French in the same conversation, open `studio/Exemple-Core-Mixte.json` with **Ouvrir un texte**. Switching a line to English selects Core for the whole scene.
3. On the first line, choose a voice. An English portrait overrides the cast for one line. Leaving the voice unset uses the role’s usual voice, which can retain a French accent. Use **Ironie → gêne** to set up dry irony giving way to embarrassment. In the example, emphasize “Bold” and turn on “Wait”.
4. Press **Créer les voix**. The English example requests a control, four directed readings and an ending retake for the first line. For a faster first run, choose **Sans témoin** and clear **Rejouer la fin**.
5. In **Prises et montage**, listen to each take on its own or in context. Change the take, gap or gain without synthesizing the scene again. Listen for changes in voice identity, especially with strong reactions.

## Try a short reaction

Open **Tu savais ? · Répliques courtes** in [the editor](../studio/output/Jeu-vocal/studio.html#replies) or load [the JSON scene](../studio/Exemple-Core-Reactions.json). Inès asks a question in French. June replies in English. In Core mode each line offers four readings by default. Choose **Réplique courte → 1 seule prise** to keep the original route and save three generations. The estimate above the render button reflects your choice.

The first reading keeps the original direction, text and seed. Three others explore pace, delivery and a short change of intention using the same portrait. One can change final punctuation at the decoder. The text you wrote stays in the scene and subtitles. Studio never pitch-shifts or time-stretches the chosen take to achieve this effect.

The selector checks the recorded audio for artifacts, unusual duration, voice drift and possible transcription errors when recognition is available. It then compares pitch movement, pace and breaths with the requested direction. A rising question and a subdued apology favor different readings. Treat the result as a listening suggestion. Compare **Seule** and **En contexte** before committing. A familiar voice can still sound wrong, especially on one word.

The short mode handles one intention at 25% or more, up to five words and 44 characters. Multiple sentences, a change of intention, a word accent, the specialized irony audition and ending retakes keep their own paths. Natural, laugh and sob directions use a single reading. Existing saved takes stay available when you reopen or remix an old scene.

The recommendation can miss irony or favour an understated take. Listen to the last syllable of a surprised question. The ranking checks for a final rise even when the first word starts high. Two very similar, nearly level readings favour the original. If every take fails checks, Studio keeps the original and asks you to listen.

In Core mode, **Suspendre** finishes and saves the current line. Safety checks stay active during generation. Select a different take under **Prises et montage** and click **Actualiser ce montage**. The mix and mouth cues follow that recording. The other takes remain intact.

## English mouth cues

The `bilingue` profile adds a pinned 378 MB [Wav2Vec2 English pack](https://huggingface.co/facebook/wav2vec2-base-960h/tree/22aad52d435eb6dbaf354bdad9b0da84ce7d6156) to `rapide`. The weights stay outside the source archive. On an existing installation you can add just this pack. From the repository root, review the plan first. The second command downloads the files.

~~~powershell
$prep = '.\studio\.analyse\jeu-vocal\distribution_base\preparer.py'
python -IBS $prep modeles --modeles ctc_en
python -IBS $prep modeles --modeles ctc_en --telecharger
python -IBS $prep verifier --modeles-seuls --modeles ctc_en
~~~

After synthesis, Studio aligns the written line to the actual waveform on CPU. It uses [CMUdict](ATTRIBUTIONS.md) to map letters to the English sounds and mouth shapes. For example, “phone” needs a lip-to-teeth contact and “thumb” ends with one lip closure. “21” can align as “twenty one”. Spell out ambiguous dates, names and numbers the way you want them spoken.

For a code or time with an ambiguous reading, the numeric interval can still follow speech energy without assuming specific phonemes. Suspected omitted words or a pause inside an aligned word trigger the timing fallback. Review flagged lines, especially names and one-word reactions.

The editor labels the timing for each take. `Reperes.json` records `en-ctc` for aligned speech or `en-estimate` for an estimate. Missing files, unsupported spelling or unreliable recognition trigger the fallback. The English pronunciation rules work in either case. Forced letter positions and predicted lip poses are approximate. Review fast clusters, regional pronunciations and overlapping dialogue.

### Refresh an older delivery

From the repository root, use a Python environment with the Studio audio packages and point to an existing delivery containing `Reperes.json`, `Mix.wav` and `Pistes`. Replace `SCENE_ID` and choose a fresh output directory with an existing parent.

~~~powershell
$python = '.\studio\.analyse\voix-locales\env\Scripts\python.exe'
& $python -B .\tools\realign.py '.\studio\output\Jeu-vocal\Creations\SCENE_ID' '.\New-animation' --fps 30
~~~

Import `New-animation/Bouches/timeline.json` in Blender. Check `Recalage.json` for each line's result. This creates a separate animation delivery with the same mix and voice stems. No TTS call is needed. The original editor session and manual selections stay untouched. Existing aligned lines keep their timestamps.

## What the controls do

The editor uses the [Core line format](../core/cuenima_core/_plan.py) with `language` per line. Omit it for French. All 26 directions work in single-take mode. The specialized audition and retake tools apply to specific English lines.

| Optional field | Purpose |
| --- | --- |
| `core_voice` | Override a role on an English line with `ada`, `ben`, `june`, `leo` or `maya`. |
| `core_short` | `false` requests a single take on a short response. Omission or `true` uses the automatic mode where eligible. |
| `core_seed` | Integer from 0 to 2147483647. Defaults to 42. Some readings use the next seed. |
| `core_takes` | 0 for no specialized audition, or 2, 4 or 6 readings plus a neutral control. Auditions need `en-wry`, an accent and active dry irony, either sustained or switching to embarrassment at a pivot. |
| `core_retake` | Try a different reaction intensity from 0 to 100 for an irony-to-embarrassment turn. Omit to disable. Use a different value from the original ending. |

The initial ending can have its own intensity in `expression.dose_fin`. A retake replays the selected line, checks the opening and looks for a shared quiet interval before joining the new ending. A refusal leaves the original selected. If every directed audition candidate fails the voice checks, Studio keeps the neutral control. The alternative recordings remain available. The choice belongs to the listener.

## Outputs and limits

Open the creation folder for the stereo mix, voices, separate tracks, SRT, `Scene.json` and `Bouches/timeline.json` for Blender. The per-take `core` entry in `Distribution.json` records the initial recommendation and the raw sample count preserved by a successful edit. The `pick` flag reflects the current mix. The local `studio/.analyse/jeu-vocal/takes/<id>_core` folder retains unprocessed WAVs and audition reports.

Qwen Base runs locally on GPU. French lines require the French CTC aligner. The CPU preview remains French. Some French production controls, linked takes, VoxCPM2 and WAV imports are unavailable in Core mode. On short takes, `core.performance` stores the actual decoder request and `core.review` stores local ranking evidence. A null score means the take did not pass a check. Scores are only comparable within one line.

From the command line use `atelier.py <scene.json> --mode core` in the production environment. A launcher may point `CUENIMA_MODEL_ROOT` to an absolute trusted workspace with `.analyse/qwen-tts/modele` and `.analyse/film70/calage`. The English pack is read from `studio/.analyse/calage-en` first, then from the shared root’s `.analyse/calage-en` if the local directory is absent. Only Qwen and alignment weights are read from the shared workspace. Install the Python dependencies separately.
