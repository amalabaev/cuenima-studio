# SPDX-License-Identifier: Apache-2.0
"""Calage anglais du WAV. Estimation explicite sans modèle ou sans correspondance fiable."""
from __future__ import annotations

from itertools import accumulate
import math


def _pivot(text, tokens, trace):
    """Indice du mot suivi et horloge du décodeur, si tous deux sont connus."""
    if not trace or trace.get('mode') != 'tracking':
        return None, None
    cue, time = trace.get('pivot'), trace.get('passage_s')
    if not isinstance(cue, str) or not isinstance(time, (float, int)) or not math.isfinite(time):
        return None, None
    from cuenima_core._plan import _pivot_offset
    try:
        offset = _pivot_offset(text, cue, 'en')
    except ValueError:
        return None, None
    return next((i for i, token in enumerate(tokens) if token.end() > offset), None), time


def _words(text, start, end, pauses, trace):
    from cuenima_core._timing_en import _PAUSE_SCALE, _TOKEN, _pause, _speech

    tokens = list(_TOKEN.finditer(text))
    if not tokens:
        return []
    weights = list(accumulate((_speech(t.group()) for t in tokens), initial=0.0))
    pivot, passage = _pivot(text, tokens, trace)
    # Horloge comprimée en secondes. Une pause a deux bords sur le WAV et
    # une seule abscisse sur cette horloge. Ne jamais couper au milieu.
    gaps = []
    skipped = 0.0
    for a, b in pauses:
        gaps.append((a - start - skipped, a, b))
        skipped += b - a
    duration = end - start - skipped
    if duration <= 0:
        return []

    # Ancrer les coupures dans l'ordre du texte. Préférer une ponctuation
    # proche et utiliser le suivi comme indice seulement au voisinage d'un
    # vrai silence. Des bruits de bord ne doivent pas recevoir un mot entier.
    anchors = [(0, 0.0)]
    for at, a, b in gaps:
        last, left = anchors[-1]
        choices = []
        for i in range(last + 1, len(tokens)):
            if at - left < .055 * (i - last) or duration - at < .055 * (len(tokens) - i):
                continue
            expected = left + (duration - left) * (weights[i] - weights[last]) / (weights[-1] - weights[last])
            error = abs(at - expected)
            if error > max(.36, .10 * duration):
                continue
            punctuation = text[tokens[i - 1].end():tokens[i].start()]
            bonus = _PAUSE_SCALE * _pause(punctuation)
            if i == pivot and a - .12 <= passage <= b + .12:
                bonus += .18
            choices.append((error - bonus, i))
        if choices:
            anchors.append((min(choices)[1], at))
    anchors.append((len(tokens), duration))

    def clock(at, opening):
        # À une coupure, finir le mot précédent avant le silence et faire
        # commencer le suivant après le silence.
        result = start + at
        for x, a, b in gaps:
            if abs(at - x) < 1e-8:
                return b if opening else a
            if x > at:
                break
            result += b - a
        return round(result, 4)

    words = []
    for (i, left), (j, right) in zip(anchors, anchors[1:]):
        scale = (right - left) / (weights[j] - weights[i])
        for k in range(i, j):
            a = clock(left + scale * (weights[k] - weights[i]), True)
            b = clock(left + scale * (weights[k + 1] - weights[i]), False)
            if b > a:
                words.append([tokens[k].group().lower().replace('’', "'"), a, b])
    return words


def _soft_edges(signal, text, start, end, threshold):
    """Do not trim a sustained quiet consonant just below the voice gate."""
    import numpy as np
    import re
    letters = re.sub("[^a-z]", "", text.lower())
    clean = np.pad(signal, (0, -len(signal) % 80))
    levels = np.sqrt(np.mean(clean.reshape(-1, 80)**2, axis=1))

    def extension(index, step):
        # At most 155 ms, with continuous energy above the noise floor.
        region = index + step * np.arange(1, 53)
        region = region[(region >= 0) & (region < len(levels))]
        if len(region) < 5:
            return 0.
        rms = levels[region]
        noise = float(np.median(rms[36:])) if len(rms) > 38 else 0.
        audible = rms >= max(.00014, .21 * threshold, 3.5 * noise)
        n = 0
        bridged = False
        for i in range(min(len(audible), 31)):
            if audible[i]:
                n = i+1
            elif i == 0 or not audible[i-1]:
                # Between voicing and frication, two adjacent 5 ms frames
                # can dip under the gate. Only join a still audible valley
                # to sustained energy at the end of a word. Never bridge
                # actual silence, bridge twice or reclaim an isolated click.
                if (step == 1 and i >= 3 and n == i-1 and not bridged
                        and i+8 < min(len(audible), 31)
                        and rms[i-1:i+1].min() >= max(.00014, threshold*.10, 3.5*noise)
                        and audible[i+1:i+9].all()):
                    bridged = True
                    continue
                break
        return n * .005 if n >= 5 else 0.

    if letters.startswith(("f", "ph", "s", "v", "th", "ch", "wh", "h")):
        start = max(0., start - extension(round(start*200), -1))
    if letters.endswith(("f", "ph", "s", "z", "sh", "th", "ch", "ve")):
        end = min(len(signal)/16000, end + extension(round(end*200)-1, 1))
    return round(start, 4), round(end, 4)


def evaluate(path, text, trace=None, english=(None, "missing")):
    """Même horloge et même schéma que le CTC français."""
    from .english_ctc import align
    from .english_numbers import expand
    import numpy as np
    from aligner import audio, bounds

    signal = audio(path, 16000)
    seconds = len(signal) / 16000
    if not .075 <= seconds <= 30 or not np.isfinite(signal).all():
        raise ValueError('Durée ou signal de la prise incorrect.')
    start, end, pauses, threshold = bounds(signal, 16000)
    if not np.any(np.abs(signal) > threshold):
        raise ValueError('Prise muette.')
    spoken = expand(text)
    start, end = _soft_edges(signal, spoken, start, end, threshold)
    estimate = dict(text=text, d=round(seconds, 4), start=start, end=end,
                pauses=pauses, threshold=threshold,
                words=_words(spoken, start, end, pauses, trace), marks=[],
                cer=None, heard='', logp=None, alignment='en-estimate', estimated=True)
    return align(signal, estimate, *english)
