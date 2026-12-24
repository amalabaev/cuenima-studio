# Estimate expression controls from paired activations

The original export script reproduces the arithmetic used to estimate expression
directions for the Qwen3-TTS talker. It starts **after activation capture**.
Each group compares several acting instructions for the same speaker and line.
Subtracting that group's ordinary reading removes any component shared by all
its readings.

The Studio checkout includes [Core 0.2](../core/README.md) under `core/`. The English fitting tools read their reference files from `core/cuenima_core/`. Keep your inputs and outputs outside the repository.

## Learn the English bank

The separate English experiment includes the capture code. It uses an exclusive Qwen3-TTS VoiceDesign 1.7B model in inference mode with BF16 and SDPA, the matching 12 Hz codec, and no weight updates. It relies on nonpublic functions in qwen-tts 0.1.1. Use a dedicated instance, since the helper intercepts its talker generation call during prompt construction. The model and prompts are caller-supplied.

Ten synthetic English calibration lines each supplied a neutral Base WAV and text. Two descriptions per line give 20 matched groups with 32 English instructions each. The same WAV prefix is reused across the two descriptions for that line. That makes ten independent source lines, not twenty speakers. `capture_english.PORTRAITS` lists the four fictional descriptions. Group a used a synthetic female voice, group b a synthetic male voice.

For each 24 kHz mono input, find the first 10 ms frame above 8% of the 95th percentile frame RMS and keep up to 40 ms of preceding context. Encode the resulting audio with `api.model.speech_tokenizer.encode(audio, sr=24000).audio_codes[0][:12]`. Call `capture_group(api, text, portrait, codes)` inside `torch.inference_mode()` and store its returned labels and activations using the NPZ schema below. The 12 codes are a fixed input to every style in the group. Capture produces layer summaries, not 640 rendered recordings. Use only audio you have permission to process. Keep the raw summaries outside the repository.

From the repository root, supply the group files explicitly, in place of the illustrative paths below. The fitter sorts paths before accumulation.

```sh
python research/fit_english.py --output candidate.npz group01.npz group02.npz
```

After paired subtraction and averaging, each English vector receives a scalar rescaling per phase using the corresponding original norm. No French vector coordinates are added. The neutral vector is zero. For dry irony we use the mean of three sarcastic readings minus 0.55 times the sincere contrast, scaled to 1.22 times the old norm. Embarrassment uses 0.6 times awkward_3 plus 0.4 times awkward_2 minus 0.65 times the confident contrast, scaled to 1.23 times the old norm. The remaining active controls use the paired English mean and unit relative norm. The settings were selected from four development lines before the comparison set. The learned direction and the effective dose both change on those two controls.

The fitter accepts a small set of groups for exploration. Such runs do not recreate the bundled bank. Reproducing the exact archive requires the original local prefixes, group order, runtime and environment. The package verifies specific files by digest and does not automatically activate experimental exports.

The second series uses `--dry-only` with the same groups and reference. Its single optional control combines 0.65 irony_2, 0.35 ironique, −0.58 sincere and 0.22 fatigue, using 1.35 times the previous phase norms. In the runtime it replaces only the irony row in a fresh copy of the English bank.

## Fit the optional English irony direction

Reuse the ten calibration lines with the same neutral prefix for each line as above. For each one, call `portrait_design.capture_line(api, text, codes, folder)` inside `torch.inference_mode()`. Use a new subdirectory of `portraits` per line. Each file contains five activation summaries for one portrait, with shape (5, 2, 5, 2048). Only the first step and the mean of the twelve prefix states are used, at layers 8, 11, 14, 17 and 20.

```sh
python research/fit_timbre.py portraits --output wry.npz
```

The recipe uses 10 lines × 10 fictional portrait descriptions × 5 instructions. Within each line, center neutral states across portraits. Average over lines. At each phase and layer, compute the first eight right singular vectors of the resulting portrait matrix, dropping near-zero singular values. Separately, subtract each matching neutral activation and average the resulting style differences. Combine 0.40 wry, 0.45 skeptical, 0.15 deadpan and −0.50 sincere. Remove its component in the estimated portrait subspace. Rescale the two phase norms to 0.68 and 0.98 of the standard English irony norms.

The weights stay fixed. This heuristic can also remove desirable acting differences. The portrait subspace comes from textual descriptions, so a small projection onto it does not guarantee a recognizable speaker. The two variants in `candidates` were compared on a development set. Only `wry` ships. To reproduce the exact bytes you need the same local activations and numerical environment. Only the single direction is included.

## Rerank English recordings

`fit_audition.py` estimates a preference for one delivery over others from the **same voice saying the same line**. This is a separate experiment from estimating the directions that influence synthesis. It leaves Qwen unchanged.

Create one small NPZ file per line and voice. Use only material you are authorized to process. Supply `whole` and `onset` as floating-point matrices of shape `(takes, 2048)` and `ratings` as one number from zero to four per row. Use two or more different directed takes. Keep the row order identical in all three arrays. Compute the first two matrices with the same Base speaker encoder on the full waveform and the first 1.1 seconds from the detected start. The runtime window rules are in [the scoring code](../core/cuenima_core/_listening.py). Keep your arrays and prompts private.

