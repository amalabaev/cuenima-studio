# Listen to the same line six ways

**« C’est toi qui as fait ça ? »** · *Did you do that?* · [Open the player locally](index.html)

| Take | French direction key | Intensity | Additional reference |
| --- | --- | --- | --- |
| [Qwen Base](audio/base.wav) | conversation | 0 | None |
| [Smile](audio/smile.wav) | sourire | 68 | None |
| [Fragile](audio/fragile.wav) | fragile | 68 | None |
| [Annoyed](audio/anger.wav) | agacement | 68 | Angry guide |
| [Laughing](audio/laugh.wav) | rire | 68 | Laughter guide |
| [In tears](audio/tears.wav) | sanglot | 68 | Sadness guide |

These are **selected recordings from the Studio**. All six used the same fictional Inès portrait, French text and Qwen3-TTS 12Hz 1.7B Base model. The Studio used a batch seed of `1736033031`, with Inès first in a three-role batch. The WAVs were level adjusted and exported in mono PCM16 at 24 kHz. No stretching was applied. Listen to the first three for the effect of changing the decoder steering without adding a guide. The last three combine controls, so the improvement cannot be attributed to the steering alone.

Matching a seed is insufficient for identical audio. Guide audio, voice prompts, random draws, batch layout and the decoding stack matter. These examples illustrate a technique. They do not certify the standalone package, and the original synthesis inputs are outside this demo.

## En français

Les six fichiers utilisent la même voix fictive et le même texte. Pour isoler au mieux l’effet du pilotage de Qwen, compare les trois premières prises. La colère, le rire et les sanglots emploient aussi un guide vocal du Studio. Le niveau a été ajusté sans modifier la vitesse. Les essais sont choisis et les résultats varient selon la voix et le tirage.

## Other comparisons

| Clips | What to listen for |
| --- | --- |
| [First take](audio/take.wav) · [Second take](audio/turn.wav) | Inès laughs, then risks inviting someone over. The intended turn begins at “Tu fais”. The seed and the direction both changed. |
| [First rhythm](audio/hurry.wav) · [Second rhythm](audio/slow.wav) | Both run for 2.96 seconds. Listen for where the tempo changes around “regarde”. |
| [Ordinary](audio/flat.wav) · [Whispered](audio/hush.wav) | Same whispered Inès cue. Listen to how Léo matches her volume and delivery. |
| [Ordinary](audio/plain.wav) · [Cheerful](audio/reply.wav) | Inès sounds upbeat. Does Léo follow her lead? |
| [Hesitation](audio/hesitate.wav) · [Sigh](audio/sigh.wav) | The sigh occupies part of an existing pause before Léo answers. |

## Film transcript and edit

[Showcase](showcase.mp4) · 42 s · 1280 × 720 · 24 fps · French voices, English translations in frame. [Cover](cover.jpg) from the final scene.

| Start | Speech |
| --- | --- |
| 0 s | Six readings of “C’est toi qui as fait ça ?” in the order above. |
| 15.92 s | “T’es bête… Tu fais quoi dimanche ? Tu passes, on le fait ensemble ?” / “You’re silly… What are you doing on Sunday? Want to come over and do it together?” |
| 22.33 s | “Il nous reste encore dix minutes.” “Et on fait quoi, alors ?” / “We still have ten minutes.” “So what do we do?” |
| 26.88 s | The same exchange, with a whispered reply. |
| 31.38 s | *Les clés du vélo*. Inès asks whether Léo gave Max his bicycle. He insists it is a loan, then realizes Max is putting it in a car. |

The last 257 frames show the previous finished Blender scene. The film keeps its cuts and rescales the vertical picture to fit beside translated captions. The player visualizes audio amplitudes. It estimates neither pitch nor emotion. The full source project includes the editable example and French subtitles. The compact listening archive just contains the player and its media.

## Credits and reuse

**Cuenima contributors — Cuenima Studio demo** · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for the creative material listed in [NOTICE](NOTICE). Credit the project, keep the license link and describe your edits. The player code uses [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0).

