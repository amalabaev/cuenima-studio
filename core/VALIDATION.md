# Local validation

## English auditions and reactions · 0.2.0.dev4

### Scope

This is a local engineering evaluation. An AI assistant rated the clips. There was no human panel. Scores describe these fictional English speakers and these lines. They cannot establish how real listeners will respond. No Qwen checkpoint weights changed. The new fitted asset is one linear preference vector, trained locally on 225 synthetic recordings. See `research/README.md` in the checkout for the fitting procedure.

### Primary comparison

The model, recipe, preference coefficients and ranking policy were fixed before the paired evaluations. Each group contained the same text and voice, a neutral control and six directed recordings. The comparator was the Dev 3 accented `en-wry` plan. It is also the first directed candidate. The rest use both banks, two seeds, a variant without the accent and a lighter standard reading. The automatic winner could be the first candidate. No runner-up replaced a winner after listening.

Six unseen texts were tested on the original five synthetic speakers. Three more texts were run on both those five and five additional speakers absent from fitting. This yields **nine distinct test lines, ten voices and 60 groups**, with 35 changes to embarrassment. The ten speakers do not all read every text. The final two sets share scripts. Do not treat the 60 comparisons as independent human votes.

The assistant compared pairs with hidden version labels, random order and matched playback levels. It knew the scripts, intended acting and speakers. The original files were retained. Ratings are subjective integers on a 0–4 scale. The same evaluator also supplied training preferences. A blind human evaluation with unfamiliar material remains necessary.

| Set | Groups | Dev 4 preferred | Dev 3 preferred | Identical waveform |
| --- | ---: | ---: | ---: | ---: |
| First six texts, original voices | 30 | 16 | 8 | 6 |
| Three more texts, original voices | 15 | 9 | 3 | 3 |
| Same additional texts, new voices | 15 | 11 | 1 | 3 |
| Total | 60 | 36 | 12 | 12 |

| Mean rating | Dev 3 | Dev 4 | Higher / lower / equal |
| --- | ---: | ---: | ---: |
| Dry irony | 2.37 | 3.22 | 38 / 8 / 14 |
| Perceived speaker consistency | 3.63 | 3.93 | 15 / 1 / 44 |
| Natural delivery | 3.42 | 3.50 | 20 / 15 / 25 |
| Embarrassment on the 35 transitions | 2.97 | 3.11 | 11 / 7 / 17 |

On the five original voices, mean embarrassment stayed at 3.00. In the first series alone it dropped from 3.00 to 2.67. This motivated a separate opt-in control for the reaction. The ranking result is a starting point for listening.

An independent WeSpeaker encoder on CPU measured a mean portrait cosine of 0.754 before and 0.769 after selection. Same-line neutral similarity changed from 0.804 to 0.821. Two original readings and zero selected readings were closer to another portrait in their five-voice group. Nine of ten voice means improved. For one male voice (Eli) the portrait mean fell from 0.735 to 0.709. On the middle set alone the reference mean fell from 0.786 to 0.781. These values are relative diagnostics on short speech, with no universal identity threshold.

Whisper Base on CPU, with no supplied transcript, gave nine word edits against 450 expected words in **each** condition. All nine involved “hold music” being transcribed as “whole music”. The comparison retains those edits. This model can miss real synthesis errors and does not certify intelligibility. Seven selected readings contained internal gaps of at least 0.8 seconds, down from eleven. On the 35 observed pivots, the mean absolute difference from the ASR word timestamp was 227 ms for live tracking and 351 ms for the estimate on the selected audio. These timestamps are approximate. They cannot be used as lip-sync ground truth.

### What the checks do

The scoring path calls the host’s existing 2,048-coordinate speaker encoder. It uses a full take, opening and ending windows, and overlapping checks inside longer sentences. It combines relative preferences, agreement with a voice portrait and a neutral reading, duration and pause checks. The rules can return no candidate. The first 30 groups used saved PCM and cached model features. The other 30 used the live Python API. Replaying all 60 from 16-bit files recovered 59 selections. A close pair changed rank on re-encoding, so preserve the report as well as the original floating-point recordings.

