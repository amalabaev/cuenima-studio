# SPDX-License-Identifier: Apache-2.0
"""Rank alternate short responses locally after checking each real recording.

All comparisons are within one role, text and seed group. These are heuristics
for proposing an audition order, never an emotion probability or a voice ID.
"""
from __future__ import annotations

import math
from statistics import median


def _pitch(x, sr, minimum):
    """Voiced windows every 10 ms. Return semitones relative to 100 Hz."""
    import numpy as np

    frame = int(.050 * sr)
    hop = int(.010 * sr)
    if len(x) < frame or not hop:
        return np.empty(0)
    windows = np.lib.stride_tricks.sliding_window_view(x, frame)[::hop]
    windows = windows[np.mean(windows**2, axis=1) > minimum**2].astype(np.float64)
    if not len(windows):
        return np.empty(0)
    windows -= windows.mean(axis=1, keepdims=True)
    n = 1 << (2*frame-1).bit_length()
    spectrum = np.fft.rfft(windows, n=n, axis=1)
    ac = np.fft.irfft(np.abs(spectrum)**2, n=n, axis=1)
    power = np.column_stack((np.zeros(len(windows)), (windows**2).cumsum(axis=1)))
    lag = np.arange(round(sr/510), round(sr/68))
    energy = power[:, -1:] - power[:, lag] + power[:, frame-lag]
    corr = 2 * ac[:, lag] / np.maximum(energy, 1e-15)
    mid = corr[:, 1:-1]
    peaks = np.where((mid >= .68) & (mid >= corr[:, :-2]) & (mid > corr[:, 2:]), mid, -1.)
    best = peaks.max(1)
    # Prefer the earliest well-supported peak to a multiple of the period.
    ix = (peaks >= best[:, None] - .075).argmax(1)
    f0 = 12 * np.log2((sr / 100) / lag[1:-1][ix[best > 0]])
    if len(f0) >= 5:
        f0 = np.median(np.lib.stride_tricks.sliding_window_view(f0, 3), axis=1)
    return f0


def _tonal_leader(samples, sr):
    """Tell a pitched squeak before the first word from a broadband breath."""
    import numpy as np

    window, step = int(.04*sr), int(.01*sr)
    if len(samples) < window + 4*step:
        return False
    chunks = np.lib.stride_tricks.sliding_window_view(samples, window)[::step]
    spectrum = abs(np.fft.rfft(chunks*np.hanning(window), n=1536))**2
    peak = spectrum.argmax(axis=1)
    narrow = spectrum.max(axis=1) > .12*spectrum.sum(axis=1)
    high = peak*(sr/1536) >= 500.
    return bool(np.count_nonzero(narrow & high) >= max(5, len(peak)*.40))


def _events(rms, threshold):
    import numpy as np

    diff = np.diff(np.pad((rms > threshold).astype(int), (1, 1)))
    parts = []
    for a, b in zip(np.flatnonzero(diff == 1), np.flatnonzero(diff == -1)):
        if parts and a - parts[-1][1] < 6:
            parts[-1][1] = int(b)
        else:
            parts.append([int(a), int(b)])
    return parts


