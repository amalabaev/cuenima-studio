# SPDX-License-Identifier: Apache-2.0
"""Generate a matched pair on a caller-owned local Qwen model.

The host supplies the model, prompt, RNG reset and inference context.
There are no hidden downloads or changes to model weights.
"""
from dataclasses import replace

from .qwen_local import generate
from cuenima_core import Plan


def compare(api, prompt, plan, *, reset_seed, seed=42, live=False):
    """Return the untreated and directed ((audio, sample_rate), trace) pairs.

    Reserve exclusive access to the model and the host RNG. Restoring any
    previous RNG state is the caller's responsibility.
    """
    if not isinstance(plan, Plan):
        raise TypeError("Expected a Plan.")
    if not any(a or b for a, b in plan.gains):
        raise ValueError("Choose an active direction for a comparison.")
    neutral = Plan(plan.text, "conversation", language=plan.language, bank=plan.bank)
    if neutral.spoken_text != plan.spoken_text:
        raise ValueError("The two spoken texts must match.")
    reset_seed(seed)
    before = generate(api, prompt, neutral)
    reset_seed(seed)
    after = generate(api, prompt, plan, live=live)
    return before, after


def compare_banks(api, prompt, plan, *, reset_seed, seed=42, live=False):
    """Previous French-derived vs selected English controls on the same English line.

    Both calls are directed. Use compare() for an untreated first call.
    Supply a caller-owned model, a private RNG and an authorized voice prompt.
    """
    if not isinstance(plan, Plan):
        raise TypeError("Expected a Plan.")
    if plan.language != "en" or not any(a or b for a, b in plan.gains):
        raise ValueError("Choose an active English plan.")
    english = plan.bank if plan.bank in ("en-dry", "en-wry") else "en"
    return _pair(api, prompt, plan, reset_seed, seed, live, ("fr", english))


def compare_irony(api, prompt, plan, *, reset_seed, seed=42, live=False):
    """Return standard English followed by the portrait-filtered irony variant."""
    if not isinstance(plan, Plan):
        raise TypeError("Expected a Plan.")
    if plan.language != "en" or not any(
        (plan.start == "ironique" and a) or (plan.end == "ironique" and b)
        for a, b in plan.gains
    ):
        raise ValueError("Choose a plan with active English irony.")
    return _pair(api, prompt, plan, reset_seed, seed, live, ("en", "en-wry"))


def _pair(api, prompt, plan, reset_seed, seed, live, banks):
    pair = []
    for bank in banks:
        cue = replace(plan, bank=bank)
        reset_seed(seed)
        pair.append(generate(api, prompt, cue, live=live))
    return tuple(pair)


def suggest_irony_bank(scores):
    """Suggest a starting bank for one voice, using at least three paired lines.

    Each item contains four speaker cosines in this order: standard vs portrait,
    standard vs neutral, wry vs portrait, wry vs neutral. Supply scores from
    the same external encoder. Equal weight per line and per anchor. This
    heuristic does not measure sarcasm. Audition new lines before keeping them.
    """
    from math import fsum

    differences = []
    for a_ref, a_neutral, b_ref, b_neutral in scores:
        if any(type(v) not in (int, float) or not -1 <= v <= 1
               for v in (a_ref, a_neutral, b_ref, b_neutral)):
            raise ValueError("Expected four cosine scores in [-1, 1].")
        differences.append(fsum([b_ref, b_neutral, -a_ref, -a_neutral]) / 2)
    if len(differences) < 3:
        raise ValueError("Supply at least three paired lines for one voice.")
    majority = 2 * sum(delta > 0 for delta in differences) > len(differences)
    return "en-wry" if majority and fsum(differences) > 0 else "en"


def compare_prosody(api, prompt, plan, *, reset_seed, seed=42, live=False):
    """Return a matched pair with the same bank, first without the accent, then with it."""
    if not isinstance(plan, Plan):
        raise TypeError("Expected a Plan.")
    if plan.accent is None or not plan.intensity:
        raise ValueError("Choose an active English irony plan with an accent.")
    reset_seed(seed)
    before = generate(api, prompt, replace(plan, accent=None), live=live)
    reset_seed(seed)
    after = generate(api, prompt, plan, live=live)
    return before, after


def suggest_voice_alternative(audition, scores, *, min_gain=.035, neutral_slack=.030,
                              portrait_slack=.018):
    """Flag a second take for listening when a separate voice model disagrees.

    Supply name -> (portrait cosine, neutral cosine) from one external
    speaker encoder for every eligible reading. Thresholds are exploratory
    and depend on that encoder. The audition and its selection stay intact.
    """
    from collections.abc import Mapping
    from numbers import Real
    from cuenima_core import Audition

    if not isinstance(audition, Audition) or not isinstance(scores, Mapping):
        raise TypeError("Pass an Audition and a mapping of cosine pairs.")

    def number(x, lower, upper):
        return isinstance(x, Real) and not isinstance(x, bool) and lower <= x <= upper

    if any(not number(v, 0, 2) for v in (min_gain, neutral_slack, portrait_slack)):
        raise ValueError("Choose finite nonnegative cosine tolerances of at most two.")

    eligible = [item for item in audition.ranked if item.eligible]
    if len(eligible) < 2:
        return None
    measured = {}
    for item in eligible:
        key = item.take.name
        pair = scores.get(key)
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2
                or not all(number(value, -1, 1) for value in pair)):
            raise ValueError("Supply two cosines between -1 and 1 per eligible take.")
        measured[key] = tuple(map(float, pair))

    first, neutral = measured[eligible[0].take.name]
    pool = [item for item in eligible if measured[item.take.name][1] >= neutral - neutral_slack]
    peak = max(measured[item.take.name][0] for item in pool)
    candidate = next(item for item in pool if measured[item.take.name][0] >= peak - portrait_slack)
    gain = measured[candidate.take.name][0] - first
    return candidate if gain > 0 and gain >= min_gain else None