The checkout example for a second speaker encoder is exploratory. On the 60 cases it suggested 11 alternatives for a further listen. The evaluator preferred seven of them. Four of five suggestions for Eli were preferred. After manual choice his mean reached 0.747. This follow-up explicitly used WeSpeaker scores for suggestions. The same encoder is no longer independent for that analysis. It has no role in initial ranking and is not bundled.

The six-take route plus control cost a median of 63.0 s per line over the 30 direct calls, excluding model loading and optional retries. A four-take recipe plus control was chosen after inspecting the first 30 cases. It matched the original selection in 28/30, 9/15 and 14/15 groups respectively when replaying saved files. Scores are relative and the eligible pool may change when recordings are omitted.

### Optional retries

A seeded retry verifies a shared opening before editing. Across 20 eligible source lines with pivots, one had no reliable edit point. Of 38 attempts on the other 19, one failed the replay check. Each of 37 successful retries preserved the source PCM up to the reported edit point (0.92–2.60 s). There is a 30 ms crossfade after that point. The original ending was preferred in 12 of 19 groups. A new ending won in seven. A separate experimental predictor for selecting embarrassment underperformed on the additional voices and is excluded from the runtime.

The independent final dose was piloted at 32 and 96 on 15 previously heard pivots, with the same starting seed and no RNG restart. All 30 pilot exports kept the measured prefix, averaging 1.85 s. Compared to 32, a dose of 96 made embarrassment more apparent in nine cases, less apparent in one and unchanged in five. In a three-way review the evaluator kept the initial version in eight cases (including two ties), 96 in six and 32 in one. One high-dose reaction repeated a vowel despite a matching automatic transcript. A subsequent active-speech check refused it on actual replay and retained a separate breathy hesitation. The check was developed on these clips and only addresses large changes in speaking time.

### Further check on new lines

Two more short scripts about a haircut and a ringtone were each read by all ten speakers with the updated worker guard. The compact mode ran first. The two omitted candidates were added and the six re-ranked. The full winner was used for a tracked replay at dose 90 with an uninterrupted random stream. The compact and expanded lists picked the same winner in 13 of 20 groups. Mean time was 46.2 s for compact and 65.9 s for compact plus expansion and a second ranking. These are workstation-specific measurements.

One line lacked a suitable pause. The other 19 kept the exact opening. WeSpeaker portrait cosine went from 0.757 to 0.747 on those 19. Each recording remained closest to its own portrait. Whisper Base returned the expected normalized words on all 159 recordings in this additional check. The new ending was preferred 12 times, the initial ending six times and one pair was tied. Mean embarrassment went from 3.11 to 3.53. Perceived identity went from 3.89 to 3.74 and naturalness from 3.74 to 3.63. The unchanged opening received the same irony marks. Keep the original, check the ending separately and avoid automatic substitution.

An exploratory measurement isolated the ending of each of those 19 pairs, beginning immediately after the crossfade at the same sample offset in both audio files. Average similarity to the portrait fell from 0.683 to 0.667. Each ending remained closer to its intended portrait than to the nine other speakers. A 0.04 decrease flagged eight pairs, including two of the three perceived identity losses. This threshold would produce many unnecessary warnings and miss a loss. It is excluded from the runtime.

### Very short ambiguous lines

A separate test used “Oh, that's just perfect.” and “I can hardly wait.” on the five original voices. All 70 outputs were recorded with the final local package code. The evaluator heard the voice portrait and then three shuffled versions of each line at matched levels. These were the neutral control, the initial accented read and the automatic choice. No context was supplied to disambiguate sincere and ironic readings.

- The automatic choice alone won twice, the initial read alone three times and the neutral control three times. In two more cases the two directed versions were identical and preferred. A third identical pair lost to the control.
- Mean irony was 1.8 for the control, 1.7 for the initial read and 2.1 for the automatic choice. The latter improved on the initial read in four cases and declined in three. On one identical pair the original scores differed by a point. The lower score was used for both before revealing the labels.
- Initial and selected mean portrait similarity was 0.634 and 0.624. One example in each was nearer another voice. All 30 comparison clips matched the normalized words. A separate rejected variant contained a loud non-speech sound and truncated words. The existing speaker and duration checks excluded it.
- Keep the neutral control available for listening. A short line with several possible intentions still needs context and editorial judgment. These ten groups are separate from the 60 primary comparisons.