def measure(samples, sr, quality, portrait):
    """Features of one mono line. No samples or biometric vectors in metadata."""
    import numpy as np

    x = np.asarray(samples, dtype=np.float32)
    if (sr != 24000 or x.ndim != 1 or len(x) < 2400 or len(x) > 12*sr
            or not np.isfinite(x).all()):
        raise ValueError("Prise courte invalide.")
    hop = sr // 200
    rms = np.sqrt(np.mean(x[:len(x)//hop*hop].reshape(-1, hop)**2, axis=1))
    peak = float(np.max(np.abs(x)))
    ref = max(.0002, float(np.quantile(rms, .98)))
    parts = _events(rms, .033 * ref)
    start, end = quality["start"], quality["end"]
    marks = quality.get("marks") or []
    first = marks[0][1] if marks else None
    last = marks[-1][1] if marks else None
    fault = []
    if quality.get("alignment_reason") in {"omission", "silence"}:
        fault.append(quality["alignment_reason"])
    if not parts or peak < .002 or np.count_nonzero(abs(x) > .99995) > 3:
        fault.append("signal")
    if portrait is None or not math.isfinite(portrait):
        fault.append("portrait")
        portrait = None
    breath = 0.
    if len(parts) > 1:
        a, b = parts[0]
        y = x[a*hop:b*hop]
        level = float(np.max(abs(y))) / max(.0001, peak)
        noisy = float(np.mean(np.signbit(y[1:]) != np.signbit(y[:-1]))) > .115
        # Brief high-frequency burst detached from the actual utterance.
        # Preserve a continuous fricative or an extended soft intake of breath.
        gap = (parts[1][0] - b) * .005
        before = first is None or first > .005*b + .035
        click = (b-a <= 5 and gap >= .095 and level > .022)
        burst = (b-a <= 24 and noisy and level > .12 and gap >= .03)
        tone = before and gap >= .080 and level > .02 and _tonal_leader(y[:sr], sr)
        if before and (click or burst or tone):
            fault.append("onset")
        elif before and 8 <= (b-a) <= 95 and noisy and level <= .35 and gap >= .04:
            breath = round((b-a) * .005, 3)
            start = parts[1][0] * .005
    if len(parts) > 1:
        # A distant speck at the end of a rendered file can survive the
        # mixer fade. Ignore ordinary final releases close to the last phone.
        if any(b-a <= 6 and a-parts[j-1][1] >= 16 and
               (last is None or a*.005 > last+.12) and
               np.max(abs(x[a*hop:b*hop])) > .035 * peak
               for j, (a, b) in enumerate(parts) if j):
            fault.append("click")
        if first is not None:
            lead = [(a,b) for a,b in parts if b-a >= 7 and b*.005 < first-.08]
            if len(lead) > 1 and first - quality["start"] > .45:
                fault.append("lead")
            elif lead and parts[1][0]*.005 - lead[0][1]*.005 > .58:
                fault.append("lead")
    if last is not None and end-last > .54:
        fault.append("tail")
    if first is not None and first-start > .42 and "lead" not in fault:
        fault.append("lead")
    if quality.get("text") and quality.get("heard"):
        from .short_lines import WORD
        wanted = WORD.findall(quality["text"].lower().replace("’", "'"))
        heard = WORD.findall(quality["heard"].lower().replace("’", "'"))
        if len(heard) > len(wanted) and any(
                a == b and heard.count(a) > wanted.count(a) for a, b in zip(heard, heard[1:])):
            fault.append("repetition")
    if any(b-a > .38 and (first is None or a > first) for a, b in quality.get("pauses", ())):
        fault.append("gap")
    lo = max(0, round(start*sr))
    hi = min(len(x), round(end*sr))
    active = float(np.count_nonzero(rms > ref*.075)/200)
    f0 = _pitch(x[max(0, lo-480):hi+480], sr, .105 * ref)
    # A sustained leap can be a genuine inflection or an octave error.
    # Never overturn a clean surprised original on that measurement alone.
    ambiguous_rise = False
    if len(f0) >= 5:
        deviation = f0 - np.median(f0)
        ambiguous_rise = len(f0) >= 16 and bool(np.count_nonzero(deviation[-8:] >= 10.) >= 6)
        f0 = f0[np.abs(deviation) < 10.]
    register, span, slope, rise = None, 0., 0., 0.
    if len(f0) >= 5:
        register = round(float(np.median(f0)), 3)
        span = round(float(np.quantile(f0, .90) - np.quantile(f0, .10)), 3)
        n = max(2, len(f0)//4)
        slope = round(float(np.median(f0[-n:]) - np.median(f0[:n])), 3)
        if len(f0) >= 10:
            # A surprised question may dip and rise on the last syllable.
            # Compare the last three voiced observations with the preceding
            # local low. One pitch spike cannot lift that final median.
            rise = round(float(np.median(f0[-3:]) - np.quantile(f0[-18:-3], .20)), 3)
    if active < .085 or end-start < .10 or end-start > 4.:
        fault.append("duration")
    return dict(portrait=portrait, register=register, span=span, slope=slope, rise=rise,
                ambiguous_rise=ambiguous_rise, breath=breath,
                duration=round(end-start, 4), active=round(active, 4),
                cer=quality.get("cer"), faults=fault)


def _near(value, target, radius):
    return max(0., 1. - abs(value - target) / radius)


def _style(direction, item, register, ratio):
    """Prefer a contour appropriate to the line, not a universal pitch increase."""
    pitch = item["register"]
    if pitch is None:
        return .08
    lift = pitch - register
    change, span = item["slope"], item["span"]
    breath = float(bool(item["breath"]))
    if direction in {"ironique", "complice"}:
        # Unhurried, descending, still some life on the stressed syllable.
        return (.30*_near(change, -3.4, 6) + .22*_near(span, 4.8, 6)
                + .27*_near(ratio, 1.30, .55) + .21*_near(lift, -1.4, 5))
    if direction in {"froid", "glace", "contenu", "impatient"}:
        return (.29*_near(change, -4.5, 8) + .23*_near(span, 5, 8)
                + .19*_near(ratio, .93, .4) + .29*_near(lift, -2, 6))
    if direction in {"surprise", "doute", "peur", "panique"}:
        level = .68 if direction == "doute" else 1.
        # Reward a final turn, not high absolute F0. Saturate above a major
        # sixth and keep the existing register, clipping and timbre guards.
        turn = min(1., max(0., (item.get("rise", 0.) - 2.) / 7.))
        return ((.18 * turn if direction == "surprise" else 0.)
                + .35*_near(change, 9.*level, 11.) + .32*_near(span, 10.*level, 10.)
                + .20*_near(lift, 2.3*level, 7.) + .13*_near(ratio, 1.06, .45))
    if direction in {"enthousiasme", "sourire", "appel", "bouscule", "agacement"}:
        rising = 0 if direction == "agacement" else 4
        return (.36*_near(span, 9.2, 10) + .28*_near(lift, 3, 7)
                + .18*_near(ratio, 1.09, .5) + .18*_near(change, rising, 12))
    # An apology, relief or an intimate line can settle gradually after a breath.
    release = direction in {"excuse", "soulagement"}
    return (.22*_near(change, -4.2, 8) + .17*_near(span, 5.5, 8)
            + .17*_near(lift, -1.8, 6) + .17*_near(ratio, 1.13, .48)
            + (.34 if release else .16)*breath)


def recommend(direction, candidates):
    """The original is index 0. Reject unsafe comparisons before ranking."""
    if not candidates:
        raise ValueError("Audition vide.")
    scores = [None] * len(candidates)
    reasons = [list(a["faults"]) for a in candidates]
    checked = any(a["cer"] is not None for a in candidates)
    for i, a in enumerate(candidates):
        if a["portrait"] is None and "portrait" not in reasons[i]:
            reasons[i].append("portrait")
        if a["cer"] is None and checked:
            reasons[i].append("unchecked")
        elif a["cer"] is not None and a["cer"] > .28:
            reasons[i].append("text")
    # Do not calibrate the relative threshold against rejected recordings.
    speakers = [a["portrait"] for a, issues in zip(candidates, reasons)
                if not issues and a["portrait"] >= .90]
    threshold = max(.90, median(speakers)-.025) if speakers else .90
    for i, a in enumerate(candidates):
        if a["portrait"] is not None and a["portrait"] < threshold:
            reasons[i].append("timbre")
    viable = [a for a, issues in zip(candidates, reasons) if not issues]
    if not viable:
        return 0, scores, reasons
    register = [a["register"] for a in viable if a["register"] is not None]
    register = median(register) if register else 0.
    duration = median(a["duration"] for a in viable)
    active = median(a["active"] for a in viable)
    identity = median(speakers)
    for i, a in enumerate(candidates):
        if reasons[i]:
            continue
        ratio = a["duration"] / max(.10, duration)
        voiced = a["active"] / max(.085, active)
        if not (.54 < ratio < 1.85 and .50 < voiced < 1.80):
            reasons[i].append("pace")
            continue
        if (a["register"] is not None and abs(a["register"] - register) > 10.5
                and len(viable) >= 3):
            reasons[i].append("register")
            continue
        score = _style(direction, a, register, ratio)
        score -= 5 * max(0., identity - a["portrait"] - .003)
        score -= .65 * (a["cer"] or 0.)
        if a["span"] > 13.:
            score -= .045 * (a["span"] - 13.)
        scores[i] = round(score, 4)
    valid = [i for i, score in enumerate(scores) if score is not None]
    picked = max(valid, key=scores.__getitem__) if valid else 0
    if picked and scores[0] is not None:
        direct, other = candidates[0], candidates[picked]
        # Two quiet, nearly flat readings are hard to distinguish by pitch.
        # Preserve a deliberate first take unless a difference is well supported.
        cautious = (max(direct["span"], other["span"]) < 4.
                    and not direct["breath"] and not other["breath"]
                    and abs(direct["duration"] - other["duration"]) < .12)
        if ((direction == "surprise" and direct.get("ambiguous_rise"))
                or scores[picked] - scores[0] < (.10 if cautious else .065)):
            picked = 0
    return picked, scores, reasons


_WARN = {
    "unchecked": "Transcription indisponible pour cette prise.",
    "signal": "Son trop faible ou saturé.", "portrait": "Timbre non vérifiable.",
    "click": "Bruit isolé possible en fin de prise.", "repetition": "Répétition possible.",
    "onset": "Bruit isolé possible avant la réplique.",
    "tail": "Son prolongé après les mots.", "lead": "Attaque éloignée des mots.",
    "gap": "Coupure possible en cours de réplique.", "duration": "Durée inhabituelle.",
    "timbre": "Timbre éloigné des autres lectures.", "text": "Vérifier les mots prononcés.",
    "pace": "Durée éloignée des autres prises.", "register": "Registre vocal inhabituel.",
    "omission": "Un mot est peut-être absent.", "silence": "Des sons tombent dans une pause.",
}


def apply_reviews(direction, choices, measurements):
    """Attach a recommendation to the editable choices, never to shared WAVs."""
    if not choices or len(choices) != len(measurements) or choices[0]["core"]["reading"] != "direct":
        raise ValueError("Groupe de prises courtes incomplet.")
    index, scores, problems = recommend(direction, measurements)
    for i, option in enumerate(choices):
        flags = problems[i]
        selected = i == index
        warning = " ".join(dict.fromkeys(_WARN[key] for key in flags))
        if selected and scores[i] is None:
            warning = "Écoute nécessaire. Original conservé. " + warning
        meta = option["core"]
        meta.update(selected=selected, warning=warning,
                    review=dict(score=scores[i], flags=flags))
        option["cout"] = 0 if selected else 1
        if warning and warning not in option["revoir"]:
            option["revoir"].append(warning)
