# SPDX-License-Identifier: Apache-2.0
"""Matched English portraits. Keep the same line and audio codes across all ten."""
from __future__ import annotations

PROFILES = (
    "A woman in her thirties, speaking American English, low and warm, rounded vowels.",
    "A woman in her thirties, speaking American English, a high bright ringing voice.",
    "A man in his thirties, speaking American English, low dark resonant voice.",
    "A man in his thirties, speaking American English, high light tenor voice.",
    "An elderly woman, speaking American English, a weathered and raspy voice.",
    "An elderly man, speaking American English, a dry textured baritone.",
    "A young adult woman, speaking British English, smooth clear light voice.",
    "A young adult man, speaking British English, smooth clear light voice.",
    "A middle-aged woman, speaking English, a nasal forward mid-register voice.",
    "A middle-aged man, speaking English, a nasal forward mid-register voice.",
)

STYLES = {
    "conversation": "Ordinary natural conversation. Speak matter-of-factly, at your own comfortable pitch.",
    "wry": "Understated verbal irony, an amused sideways look. Lean just a little on the key word and leave a beat. You mean the exact opposite.",
    "skeptical": "A pointed sarcastic compliment. A tiny pause and an exaggerated stress on a single vowel, then a dry falling cadence. Stay in your usual speaking voice.",
    "deadpan": "Bone-dry British-style comic timing, feigned enthusiasm that collapses into a deadpan ending. Use the timing of the words to make the joke.",
    "sincere": "An honest and straightforward compliment. Every word is sincere and meant literally.",
}


def capture_line(api, text, codes, folder, check=lambda: None):
    """Write ten matched samples for one line in a dedicated, new folder."""
    from pathlib import Path
    import numpy as np
    if __package__:
        from .capture_english import capture_group
    else:
        from capture_english import capture_group
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    for i, portrait in enumerate(PROFILES):
        labels, x = capture_group(api, text, portrait, codes, check, styles=STYLES)
        states = x[:, [0, 2]][:, :, [8, 11, 14, 17, 20]]
        with (folder / f"{i:02d}.npz").open("xb") as stream:
            np.savez(stream, labels=labels, activations=states, text=np.array(text),
                     portrait=np.array(portrait))
