# SPDX-License-Identifier: Apache-2.0
"""English forced alignment. Optional, local Wav2Vec2 on the CPU, 20 ms stride.

The peaks are evidence for graphemes, not measured boundaries between phones.
We keep that distinction when choosing the lip poses.
"""
from __future__ import annotations

import json
from pathlib import Path
import re


def _verified(folder):
    from distribution_base.preparer import manifest, status

    folder = Path(folder).resolve()
    entry = manifest("modeles.json")["ctc_en"]
    for item in entry["files"]:
        if item["path"] not in ("model.safetensors", "vocab.json", "config.json"):
            continue
        path = folder / item["path"]
        if path.resolve().parent != folder or status(path, item, True):
            raise ValueError("Incomplete English alignment pack.")
    return folder


class EnglishCTC:
    def __init__(self, folder):
        folder = _verified(folder)
        import torch
        from transformers import Wav2Vec2ForCTC

        torch.set_num_threads(min(2, torch.get_num_threads()))
        self.torch = torch
        self.net = Wav2Vec2ForCTC.from_pretrained(
            str(folder), local_files_only=True, use_safetensors=True, weights_only=True,
            low_cpu_mem_usage=True, attn_implementation="sdpa",
            apply_spec_augment=False, mask_time_prob=0.0, mask_feature_prob=0.0,
        ).cpu().eval().requires_grad_(False)
        vocab = json.loads((folder / "vocab.json").read_text("utf-8"))
        self.vocab = {key.lower(): code for key, code in vocab.items()}
        self.symbols = {code: key for key, code in self.vocab.items()}

    def listen(self, signal, text):
        import numpy as np
        from aligner import cer, recognized, viterbi

        # Match the French CTC time base. Padding protects initial and final stops.
        audio = np.pad(signal, (2560, 2560))
        audio = (audio - audio.mean()) / (audio.std() + 1e-7)
        with self.torch.inference_mode():
            logits = self.net(self.torch.from_numpy(audio[None])).logits[0].log_softmax(-1).numpy()
        if not np.isfinite(logits).all():
            raise ValueError("Invalid CTC output.")
        heard = recognized(logits, self.symbols)
        peaks, logp = viterbi(logits, text, self.vocab)
        peaks = [[c, round(t - .160, 4)] for c, t in peaks]
        return dict(heard=heard, cer=cer(text, heard), marks=peaks, logp=logp)


def optional():
    """Called once per alignment job. A broken pack must not block the mix."""
    from .moteurs import english_folder
    try:
        folder = english_folder()
        if not folder.exists():
            return None, "missing"
        return EnglishCTC(folder), ""
    except (ImportError, ValueError, RuntimeError, KeyError, OSError, TypeError) as exc:
        print("Calage anglais facultatif indisponible", type(exc).__name__, flush=True)
        return None, "unavailable"


def target(text):
    """Never force a number, abbreviation or a non-English glyph to disappear."""
    from cuenima_core._timing_en import _TOKEN
    from .english_numbers import expand
    text = expand(text)
    groups = [m.group().replace("’", "'").lower() for m in _TOKEN.finditer(text)]
    if not groups or any(not re.fullmatch(r"[a-z]+(?:'[a-z]+)*", w) for w in groups):
        return None
    if re.search(r"[@&+%=$£€#]", text):
        return None
    return " ".join(groups)


def _omission(target, heard):
    # Harmless differences in word division ("hair cut" / "haircut") and
    # apostrophes must not turn into false reports of missing speech.
    from difflib import SequenceMatcher
    wanted = target.replace("'", "").split()
    spoken = heard.replace("'", "").lower().split()
    if "".join(wanted) == "".join(spoken):
        return False
    for op, i, j, a, b in SequenceMatcher(None, wanted, spoken, autojunk=False).get_opcodes():
        if op == "delete":
            return True
        if op == "replace" and j - i > b - a and "".join(wanted[i:j]) != "".join(spoken[a:b]):
            return True
    return False


