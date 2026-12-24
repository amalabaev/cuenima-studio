# SPDX-License-Identifier: Apache-2.0
"""Temporary acting directions for a local Qwen3-TTS Base decoder."""
from ._plan import ENGLISH_DIRECTIONS, FRAME_RATE, FRAMES, PALETTE, Plan
from ._vectors import LAYERS
from ._qwen import steer
from ._review import review_gaps, retime_pause
from ._tracking import Trace
from ._render import generate
from ._retake import Retake, RetakeError, retake
from ._audition import Audition, Reading, Review, Take, audition, rank_takes, readings

__all__ = ["ENGLISH_DIRECTIONS", "FRAME_RATE", "FRAMES", "LAYERS", "PALETTE", "Plan", "Trace", "review_gaps", "retime_pause", "steer",
           "Audition", "Reading", "Review", "Take", "audition", "generate", "rank_takes", "readings",
           "Retake", "RetakeError", "retake"]
__version__ = "0.2.0.dev4"
