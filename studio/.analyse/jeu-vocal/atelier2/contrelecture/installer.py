"""Télécharger explicitement les poids de Whisper dans ce seul sous-dossier.

Aucune récupération automatique pendant l'exploitation du studio.
"""
from pathlib import Path
import argparse
import hashlib
from urllib.request import urlopen, Request
from urllib.parse import urlparse

D = Path(__file__).resolve().parent
SOURCES = {
    "base": ("ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66", {
        "config.json": (2309, "56a6d8110d311f19c8f0471e562832c7527f146b567275bfca59fcf7c184da9a"),
        "model.bin": (145217532, "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9")}),
}
COMMUN = {
    "tokenizer.json": (2203239, "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab"),
    "vocabulary.txt": (459861, "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913")}

def complet(p, taille, sha):
    if not p.is_file() or p.stat().st_size != taille:
        return False
    with p.open("rb") as f:
        return hashlib.file_digest(f,'sha256').hexdigest() == sha

EMPREINTE = "b82330fcfd4a0ec0fbd13ebfd2204c4cd3fcf100a853202d162da20609ffb15e"
ROUE = "db6ab30a7a1e4d89c65d1fb5f47be029e63b362266e1cdc0fc59149ec39cc735"

def moteur():
    chemin = D/"cible"/"ctranslate2"
    if not chemin.is_dir() or chemin.resolve()!=chemin:
        raise OSError("Moteur facultatif absent")
    h = hashlib.sha256()
    for f in sorted(chemin.rglob("*")):
        if f.resolve()!=f or f.is_symlink():
            raise OSError("Module redirigé")
        if f.is_file() and "__pycache__" not in f.parts:
            h.update((f.relative_to(chemin).as_posix()+"\n").encode())
            with f.open("rb") as src:
                h.update(hashlib.file_digest(src,"sha256").digest())
    if h.hexdigest()!=EMPREINTE:
        raise ValueError("Module CTranslate2 incohérent")
    return chemin

def installer_moteur(python=None):
    import subprocess,sys,os,platform
    if (os.name!="nt" or sys.version_info[:2]!=(3,11)
            or platform.machine().upper() not in ("AMD64","X86_64")):
        raise OSError("Composant prévu pour Windows x64 avec Python 3.11")
    cible=D/"cible"
    if cible.exists():
        moteur()
        return
    if cible.resolve()!=cible or cible.is_symlink():
        raise OSError("Dossier non conforme")
    temporaire=D/"temp"
    if temporaire.resolve()!=temporaire or temporaire.is_symlink():
        raise OSError("Dossier temporaire non conforme")
    temporaire.mkdir(exist_ok=True)
    env=dict(os.environ,TEMP=str(temporaire),TMP=str(temporaire),TMPDIR=str(temporaire),
             PIP_NO_INPUT="1",PIP_DISABLE_PIP_VERSION_CHECK="1",PIP_CONFIG_FILE=os.devnull)
    commande=[str(python or sys.executable),"-IB","-X","utf8","-m","pip","--isolated","--disable-pip-version-check",
              "install","--index-url","https://pypi.org/simple","--target",str(cible),
              "--no-input","--no-cache-dir","--no-compile","--only-binary",":all:",
              "--no-deps","--require-hashes","--requirement","-"]
    # Un fichier borné évite la lecture d’un manifeste modifié ou d’un dépôt tiers.
    f=temporaire/"ctranslate2-4.9.4.txt"
    ligne=f"ctranslate2==4.9.4 --hash=sha256:{ROUE}\n"
    if f.is_symlink() or f.resolve()!=f:
        raise OSError("Manifeste non conforme")
    if not f.exists():
        with f.open("x",encoding="ascii") as p:
            p.write(ligne)
    if f.read_text("ascii")!=ligne:
        raise OSError("Manifeste non conforme")
    commande[-1]=str(f)
    subprocess.run(commande,cwd=str(D),env=env,check=True,
                   creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    moteur()

def dossier(modele, recuperer=False):
    version, data = SOURCES[modele]
    cible = D / "modeles" / modele
    if cible.resolve() != cible or cible.is_symlink():
        raise OSError("Répertoire redirigé")
    if recuperer:
        cible.mkdir(parents=True,exist_ok=True)
    for n, (taille, sha) in {**COMMUN, **data}.items():
        f = cible / n
        if f.resolve()!=f or f.is_symlink():
            raise OSError("Redirection de fichier interdite")
        if complet(f,taille,sha):
            continue
        if not recuperer or f.exists():
            raise ValueError("Poids manquant ou signature inattendue pour " + n)
        import tempfile
        with tempfile.TemporaryDirectory(prefix="chargement-",dir=cible) as rep:
            temp=Path(rep)/n
            route = 'resolve' if n.endswith('bin') else 'raw'
            url = f"https://huggingface.co/Systran/faster-whisper-{modele}/{route}/{version}/{n}"
            print("Téléchargement", n, taille, flush=True)
            with urlopen(Request(url, headers={"User-Agent":"Cuenima/2.0"}),timeout=40) as source, temp.open("xb") as out:
                if urlparse(source.url).scheme != 'https':
                    raise OSError("Source non HTTPS")
                while True:
                    b = source.read(2**20)
                    if not b:
                        break
                    if out.tell()+len(b)>taille:
                        raise OSError("Taille inattendue")
                    out.write(b)
            if not complet(temp,taille,sha):
                raise ValueError("Signature inattendue pour " + n)
            temp.rename(f)
    return cible

if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("modele",choices=SOURCES)
    p.add_argument("--telecharger",action="store_true")
    args = p.parse_args()
    if args.telecharger:
        installer_moteur()
    print(moteur(),"vérifié")
    print(dossier(args.modele,args.telecharger),"vérifié")
