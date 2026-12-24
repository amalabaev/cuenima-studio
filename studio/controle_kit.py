"""Contrôle hors ligne du kit initial. Aucun import des moteurs ou de leur code."""
from pathlib import Path, PureWindowsPath
import hashlib
import re
import stat
import sys

ROOT=Path(__file__).resolve().parent

def local(rel):
    p=ROOT
    for part in rel.split("/"):
        if (not part or part in (".","..") or PureWindowsPath(part).is_reserved() or
                part.rstrip(" .")!=part or re.search(r'[\\:\x00-\x1f*?"<>|]',part)):
            raise ValueError("Chemin non admis")
        p=p/part
        s=p.lstat()
        if stat.S_ISLNK(s.st_mode) or getattr(s,"st_file_attributes",0)&1024:
            raise ValueError("Lien ou jonction refusé")
    if not p.is_file():
        raise ValueError("Fichier attendu")
    return p

def main():
    seen=set()
    errors=[]
    lines=local("SHA256SUMS.txt").read_text("utf8").splitlines()
    if not lines:raise ValueError("Liste vide")
    for row in lines:
        expected,rel=row.split("  ",1)
        if not re.fullmatch("[a-f0-9]{64}",expected) or rel.casefold() in seen:
            raise ValueError("Empreinte incorrecte ou doublon")
        seen.add(rel.casefold())
        try:
            with local(rel).open("rb") as fd:
                actual=hashlib.file_digest(fd,"sha256").hexdigest()
            if expected!=actual:
                errors.append(rel+" (différent)")
        except (OSError,ValueError):
            errors.append(rel+" (absent ou inaccessible)")
    if errors:
        print("\n".join(errors))
        return 1
    print(f"Kit initial conforme. {len(seen)} fichiers vérifiés hors ligne.")
    print("Les fichiers supplémentaires, modèles externes et pilotes restent hors du contrôle.")
    return 0

if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (OSError,ValueError) as exc:
        print("Liste non lisible ou non conforme —",exc,file=sys.stderr)
        raise SystemExit(2)
