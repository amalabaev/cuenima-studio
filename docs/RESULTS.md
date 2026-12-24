# What did the listening trials measure?

[Français](RESULTATS.md) · [Aggregate data](results.csv)

**Development notes, 21–22 December 2026.** On short French lines, the agents usually picked the faster reading (35/36 pairs with the revised control). They identified the exact acting direction on only 36/156 takes with 26 possible labels. The two tasks asked very different questions. A natural-sounding line can convey the wrong intention.

All listening scores below come from **AI agents using the same model**. There was no independent panel of French speakers. Agreement across runs can reflect shared biases. These results describe specific research builds and selected samples. They do not establish audience preference, production reliability or the performance of a fresh install of this alpha.

## How to read the counts

The expressive synthesis experiments used Qwen3-TTS Base 1.7B and three fictional French voices, Inès, Léo and Mamie. Some controls used contrasts derived from VoiceDesign. The results do not transfer automatically to other voices, engines, imported recordings or the CPU preview.

- The listening tasks hid system identities or target labels, shuffled items and generally brought playback levels closer. In paired trials A/B order varied. Some tasks showed the line, candidate words or requested transition. Only the intention recognition tasks asked for a label without revealing the target.
- Each scored item received three judgments. Two matching responses determined the outcome. A split with no majority counted as undecided or tied. These remain in the denominator. Identical A/B controls count separately. The unit is a take, pair or target position, never three independent participants.
- Naturalness and response fit are separate arithmetic means of individual ratings, from 1 to 5. For naturalness, 1 indicates broken or robotic audio, 3 a usable take with audible synthesis and 5 a spontaneous delivery. Reported clarity means the evaluator thought the words were intact. It can miss short artifacts.
- Texts, roles and sometimes source audio recur. The trials informed later tuning. Comparing the same role and seed reduces variation, but autoregressive samples can diverge. Pooling studies or treating ratings as independent observations would hide these dependencies.

## Can listeners name the intended performance?

### Four possible intentions on held-out lines

Each set used two new lines × three roles × four directions (smiling, irritated, confiding, voice breaking). The agents heard 24 selected takes per method in shuffled order and could abstain. The comparison covers selection as well as synthesis. Settings changed between sets, particularly for the third comparison against the earlier mixed mode.

| Set | Exact, mixed → directed | Undecided, mixed → directed | Naturalness /5, mixed → directed |
| --- | ---: | ---: | ---: |
| `reserve01` | 4/24 → 12/24 | 18 → 10 | 3.92 → 4.22 |
| `reserve02` | 8/24 → 14/24 | 13 → 9 | 4.01 → 3.93 |
| `reserve03` | 5/24 → 22/24 | 19 → 2 | 3.99 → 3.72 |

The last set used “Tu peux fermer la fenêtre ?” and “Il nous reste encore dix minutes.” The large difference in recognition came with lower naturalness. Each set covers only two texts.

### The same words under 26 directions

`pal01` used “C’est toi qui as fait ça ?” and “Je viens d’écouter ton message.” Each voice read both lines under every direction. The neutral setting had zero intensity. Other settings used 68 for the question and 72 for the statement, temperature 0.87 and a fixed seed per voice and text. The listening set excluded a third, intention-specific line per direction. Clips were level-adjusted and split into two shuffled blocks of 78 originals plus six hidden repeats each.

| Measure | Result | What was counted |
| --- | ---: | --- |
| Exact | 36/156 | Majority selected the target code. 17 takes were undecided. |
| Family | 67/156 | Map each vote to a family **before** taking the majority. |
| Naturalness | 4.44/5 | 2,078 rating points across 468 judgments, excluding repeats. |
| Repeat agreement | 25/36 | Same agent gave the same code twice, 12 repeats × three judgments. |

The CSV uses the original codes. Each group below is one family. The last row lists eight separate singletons. `?` means undecided and cannot be a target.

| Codes | Labels in order |
| --- | --- |
| `J U Y M` | Joy, complicity, enthusiasm, laughter |
| `A G B` | Open anger, irritation or impatience, suppressed anger |
| `C V` | Confiding in a low voice, unvoiced whisper |
| `T D K` | Choked voice, disappointment, sobbing |
| `P O` | Fear, panic |
| `W Z` | Icy delivery, coldness |
| `Q E` | Hesitation or doubt, embarrassment |
| `L I H R F X S N` | Tenderness, irony, calling across a distance, relief, fatigue, rushing, surprise, conversation |

For sobbing (`K`), the family matched 6/6 times and the precise label 0/6. Fear, tenderness and irony also scored 0/6 exact each. Six examples per label provide little evidence about general ability. The family score depends on the grouping above.

## Can the controls be heard?

| Trial | Task and design | Result |
| --- | --- | --- |
| `reg02` | Eight lines × three voices. Choose the higher, more projected or faster voice in separate pairs. | Pitch 20/24, projection 22/24, rate 18/24. All six identical pairs scored as ties. |
| `cad04` | Twelve lines outside rate tuning × three voices. Compare slow vs fast **within** each control, keeping text, role, direction, seed and batch position matched. | Earlier 30/36, revised 35/36. Six previously unclear pairs improved, one regressed. Six identical controls scored as ties. |
| `ap04` | Twelve lines × three voices × two possible stress positions. Pick one of two displayed words or abstain. | Energy adjustment alone 38/72, adding learned pitch shaping 66/72. Undecided 9 and 2. Naturalness 3.88 and 3.97. |

