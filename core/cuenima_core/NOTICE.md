# Component origins and attribution

## Cuenima Studio

The package adapts the following parts of Cuenima Studio (originally Petites scènes 2). Paths below identify the original sources. None is needed outside the installed package.

| Packaged component | Source and changes |
| --- | --- |
| `_plan.py` | Direction keys, dosage, validation and estimated cue timing from `atelier2/expression/__init__.py`. Text normalization derives from `regie.py` and `voix.py`. The curve follows `atelier2/expression/activer.py`. This port uses immutable single-line plans and Python scalar arithmetic. |
| `_vectors.py` and `_qwen.py` | Single-line adaptation of `atelier2/expression/activer.py`. The archive reader, tensor interface, registration checks and cleanup were adapted for a standalone runtime. |
| `_tracking.py` | Causal alignment from `atelier2/expression/suivi.py`. The 81 punctuation regression coefficients are unchanged. The implementation reduces 16 attention heads to positions and peak probabilities, then evaluates the controls with scalar arithmetic. The original calibration used 178 development occurrences after punctuation. |
| `nuances.npz` | Unmodified `atelier2/expression/nuances.npz`. The studio calculated the contrasts locally with [Qwen3-TTS 12Hz 1.7B VoiceDesign](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign/tree/5ecdb67327fd37bb2e042aab12ff7391903235d3), holding French text and fictional portraits constant while varying delivery. SHA-256 `15982502fe2125d403b729ded8e81b65328fc85e1de629b726526d13a491b874`. |
| `_render.py` and `examples/qwen_local.py` | Calling convention and generation defaults adapted from the studio's `voix.py`. |

The target in the local inventory is [Qwen3-TTS 12Hz 1.7B Base](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base/tree/fd4b254389122332181a7c3db7f27e918eec64e3) by the Qwen team. The recorded Python package is `qwen-tts` 0.1.1. The Qwen models, model implementation, reference prompts, audio and original experimental recordings are excluded from the wheel. Listening examples are distributed separately in the source repository. The model identifiers describe provenance and compatibility. The Cuenima contributors license their software, original tracking coefficients and rights in the calculated direction bank under Apache 2.0. This does not license the upstream models. The duration profile has separate terms below.

The 26 French directions comprise 22 direct contrasts and four blends derived from the same two local experimental banks. Cuenima retained two positions on five layers. The Git demo uses a fictional voice designed with [VoxCPM2 by OpenBMB](https://huggingface.co/openbmb/VoxCPM2/tree/7936080b41163874f38610f46f438e2c0757f9fd). The Qwen and VoxCPM2 model cards identify Apache 2.0.

## English direction bank

`nuances_en.npz` contains paired VoiceDesign activation differences computed locally from English text, English instructions and neutral synthetic English audio prefixes. It is original Cuenima work using the model revisions above. SHA-256 `68f21be17ee88a7c608698162bd4e0f0ab3b29dc488383f94edd6ce4e8b0428c`. There are 25 active controls and a zero baseline. Two controls combine several contrasts. The original French bank determines scalar phase norms only. The same Apache-2.0 terms apply to the contributors' rights in these controls. No voice prompts or raw layer activations are distributed.

The optional `irony_en.npz` replaces one direction using the same English groups. SHA-256 `1727ab79b585e48ee14c29be0db1d5a31557824e5b3b1e0494ddd080ec642e07`. It carries the same terms as the English bank.

The optional `irony_wry.npz` contains one English direction computed from new matched prompts with ten fictional portrait descriptions per calibration line. A low-rank projection reduces overlap with differences among neutral portrait prompts. SHA-256 `bc8ce21ca51950896558bc4424feefe9916f6425bac0c0f73a1b6460c16ee65a`. The same Apache-2.0 terms apply to the contributors' rights in this file. It contains no voice references or speaker verification model.

## English audition

`audition_en.npy` contains 2,048 original linear preference coefficients. SHA-256 `4f2c5852fdcf3a6c929213ed1685b886b24b4796e3d44766928c930aa421f0e3`. Cuenima contributors offer their rights in these coefficients under Apache 2.0. Training used within-line comparisons of 225 local synthetic readings, five fictional VoiceDesign voices and the speaker encoder of the Qwen Base revision above. The preferences come from an AI listening pass. No private actor recordings, prompt vectors, individual labels or Qwen parameters are included in this file. The inference code uses the caller's encoder. The independent evaluation tools are outside the distribution.

## English duration estimator

`_timing_en.py` is original Apache-2.0 code. Its rules were calibrated with ten synthetic English lines from two fictional voices designed locally with the VoiceDesign model above, then generated with Base. No external English corpus, pronunciation dictionary or reference recording is included. English keeps the original tracking coefficients.

## French duration estimator

`_debit_fr.py` is the unchanged code of `prosodie/debit_fr.py`, renamed for the package. Its SPDX identifier is Apache-2.0. The [Apache License 2.0](LICENSE-APACHE-2.0.txt) accompanies it. The original arrangements and source attribution are preserved here for the one included timing model.

`poids_debit.json` is an unmodified copy of the studio's French duration coefficients. SHA-256 `d51f0130a548253fc372b78bc083d1380e66469e82604978a95dabc984d869ae`. These coefficients are an adaptation of [SUMM-RE, LINAGORA revision 47cb4ec3437ef5497b6092b8c6d1e0b5b1d86dc0](https://huggingface.co/datasets/linagora/SUMM-RE/tree/47cb4ec3437ef5497b6092b8c6d1e0b5b1d86dc0). The source and adapted data use [Creative Commons Attribution-ShareAlike 4.0 International](https://creativecommons.org/licenses/by-sa/4.0/). Preserve attribution and the license, indicate changes, and share adaptations under the same terms. The studio selected and analyzed annotated segments and fit an articulation-duration regression and duration intervals. The package contains the numerical profile and its descriptors. No meeting audio or transcripts are included.

The Laboratoire Parole et Langage at Aix-Marseille Université and LINAGORA created SUMM-RE under ANR-20-CE23-0017. The [dataset card](https://huggingface.co/datasets/linagora/SUMM-RE/blob/47cb4ec3437ef5497b6092b8c6d1e0b5b1d86dc0/README.md) credits Guokan Shang, Brigitte Bigi and Stéphane Rauzy, with manual annotation by Océane Granier for development and Eliane Bailly, Manon Méaume, Lyne Rahabi and Lucille Rico for the test set.

- Julie Hunter, Hiroyoshi Yamasaki, Océane Granier, Jérôme Louradour, Roxane Bertrand, Kate Thompson and Laurent Prévot (2024). [SUMM-RE, a corpus of French meeting-style conversations](https://aclanthology.org/2024.jeptalnrecital-taln.35/), TALN 2024, pp. 508–529.
- Hiroyoshi Yamasaki, Jérôme Louradour, Julie Hunter and Laurent Prévot (2023). [Transcribing and aligning conversational speech. A hybrid pipeline applied to French conversations](https://hal.science/hal-04404777/document), ASRU 2023.
