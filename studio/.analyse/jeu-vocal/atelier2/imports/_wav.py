"""Lire une réplique WAV en mémoire, sans accès à un décodeur de conteneurs arbitraires."""
from __future__ import annotations

import math
import struct

MAX_OCTETS = 24 * 1024**2
MIN_SECONDES = .15
MAX_SECONDES = 24  # Borne de prosodie.mesures_fr.lire.
SR = 48_000

_ENCODAGES = {
    (1, 8): 'PCM_U8', (1, 16): 'PCM_16', (1, 24): 'PCM_24', (1, 32): 'PCM_32',
    (3, 32): 'FLOAT', (3, 64): 'DOUBLE',
}


def _blocs(contenu: bytes):
    """Vérifier le RIFF et borner les lectures avant toute allocation de signal."""
    if not isinstance(contenu, bytes) or len(contenu) < 44:
        raise ValueError('Fournir les données d’un fichier WAV complet.')
    if len(contenu) > MAX_OCTETS:
        raise ValueError('Le fichier WAV dépasse 24 Mio. Découper la réplique.')
    riff, taille, forme = struct.unpack_from('<4sI4s', contenu)
    if riff != b'RIFF' or forme != b'WAVE':
        raise ValueError('Format inconnu. Exporter la réplique en WAV PCM ou flottant.')
    if taille + 8 != len(contenu):
        raise ValueError('Taille du WAV incohérente. Réexporter le fichier complet.')

    vue = memoryview(contenu)
    position = 12
    blocs = {}
    nombre = 0
    while position < len(vue):
        nombre += 1
        if nombre > 256 or position + 8 > len(vue):
            raise ValueError('Structure du WAV invalide ou trop complexe.')
        nom, taille = struct.unpack_from('<4sI', vue, position)
        position += 8
        fin = position + taille
        if fin > len(vue):
            raise ValueError('Fichier WAV tronqué. Réexporter la réplique entière.')
        if nom in (b'fmt ', b'data'):
            if nom in blocs:
                raise ValueError('Utiliser un seul flux audio par fichier WAV.')
            blocs[nom] = vue[position:fin]
        # Certains enregistreurs omettent l’octet de remplissage du tout dernier bloc.
        position = fin + (taille & 1)
    if set(blocs) != {b'fmt ', b'data'} or len(blocs[b'fmt ']) < 16:
        raise ValueError('Le WAV doit contenir un format et une piste audio.')
    return blocs[b'fmt '], blocs[b'data']