### Regression and limitations

The French tracked cake example and an earlier English tracked example were regenerated byte-for-byte on the local model. This check is specific to those settings. Random generation, version changes, codecs and hardware can affect reproducibility. Core does not install or ship a speaker recognizer, ASR system or speech model. The comparisons, model inputs and generated audio from this study are kept outside the package.

## English irony, prosody and voice consistency · 0.2.0.dev3

### Changes

The optional `accent` parameter shapes an English line starting with irony. It changes the strength of the existing direction over time. It leaves the text, bank, weights, seed and the second direction's gain curve alone. `accent` and `pivot` are distinct. The former uses an estimate of word timing, even during live pivot tracking. The actual word and transition may move when the sampled audio changes.

For decoder time t in seconds, the gain multiplier is 0.18 + smoothstep(t / 0.36) × (0.36 + 0.78 × pulse). The smoothstep input is clamped to [0, 1]. The pulse is a unit Gaussian with its center 48% of the way through the word and a standard deviation of 0.14 s plus 35% of estimated word length. Word length is capped at 0.65 s. We estimate the first word at 0.48 s, a second word after a short introductory “oh”, “well”, “how” or “so” at 0.62 s, and use the English clock elsewhere. These are heuristics.

### Test design

- Same five synthetic voice prompts and local Qwen Base environment as dev2. For each comparison the four conditions were untreated, standard (`en`), filtered (`en-wry`) and filtered with accent. The direct test of the envelope is dev2 vs dev3, since dev1 uses a different vector. Constant playback gain was set separately per file to match loudness within each comparison. The final audio was retained, including unfavorable results.
- Two candidate schedules with different banks were piloted on five existing cases. We favored the schedule that best preserved a particularly difficult voice. These five repeats are explicitly included in the 25 historical cases. The other 20 historical cases were already familiar from earlier tests. Only the final two texts were new to this iteration.
- Historical accents in the dev2 texts below were “Lovely”, “Sure”, “Thanks”, “good” and “Brilliant”. New lines were “Nice. You parked in my spot again.” (seed 411, intensity 72, accent “Nice”) and “Great. Another bill. Wait, you paid it?” (seed 846, intensity 70, accent “Great”, pivot “Wait” to embarrassment). We also tried shifting “Sure” to “love” on the five voices as a separate diagnostic. No sample was swapped into the main comparison.
- Three directed versions were presented in random order with a separate neutral reference. Prior familiarity with the samples and repeated seeds can bias model-based listening. This was not a human listening study. We used the same external WeSpeaker encoder and Whisper Base alignment as in dev2. Both are fallible, especially on short utterances. The optional pause retiming edits were excluded from all voice comparisons.

### Measurements

| Scope | Comparisons | Portrait dev1 | Portrait dev2 | Portrait dev3 |
|---|---:|---:|---:|---:|
| All | 35 | 0.699 | 0.708 | 0.729 |
| Excluding the five pilot repeats | 30 | 0.710 | 0.716 | 0.726 |
| Two new lines only | 10 | 0.699 | 0.711 | 0.695 |

Across 35 cases, the portrait cosine improved over dev2 in 23 cases. Mean cosine to the corresponding untreated reading was 0.762 / 0.772 / 0.793. The new cases are mixed. In particular, “Great” with one voice yielded a dev3 portrait cosine of 0.243 against 0.710 in dev2. The voice can still change. In a separate follow-up with the affected voice, moving the accent to “bill” yielded 0.247 on the same seed. Keeping “Great” and changing the seed yielded 0.574 on seed 847 and 0.756 on seed 848. These exploratory retries are outside the table. Moving the accent from “Sure” to “love” improved the portrait cosine for two of five speakers and reduced it for the other three.

All 140 main renders had the intended word sequence under a case- and punctuation-insensitive comparison against Whisper Base. This check missed a musical artifact carried over from the original dev1 comparison. No signed PCM16 rail samples were detected. There were 10 / 7 / 6 internal pauses of 800 ms or more. Mean absolute difference between estimated decoder crossing and Whisper onset across 15 transitions was 233 / 273 / 188 ms. Speech timing can change with the delivery even when the tracker is unchanged. This test cannot establish lip-sync precision.