```sh
python -B -m unittest -v test_fit_audition
python -B fit_audition.py --output local-candidate.npy group01.npz group02.npz
```

The command creates a separate file and refuses to overwrite an existing file. The installed ranker checks the hash of its bundled coefficients. This research command does not install a replacement.

Each representation is the sum of 0.8 times the normalized full reading and 0.2 times the normalized opening. Center features and ratings within each group. Divide centered ratings by the greater of one and the original group standard deviation. Fit ridge regression in observation space with the mean diagonal of the Gram matrix as the penalty. Save the resulting 2,048 values as little-endian float32. Speaker and pause checks are separate from this projection.

The bundled candidate used 35 earlier groups of three readings and 20 additional groups of six. There were 11 English lines and five synthetic voices. Earlier labels encode relative preference within triples. The additional labels give irony 60% and natural delivery 40%. The evaluator was an AI assistant. There is no human preference dataset in this repository. Reproducing a fit on other data does not reproduce the shipped values. See [validation](../core/VALIDATION.md) for the held-out comparisons, independence limits and missed transitions.

## Run the synthetic example

Run these commands from `research/` with Python 3.11 and NumPy installed.
The example runs offline on a CPU. It requires no recordings, model weights
or other project files.

```sh
python export_axes.py --demo --add-rire -o example.npz
python -m unittest -v test_export_axes
```

Choose a fresh output path on each run. The two invented groups have five
styles and just two hidden coordinates. With the optional mix, `suivi` has
shape `(6, 2, 5, 2)`. Inspect the two windows for the smile direction at layer 8.

```python
import numpy as np

with np.load("example.npz", allow_pickle=False) as data:
    i = data["noms"].tolist().index("sourire")
    print(data["suivi"][i, :, 0].tolist())  # [[6.0, 8.0], [54.0, 72.0]]
```

The two onset differences are `[3, 4]` and `[9, 12]`. Their mean is
`[6, 8]`. In this example the continuation at layer 8 multiplies both
differences by nine. The large values in the middle window have no effect.

## Supply matched groups

Write one NPZ per speaker and line. Keep the same speaker description, text,
model settings and audio prefix within a group. Vary only the acting
instruction. Use the same style order and hidden width across files.

| Input key | Type and shape | Meaning |
| --- | --- | --- |
| `labels` | Unicode array `(S,)` | At least two distinct names, with `conversation` first |
| `activations` | Floating array `(S, 3, 28, D)` | Style, time window, zero-based talker layer, hidden coordinate |

The original Qwen3-TTS 1.7B setup used **D = 2048** and a VoiceDesign
talker. Append the same 12 audio code frames to every prompt in the group.
For each layer and instruction, take the layer output at the final prompt
position for window 0. Window 1 is the mean over the first five appended
positions and window 2 is the mean over all 12. The prompt position is
excluded from both means. The exporter accepts these three summaries and
keeps windows 0 and 2.

The following round trip uses the synthetic groups to demonstrate the input
format. Substitute your own labels and summaries when preparing real inputs.

```python
import numpy as np
from export_axes import demo_groups

for i, (labels, x) in enumerate(demo_groups()):
    np.savez_compressed(f"group{i}.npz", labels=labels, activations=x)
```

```sh
python export_axes.py group0.npz group1.npz -o controls.npz
```

## Estimator and output

For group `g` and style `s`, compute `x[g,s] - x[g,conversation]` in
float32. Average these differences over groups with equal weight. Each file
counts once, so a speaker with more files contributes more to the average.
Select layers **8, 11, 14, 17, 20**. The implementation selects coordinates
before subtracting to keep the accumulator small.

| Output key | Contents |
| --- | --- |
| `suivi` | Float32 directions `(styles, 2, 5, D)`, onset then continuation |
| `noms` | Unicode style names in input order, followed by any added mix |
| `couches` | Five zero-based layer indices as int64 |

The `conversation` row is zero. Original directions retain their scale.
The optional `--add-rire` switch appends one experimental laughter direction
using four named rows. Its source recipe was called `sourire2`.

```text
m = sourire - 0.15 * fragile - 0.24 * enthousiasme - 0.21 * appel
gain = 1.61 * norm(sourire[1]) / norm(m[1])
rire = gain * m
```

Each norm spans all five layers and hidden coordinates of the continuation.
The same gain scales both windows. This preserves the relative onset strength.
The mix requires nonzero continuation norms and an unused name `rire`.

## What the checks establish

The tests cover paired averaging, layer and window order, the joint gain,
the NPZ round trip and invalid inputs. The exporter can check dimensions and
labels. Only the data provider can verify actual speaker, line and prefix
alignment. The synthetic numbers say nothing about perceived expression.

The original corpus, model execution and full control bank are outside this
experiment. Matching the array layout alone does not make an archive suitable
for the studio. Keep research outputs separate from the shipped controls.
