# Cuenima Studio

[Français](README.fr.md) · `cuenima-studio` · **0.2.0-alpha.2** · Local French and English dialogue and paper animation · [Licensing](LICENSING.md)

**Can you make the same sentence sound like a joke, a question or an accusation?** Pick a voice, change its delivery on a particular word and listen to the other character’s reply. Export the performances as separate tracks, subtitles and mouth cues for an editable Blender scene.

**[Try the blind casting test](https://cuenima-casting.amalabaev.chatgpt.site/?lang=en)** · Which take would you animate? Listen to three English lines, pick a performance for each, then see how the takes were made. No sign-in required. Sending your picks and comments is optional.

**[Try Core 0.2 in Studio](docs/CORE-STUDIO.md)** · [Short replies](studio/Exemple-Core-Reactions.json) · [English script](studio/Exemple-Core-EN.json) · [Mixed dialogue](studio/Exemple-Core-Mixte.json)

Choose a language per line. Compare four readings of a short reaction, or retake an English turn from irony to embarrassment. The optional English aligner times the mouth poses against your rendered speech. The editor labels estimates when that check is unavailable. Five synthetic English voices are included. The CPU preview speaks French.

**[▶ Play the Blender scenes and voice comparisons](https://amalabaev.github.io/cuenima-studio/reel/)** · [16 French samples and a 42-second film](https://amalabaev.github.io/cuenima-studio/) · [Download the alpha](https://github.com/amalabaev/cuenima-studio/releases/tag/v0.2.0-alpha.2)

[![The Part. June tells Leo the result of his audition. Compare both performances.](demo/reel/the-part.jpg)](https://amalabaev.github.io/cuenima-studio/reel/)

**The Part · 12 s** — Hear June break the news to Leo, then compare the same scene with Studio’s picks. Choose **Close-up** to inspect “phone” and “me” in slow motion. These are selected examples with synthetic voices. [Script](demo/reel/the-part.json) · [Method and credits](demo/README.md#studio-02-reel)

**[Watch 42 seconds](https://amalabaev.github.io/cuenima-studio/#film)** · [Hear the untreated voice](demo/audio/base.wav) · [Smile](demo/audio/smile.wav) · [Fragile](demo/audio/fragile.wav) · [See the recording notes](demo/README.md)

## Install with pip

On Windows 11 with 64-bit Python 3.11, choose a new or empty workspace. Install [Studio from PyPI](https://pypi.org/project/cuenima-studio/), extract the kit and check it without downloading models. Then open `Cuenima\Start.cmd`. The [offline demo archive](https://github.com/amalabaev/cuenima-studio/releases/download/v0.2.0-alpha.2/cuenima-studio-demos-0.2.0-alpha.2.zip) is separate.

```powershell
py -3.11 -m pip install "cuenima-studio==0.2.0a2"
py -3.11 -m cuenima_studio init .\Cuenima
py -3.11 -m cuenima_studio check --workspace .\Cuenima
```

## First minute

1. Extract the project. Open [demo/index.html](demo/index.html) **locally** in a browser for 16 audio clips. No account, installation or microphone needed. On GitHub, download the archive first.
2. Play **C’est toi qui as fait ça ?** Listen for the shorter vowel in the smiling take. Then compare the whispered question and the two different replies. The last three emotional takes also use audio guides.
3. Open [Le gâteau de secours](studio/output/Jeu-vocal/studio.html#gateau) locally. The French editor includes recordings you can audition. For your own words, choose CPU or GPU synthesis below.

## Choose your starting point

| Component | What you get | First step |
| --- | --- | --- |
| [Studio](docs/STUDIO.md) | Cast, timing, delivery, room placement and export. French interface. | On Windows 11 x64, install CPython 3.11 x64 with the Python launcher. Run [Start.cmd](Start.cmd). |
| [Core](core/README.md) | 26 directions, estimated word cues, optional decoder hooks for Qwen3-TTS 12Hz 1.7B Base. | From `core/`, run `python -m cuenima_core --pivot Cache`. Planning uses only Python 3.11+. |
| [Blender](blender/README.md) | Editable cut-paper scene, mouth shapes, eye and body animation. | With Blender 4.5 LTS and Python 3.11+, run `python blender/build.py --out-dir dist`, install the ZIP and load the included [timeline](blender/example/Bouches/timeline.json). |
| [Research](research/README.md) | Derive directions from paired activation summaries. | Run the tiny synthetic experiment with NumPy. The original training inputs are excluded. |

Studio’s Core mode uses the bundled SDK directly. Previous French modes keep their existing engines.

## Generate a new dialogue

Keep the whole tree together in a short writable path. From PowerShell at the project root, run one command at a time.

```powershell
.\Start.cmd plan
.\Start.cmd cpu
```

The first command estimates download sizes offline. The second asks before the first download, then opens the local Pocket TTS preview with five French voices. Allow **540 MB to download and 3 GiB free**. Select **Le gâteau de secours**, change Mamie’s pause from 780 to 200 ms, run **Écoute rapide**, then **Exporter la maquette**. The draft uses approximate timing.

For English lip sync, choose `.\Start.cmd gpu --profile bilingue`. It includes Qwen and both aligners, about **6.18 GB of model files**. [Add just the English pack or realign an older scene](docs/CORE-STUDIO.md#english-mouth-cues).

For directed generation with Qwen, run `.\Start.cmd gpu --profile rapide`. You need a compatible NVIDIA GPU, CUDA 12.8 driver support and BF16. The first setup downloads about **3.44 GB of packages plus 5.81 GB of models**. See [profiles and troubleshooting](docs/STUDIO.md) for VoxCPM2, voice design, real recordings, alignment and memory requirements. The large engines remain separate. The CPU preview will sound different from the showcase.

## What we know

In exploratory blind comparisons, AI reviewers correctly identified the faster take in **35 of 36** pairs with the revised tempo control. When choosing among 26 acting directions, they matched the exact label on **36 of 156** takes. Multiple directions sound alike. The reviewers shared a model and no independent human panel took part. The clips are selected examples from the Studio.

Read [results, ties and limitations](docs/RESULTS.md) and [the data](docs/results.csv). Test a few short lines with your own cast before committing to a full episode. Check pronunciation, identity, noise, cue placement and lip timing by ear and eye.

## Develop locally

Run `python -B tools/check.py` with Python 3.11. Add `--require-numpy` to include and require the research tests. These checks exercise the kit, installer logic, Core and Blender file handling without downloading models. See [contributing](CONTRIBUTING.md), [privacy and security](SECURITY.md) and [changes](CHANGELOG.md).

Use voices you own or have permission to use. Identify synthetic performances. Read [credits](docs/ATTRIBUTIONS.md) and [component terms](LICENSING.md) before reuse. The [default software license](LICENSE) is Apache 2.0. The Blender add-on and importer use GPL-3.0-or-later. Bundled media and data have separate CC BY 4.0 or CC BY-SA 4.0 terms.