These synthetic French examples use original fictional voices designed with [VoxCPM2 by OpenBMB](https://huggingface.co/openbmb/VoxCPM2) and [VoiceDesign by the Qwen team](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign). Speech was generated with [Qwen3-TTS Base](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base). The film and cover reuse *Les clés du vélo* and **Cuenima contributors — Cuenima Studio paper artwork**, with cropping, bilingual captions and waveform graphics. No third-party approval or speaking role is implied.

## Studio 0.2 reel

[Play in English](https://amalabaev.github.io/cuenima-studio/reel/) · [Voir en français](https://amalabaev.github.io/cuenima-studio/reel/?lang=fr) · [Open offline](reel/index.html)

| Media | What changes |
| --- | --- |
| [The Part](reel/the-part.mp4) · [Script](reel/the-part.json) | June calls Leo after his audition. The first half uses first takes, the second uses Studio’s recommendations. Same script, casting, scene and gaps. “How many lines?” keeps its first take. The English and French captions are in the picture. |
| [On speaker](reel/telephone.mp4) · [Side by side](reel/lip-sync.mp4) · [Close-up](reel/close-up.mp4) | One English soundtrack for all three files. Earlier timing on the left, new timing on the right. Watch the lip contact in “phone” at frame 38 and the closure in “me” at frame 152, counting from 1 at 30 fps. |
| [Short replies](reel/short-replies.wav) | Each pair starts with the first take, then Studio’s pick from four readings. The clips are trimmed and level matched. The seven examples were selected to illustrate different outcomes. |
| [New directions](reel/direction.wav) | Ada says “I forgot your birthday.” (apology 67% → vulnerability 62%). Maya says “Keep it between us.” (secrecy 74% → confiding 82%). Both direction and seed change in each pair. The difference for Maya is subtle. |

| Time | Voice | Text | Intent |
| --- | --- | --- | --- |
| 0.00 | Ada | Nice timing. | Irony |
| 3.22 | Ada | You knew? | Surprise |
| 5.92 | Maya | Sorry about that. | Apology |
| 9.35 | Louis | C’est ma faute. | Apology |
| 12.93 | Louis | On a gagné ! | Joy |
| 16.04 | Inès | Tu me manques. | Vulnerability |
| 19.48 | Ben | What a surprise. | Irony |

**Phone transcript.** Maya asks “Ben, can you call my phone? I can’t find it.” Ben says “Maya?” She asks “What?” He replies “You called me.” Maya says “Please don’t tell anybody.” Ben answers “You’re on speaker.”

**En français.** Écoute d’abord les premières prises du casting puis les choix de Studio. Pour le téléphone, la bande-son est identique dans les trois vidéos. Dans le montage de sept paires, la première prise précède chaque recommandation. Le deuxième fichier audio change à la fois l’intention et la graine. L’ironie de Ben reste ambiguë sans contexte. Cette sélection illustre des possibilités sans mesurer les préférences du public.

**Reel credits.** Cuenima contributors — Cuenima Studio demo. The four videos, cover frame, two audio montages, script and original lines are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) to the extent of the contributors’ rights. The player code is Apache-2.0. Retain [NOTICE](NOTICE), these credits, license links and a description of your changes.

- Cuenima contributors — Cuenima Studio paper artwork. The [paper elements](https://github.com/amalabaev/cuenima-studio/blob/v0.2.0-alpha.2/blender/extension/NOTICE) were reanimated in Blender, reframed and edited for the comparisons. The cover is from The Part.
- Cuenima contributors — Cuenima Core listening demo. [English fictional voice references](https://github.com/amalabaev/cuenima-core/blob/4effb70b05838da51c80f4f5a1585fc27f6e679c/demo/README.md).
- Cuenima contributors — Cuenima Studio voice examples. [French fictional voice references](https://github.com/amalabaev/cuenima-studio/blob/v0.2.0-alpha.2/studio/CREDITS.md). The new dialogue uses Qwen3-TTS 12Hz 1.7B Base by the Qwen team with Cuenima controls. Audio was edited and mixed for comparison. Mouth poses were timed to the renders.