On the ten cases where energy and ASR boundaries passed an automatic check in all three directed versions, median first-group spans were 580 / 630 / 705 ms. The corresponding following gaps were 465 / 515 / 500 ms. Boundary detection on short or connected words is difficult. These descriptive measurements concern a selected subset.

### Listening

On 35 masked comparisons the first audio reviewer picked dev1 / dev2 / dev3 / tie 9 / 5 / 20 / 1 times for voice resemblance and 13 / 12 / 9 / 1 times for irony. On the ten new cases the corresponding counts were 3 / 2 / 5 / 0 and 3 / 5 / 2 / 0. On the historical cases alone a second model-based review chose dev3 for timbre on 14 of 25 and for irony on 7 of 25. Earlier pilot exposure and recognition of familiar samples limit the masking. The primary benefit is a second interpretation when the initial word changes voice. Our results do not support replacing the standard setting for every line.

### Implementation checks

The two earlier reference renders (one French and one English with live tracking) matched byte for byte on the development machine. The pause helper was tried separately on three examples, shortening existing gaps to 420 ms. Samples outside each edited gap were identical. Placement depends on the energy gate. The user still needs to check breaths and timing. Realign animation after retiming.

## English irony and speaker consistency · 0.2.0.dev2

The default remains `en`. The optional `en-wry` variant removes variation estimated from ten fictional portrait descriptions and softens the first decoder step. It replaces only the English irony vector. We kept the base model weights, word tracker and all other directions unchanged. We tested a second candidate during development. The six pairs used to choose between candidates are excluded from the results below.

### Protocol

- Five local synthetic English voices. Two were already used in development. Three additional voice prompts were kept out of the fit. No recordings of actors or external speech services were used.
- One generation per voice, sentence and condition. Same prompt, seed, intensity and text for the two directed takes. Separate Qwen-only control with the same seed. All 75 original 24 kHz mono WAVs were retained locally, including an unwanted musical sound in one standard take. The audio is outside this repository.
- First series of 15 pairs. “Lovely. Another password reset.” (72, seed 26), “Sure, I love group chats. Oh, you started it.” (70, seed 68, transition to embarrassment on Oh), “Thanks for the early warning.” (74, seed 117).
- Follow-up series of ten pairs. “Oh good, another meeting.” (70, seed 223) and “Brilliant idea. Wait, was that yours?” (70, seed 507, transition on Wait). All relevant traces reported a crossing. The absolute distance to Whisper Base word timing averaged 0.262 s for each setting across the ten transitions. Whisper timing is approximate.
- WeSpeaker ResNet34 VoxCeleb on CPU. Cosine similarities to the source voice prompt and to the corresponding Qwen-only utterance. These are proxies affected by the text, duration, pitch and recording conditions. The model and its dependencies are external to Core. Cosines are neither percentages nor thresholds for identity.
- Randomized A/B playback at matched integrated loudness, with the neutral line and voice prompt available. The listening judgments below come from model-based audio reviews, without a human panel. Repeated lines and shared seeds limit independence. There is no test of generalization to real performers.

### Observations

| Scope | Pairs | Portrait en | Portrait en-wry | Neutral en | Neutral en-wry |
|---|---:|---:|---:|---:|---:|
| First series | 15 | 0.681 | 0.705 | 0.747 | 0.795 |
| Follow-up | 10 | 0.727 | 0.710 | 0.776 | 0.765 |
| All | 25 | 0.699 | 0.707 | 0.759 | 0.783 |
| Three additional voices | 15 | 0.722 | 0.696 | 0.774 | 0.755 |

The portrait cosine improved in 10 of 25 pairs. The average gain was concentrated in one previously difficult voice. For that voice the five-line mean rose from 0.552 to 0.665. Another fictional portrait still scored higher on “Lovely” for both settings. One added voice improved (0.719 to 0.742), while two fell (0.704 to 0.663 and 0.744 to 0.684). No overall improvement in irony was demonstrated. The first audio review preferred standard / wry / tie in 15 / 9 / 1 pairs for irony and 11 / 12 / 2 for timbre. A second masked review of the first 15 pairs alone preferred 12 / 2 / 1 for irony and 5 / 7 / 3 for timbre.

