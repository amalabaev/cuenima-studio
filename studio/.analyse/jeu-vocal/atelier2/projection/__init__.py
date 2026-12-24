"""Séance A/B hors ligne. Seuls les échantillons et leur format quittent le studio."""
from __future__ import annotations

import base64
import hashlib
import math
import struct
import unicodedata
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class _Piste:
    entete: bytes
    donnees: memoryview
    duree: float
    empreinte: bytes

    def wav64(self) -> bytes:
        return base64.b64encode(self.entete + self.donnees + b"\0" * (len(self.donnees) % 2))


def _piste(wav: bytes) -> _Piste:
    """Rebâtit un RIFF minimal, sans recopier de bloc libre ni d'extension du fmt."""
    if type(wav) is not bytes or wav[:4] != b"RIFF" or wav[8:12] != b"WAVE":
        raise ValueError("Fichier WAV attendu.")
    fin = 8 + int.from_bytes(wav[4:8], "little")
    if fin > len(wav):
        raise ValueError("WAV tronqué.")
    pos = 12
    blocs = {}
    while pos < fin:
        if pos + 8 > fin:
            raise ValueError("En-tête de bloc WAV incomplet.")
        nom, taille = struct.unpack_from("<4sI", wav, pos)
        pos += 8
        if pos + taille > fin:
            raise ValueError("Bloc WAV tronqué.")
        if nom in (b"fmt ", b"data"):
            if nom in blocs:
                raise ValueError("Plusieurs blocs de même type dans le WAV.")
            blocs[nom] = memoryview(wav)[pos:pos + taille]
        pos += taille + taille % 2
    fmt, pcm = blocs.get(b"fmt ", b""), blocs.get(b"data")
    if len(fmt) < 16 or not pcm:
        raise ValueError("Format ou échantillons absents du WAV.")
    typ, canaux, hz, debit, pas, bits = struct.unpack_from("<HHIIHH", fmt)
    if typ == 0xFFFE:  # WAVE_FORMAT_EXTENSIBLE, sous-format PCM ou IEEE_FLOAT
        if (len(fmt) < 40 or int.from_bytes(fmt[16:18], "little") < 22
                or fmt[28:40] != bytes.fromhex("00001000800000aa00389b71")):
            raise ValueError("Extension WAV inconnue.")
        typ = int.from_bytes(fmt[24:28], "little")
    if canaux not in (1, 2) or not ((typ == 1 and bits in (8, 16, 24, 32))
                                   or (typ == 3 and bits == 32)):
        raise ValueError("Utilisez un WAV PCM mono ou stéréo.")
    if not hz or pas != canaux * (bits // 8) or debit != hz * pas or len(pcm) % pas:
        raise ValueError("Format et taille du signal incompatibles.")
    taille = len(pcm)
    entete = struct.pack("<4sI8sIHHIIHH4sI", b"RIFF", 36 + taille + taille % 2,
                         b"WAVEfmt ", 16, typ, canaux, hz, debit, pas, bits, b"data", taille)
    h = hashlib.sha256(entete)
    h.update(pcm)
    return _Piste(entete, pcm, taille / debit, h.digest())


def _essai(a: bytes, b: bytes) -> tuple[str, dict[str, tuple[str, _Piste]]]:
    pistes = (_piste(a), _piste(b))
    x, y = sorted(p.empreinte for p in pistes)
    if x == y:
        raise ValueError("Les deux prises contiennent exactement le même signal.")
    cle = hashlib.sha256(b"projection/v1\0" + x + y).digest()
    # Les jetons sont propres à la paire. Aucun ne désigne la référence du studio.
    table = {hashlib.sha256(cle + p.empreinte).hexdigest()[:32]: (arg, p)
             for arg, p in zip(("a", "b"), pistes)}
    return cle.hex()[:32], table


def fabriquer(a: bytes, b: bytes) -> bytes:
    """Produit une page UTF-8 autonome. Permuter les arguments donne le même fichier."""
    essai, table = _essai(a, b)
    (x, y) = sorted(table)
    page = Path(__file__).with_name("salle.html").read_bytes()
    page = page.replace(b"@ESSAI@", essai.encode("ascii"))
    page = page.replace(b"@JETON1@", x.encode("ascii")).replace(b"@JETON2@", y.encode("ascii"))
    avant, reste = page.split(b"@SON1@")
    milieu, apres = reste.split(b"@SON2@")
    return b"".join((avant, table[x][1].wav64(), milieu, table[y][1].wav64(), apres))


def _objet(objet, cles) -> bool:
    return type(objet) is dict and set(objet) == set(cles)


def _texte(texte) -> bool:
    if type(texte) is not str or len(texte) > 800:
        return False
    return all(unicodedata.category(c)[0] in "LNM" or unicodedata.category(c) == "Zs"
               or c in "\n.,:;!?…'’‘\"“”«»()[]‑–—-/%+&" for c in texte)


def depouiller(avis: dict, a: bytes, b: bytes) -> dict:
    """Vérifie l'essai et les types, puis traduit les choix en arguments 'a' et 'b'.

    L'ordre et les secondes distinctes restent indexés par les lettres de la séance.
    Les données déclarées par le navigateur ne prouvent ni identité ni présence.
    """
    criteres = ("jeu", "naturel", "clarte")
    v=avis.get("version") if type(avis) is dict else None
    champs=("version", "essai", "pistes", "ecoute_s", *criteres, "remarque")
    session={}
    if type(v) is int and v==2:
        champs+=("session",)
        numero=avis.get("session")
        if type(numero) is not str or len(numero)!=32 or any(c not in '0123456789abcdef'for c in numero):
            raise ValueError("Numéro d’écoute invalide.")
        session["session"]=numero
    if (type(v) is not int or v not in (1,2) or not _objet(avis, champs)
            or not _objet(avis["pistes"], "AB") or not _objet(avis["ecoute_s"], "AB")):
        raise ValueError("Format de l’avis inconnu ou incomplet.")
    essai, table = _essai(a, b)
    jetons = avis["pistes"]
    if (type(avis["essai"]) is not str or avis["essai"] != essai
            or not all(type(j) is str for j in jetons.values())
            or set(jetons.values()) != set(table)):
        raise ValueError("Cet avis ne correspond pas à ces deux prises.")
    ordre, ecoute, votes = {}, {}, {}
    for lettre in "AB":
        ordre[lettre], piste = table[jetons[lettre]]
        t = avis["ecoute_s"][lettre]
        if (type(t) not in (int, float) or not (0 < t <= piste.duree + 0.01)
                or not math.isfinite(t)):
            raise ValueError("Durée d’écoute absente ou incohérente.")
        ecoute[lettre] = float(t)
    for critere in criteres:
        choix = avis[critere]
        if type(choix) is not str or choix not in ("A", "B", "indecis"):
            raise ValueError("Choix absent ou inconnu.")
        votes[critere] = ordre.get(choix, "indecis")
    if not _texte(avis["remarque"]):
        raise ValueError("La remarque doit rester en texte simple et respecter 800 caractères.")
    return {"essai": essai, "ordre": ordre, "ecoute_s": ecoute,
            **session, **votes, "remarque": avis["remarque"].strip()}