def _format(fmt, taille):
    codec, canaux, freq, debit, bloc, bits = struct.unpack_from('<HHIIHH', fmt)
    if canaux not in (1, 2):
        raise ValueError('Utiliser une piste mono ou stéréo avec une seule voix.')
    if not 8_000 <= freq <= 96_000:
        raise ValueError('Choisir une fréquence de 8 à 96 kHz.')
    if len(fmt) != 16 and (len(fmt) < 18 or 18 + struct.unpack_from('<H', fmt, 16)[0] > len(fmt)):
        raise ValueError('Description du format WAV incomplète.')
    if codec == 0xFFFE:  # WAVE_FORMAT_EXTENSIBLE
        if len(fmt) < 40 or struct.unpack_from('<H', fmt, 16)[0] < 22:
            raise ValueError('Description du WAV multicanal incomplète.')
        utiles, masque, codec = struct.unpack_from('<HII', fmt, 18)
        if (fmt[28:40] != bytes.fromhex('00001000800000aa00389b71') or
                utiles > bits or (masque and masque.bit_count() != canaux)):
            raise ValueError('Format étendu non reconnu. Exporter en WAV PCM 24 bits.')
    encodage = _ENCODAGES.get((codec, bits))
    if encodage is None:
        raise ValueError('Utiliser le PCM 8, 16, 24 ou 32 bits ou le WAV flottant 32 ou 64 bits.')
    if bloc != canaux * (bits // 8) or debit != freq * bloc or taille % bloc:
        raise ValueError('Taille des échantillons WAV incohérente.')
    duree = (taille // bloc) / freq
    if not MIN_SECONDES <= duree <= MAX_SECONDES:
        raise ValueError('Prévoir une réplique de 0,15 à 24 secondes par WAV.')
    return freq, canaux, encodage, bits, duree


def _echantillons(data, encodage, bits):
    import numpy as np

    if bits == 8:
        return (np.frombuffer(data, 'u1').astype('float32') - 128) / 128
    if bits == 24:
        # Extension signée par alignement à gauche dans un entier 32 bits.
        octets = np.empty((len(data) // 3, 4), dtype=np.uint8)
        octets[:, 0] = 0
        octets[:, 1:] = np.frombuffer(data, 'u1').reshape(-1, 3)
        return octets.view('<i4').ravel().astype('float32') / np.float32(2**31)
    if encodage.startswith('PCM'):
        x = np.frombuffer(data, '<i' + str(bits // 8))
        return x.astype('float32') / np.float32(2**(bits - 1))
    x = np.frombuffer(data, '<f' + str(bits // 8))
    if not np.isfinite(x).all() or np.max(np.abs(x)) > 32:
        raise ValueError('Échantillons flottants invalides. Réexporter à un niveau normal en WAV PCM.')
    return x.astype('float32', copy=False)


def _mono(x, canaux, alertes):
    import numpy as np

    if canaux == 1:
        return x, 'mono'
    voies = x.reshape(-1, 2)
    moyenne = (voies[:, 0] + voies[:, 1]) * .5
    niveaux = np.std(voies, axis=0, dtype=np.float64)
    k = int(np.argmax(niveaux))
    if niveaux[k] and (niveaux[1-k] < niveaux[k] * .1 or
                       np.std(moyenne, dtype=np.float64) < niveaux[k] * .32):
        cote = ('gauche', 'droit')[k]
        cause = ('Canaux très déséquilibrés' if niveaux[1-k] < niveaux[k] * .1
                 else 'Annulation entre les canaux')
        alertes.append(f'{cause}. Seul le canal {cote} est conservé.')
        return voies[:, k], cote
    return moyenne, 'moyenne'


def _ecrire(y):
    """Produire uniquement les blocs utiles, sans balises, nom ni horodatage du fichier reçu."""
    data = y.astype('<f4', copy=False).tobytes()
    return (struct.pack('<4sI4s', b'RIFF', 50 + len(data), b'WAVE') +
            struct.pack('<4sIHHIIHHH', b'fmt ', 18, 3, 1, SR, SR * 4, 4, 32, 0) +
            struct.pack('<4sII4sI', b'fact', 4, len(y), b'data', len(data)) + data)


def convertir(contenu: bytes) -> tuple[bytes, dict]:
    """Préserver la durée et les nuances. Un gain éventuel est constant sur la prise."""
    fmt, data = _blocs(contenu)
    freq, canaux, encodage, bits, duree = _format(fmt, len(data))
    import numpy as np
    from scipy.signal import resample_poly
    from prosodie.mesures_fr import trace

    x = _echantillons(data, encodage, bits)
    alertes = []
    plafond = 1 - 2.**(1 - bits) if encodage.startswith('PCM') else 1.
    if np.count_nonzero(np.abs(x) >= plafond) >= max(4, math.ceil(len(x) * .0005)):
        alertes.append('Crêtes proches du plafond. Vérifier à l’oreille si le son sature.')
    y, canal = _mono(x, canaux, alertes)
    moyenne = float(y.mean(dtype=np.float64))
    ecart = float(y.std(dtype=np.float64))
    if ecart < .00001:
        raise ValueError('La prise est muette ou trop faible. Vérifier le micro et le niveau.')
    continu = abs(moyenne) > max(.001, .08 * ecart)
    if continu:
        y = y - np.float32(moyenne)
    if freq != SR:
        div = math.gcd(SR, freq)
        y = resample_poly(y, SR // div, freq // div, window=('kaiser', 8.0))
    crete = float(np.max(np.abs(y)))
    if not math.isfinite(crete) or crete < .0001:
        raise ValueError('Aucun son exploitable. Vérifier le niveau de la voix.')
    gain = 1.
    if crete > 1.:
        gain = .98 / crete
    elif crete < .02:
        gain = .10 / crete
        alertes.append('Niveau faible. Vérifier le bruit de fond après la mise à niveau.')
    if gain != 1.:
        y = y * np.float32(gain)
    # Le calage à 16 kHz arrondit sa borne finale au dixième de ms.
    # Ne rallonger que les prises où cette borne dépasserait le dernier échantillon.
    borne = round(round(math.ceil(len(y) / 3) / 16_000, 4) * SR)
    ajout = (-len(y)) % 24 if borne > len(y) else 0
    if ajout:
        y = np.pad(y, (0, ajout))
    # Même contrôle léger que mesurer.py, y compris les réactions peu ou non voisées.
    profil = trace((y, SR))
    if profil is None:
        raise ValueError('Son utile trop bref. Enregistrer une réplique audible avec un peu de marge.')
    if (profil['duration'] >= .7 and profil['mask'].mean() < .15 and
            np.ptp(np.quantile(profil['broad'], [.2, .9])) < 2.5):
        alertes.append('Signal presque uniforme. Vérifier que la voix se distingue du bruit de fond.')
    if freq < 16_000:
        alertes.append('Fréquence basse. Les consonnes peuvent manquer de précision.')
    return _ecrire(y), dict(
        frequence=freq, canaux=canaux, format=encodage, duree=round(duree, 6),
        canal=canal, gain_db=round(20 * math.log10(gain), 4),
        decalage_retire=round(moyenne, 8) if continu else 0.,
        echantillons=len(y), fin_ajoutee=ajout, crete=round(float(np.max(np.abs(y))), 8),
        alertes=alertes,
    )