The optional source example `suggest_irony_bank` fixed one choice per character on the first three lines, before generating the last two. On the follow-up, it yielded 0.718 against the portrait and 0.786 against neutral. Standard alone yielded 0.727 and 0.776. This heuristic did not consistently generalize. Compare both deliveries on important lines.

Whisper Base recovered the expected word sequences for all 75 clips after ignoring case and punctuation. No samples hit signed PCM16 limits. Transcripts missed the musical lead-in on one standard “Oh good” take. We heard no such lead-in when repeating that voice and line with seeds 224 and 225 in all three conditions. Those six diagnostic renders were excluded from the table. In these retries, the portrait cosine for standard / wry was 0.802 / 0.312 at seed 224, then 0.547 / 0.707 at seed 225. Compare multiple seeds before approving a character voice. A French reference render and the chosen development render were byte-identical to their respective local baselines.

Les cinq voix sont synthétiques. L’option `en-wry` a nettement aidé une voix difficile, mais la proximité moyenne avec le portrait a diminué sur les trois nouvelles voix prises ensemble. Le réglage anglais habituel reste actif. Écoutez les deux prises et leur témoin pour chaque réplique importante.

## English controls · 0.2.0.dev1

`language="en"` now selects directions calculated on English prompts and speech prefixes. `bank="fr"` on an English plan reproduces the earlier French-derived controls with the English clock. `bank="en-dry"` selects the experimental irony variation. Neither changes the spoken language. The control scales differ on irony and embarrassment. Comparing these presets measures their overall effect, including scale.

### Comparison procedure

We estimated controls from 20 groups built on the ten neutral calibration lines described below, each with two portrait descriptions, 32 instructions and an identical 12-frame prefix within a group. We listened to four separate development lines to pick the two focus recipes. VoiceDesign and Base model weights remained unchanged. The unmodified tracking coefficients and French norms still influence steering. These results concern two fictional US English voices involved in calibration. They do not measure performance on unseen speakers.

The first series used the same text, prompt, seed, intensity and decoding options across the original directions, English directions and unsteered Qwen. Both directed versions tracked the pivot when present. The first six pairs below use seed 42, the next three seed 93, and the last three seed 42. A is the female voice and B the male voice. The last three lines repeat previous smoke tests, as does the question about recording. Other evaluation lines were kept separate from fitting and development.

| Line | Voice | Direction | Pivot | Intensity |
| --- | --- | --- | --- | --- |
| Great. Another meeting about meetings. | A, B | dry_irony | — | 72 |
| I didn't realize my mic was on. | A, B | embarrassment | — | 72 |
| You're still recording, aren't you? | A, B | dry_irony → embarrassment | aren't | 63 |
| Well, that was incredibly helpful. | B | dry_irony | — | 75 |
| I sent that to the whole office. | A | embarrassment | — | 75 |
| Brilliant idea. Oh, you're his boss. | B | dry_irony → embarrassment | Oh | 76 |
| I thought it was a burglar. It's just the cat. | B | fear → relief | It's | 72 |
| We got the tickets! Wait, that's for yesterday. | B | enthusiasm → disappointment | Wait | 48 |
| Shh, she's coming. Hide the cake! | A | secret → fear | Hide | 60 |

An exploratory model listening pass on 12 level-matched pairs, with the direction label hidden and the neutral reference separate, preferred the English direction on 6, the previous one on 5, and tied 1. The results split 1/2 on irony alone, 2/1 on embarrassment alone, 2/0 with one tie on transitions between them, and 1/2 on other directions. There is no independent human panel. The sample is small, some previous audio had been heard before, and the outputs can diverge due to sampling.

Both banks returned six crossings out of six pivot cases. Mean absolute distance to the Whisper Base word estimate was 0.140 s for the older controls and 0.237 s for English controls. On “Oh” the English tracker reported 2.88 s, Whisper placed it at 2.18 s during a quiet interval and the audio rose again near 2.86 s. This discrepancy illustrates why neither number is a reliable timing label. French directed demo files remained byte-identical in both regression checks. The four repeated English comparisons reproduced all eight original unsteered and legacy-directed WAVs.

### Second exploratory series