`cad04` measures discrimination. No one was asked to prefer a speed controller. Naturalness dropped from 4.14 to 3.98 for slow takes and from 4.79 to 4.76 for fast takes. Two judgments flagged the same syllable in one Mamie take. For `ap04`, the two baseline targets shared a source recording. Doubled onsets survived clarity checks.

### Responding to the previous voice

`re02` crossed three dialogue prompts with three roles and seven deliveries. The prototype offered a reaction for **30 of 63** inputs and abstained on 33. Only those 30 proposals entered `re03`. Both alternatives played the identical first turn followed by the same reply words and voice. One direction came from the text, the other also used the previous audio. Several aspects of phrasing could change together.

- The agents preferred the audio-guided reply in **25/30** pairs, text guidance in 4 and neither in 1. Five identical controls scored as ties.
- Mean fit with the other speaker rose from 3.52 to 4.43. Naturalness rose from 4.12 to 4.34. Each mean covers 90 ratings.
- A sob was interpreted as a smile. The detector changed later. The conditional preference cannot be extrapolated to all 63 inputs or used to infer interactive latency.

## Command timing and perceived performance

In `at11`, 12 new lines × three voices had a specified transition word. The timer supplied a predicted time. For word tracking, the analysis added an assumed 100 ms response delay to the recorded command time. Both were compared with the word onset estimated by an automatic speech aligner. In `pv07` the agents knew the requested transition and word, and evaluated the same 36 pairs blind to method.

| Measure | Timer | Word tracking | Ties |
| --- | ---: | ---: | ---: |
| Absolute error ≤ 160 ms | 6/36 | 25/36 | — |
| Median absolute error | 417 ms | 117.5 ms | — |
| Preferred acting | 14 | 22 | 0 |
| Preferred naturalness | 20 | 14 | 2 |

A better command timestamp did not guarantee a more natural result. The comparison also changed voice guidance. It cannot isolate a timing effect or locate the audible emotional change or a lip closure.

`cad07` measured articulation on either side of a change in eight lines × three voices. Slow-to-fast and fast-to-slow readings had the expected relative durations on **both** sides in 20/24 cases. The measurement sums aligned word durations, caps each internal gap at 35 ms and excludes the pause at the change. This is an acoustic check.

## Experiments left out of the default approach

- Blending weights from two Qwen variants in memory could change the character or exaggerate delivery.
- An exploratory Oréau experiment used 165 recordings from 19 speakers for fitting and 60 from six different speakers for evaluation. On the 12 cases with held-out text too, the target beat a distractor only six times in a model scoring task. No speaker cloning took place. The studio did not adopt those learned directions.
- In `stb01`, a timbre correction at layers 9 and 17 reduced excursions more than nine semitones above the role reference from 4/30 to 0/30 on deliberately difficult cases. It sometimes weakened urgency. This sample cannot estimate the normal failure rate.

Two follow-ups remained incomplete at the time of the report. From 114 synthetic cues in `chro01`, the team kept references for 55 of 57 role–direction combinations. In a separate batch of 114 takes (`pal02`), none exceeded 16% automatic character error rate, yet seven rose more than nine semitones above the role reference, six of them for Léo. A stricter eight-semitone warning flagged nine takes. Neither batch established a gain in a masked transfer comparison.

## Reuse the protocol

[results.csv](results.csv) provides aggregate arithmetic from the archived evaluations. Divide `numerator` by `denominator`. For `rating_1_to_5` this gives a mean, otherwise a fraction. Within `pal01`, use either `all` or the individual codes, never both. For example, run this Python snippet from the repository root to reconstruct the exact and family totals.

```python
import csv
from pathlib import Path

with Path("docs/results.csv").open(encoding="utf-8", newline="") as source:
    rows = list(csv.DictReader(source))
for metric in ("exact", "family"):
    parts = [r for r in rows if r["study"] == "pal01"
             and r["metric"] == metric and len(r["condition"]) == 1]
    print(metric, sum(int(r["numerator"]) for r in parts),
          "/", sum(int(r["denominator"]) for r in parts))
```

The repository does not supply the complete original audio, blinded assignments, individual ballots, generation environment or experiment harness. The table supports arithmetic checks. It cannot recover the original judgments or reproduce the medians from raw timestamps.

Two parts can be explored without the recordings. The [research example](../research/README.md) computes activation differences on synthetic arrays. From `core/`, with its dependencies installed, `python -m cuenima_core --json` previews a steering plan and estimated switch time on CPU. To synthesize a new take, the [local Qwen example](../core/examples/qwen_local.py) expects a loaded model and an authorized voice prompt from the caller. The example alone does not implement the whole studio or the historical evaluation.

**A small independent replication using fictional voices**

1. Freeze two settings, twelve unfamiliar French lines and three fictional voices you can use. Record the engine revision, references, directions, seed, batch order and any failures. Keep tuning texts separate.
2. For a rate study, render one slow and one fast take per setting and role–line combination. This gives 144 takes, 72 pairs. Add six identical pairs. Match levels without altering rate. Shuffle pairs and A/B order with a recorded seed. Keep the key separate.
3. Have three French speakers assess each pair separately. Ask “Qui parle plus vite, A, B ou aucune différence nette ?” Collect naturalness for each take, unclear words and one short observation. Store one row per judgment with `pair_id,listener_id,choice,natural_a,natural_b,clear_a,clear_b,note`.
4. Lock the ballots before decoding. Report majority matches, reversals, ties and controls separately, then ratings and word failures by role. For dialogue, record all eligible inputs and abstentions before scoring proposals. Separate human and automated results. After tuning, repeat on new lines.
