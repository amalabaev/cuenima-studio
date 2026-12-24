# Changes

## 0.2.0-alpha.2 · public alpha

- Watch The Part and compare English lip timing in the [bilingual player](https://amalabaev.github.io/cuenima-studio/reel/). Open `demo/reel/index.html` for offline playback.

- Compare the original and three new short readings per eligible English or French line in Core mode. Choose a single take to save time.
- Check speech, voice similarity, timing, noisy edges and direction-specific prosody before recommending a take. Preserve manual selection and original words.
- Map English pronunciations with CMUdict and support a local, CPU-only English alignment pass on finished speech. A reason accompanies estimated timings.
- Add the `bilingue` setup profile, a two-line editor example and `tools/realign.py` for updating a separate copy of an older animation.
- Keep the bundled Core SDK at 0.2.0.dev4. These changes belong to Studio.

## 0.2.0-alpha · local preview

- Integrated the Core 0.2.0.dev4 SDK into the Studio production path. Existing French presets remain available.
- Choose a language per line, audition English irony, compare a neutral control and retake a tracked reaction with the original preserved.
- Five optional synthetic English voices from the public Core listening room, plus English and mixed-language example scripts.
- Estimated English word timing uses the completed audio, with separate French CTC alignment. Export both languages to the same Blender timeline.
- Verify cached takes on interrupted Core renders and include the chosen delivery in mixer reports.

## 0.1.0-alpha · unreleased

- Bilingual listening room with 16 takes, waveform seeking and a 42-second film.
- Windows launcher for offline editing, CPU rehearsal and selected GPU profiles.
- Session cast assembled locally so new voices stay out of the tracked catalogue.
- Standalone Core 0.1.0a0, including French cue planning, decoder hooks and a matched comparison example.
- Blender 1.2.0 extension sources with an editable dialogue, plus a small activation experiment and exploratory results.

Known gaps include variable expression, approximate CPU timings, French-only Studio controls and experimental tracking. The standalone Qwen integration has passed [two local comparisons](core/VALIDATION.md) with one synthetic voice. See [evidence](docs/RESULTS.md).

- Added licenses by component, credits for the example material and portable notices for Blender exports.