We then tried a drier, optional English direction on three new lines spoken by both voices at 72%. “Perfect. My flight is delayed again.” (seed 37) and “Wow, you're a real genius.” (seed 86) used constant irony. “Excellent choice. Sorry, I didn't see you there.” (seed 55) switched to embarrassment on “Sorry”. A three-way listening pass favored the drier alternative three times, the standard English setting twice and the legacy one once. The drier setting changed the female speaker's timbre markedly on the third line. It remains opt-in. A single sample on the last untreated male reference reached full scale. A fixed gain of 0.94 was applied before PCM16 export. No audio was trimmed.

Across both series, full-window Whisper Base recovered the requested English words after case and punctuation normalization on 57 of 60 files. The remaining three differed by the whispered “Shh”. Transcription does not establish naturalness, voice preservation or the perceived emotion. All private trial audio stays outside the package.

### En français

La préversion dev1 utilise les directions anglaises pour une réplique anglaise. Pour la comparer au réglage précédent, gardez `language="en"` et ajoutez `bank="fr"`. Le réglage facultatif `bank="en-dry"` accentue l’ironie et peut modifier le timbre. Les deux séries sont exploratoires. Les préférences d’un modèle à l’écoute ne remplacent pas celles d’un public.

## English development preview · 0.2.0.dev0 (historical baseline)

This is a small engineering trial with fictional voices. No listening panel or statistical test establishes preference. The directions and attention model are unchanged from the French bank. The current demo files in the repository illustrate French.

### Procedure

Two synthetic adult voices were generated locally with Qwen3-TTS 1.7B VoiceDesign. Each reference was used with its English transcript in Base 1.7B, non-streaming ICL. The local runtime and precision match the French validation below. Generation used `examples.compare.compare`, seed 42 before each take, and `live=True` for word cues. The untreated calls contained no steering hooks. For each pair, one text, one prompt, one language and identical sampling parameters were used. No postprocessing was applied to measurements. Listening copies use constant gain for loudness matching.

The English heuristic was calibrated on ten separate neutral lines, five per voice. A 10 ms energy envelope, with threshold 8% of the 95th percentile frame RMS, helped estimate the silence around the speech. The approximate onset and tail constants are 0.54 s and 0.16 s. Speech and pause multipliers are 0.85 and 1.7. They depend on our prompts and decoding setup. The duration error on these ten lines was 0.251 s on average.

### Held-out dialogue

Eight new English texts produced 12 matched pairs across the same two voices. The following table covers the first pass only. A and B designate the fictional voices, independent of listening order. The percentages are control intensities.

| Line | Voices | Direction | Word | % |
| --- | --- | --- | --- | --- |
| Shh, she's coming. Hide the cake! | A, B | secret → fear | Hide | 60 |
| I thought it was a burglar. It's just the cat. | A, B | fear → relief | It's | 72 |
| We got the tickets! Wait, that's for yesterday. | A, B | enthusiasm → disappointment | Wait | 70 |
| Don't open that door until I tell you to. | A, B | hushed → anger | until | 68 |
| You're still recording, aren't you? | A | dry_irony → embarrassment | aren't | 63 |
| I finally found my keys! | B | relief | — | 75 |
| Did you make that for me? | A | smile | — | 68 |
| We have two minutes. Run! | B | neutral → panic | Run | 80 |

| Check | Result |
| --- | --- |
| Mean absolute duration error on the 12 untreated English outputs | 0.304 s with the English estimator, 0.686 s applying the previous French estimator to the same English text |
| Mean absolute duration error on 12 directed English outputs | 0.705 s with English timing, 1.136 s with French timing. Includes the outlier described below. Median absolute error with English timing was 0.366 s. |
| Pivot tracking | All 10 planned word changes yielded a trace crossing. The mean absolute distance to the Whisper Base word onset estimate was 0.160 s with live tracking and 0.312 s with the precomputed schedule. These quantities are proxies. Neither measures perceived emotional timing. |
| Audio and hook checks | Both outputs of every pair were finite, nonempty, different, mono at 24 kHz and below full scale. Hook counts returned to baseline. Four regenerated French WAVs matched the previous demo byte for byte. |

