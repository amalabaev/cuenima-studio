"""Marche sur Windows, s'abstient ailleurs quand la mémoire est inconnue."""
import os
import ctypes
G = ctypes.c_size_t

class Stat(ctypes.Structure):
    _fields_ = [('size', ctypes.c_uint32), ('charge', ctypes.c_uint32),
                ('total', ctypes.c_uint64), ('libre', ctypes.c_uint64),
                ('etc', ctypes.c_uint64 * 5)]

class Processus(ctypes.Structure):
    _fields_ = [('size', ctypes.c_uint32), ('page', ctypes.c_uint32),
                ('pic', G), ('utilise', G), ('etc', G * 6)]

def mem():
    if os.name != 'nt':
        return 0, 0, 0
    d = Stat()
    p = Processus()
    d.size, p.size = ctypes.sizeof(d), ctypes.sizeof(p)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(d)):
        return 0, 0, 0
    if not ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(p),p.size):
        return 0, 0, 0
    return tuple(w//2**20 for w in (d.libre,p.utilise,p.pic))

def reserve(plancher=1240,prevoir=0,limiter=True):
    libre,actuel,pic=mem()
    if libre < plancher+prevoir or (limiter and pic>600):
        raise MemoryError(f"Réserve physique insuffisante ({libre} Mio libres, pic {pic} Mio)")
    return libre,actuel,pic
