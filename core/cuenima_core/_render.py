# SPDX-License-Identifier: Apache-2.0
"""A single non-streaming call on a model and voice prompt owned by the host.

This module deliberately has no model loader. The host is responsible for
local model files, its inference context and authorisation to use the voice.
"""
from ._plan import Plan
from ._qwen import steer


def generate(api, prompt, plan: Plan, *, live=False):
    """Return ((waveforms, sample_rate), trace) using an existing Qwen3TTSModel."""
    rotary = None
    if live:
        try:
            from qwen_tts.core.models.modeling_qwen3_tts import apply_multimodal_rotary_pos_emb as rotary
        except ImportError:
            # steer reports the reason for falling back to timed interpolation.
            pass
    text = plan.spoken_text
    limit = min(176, max(36, int(0.84 * len(text) + 33)))
    if plan.language == "en":
        limit = min(176, max(limit, int(18 * plan.duration_s + 26)))
    with steer(api, plan, follow=prompt if live else None, rotary=rotary) as trace:
        audio = api.generate_voice_clone(
            text=[text], language=[plan.qwen_language], voice_clone_prompt=[prompt],
            non_streaming_mode=True, max_new_tokens=limit, temperature=0.87,
            top_p=0.96, top_k=48, repetition_penalty=1.05,
        )
    return audio, trace
