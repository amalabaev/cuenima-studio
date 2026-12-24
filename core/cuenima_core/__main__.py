# SPDX-License-Identifier: Apache-2.0
"""Preview a plan and its internal steering vectors on the CPU."""
from __future__ import annotations

import argparse
import sys
import json
import math

from . import ENGLISH_DIRECTIONS, FRAME_RATE, FRAMES, LAYERS, PALETTE, Plan


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", choices=("fr", "en"), default="fr")
    parser.add_argument("--bank", choices=("auto", "fr", "en", "en-dry", "en-wry"), default="auto",
                        help="Direction source. Use fr with --language en to compare the previous controls.")
    parser.add_argument("--text")
    parser.add_argument("--accent", help="Unique word to stress during initial English irony.")
    directions = sorted(set(PALETTE) | set(ENGLISH_DIRECTIONS))
    parser.add_argument("--start", choices=directions, default="secret")
    parser.add_argument("--end", choices=directions, default="peur")
    parser.add_argument("--intensity", type=float, default=60.0)
    parser.add_argument("--reaction-intensity", type=float, help="Final embarrassment dose for English irony.")
    where = parser.add_mutually_exclusive_group()
    where.add_argument("--pivot")
    where.add_argument("--center", type=float)
    parser.add_argument("--json", action="store_true", help="Emit the whole gain curve as JSON.")
    args = parser.parse_args(argv)
    try:
        example = "Shh, she's coming. Hide the cake!" if args.language == "en" else "Chut, elle arrive. Cache le gâteau !"
        plan = Plan(example if args.text is None else args.text, args.start, args.end,
                    language=args.language, bank=args.bank, intensity=args.intensity, pivot=args.pivot,
                    center=args.center, accent=args.accent, reaction_intensity=args.reaction_intensity)
        center = plan.switch_s if plan.switch_s is not None else plan.duration_s / 2
        indices = sorted({0, 1, round(center * FRAME_RATE), round(plan.duration_s * FRAME_RATE), FRAMES - 1})
        samples = [{"step": i, "layer_14_norm": round(math.hypot(*plan.vector(14, i)), 7)} for i in indices]
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps({"line": plan.to_studio(), "duration_s": plan.duration_s, "switch_s": plan.switch_s,
                          "frame_rate": FRAME_RATE, "layers": LAYERS, "gains": plan.gains, "samples": samples},
                         ensure_ascii=False, allow_nan=False))
        return
    print(plan.text)
    labels = {value: key for key, value in ENGLISH_DIRECTIONS.items()} if plan.language == "en" else {}
    start, end = labels.get(plan.start, plan.start), labels.get(plan.end, plan.end)
    level = f"{plan.intensity:g}%"
    if plan.reaction_intensity is not None:
        level += f" → {plan.reaction_intensity:g}%"
    print(f"{start} → {end}   {level}   estimated {plan.duration_s:.3f} s")
    if plan.switch_s is not None:
        print(f"Estimated switch at {plan.switch_s:.3f} s")
    print("step    seconds     start       end     layer 14 norm")
    for sample in samples:
        i = sample["step"]
        a, b = plan.gains[i]
        print(f"{i:4}   {i / FRAME_RATE:8.3f}   {a:7.4f}   {b:7.4f}   {sample['layer_14_norm']:13.6f}")


if __name__ == "__main__":
    # Redirected Windows output may inherit a code page without French glyphs.
    if hasattr(sys.stdout, "reconfigure") and sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    main()
