# SPDX-License-Identifier: Apache-2.0
"""Capture paired English directions with a private, caller-owned VoiceDesign instance.

Only the instruction varies inside a group. Use one GPU process and inference_mode.
The model must be reserved for this operation, including its generate method.
"""
from __future__ import annotations

import numpy as np

STYLES = {
    "conversation": "Speak normally, in an everyday matter-of-fact conversational voice, relaxed and natural.",
    "sourire": "Speak with a delighted, audible smile and warm bright vowels. Happy to see a close friend.",
    "complice": "Warm and conspiratorial, a playful knowing grin, sharing an inside joke in a lowered voice.",
    "agacement": "Furious, sharp and forceful. Hit the stressed syllables hard. A short angry outburst.",
    "impatient": "Fed up and impatient, quick clipped impatient stresses, annoyed and in a hurry.",
    "confidence": "Speaking very softly and closely, low intimate volume, sharing a private thought.",
    "secret": "A true unvoiced whisper. Whisper quietly in a sleeping baby's room, breathy and secretive.",
    "fragile": "A lump in the throat, voice catching with emotion, trying to hold back tears.",
    "decu": "Deflated and disappointed, energy drains away as the voice falls, a quiet resigned ending.",
    "tendre": "Deep affection and tenderness toward a loved one, reassuring and very gentle.",
    "ironique": "Bitingly sarcastic and bone dry. Draw out the stressed vowel in mock admiration. Drop into a flat, unimpressed low finish.",
    "surprise": "Startled and genuinely surprised. Sudden jump up in pitch, then a quick rush of words.",
    "appel": "Calling loudly to a friend across a busy street, projecting and stretching the stressed vowels.",
    "doute": "Uncertain, tentatively searching for words, upward inflection, hesitant and questioning.",
    "peur": "Frightened by a real threat. Breath catches, anxious shaking voice, urgent and tense.",
    "soulagement": "Visibly relieved, let go of tension with a soft exhale, relaxed smile at the end.",
    "fatigue": "Drowsy, exhausted, low slow heavy voice, fading gently toward the end.",
    "excuse": "Audibly embarrassed and sheepish, caught making a silly mistake. Hesitant breathy start, an awkward little pause and a shy nervous smile.",
    "froid": "Strict and forbidding, a cold deliberate monotone, low controlled pitch.",
    "contenu": "Barely holding back real anger, restrained through gritted teeth, tight and tense.",
    "enthousiasme": "Thrilled to share great news, bursting with excitement, fast and bright with a big smile.",
    "bouscule": "Racing to finish before being interrupted, extremely quick connected speech with clear diction.",
    "rire": "Laughing with genuine amusement as you speak, a contagious laugh bubbling through the words.",
    "sanglot": "Crying, overcome with grief, speaking through audible sobs, voice cracking and shaking.",
    "panique": "Panicking, desperate, almost out of breath, speaking in short frantic urgent bursts.",
    "glace": "Icy menace, almost motionless low register and precise consonants, very quiet and chilling.",
    "irony_2": "Wry, deadpan sarcasm. A slow, heavily stressed word with a low falling pitch and a dry dismissive ending. You mean the exact opposite.",
    "irony_3": "Mock enthusiasm. Exaggerated fake politeness in a sarcastic singsong, then suddenly flat and unimpressed. The irony is obvious.",
    "awkward_2": "Flustered and mortified that everyone heard you. A timid false start in the breath, a nervous pitch lift, then quickly trail off in embarrassment.",
    "awkward_3": "Embarrassed, self-conscious, trying to play it cool and failing. Voice wavers with a tiny nervous chuckle, tentative, soft and apologetic.",
    "sincere": "Absolutely sincere and earnest. Warm genuine admiration, openly appreciative, with a bright natural rising tone.",
    "confident": "Very confident and self-assured. Clear direct steady voice, fluent and firm from the first word to the last.",
}
PORTRAITS = {
    "a": ("A woman in her late twenties, native American English, clear warm middle register.",
          "A mature woman in her fifties with a slightly husky voice, speaking American English."),
    "b": ("A man in his thirties, native American English, lightly textured baritone.",
          "A young man with a light tenor, speaking conversational American English."),
}


class _Captured(Exception):
    pass


def _prompt(api, text, instruction):
    talker = api.model.talker
    token = api._tokenize_texts
    ids = token([api._build_assistant_text(text)])
    directions = token([api._build_instruct_text(instruction)])
    result = {}

    def intercept(**kwargs):
        result.update(kwargs)
        raise _Captured

    marker = object()
    previous = vars(talker).get("generate", marker)
    talker.generate = intercept
    try:
        api.model.generate(input_ids=ids, instruct_ids=directions, languages=["English"],
                           non_streaming_mode=True, max_new_tokens=15)
    except _Captured:
        return result
    finally:
        if previous is marker:
            del talker.generate
        else:
            talker.generate = previous
    raise RuntimeError("Qwen did not prepare the expected talker input.")


def capture_group(api, text, portrait, codes, check=lambda: None, *, styles=None):
    """One group. codes is the same 12-frame neutral prefix for every direction."""
    import torch
    from contextlib import ExitStack
    talker = api.model.talker
    if tuple(codes.shape) != (12, 16):
        raise ValueError("Expected 12 frames and 16 quantizers.")
    tables = [talker.get_input_embeddings(), *talker.code_predictor.get_input_embeddings()]
    prefix = torch.cat([t(codes[:, i:i+1]) for i, t in enumerate(tables)], dim=1).sum(1)[None]
    palette = STYLES if styles is None else styles
    rows = []
    for style in palette.values():
        check()
        batch = _prompt(api, text, portrait + " " + style)
        x = batch["inputs_embeds"]
        n = x.shape[1]
        x = torch.cat((x, prefix + batch["tts_pad_embed"]), dim=1)
        records = []

        def summarize(layer, inputs, output):
            h = output[0][0, n-1:].float()
            records.append(torch.stack([h[0], h[1:6].mean(0), h[1:].mean(0)]))

        with ExitStack() as stack:
            for layer in talker.model.layers:
                stack.callback(layer.register_forward_hook(summarize).remove)
            talker.model(inputs_embeds=x, attention_mask=torch.ones(x.shape[:2], dtype=torch.long, device=x.device),
                         use_cache=False, return_dict=True)
        rows.append(torch.stack(records).transpose(0, 1).cpu().numpy())
    activations = np.stack(rows)
    if activations.shape != (len(palette), 3, 28, 2048) or not np.isfinite(activations).all():
        raise RuntimeError("Invalid capture.")
    return np.array(list(palette)), activations
