"""Limites locales pour un contrôle facultatif. Pas de modification de l'environnement hôte."""
from __future__ import annotations

import ctypes
import os
from pathlib import Path

MIO = 1024 * 1024

if os.name == "nt":
    from ctypes import c_uint32 as U32, c_uint64 as U64, c_size_t as US

    class Systeme(ctypes.Structure):
        _fields_ = [("taille", U32), ("charge", U32), ("total", U64),
                    ("dispo", U64), ("suite", U64 * 5)]

    class Processus(ctypes.Structure):
        _fields_ = [("taille", U32), ("defauts", U32), ("pic", US),
                    ("resident", US), ("suite", US * 6)]


def ressources():
    """Mio physiques disponibles, jeu résident et pic du processus, si accessibles."""
    if os.name == "nt":
        s, p = Systeme(), Processus()
        s.taille, p.taille = ctypes.sizeof(s), ctypes.sizeof(p)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)):
            return None
        f = ctypes.windll.psapi.GetProcessMemoryInfo
        f.argtypes = [ctypes.c_void_p, ctypes.POINTER(Processus), U32]
        if not f(ctypes.c_void_p(-1), ctypes.byref(p), p.taille):
            return None
        return tuple(round(int(z) / MIO, 1) for z in (s.dispo, p.resident, p.pic))
    if os.name == "posix" and Path("/proc/self/status").exists():
        def kib(nom, prefixe):
            for ligne in Path(nom).read_text("ascii").splitlines():
                if ligne.startswith(prefixe):
                    return round(int(ligne.split()[1]) / 1024, 1)
            raise ValueError("Métrique mémoire indisponible.")
        return (kib("/proc/meminfo", "MemAvailable:"), kib("/proc/self/status", "VmRSS:"),
                kib("/proc/self/status", "VmHWM:"))
    return None


def permet(reserve=64):
    """Laisser au moins 1 Gio au système et viser un pic inférieur à 350 Mio."""
    try:
        infos = ressources()
        return bool(infos and infos[0] >= 1024 + reserve and infos[1] + reserve < 342
                    and infos[2] < 350)
    except (OSError, ValueError, AttributeError):
        return False