def _soft_contact(signal, pauses, peaks, threshold):
    """A stop plus a quiet fricative can fall under the broad speech gate."""
    import numpy as np

    kept = []
    for a, b in pauses:
        internal = (0 < b-a <= .240 and peaks[0][1] < a and peaks[-1][1] > b
                    and not any(c == "|" and a-.020 < t < b+.020 for c, t in peaks)
                    and any(c in "fvsz" and a <= t <= b for c, t in peaks))
        if internal:
            # Require actual sustained noise, not just a forced spelling.
            x = signal[round(a*16000):round(b*16000)]
            if len(x) >= 480:
                power = np.mean(x[:len(x)//80*80].reshape(-1, 80)**2, axis=1)
                floor = max(.0002, threshold*.22)
                if (np.mean(power > floor**2) >= .40
                        and np.mean(np.signbit(x[1:]) != np.signbit(x[:-1])) >= .10):
                    continue
        # An initial F after a breath sometimes starts below the gate. Retain
        # the long silence and reclaim only its continuous, audible fringe.
        if b-a >= .28:
            for i, (c, t) in enumerate(peaks):
                if c != "f" or (i and peaks[i-1][0] != "|") or not b-.025 < t < b+.085:
                    continue
                from .core_timing import _soft_edges
                edge = _soft_edges(signal, "f", b, b, threshold)[0]
                if b-edge >= .045 and (not i or peaks[i-1][1] <= edge):
                    b = edge
                    peaks[i][1] = round((edge+t)*.5, 4)
                break
        kept.append([a, b])
    return kept


def _nasal_contact(signal, start, pauses, peaks, threshold):
    """Recover a sustained initial M when CTC emits it at the end of the vowel.

    Use only a short, strongly low-frequency run before a late M peak. There
    must be a measured signal. Never cross a pause or move another word.
    """
    import numpy as np

    for i, (letter, t) in enumerate(peaks[:-1]):
        if letter != "m" or (i and peaks[i-1][0] != "|") or peaks[i+1][0] not in "aeiouy":
            continue
        compressed = peaks[i+1][1]-t < .055
        if i and not compressed:
            continue
        left = peaks[i-2][1] if i else start
        left = max([left] + [b for a, b in pauses if b <= t])
        if not .235 <= t-left <= .600 or any(left < b and a < t for a, b in pauses):
            continue
        block = signal[round(left*16000):round(t*16000)]
        if len(block) < 480:
            continue
        frames = np.lib.stride_tricks.sliding_window_view(block, 480)[::160]
        spectrum = abs(np.fft.rfft(frames*np.hanning(480), n=1024))**2
        voiced = np.mean(frames**2, axis=1) > max(.001, .8*threshold)**2
        low = np.sum(spectrum[:, 1:31], axis=1) > .90*np.sum(spectrum, axis=1)
        edges = np.diff(np.pad((voiced & low).astype(int), (1, 1)))
        for a, b in zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)):
            if b-a < 3 or a > 10:
                continue
            length = min(b-a, 14) if compressed else b-a
            center = left + .015 + (a + length*.5) * .010
            peaks[i][1] = round(float(center), 4)
            if i:
                peaks[i-1][1] = min(peaks[i-1][1], round(float((left+center)/2), 4))
            if compressed and i+2 == len(peaks):
                peaks[i+1][1] = round(float((center+peaks[i+1][1])/2), 4)
            break


def align(signal, estimate, model, reason="missing"):
    """Keep recognition evidence even if its correspondence is too weak to use."""
    fallback = dict(estimate)
    if model is None:
        return dict(fallback, alignment_reason=reason)
    text = target(estimate["text"])
    if text is None:
        return dict(fallback, alignment_reason="unsupported")
    try:
        evidence = model.listen(signal, text)
    except (ValueError, RuntimeError, OSError, FloatingPointError) as exc:
        print("Calage anglais estimé", type(exc).__name__, flush=True)
        return dict(fallback, alignment_reason="inference")
    fallback.update(heard=evidence["heard"], cer=evidence["cer"], logp=evidence["logp"])
    start, end = estimate["start"], estimate["end"]
    peaks = evidence["marks"]
    if (not evidence["heard"] or evidence["cer"] > .32 or not peaks or
            "".join(c for c, _ in peaks) != text.replace(" ", "|") or
            peaks[0][1] < start - .130 or peaks[-1][1] > end + .130):
        return dict(fallback, alignment_reason="weak")
    if _omission(text, evidence["heard"]):
        return dict(fallback, alignment_reason="omission")
    pauses = estimate["pauses"]
    if signal is not None and estimate.get("threshold") and evidence["cer"] <= .10:
        # The legacy realigner keeps the locked gaps of delivered scenes.
        # Only a new synthesis provides the original voice-gate threshold.
        peaks = [list(point) for point in peaks]
        pauses = _soft_contact(signal, pauses, peaks, estimate["threshold"])
        _nasal_contact(signal, start, pauses, peaks, estimate["threshold"])
    if any(a + .045 < t < b - .045 for char, t in peaks if char != "|"
           for a, b in pauses):
        return dict(fallback, alignment_reason="silence")
    peaks = [[c, min(end, max(start, t))] for c, t in peaks]
    # Keep every token, even short articles, without stretching a word across
    # an inhalation or a pause. The phonetic pass uses the peaks themselves.
    groups = [[]]
    for char, t in peaks:
        if char == "|":
            groups.append([])
        else:
            groups[-1].append(t)
    spans = []
    for i, (word, points) in enumerate(zip(text.split(), groups, strict=True)):
        lo = max(start, points[0] - .105)
        hi = min(end, points[-1] + .105)
        if i:
            lo = max(lo, .5 * (groups[i-1][-1] + points[0]))
        if i+1 < len(groups):
            hi = min(hi, .5 * (points[-1] + groups[i+1][0]))
        for a, b in pauses:
            if b <= points[0] + .045:
                lo = max(lo, b)
            elif a >= points[-1] - .045:
                hi = min(hi, a)
            else:
                # Neither edge explains this gap. Even if no single peak fell
                # inside it, the word or vowel could bridge a real pause.
                return dict(fallback, alignment_reason="silence")
        if hi - lo < .008:
            return dict(fallback, alignment_reason="weak")
        spans.append([word, round(lo, 4), round(hi, 4)])
    return dict(fallback, marks=peaks, words=spans, pauses=pauses, alignment="en-ctc", estimated=False)
