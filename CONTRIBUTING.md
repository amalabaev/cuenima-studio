# Contributing

Test on a fresh copy. Keep each change focused and document a minimal example and its limitations. Preserve the public English and French entry points. Keep private audio, original corpora, local prompts, generated drafts, model downloads and credentials outside the patch. Confirm that any new material can be distributed and document its provenance. Read [component terms](LICENSING.md) and [security guidance](SECURITY.md).

For a listening comparison, keep the same speaker, line and decoding settings, write down the seed and change one control at a time. Match loudness, randomize presentation order, include identical controls and keep ties. Record where listeners disagreed, which words were lost and whether listeners knew the intended direction. Distinguish human feedback from model judgments. Use a fictional example.

## Checks from the root

Use Python 3.11. The [CI workflow](.github/workflows/check.yml) pins NumPy, SciPy, SoundFile and their dependencies. Install those wheels in a clean virtual environment to exercise audio alignment, short replies and realignment. The first Core run omits site packages by design. The second exercises the full suite with NumPy.

```sh
python -B tools/check.py --require-numpy
python -B tools/start.py check
```

Python 3.11 is the test baseline. Install NumPy for the small research suite or omit `--require-numpy` to allow skipping it. The tests use simulated model calls and local files. Test the affected runtime separately. On a disposable copy with Pocket TTS installed, `python -B tools/check_preview.py --speak` exercises speech, mixing, export and both timelines on loopback.

The Studio allowlist is in `studio/SHA256SUMS.txt`. To include a new source, review its contents and add a line with 64 zeroes, two spaces and the relative POSIX path. Run `python -B tools/studio_manifest.py --write` only after checking all changes. It updates hashes and the Studio ignore rules. Review both diffs. Preserve byte-exact assets and vendor notices. Test with an exported Git tree before sharing.

The standalone Core is a snapshot. When changing its implementation, keep the two copies of `cuenima_core/`, examples and tests in sync. The Studio production code runs separately.

## Python distribution

From a reviewed checkout, run `python -IBS packaging/test_launcher.py`, then `python -IBS packaging/prepare.py` and `python -m build --outdir dist packaging`. The preparation step reads the Git index for the kit and uses the packaging README and demo links from disk. It omits the listening and video gallery. The generated kit contains editable sources and their licenses. The distribution includes those sources in both the wheel and the source archive. See [the publishing workflow](.github/workflows/publish-pypi.yml) for tests and pinned build tools.

## Rights in contributions

Contribute only material you are entitled to share under the [terms of the affected files](LICENSING.md). Include the origin, version and license of each third-party component. Do not contribute personal recordings, model prompts or credentials. Keep GPL importer changes with their source and change notices.