On the directed "tickets" example with voice B, a late sound after a pause lengthened the result to 6.40 s. `review_gaps` flagged the interval from 3.15 to 4.18 s. A retry at 48% produced a clean 3.04 s take on this seed. Two more exploratory retries used 48% on "burglar" with A and rushed → fear at 92% on "Run" with B. None of the three retries contributes to the first-pass numbers.

ASR used a local CPU run of Whisper Base with a full 30-second padded feature window and no transcript hint. The short-window trial sometimes repeated text that was not audible. Even the longer window omitted the nonlexical "Shh" on the cake lines. Check the actual audio, especially for short words, pauses, and sounds after the line. The small set covers eight lines and two synthetic English voices. Generalization to other speakers, accents, languages or the entire direction palette remains untested.

## Essais en anglais

Deux voix de fiction et huit textes ont servi à comparer douze paires, après réglage sur dix autres répliques. Le suivi en direct a trouvé les dix mots visés avec un écart moyen de 0,16 s par rapport au repère automatique. Ce chiffre ne date pas l’émotion perçue. L’intensité gagne à être ajustée selon la voix. Un bruit après la fin d’une prise a motivé l’ajout de `review_gaps`. Aucun panel indépendant n’a comparé le naturel des voix.

## French Qwen3-TTS integration · 0.1.0a0

A local test ran the standalone Python package's comparison example against an already available Qwen3-TTS 12Hz 1.7B Base model. All four outputs were finite, nonempty mono waveforms at 24 kHz. Each pair changed the audio samples. The number of forward hooks and pre-hooks on every talker submodule returned to its initial value after each pair.

- Windows x64, Python 3.11, `qwen-tts` 0.1.1, Transformers 4.57.3, PyTorch 2.7.1+cu128, BF16, SDPA. The host supplied a local model loader, the tokenizer and a synthetic French voice prompt with transcript. Model revisions are in the [notice](cuenima_core/NOTICE.md).
- One line per call, non-streaming ICL, seed 42 reset with `torch.manual_seed` before each call. No additional acting guide, adapter, postmix or timing correction. Decoding settings are in [qwen_local.py](examples/qwen_local.py).
<!-- checkout -->
- Listen to both [matched pairs](https://github.com/amalabaev/cuenima-core/blob/main/demo/README.md) in the Core repository. The private prompt and weights are excluded. The examples illustrate the settings without guaranteeing identical waveforms on a different host.
<!-- /checkout -->

```python
# Use your authorized prompt and model as described in the README.
import torch
from cuenima_core import Plan
from examples.compare import compare

cases = [
    (Plan("Chut, elle arrive. Cache le gâteau !", "secret", "peur",
          pivot="Cache", intensity=60), True),
    (Plan("C’est toi qui as fait ça ?", "sourire", intensity=68), False),
]
with torch.inference_mode():
    for plan, follow in cases:
        base, directed = compare(api, prompt, plan, reset_seed=torch.manual_seed,
                                 seed=42, live=follow)
        print(base[1], directed[1])
```

| Case | Base | Directed | Reported mode | Steps |
| --- | --- | --- | --- | --- |
| Secret to fear | 2.00 s | 2.80 s | tracking · token 6 at 1.92 s | 36 |
| Smile | 1.04 s | 1.20 s | timed | 16 |

The initial estimate for “Cache” was 0.937 s. The attention tracker crossed it at 1.92 s during a delivery that included an audible breath. Neither number is a forced alignment. Inspect the finished audio before animating. The smile was subtle. These two runs on one synthetic voice establish compatibility in this configuration. They cannot estimate listener preference, cross-speaker reliability or the effect of the remaining directions.

The CPU unit tests use real direction vectors and synthetic decoder states. They cover validation, timing, interpolation, cue tracking, injected failures, cleanup and paired sampling. The NumPy research tests exercise a miniature contrast estimator on invented inputs. They cannot reproduce the upstream activation collection.

## En français

Le module autonome a produit deux paires sur le modèle réel, une avec suivi de mot et une avec consigne constante. Même voix de fiction et même graine, sans guide. L’interprétation change la durée. Le suivi a détecté « Cache » près d’une seconde après la prévision. Pour les bouches, il faut se recaler sur le signal obtenu. Une seule voix et deux textes ne permettent pas de conclure à une amélioration générale.
