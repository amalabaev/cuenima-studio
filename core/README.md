# Cuenima Core

[Français](README.fr.md) · `cuenima-core` · Version `0.2.0.dev4` · Python 3.11+

Direct emotional transitions in Qwen3-TTS. Choose two acting directions and the exact word where the delivery should change. French is the default. English support is experimental. Inspect the resulting curve on a CPU or apply it to one generation on an existing Qwen3-TTS 12Hz 1.7B Base model.

The package contains 26 directions, language-specific duration estimates and an optional causal word tracker. Planning, reading the vectors, running the demo and testing require only the Python standard library. Nothing downloads a model, starts a server or opens a microphone.

<!-- checkout -->
**[▶ Hear Core 0.2 in English](https://amalabaev.github.io/cuenima-core/)** · [44-second WAV](https://amalabaev.github.io/cuenima-core/cuenima-core-0.2-english.wav) · [French examples](https://amalabaev.github.io/cuenima-core/#word) · [Recordings and settings](https://github.com/amalabaev/cuenima-core/blob/main/demo/README.md)

“Bold haircut. **Wait**, you did it yourself?” Start with [Ben](https://amalabaev.github.io/cuenima-core/#haircut) and play A then B. Hear the same voice go from dry irony to embarrassment. Skip to [Maya](https://amalabaev.github.io/cuenima-core/#wifi) for two endings with an identical opening.

The six handpicked pairs feature five synthetic voices. The first three compare Qwen Base with Core, the next two compare a first directed take with automatic selection, and the last changes the intensity of the reaction. For offline playback, extract the [Core demo ZIP](https://github.com/amalabaev/cuenima-core/releases/download/v0.2.0.dev4/cuenima-core-0.2-demo.zip) and open `demo/index.html` inside it.

**New in the 0.2 preview** · [Audition an English line](#audition-several-deliveries) · [Retake the ending](#keep-the-opening-and-try-a-different-reaction) · [Listening results](VALIDATION.md) · [Derive controls](../research/README.md) · [Licensing](../LICENSING.md)
<!-- /checkout -->

## Try it offline

From this directory, use the following commands. On Windows, `py -3.11` can replace `python`.

```sh
python -B -S -X utf8 -m cuenima_core --pivot Cache
python -B -S -X utf8 -m cuenima_core --language en --pivot Hide
python -B -S -X utf8 -m unittest discover -s tests -v
```

The example is “Chut, elle arrive. Cache le gâteau !” The delivery starts in a hushed voice and moves towards fear around “Cache”. The estimator gives 1.806 s for the line and 0.937 s for the cue. At step 12 the two gains are approximately 0.2444 and 0.6634. The table also shows the length of the actual layer-14 offset vector. Add `--json` for all 184 pairs of gains.

Install into a Python environment containing pip from the directory with `pyproject.toml`.

```sh
python -m pip --disable-pip-version-check install --no-index --no-deps --no-build-isolation .
```

The package uses an in-tree PEP 517 backend with no build requirements. For a wheel, use `python -m pip --disable-pip-version-check wheel --no-index --no-deps --no-build-isolation .`. Installation requires neither the studio tree nor any model package.

## English dialogue · development preview

```python
from cuenima_core import Plan, ENGLISH_DIRECTIONS

line = Plan("Shh, she's coming. Hide the cake!", "secret", "fear",
            language="en", pivot="Hide", intensity=60)
print(line.qwen_language, line.duration_s, line.switch_s)
print(sorted(ENGLISH_DIRECTIONS))
```

Use `language="en"` and an English reference with its transcript. French remains the default. The CLI accepts `--language en` or `--language fr`. The Python API also accepts `English` and `French`. Other language values raise an error.

All 26 English aliases map to the same stable vector keys. The new English estimate considers syllables, contractions, reduced words, numbers and punctuation. A cue on “can” skips “can’t”. The cue identifies a target, with approximate timing. English now uses directions estimated on English speech prefixes and English VoiceDesign prompts. The neutral key adds nothing. The other 25 controls include dedicated contrasts for dry irony and embarrassment. The attention tracker still uses the original calibration.

`to_studio()` includes the `language` field for English. Use Core 0.2 or later for round trips. Older readers can ignore it and select French.

### Compare direction banks

`language="en"` selects English speech and English timing. It also selects the new English controls by default. To reproduce dev0, set `bank="fr"` on the same English plan. In a source checkout, run this inside your Qwen host with its own English voice prompt, model and seed reset function.

```python
import torch
from examples.compare import compare_banks

test = Plan("You're still recording, aren't you?", "dry_irony", "embarrassment",
            pivot="aren't", intensity=63, language="en")
old, new = compare_banks(api, prompt, test, reset_seed=torch.manual_seed,
                         seed=42, live=True)
```

Both takes use English with active direction. The separate `compare` helper uses an untreated first take. The offline CLI also accepts `--language en --bank fr` for the legacy controls. Selecting English controls for French text raises a validation error. See [validation](VALIDATION.md) for the actual comparisons and limits.

For a more exaggerated deadpan reading, try `Plan("Wow, you're a real genius.", "dry_irony", language="en", bank="en-dry", intensity=72)`. This experimental option replaces the irony vector only. It can introduce long pauses or a change in vocal identity. Compare with the default before keeping a take.

### Keep an ear on voice identity

If the character changes voice on the first word, try the experimental `en-wry` setting. It softens the first decoder step and filters out some variation associated with voice descriptions. Judge the timbre and the delivery separately. Some readings lose their bite or still drift. The default remains `en` for English lines.

```python
from cuenima_core import Plan

cue = Plan("Lovely. Another password reset.", "dry_irony",
           intensity=72, language="en", bank="en-wry")
```

From the source checkout, use `examples.compare.compare_irony(api, prompt, cue, reset_seed=torch.manual_seed, seed=26)` inside your Qwen host. The two results use the same text, prompt, intensity and seed, with `en` first and `en-wry` second. For an irony transition, pass `live=True`. To inspect a plan without generating audio, use `python -m cuenima_core --language en --bank en-wry --text "Lovely." --start dry_irony --end dry_irony`.

A source-only helper, `examples.compare.suggest_irony_bank(scores)`, can suggest a starting point for a single character. Supply at least three matched lines. Each row contains four cosine scores from your own speaker encoder, in order `(en_vs_portrait, en_vs_neutral, wry_vs_portrait, wry_vs_neutral)`. Use the same seed for each pair and its neutral take. This exploratory rule favors `en-wry` only when both the mean difference and a strict majority of paired differences are positive. It cannot judge acting or detect non-speech. Always audition the result, especially the first word and any extra sound before it.

### Shape English irony around one word

```python
from cuenima_core import Plan

cue = Plan("Sure, I love group chats. Oh, you started it.",
           "dry_irony", "embarrassment", language="en", bank="en-wry",
           accent="love", pivot="Oh", intensity=70)
```

The accent softens the initial steering, briefly increases it near the selected word and reduces it afterwards. The word must appear once within the opening irony segment. Its position comes from an English timing estimate. Only the separate pivot can use the live tracker. An accent can change breathing, pitch or duration and can miss the intended syllable. There is no pitch shift, time stretch or built-in speaker encoder. Omitting `accent` keeps the previous curve.

From the source checkout, `examples.compare.compare_prosody(api, prompt, cue, reset_seed=torch.manual_seed, seed=68, live=True)` generates two readings with the same bank. The first omits the accent. The second follows your cue. A CPU preview is available with `python -m cuenima_core --language en --bank en-wry --text "Lovely." --start dry_irony --end dry_irony --accent Lovely`.

For an optional edit after rendering, find an existing gap using `review_gaps(samples, sr, minimum_s=0.12)`. Listen first. If a pause spans 0.99–2.02 s, `retime_pause(samples, sr, at_s=1.5, duration_s=0.42)` from `cuenima_core` returns a new mono float list with that pause set to 420 ms. It looks for a low-energy splice, retains at least 40 ms at each edge and applies 10 ms fades inside the pause. The measurement is based on energy. Breaths or a noisy background can be misclassified. The input stays unchanged. Update later timestamps by the length difference divided by the sample rate, or realign the finished take.

## Plan a line

```python
from cuenima_core import PALETTE, Plan

cue = Plan("Chut, elle arrive. Cache le gâteau !",
           "secret", "peur", pivot="Cache", intensity=60)
print(cue.duration_s, cue.switch_s)
print(cue.gains[12])
delta = cue.vector(layer=14, step=12)
assert len(delta) == 2048
assert Plan.from_studio(cue.to_studio()) == cue
print(PALETTE["peur"])
```

- Use one direction for a sustained delivery, for example `Plan("On y va ?", "complice")`. `PALETTE` maps stable keys to French names. `conversation` is neutral.
- An intensity from 0 to 100 scales the learned contrast. The default is 68. Zero disables intervention. Gains can exceed 1 and are independent of the audio volume.
- The pivot must match one whole word or phrase exactly once after case, apostrophe and accent folding. Alternatively use `center=65` for a transition at 65% of the estimated duration. The default for two directions is 50%. Lines are limited to 165 characters.
- `Plan.from_studio(row)` reads `text` and `expression` from one dialogue line. Merge `cue.to_studio()` into the original row to keep unrelated fields. The component ignores casting, role and room data.
- The curve runs at 12.5 codec steps per second. A smooth transition begins before the estimated cue, then the effect decays. The bank has separate first-step and continuation vectors for zero-based talker blocks 8, 11, 14, 17 and 20. `vector` returns an independent float32 array.

## Use an existing Qwen model

The installed `generate` function makes a single generation call. Common sampling settings are in `cuenima_core/_render.py`. Supply your own local `Qwen3TTSModel` and a voice prompt you have permission to use. Run this inside the host's inference context. For live tracking, use the original non-streaming ICL prompt, with reference audio and its transcript. The example accepts one prompt item.

```python
from cuenima_core import generate

# api, samples, sample_rate and transcript come from the host application.
prompt = api.create_voice_clone_prompt(
    ref_audio=(samples, sample_rate), ref_text=transcript, x_vector_only_mode=False
)[0]
(waveforms, sr), trace = generate(api, prompt, cue, live=True)
print(trace.mode, trace.reason, trace.passage_s)
```

To integrate directly, wrap exactly one call in `with steer(api, cue) as trace:` after importing `steer` from `cuenima_core`. Pass `text=[cue.spoken_text]`, `language=[cue.qwen_language]`, `voice_clone_prompt=[prompt]` and `non_streaming_mode=True`. For tracking, pass `follow=prompt` and `rotary=apply_multimodal_rotary_pos_emb` to `steer` as in `cuenima_core/_render.py`. The tracker observes 16 heads in block 3. `trace.mode` is `tracking`, `timed` or `inactive`. Missing prerequisites before decoding select the timed curve and set `trace.reason`. A missing crossing leaves `trace.passage_s` at `None`. Malformed runtime state raises an error and removes the hooks.

## Audition several deliveries

Use a short English line that begins in dry irony. Give the opening a single accent word and optionally change to embarrassment on a later word. Reserve one local 1.7B Base instance and its random generator for the full operation. The per-talker guard covers overlapping Core operations on that instance. Your host still owns all other access to the model and to the process RNG. Use the `api` and single `prompt` item above. The optional audio path needs NumPy, PyTorch and the host model’s speaker encoder. Planning works without them.

```python
from cuenima_core import Plan, RetakeError, audition, retake
import torch

cue = Plan("Nice parking. Wait, is that your car?",
           "dry_irony", "embarrassment", language="en",
           bank="en-wry", accent="parking", pivot="Wait", intensity=70)
with torch.inference_mode():
    session = audition(api, prompt, cue, reset_seed=torch.manual_seed, seed=42)

print(session.report()["selected"], session.warnings)
if session.selected is not None:
    original = session.selected.take
    samples, sr = original.samples, original.sample_rate
    print(original.name, sr, session.selected.warnings)
```

One audition makes a neutral control and six directed recordings in sequence. This is an offline workflow. The first directed reading uses your original plan. The others vary the random seed, direction bank, accent or strength. Call `readings(cue, seed=42)` to inspect the full recipe before rendering. `takes=2` through `takes=6` select a prefix of the recipe, plus the control. The optional `takes="compact"` renders five recordings in total. It keeps the accented and standard delivery with both seeds, using a lighter standard delivery for the second seed. It skips both unaccented `en-wry` variants. A shorter list can change the winner. Keep the full set for a difficult line.

For a very short line such as “I can hardly wait”, include `session.control.samples` in the listening session. A neutral reading can sound more ironic in context. The control is outside the ranking. The short-line check in [local validation](VALIDATION.md) found little advantage for automatic selection.

The ranker uses a small preference model fitted on synthetic English readings, the prompt portrait, a same-line neutral control, short speaker windows and timing checks. The recording itself stays untouched. Compare `session.selected` with `session.alternate` and listen around any `check_at_s`. Either recommendation can be `None`. `session.ranked` keeps every directed take, including rejected ones. A positive score is meaningful only within this group. Check intelligibility and the transition yourself, especially with a new voice. The strongest ironic opening can have the least believable apology.

Use `on_take=callback` to save or inspect each recording after its hooks are removed. Keep the arrays unchanged. `session.report()` contains the seeds, scores and warnings without waveforms, text or speaker vectors. The report alone cannot recreate the voice. With stored `Take` objects from the same voice and line, call `rank_takes(api, prompt, control, takes)` under the same inference context to review them again without synthesis.

If you already run a second speaker encoder, the checkout helper `examples.compare.suggest_voice_alternative(session, scores)` can flag one more recording for review. Supply a mapping from each eligible take name to its pair of external cosines `(portrait, neutral)`. Use the same encoder for every pair. Do not substitute the internal scores. The included tolerances are exploratory, depend on the encoder and do not alter the main recommendation.

### Keep the opening and try a different reaction

After listening, use this only on a tracked line with a clear pause near the pivot. Keep the same model, prompt, decoding settings and original take.

```python
if session.selected is not None:
    with torch.inference_mode():
        try:
            alt = retake(api, prompt, original, reset_seed=torch.manual_seed, seed=213)
        except RetakeError as error:
            print(error)
        else:
            print(alt.preserved_s, alt.continuation_seed)
            alternative = alt.take.samples
```

To hear just the changed ending after a successful retry, compare `original.samples[cut:]` and `alt.take.samples[cut:]` with `cut = alt.preserved_samples + alt.fade_samples`. An unchanged opening can hide a voice change when a speaker encoder scores the whole line. Listen to both the ending and its transition in context.

For independent control of the second direction, use `retake(api, prompt, original, reset_seed=torch.manual_seed, reaction_intensity=90)` in the same inference context **instead of** the seeded call. Omit `seed` to let the original random stream continue. You can also supply both settings. Keep the first take for any further retries.

An English plan that moves from dry irony to embarrassment on a word can also set `reaction_intensity` directly. Values from 0 to 100 set the final dose. The dose stays unchanged through the first half of the transition. From there, it eases towards the target. A value of zero still leaves the natural performance and the early part of the transition. Higher values can change the rhythm, the words or the speaker. The CLI accepts `--reaction-intensity` and the plan’s JSON expression stores `dose_fin` only when requested.

The opt-in retake replays the full line. A supplied continuation seed changes the sampling stream during the pause. It checks the replayed lead-in and joins the new ending with a 30 ms fade in shared low-energy audio. The first `alt.preserved_samples` samples match the source exactly before any gain or export. Keep the original on `RetakeError`. An additional check rejects extreme changes in active speech duration after the join. It is an energy check and cannot certify the transcript. Listen for a change of speaker or missed words after the join. Store both seeds, the original plan and the unmodified audio for editing. Recheck animation timing after the join.

## Compare two takes

From the source tree, use the same prompt and reset your host generator before each call. This example uses an already loaded API, the prompt and cue above, and a PyTorch inference context.

```python
import torch
from examples.compare import compare

with torch.inference_mode():
    first, second = compare(api, prompt, cue, reset_seed=torch.manual_seed, seed=42)
(wav_a, sr_a), trace_a = first
(wav_b, sr_b), trace_b = second
print(trace_a.mode, trace_b.mode)
```

For an optional audio check, run `from cuenima_core import review_gaps` and inspect `review_gaps(wav_b[0], sr_b)`. Each pair marks the start and end of a quiet interval lasting at least 0.8 seconds followed by renewed sound. This review cue can include intentional pauses. It never trims audio.

Listen for a change in timbre or dropped words as well as the intended emotion. Sampling can diverge even with the same seed. This helper changes the host random state. Reserve the model for both calls.

The [local integration trials](VALIDATION.md) include both French and English comparisons. The automated suite remains independent of the runtime.

## Limits and provenance

Reserve the model exclusively for the context. Hooks affect every concurrent caller on that talker. Use batch size 1, a cached decoder, one token per step after the initial prompt, and at most 184 steps. The expected architecture has 28 decoder blocks and width 2048. Hook outputs must put the hidden state first in a tuple. The integration follows the studio's `qwen-tts` 0.1.1 interface. Other model variants, compiled graphs and alternate decoder layouts are unverified.

The tracker estimates passage through text. It cannot verify pronunciation. The scalar implementation exchanges data with the host per step and can slow accelerator inference. Expect small rounding differences from the studio. This component omits portrait-specific tuning, two-context generation, audio processing and final alignment. Its offline tests check the real palette, timing and interpolation, then exercise the hook protocol with simulated states. They do not validate a live Qwen generation or perceptual quality.

See the [component notice](cuenima_core/NOTICE.md) for model provenance, the Apache-2.0 timing code and the CC BY-SA 4.0 timing coefficients. Those notices cover their named components only.

## Licensing

[Software and direction bank](LICENSE) under Apache 2.0. The [French duration profile](LICENSES/CC-BY-SA-4.0.txt) is CC BY-SA 4.0. Keep the [credits](NOTICE). The separate listening media in the Git repository are CC BY 4.0.
