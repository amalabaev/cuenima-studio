# SPDX-License-Identifier: Apache-2.0
"""Optional causal pivot tracking, adapted from expression/suivi.py.

A small local regression uses the fourth talker block. It estimates passage
through the text and cannot establish whether the word was pronounced.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import re

from ._plan import FRAME_RATE, _DIRECTIONS, _pivot_offset, _reaction

# One shared punctuation model, unchanged from the 178 development events.
_PAUSE=(
    -4.0958451, 0.8824915, 0.5127591, -0.0404353, 0.0670433, 0.1513049, 0.0874623, -0.0711492,
    -0.0499206, -0.1084161, 0.0895278, 0.0830846, -0.0529577, -0.3478048, -0.0189679, 0.0443662,
    -0.0458005, 0.8623638, 0.3492708, 0.0876625, -0.1943458, 0.0351608, -0.1325596, 0.2649558,
    -0.2880883, 0.166744, -0.1933827, -0.0782006, 0.0348352, 0.3730759, 0.0032612, -0.0886139,
    -0.0289327, 1.8379117, 2.8993882, -0.2992184, -0.3990998, -0.6355436, -0.0891786, -0.8501688,
    -0.1328478, -0.4551124, 0.9225233, -0.2527781, 0.3602911, 1.1414043, 0.9635983, -2.9317392,
    0.7484318, -0.205973, 0.0231603, -0.0532635, 0.0546642, -0.0946214, 0.0244146, -0.0189849,
    0.0300864, -0.0504659, 0.0385092, 0.017995, -0.020603, -0.0927904, 0.6817533, -0.0975057,
    -0.0480722, -1.1339001, -1.6046667, 0.8871633, 0.0702442, 0.3502662, 0.0895114, 0.5104763,
    -0.0024183, -0.0659672, -0.5834996, 0.0565035, -0.0240424, 0.4391759, 0.6056649, -2.413312,
    0.7850987,
)


@dataclass(slots=True)
class Trace:
    """Summary of one invocation of steer(). Times are in decoder seconds."""
    mode: str = "timed"
    reason: str | None = None
    pivot_token: int | None = None
    passage_s: float | None = None
    steps: int = 0


def _locate(tokenizer, text, pivot, language="fr"):
    phrase = pivot.replace("’", "'").replace("…", "...").replace("«", "").replace("»", "")
    offset = _pivot_offset(text, phrase, language)
    if offset == 0:
        return None
    offsets = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True)["offset_mapping"]
    token = next((i for i, (_, stop) in enumerate(offsets) if stop > offset), None)
    if token is None or not 0 < token < len(offsets) <= 190:
        return None
    pause = bool(re.search(r"[,;:!?…\.]\s*$", text[:offset]))
    return len(offsets), token, pause


def _clip(value, bound):
    return min(bound, max(-bound, value))


class _Progress:
    """Scalar equivalent of the studio's 16-head causal transition."""
    def __init__(self, plan, pause, trace):
        self.plan = plan
        self.pause = pause
        self.trace = trace
        self.previous = None
        self.fraction = 0.0
        self.age = 0

    def update(self, step, levels, peaks):
        if len(levels) != 16 or len(peaks) != 16 or not all(map(math.isfinite, (*levels, *peaks))):
            raise RuntimeError("Expected 16 finite attention observations.")
        previous, old_peaks = self.previous or (levels, peaks)
        self.previous = levels, peaks
        position = levels[0]
        if self.pause:
            features = ([_clip(x, 3) for x in levels] + [_clip(3 * x, 1) for x in levels]
                        + list(peaks) + [_clip(x - y, 2) for x, y in zip(levels, previous)]
                        + [x - y for x, y in zip(peaks, old_peaks)])
            score = _PAUSE[0] + sum(x * a for x, a in zip(features, _PAUSE[1:], strict=True))
            u = 1 / (1 + math.exp(_clip(-(score + 0.1) * 1.15, 700)))
            if position < -1.35:
                u = 0.0
            elif position > 0.85:
                u = 1.0
        else:
            u = min(1.0, max(0.0, (position + 0.82) / 1.92 + 0.5))
            u = u * u * (3 - 2 * u)
        last = self.fraction
        floor = min(1.0, last + 0.265) if last >= 0.5 else last
        u = max(floor, min(u, last + 0.47))
        if (step + 1) / FRAME_RATE < max(0.16, self.plan.switch_s * 0.22):
            u = 0.0
        self.fraction = u
        if u >= 0.5:
            self.age += 1
            if self.trace.passage_s is None:
                self.trace.passage_s = round(step / FRAME_RATE, 3)
        fade = math.exp(-0.11 * max(0, step - 157))
        strength = self.plan.intensity / 100 * fade
        response = _reaction(self.plan.intensity, self.plan.reaction_intensity, u) / 100 * fade
        initial = strength * _DIRECTIONS[self.plan.start][1] * (1 - u) * 0.982 ** max(0, step - 1)
        if self.plan._accent:
            if not 0 <= step < len(self.plan._accent):
                raise RuntimeError("Accent frame limit exceeded.")
            initial *= self.plan._accent[step]
        return (initial,
                response * _DIRECTIONS[self.plan.end][1] * u * 0.983 ** max(0, self.age - 2))


