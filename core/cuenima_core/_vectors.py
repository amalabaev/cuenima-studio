# SPDX-License-Identifier: Apache-2.0
"""Read the pinned float32 directions. Never load object arrays or pickle."""
from __future__ import annotations

from array import array
import ast
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import math
from pathlib import Path
from struct import unpack
import sys
from zipfile import ZipFile

from ._plan import FRAMES, PALETTE

LAYERS = (8, 11, 14, 17, 20)
WIDTH = 2048
_PALETTE_SHA256 = "15982502fe2125d403b729ded8e81b65328fc85e1de629b726526d13a491b874"


_BANKS = {
    "en-wry": ("irony_wry.npz", 77_137, "bc8ce21ca51950896558bc4424feefe9916f6425bac0c0f73a1b6460c16ee65a"),
    "en-dry": ("irony_en.npz", 77_169, "1727ab79b585e48ee14c29be0db1d5a31557824e5b3b1e0494ddd080ec642e07"),
    "fr": ("nuances.npz", 1_670_561, _PALETTE_SHA256),
    "en": ("nuances_en.npz", 1_846_783, "68f21be17ee88a7c608698162bd4e0f0ab3b29dc488383f94edd6ce4e8b0428c"),
}


def _array(archive, name, dtype, shape, itemsize):
    # Only the exact version-1 NPY layouts of the verified archives.
    data = archive.read(name + ".npy")
    if data[:8] != b"\x93NUMPY\x01\x00":
        raise ValueError("Unexpected NPY version.")
    length = unpack("<H", data[8:10])[0]
    header = ast.literal_eval(data[10:10 + length].decode("ascii"))
    if header != {"descr": dtype, "fortran_order": False, "shape": shape}:
        raise ValueError(f"Invalid layout for {name}.")
    raw = memoryview(data)[10 + length:]
    if len(raw) != math.prod(shape) * itemsize:
        raise ValueError(f"Invalid data size for {name}.")
    return raw


def _read_bank(path, language="fr"):
    _, size, digest = _BANKS[language]
    if not path.is_file() or path.stat().st_size != size:
        raise ValueError("Missing or incomplete acting palette.")
    payload = path.read_bytes()
    if sha256(payload).hexdigest() != digest:
        raise ValueError("Acting palette checksum mismatch.")
    expected = {"ironique"} if language in ("en-dry", "en-wry") else set(PALETTE)
    count = len(expected)
    with ZipFile(BytesIO(payload)) as archive:
        layers = unpack("<5i", _array(archive, "couches", "<i4", (5,), 4))
        raw_names = _array(archive, "noms", "<U12", (count,), 48)
        names = [bytes(raw_names[i:i+48]).decode("utf-32-le").rstrip("\0")
                 for i in range(0, len(raw_names), 48)]
        if layers != LAYERS or set(names) != expected:
            raise ValueError("Unexpected acting layers or labels.")
        values = array("f")
        if values.itemsize != 4:
            raise RuntimeError("The platform must support 32-bit floats.")
        values.frombytes(_array(archive, "suivi", "<f4", (count, 2, 5, WIDTH), 4))
        if sys.byteorder != "little":
            values.byteswap()
        if not all(map(math.isfinite, values)):
            raise ValueError("Non-finite acting vector.")
    return {name: index for index, name in enumerate(names)}, values


@lru_cache(maxsize=4)
def _bank(language="fr"):
    index, values = _read_bank(Path(__file__).with_name(_BANKS[language][0]), language)
    if language in ("en-dry", "en-wry"):
        # A distinct copy keeps normal and experimental calls independent.
        base_index, base_values = _bank("en")
        offset = base_index["ironique"] * len(values)
        merged = base_values[:]
        merged[offset:offset + len(values)] = values
        return base_index, merged
    return index, values


def mix(plan, layer, step, gains=None):
    if type(layer) is not int or layer not in LAYERS:
        raise ValueError(f"Choose a decoder layer from {LAYERS}.")
    if type(step) is not int or not 0 <= step < FRAMES:
        raise ValueError(f"Expected a step between 0 and {FRAMES - 1}.")
    a, b = plan.gains[step] if gains is None else gains
    if not a and not b:
        return array("f", [0]) * WIDTH
    index, values = _bank(plan.direction_bank)
    # Axes in the source file are direction, initial/later phase, layer, channel.
    inner = (int(step != 0) * len(LAYERS) + LAYERS.index(layer)) * WIDTH
    stride = 2 * len(LAYERS) * WIDTH
    x = index[plan.start] * stride + inner
    y = index[plan.end] * stride + inner
    return array("f", (a * u + b * v for u, v in zip(values[x:x + WIDTH], values[y:y + WIDTH])))
