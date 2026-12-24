# SPDX-License-Identifier: Apache-2.0
"""Refresh the English mouth cues of a delivered Studio scene, on CPU.

Usage: python tools/realign.py CREATION NEW_DIRECTORY [--fps 30]
Only Reperes.json, Mix.wav and the mono stems in Pistes are needed. No
private take cache, voice model, Blender install or remote service is used.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile
import wave


ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "studio/.analyse/jeu-vocal"
if __name__ == "__main__":
    sys.dont_write_bytecode = True
sys.path[:0] = [str(KIT), str(ROOT / "core")]

from atelier2 import english_ctc


NAMES = {"I": "Inès", "L": "Léo", "M": "Mamie"}
RATE = 48000
MESSAGES = {
    "missing": "English alignment pack is absent. Install ctc_en and run again to a new directory.",
    "unavailable": "Check the local ctc_en pack and the Studio Python environment.",
    "weak": "The recognized speech did not match the line closely enough.",
    "omission": "The recognizer may have missed one or more words.",
    "silence": "The new marks conflict with an existing pause.",
    "inference": "The local recognizer could not process this line.",
    "unsupported": "The local recognizer cannot align this spelling.",
    "same-role-overlap": "Overlapping lines cannot be separated on a single voice stem.",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def paths(source, output):
    source = Path(source).resolve(strict=True)
    output = Path(output).absolute()
    require(source.is_dir(), "Expected a Studio creation folder.")
    require(not output.is_symlink() and not output.exists(), "Choose a new, empty destination name.")
    output = output.parent.resolve(strict=True) / output.name
    require(output.parent.is_dir() and not output.is_relative_to(source),
            "Choose a destination outside the original creation.")
    return source, output


def checked(root, name, limit):
    """No user-provided paths, symlinks, Windows junctions or alternate streams."""
    current = root
    for component in Path(name).parts:
        require(component not in ("..", ".") and not re.search(r'[:/\\]', component),
                "Invalid input filename.")
        current /= component
        info = current.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 0x400,
                "Linked files and folders are not supported.")
    require(current.resolve() == current and stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1 and 0 < info.st_size <= limit,
            f"Invalid file or size for {name}.")
    return current


def stem(row):
    # Keep in sync with atelier.livrer, but never resolve a path from the JSON.
    role = row["p"]
    require(role in NAMES, "Unknown role.")
    name = row.get("name", NAMES[role])
    require(isinstance(name, str) and re.fullmatch(r"[\wÀ-ž][\wÀ-ž ’'.-]{0,25}", name),
            "Invalid role name.")
    suffix = re.sub(r"[^\w ’'.-]", "_", name).strip(". ")[:26] or NAMES[role]
    label = name if name == NAMES[role] else role + " - " + suffix
    return Path("Pistes") / (label + ".wav")


def validate(data, fps):
    require(1 <= fps <= 240, "Frame rate must be between 1 and 240.")
    require(isinstance(data, dict) and data.get("sr") == RATE and data.get("id"),
            "Expected a Studio delivery at 48 kHz.")
    duration = data["duration"]
    require(0 < duration <= 1800 and max(fps, 30) * duration <= 200000, "Invalid scene duration.")
    rows = data["lines"]
    require(isinstance(rows, list) and 1 <= len(rows) <= 50, "Expected 1–50 lines.")
    files = {}
    for i, row in enumerate(rows, 1):
        require(isinstance(row, dict) and row["i"] == i and isinstance(row["text"], str)
                and 1 <= len(row["text"]) <= 210, f"Invalid line {i}.")
        require(row.get("language", "fr") in ("en", "fr"), f"Invalid language on line {i}.")
        first, last = row["start"], row["end"]
        require(0 <= first < last <= duration and last - first <= 60, f"Invalid times on line {i}.")
        require(len(row.get("marks", [])) <= 1200 and len(row.get("words", [])) <= 300
                and len(row.get("pauses", [])) <= 500, f"Excessive cue count on line {i}.")
        require(all(isinstance(word, str) and len(word) <= 210 for word, _, _ in row.get("words", []))
                and all(isinstance(c, str) and len(c) <= 8 for c, _ in row.get("marks", [])),
                f"Invalid word or character marks on line {i}.")
        row.pop("dry", None)  # Never follow private paths, including in a relocated project.
        file = stem(row)
        require(files.setdefault(row["p"], file) == file, "Inconsistent role names.")
    return files


def copy_audio(source, folder, files, duration):
    import soundfile as sf

    frames = round(duration * RATE)
    mix = checked(source, "Mix.wav", frames * 8 + 65536)
    with wave.open(str(mix), "rb") as wav:
        require(wav.getframerate() == RATE and wav.getnchannels() in (1, 2)
                and wav.getnframes() == frames, "Mix.wav does not match the recorded timeline.")
        wav.setpos(frames - 1)
        require(len(wav.readframes(1)) == wav.getsampwidth() * wav.getnchannels(), "Truncated mix.")
    shutil.copyfile(mix, folder / "Mix.wav")
    (folder / "Pistes").mkdir()
    for name in files.values():
        src = checked(source, name, frames * 4 + 65536)
        info = sf.info(src)
        require(info.format == "WAV" and info.channels == 1 and info.frames == frames
                and info.samplerate == RATE, f"Expected a full length mono WAV for {name}.")
        shutil.copyfile(src, folder / name)


def samples(path, a, b):
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly

    with sf.SoundFile(path) as wav:
        wav.seek(a)
        clip = wav.read(b - a, dtype="float32")
    require(len(clip) == b - a and np.isfinite(clip).all(), "Incomplete or invalid voice stem.")
    return resample_poly(clip, 1, 3)


def align_line(row, path, model):
    # The delivered stem has the complete mix clock. Work only inside the
    # spoken interval so leading/trailing breaths of neighbouring takes stay out.
    start, end = row["start"], row["end"]
    first, last = round(start * RATE), round(end * RATE)
    if last - first < RATE * .075:
        return {"result": "kept", "reason": "too-short"}
    origin = first / RATE
    local = dict(text=row["text"], start=start - origin, end=end - origin,
                 pauses=[[a - origin, b - origin] for a, b in row.get("pauses", [])])
    result = english_ctc.align(samples(path, first, last), local, model)
    evidence = {k: result[k] for k in ("cer", "heard") if k in result}
    if result.get("alignment") != "en-ctc":
        return dict(result="kept", reason=result.get("alignment_reason", "weak"), **evidence)

    def absolute(t):
        return max(start, min(end, round(origin + t, 6)))

    row.update(marks=[[c, absolute(t)] for c, t in result["marks"]],
               words=[[w, absolute(a), absolute(b)] for w, a, b in result["words"]],
               alignment="en-ctc", estimated=False)
    row.pop("alignment_reason", None)
    if row.get("core"):
        row["core"].update(alignment="en-ctc", alignment_reason="")
    if (row.get("repere_jeu") or {}).get("source") in ("mot", "repli") and row.get("expression"):
        from atelier2.expression import repere_jeu
        cue = repere_jeu(row)
        if cue and cue["source"] == "mot":
            row["repere_jeu"] = cue
    return dict(result="updated", reason="en-ctc", **evidence)


def refresh(data, folder, files):
    rows = data["lines"]
    report = []
    backend = None
    for row in rows:
        entry = dict(i=row["i"], result="kept")
        if row.get("language") != "en":
            entry["reason"] = "french"
        elif row.get("marks"):
            # Includes manually corrected and measured lines. Do not downgrade
            # a prior success if the optional pack has subsequently been removed.
            entry["reason"] = "existing-marks"
        elif any(other is not row and other["p"] == row["p"]
                 and other["start"] < row["end"] and row["start"] < other["end"] for other in rows):
            entry["reason"] = "same-role-overlap"
        else:
            if backend is None:
                backend = english_ctc.optional()
            model, reason = backend
            if model is None:
                entry["reason"] = reason
            else:
                entry.update(align_line(row, folder / files[row["p"]], model))
        if entry["reason"] in MESSAGES:
            entry["note"] = MESSAGES[entry["reason"]]
        report.append(entry)
    return report


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")


def deliver(source, output, fps=30):
    source, output = paths(source, output)
    data = json.loads(checked(source, "Reperes.json", 16 * 1024**2).read_text("utf-8-sig"))
    files = validate(data, fps)
    from calage_blender import exporter
    from partenaire import deposer

    with tempfile.TemporaryDirectory(prefix="cuenima-", dir=output.parent) as temp:
        folder = Path(temp)
        copy_audio(source, folder, files, data["duration"])
        entries = refresh(data, folder, files)
        # RMS comes from the whole isolated role stem. A zero offset here
        # leaves the original dry_start, mix times and all pauses intact on disk.
        view = dict(data, lines=[dict(row, dry=str(folder / files[row["p"]]), dry_start=0.)
                                 for row in data["lines"]])
        cues = folder / "Bouches"
        exported = exporter(view, cues, fps=fps)
        deposer(data, cues)
        write_json(folder / "Reperes.json", data)
        report = dict(id=data["id"], fps=fps, lines=entries, warnings=exported["warnings"])
        write_json(folder / "Recalage.json", report)
        # Reserve the new name exclusively, even if another process just used it.
        output.mkdir()
        for item in list(folder.iterdir()):
            item.rename(output / item.name)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("creation", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--fps", type=float, default=30)
    args = parser.parse_args()
    os.environ.update(CUENIMA_LEGER="1", CUDA_VISIBLE_DEVICES="", HF_HUB_OFFLINE="1",
                      TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    try:
        report = deliver(args.creation, args.destination, args.fps)
    except ImportError as exc:
        parser.error(f"Missing {exc.name}. Use the Studio Python environment.")
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, wave.Error, EOFError, OverflowError) as exc:
        parser.error(str(exc))
    for item in report["lines"]:
        print(f"Line {item['i']} · {item['result']} · {item['reason']}")
        if "note" in item:
            print(item["note"])
    print("Open Bouches/timeline.json in Blender. See Recalage.json for alignment details.")


if __name__ == "__main__":
    main()