class _Observer:
    """Observe normalized Q/K without requesting full attention matrices."""
    def __init__(self, plan, rotary, location, ref_length, trace):
        self.rotary = rotary
        self.count, self.target, pause = location
        self.ref_length = ref_length
        self.transition = _Progress(plan, pause, trace)
        self.norms = {}
        self.keys = None
        self.step = -1
        self.gains = None

    def capture(self, name):
        def remember(module, args, output):
            self.norms[name] = output
        return remember

    def read(self, attention, args, kwargs, output):
        if set(self.norms) != {"q", "k"} or "position_embeddings" not in kwargs:
            raise RuntimeError("Missing Qwen normalized queries, keys or rotary positions.")
        self.step += 1
        q, k = (self.norms.pop(name).transpose(1, 2) for name in ("q", "k"))
        cos, sin = kwargs["position_embeddings"]
        rope = attention.rope_scaling
        q, k = self.rotary(q, k, cos, sin, rope["mrope_section"], rope["interleaved"])
        if q.shape[:2] != (1, 16) or k.shape[:2] != (1, 8):
            raise RuntimeError("Pivot tracking expects one sequence, 16 query heads and 8 key heads.")
        if self.step == 0:
            # The prompt ends with the text, its stop token, one speech token
            # and the reference codes. Keep only the text keys and its stop.
            first = k.shape[2] - 2 - self.ref_length - self.count
            if first < 9:
                raise RuntimeError("Incompatible prompt layout. Use a non-streaming ICL prompt.")
            text_keys = k[:, :, first:first + self.count + 1, :]
            self.keys = text_keys.transpose(-1, -2).repeat_interleave(2, dim=1).contiguous()
        logits = (q[:, :, -1:] @ self.keys).squeeze(-2).float() * attention.scaling
        probabilities = logits.softmax(dim=-1)
        positions = probabilities.new_tensor(list(range(self.count + 1)))
        levels = (probabilities * positions).sum(dim=-1) - self.target
        peaks = probabilities.amax(dim=-1)
        # Transfer only 32 aggregate numbers. No audio, prompt or attention
        # matrix is saved in the trace returned to the caller.
        observed = probabilities.new_empty((2, 16))
        observed[0] = levels[0]
        observed[1] = peaks[0]
        self.gains = self.transition.update(self.step, *observed.detach().tolist())


def attach(api, plan, prompt, rotary, trace, cleanup):
    """Use the timed plan when support is absent before the first decoder step."""
    if plan.pivot is None:
        trace.reason = "A word pivot is required."
        return None
    if not getattr(prompt, "icl_mode", False) or getattr(prompt, "ref_code", None) is None:
        trace.reason = "The prompt has no in-context reference codes."
        return None
    if not callable(rotary):
        trace.reason = "Missing Qwen rotary helper."
        return None
    try:
        location = _locate(api.processor.tokenizer, plan.spoken_text, plan.pivot, plan.language)
        ref_length = int(prompt.ref_code.shape[0])
        attention = api.model.talker.model.layers[3].self_attn
        norms = (attention.q_norm, attention.k_norm)
    except (TypeError, AttributeError, KeyError, IndexError, ValueError, NotImplementedError):
        location = None
    if not location or ref_length <= 0:
        trace.reason = "The pivot or decoder could not be located in the ICL prompt."
        return None
    observer = _Observer(plan, rotary, location, ref_length, trace)
    for name, norm in zip(("q", "k"), norms):
        cleanup.callback(norm.register_forward_hook(observer.capture(name)).remove)
    cleanup.callback(attention.register_forward_hook(observer.read, with_kwargs=True).remove)
    trace.mode = "tracking"
    trace.pivot_token = location[1]
    return observer
