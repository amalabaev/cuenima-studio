"""Inventaire hors ligne du studio français. L'aide documente l'option de téléchargement explicite."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import stat
import sys
from email.parser import BytesHeaderParser

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LIB = {"moteur": ".analyse/voix-locales/env/Lib/site-packages", "qwen": ".analyse/qwen-tts/lib"}
VENV = ".analyse/voix-locales/env"
PROFILES = {"rapide": ["qwen", "ctc"], "bilingue": ["qwen", "ctc", "ctc_en"],
            "qwen": ["qwen", "ctc", "regie"],
            "studio": ["qwen", "ctc", "regie", "vox"], "tout": ["qwen", "ctc", "ctc_en", "regie", "vox", "design"]}
CHECKSUMS = {
    "modeles.json": "8ca2c3edac18dbee0e5c06700c93805adaf7ebdc35fa58296e9c56a9457d997f",
    "outils.json": "5595fedb64437a5c3c9ef3087005739d50627183d993fd1e69186a0eee3403cf",
    "paquets.json": "db000f382b91146ba008aeddaed4cf314031c4b708a2b3741ea71ec5c88d71cb"
}

class Refus(Exception):
    pass

def need(ok, message):
    if not ok:
        raise Refus(str(message))

def normal(name):
    return re.sub(r"[-_.]+", "-", name).lower()

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def inside(base, rel):
    """Chemins du catalogue uniquement. Refuser aussi jonctions et flux NTFS."""
    parts = rel.split("/")
    need(parts and all(x and x not in (".", "..") and not PureWindowsPath(x).is_reserved()
                       and not any(ord(c) < 32 or c in '\\:*?"<>|' for c in x)
                       and x.rstrip(" .") == x for x in parts), "Chemin non autorisé")
    p = base
    for part in parts:
        p /= part
        try:
            s = p.lstat()
        except FileNotFoundError:
            continue
        need(not stat.S_ISLNK(s.st_mode) and not getattr(s, "st_file_attributes", 0) & 1024,
             f"Lien ou jonction refusé pour {p.name}")
    return p

def info_dirs(base):
    if not base.is_dir():
        return {}
    found = {}
    for p in base.iterdir():
        if p.suffix.lower() not in (".dist-info", ".egg-info"):
            continue
        p = inside(base, p.name)
        if not p.is_dir():
            continue
        meta = inside(p, "METADATA" if p.suffix.lower() == ".dist-info" else "PKG-INFO")
        if not meta.is_file():
            continue
        with meta.open("rb") as f:
            msg = BytesHeaderParser().parsebytes(f.read(65536))
        name = normal(msg.get("Name", ""))
        if not name:
            continue
        need(name not in found, "Dossier en double pour le paquet " + name)
        found[name] = (p, msg["Version"])
    return found

def fingerprint(base, directory, name):
    """Arbre installé, hors lanceurs dépendant du chemin et métadonnées créées par pip."""
    if name == "sox":
        paths = ["sox/" + p.name for p in inside(base, "sox").glob("*.py")]
    else:
        rec = inside(base, directory.name + "/RECORD")
        need(rec.is_file() and rec.stat().st_size < 16_000_000, f"RECORD absent pour {name}")
        with rec.open(encoding="utf8", newline="") as f:
            paths = []
            for row in csv.reader(f):
                need(bool(row) and bool(row[0]), "Entrée vide dans RECORD pour " + name)
                key = row[0].replace("\\", "/")
                top = key.partition("/")[0]
                if (top in ("..", "bin", "Scripts") or top.endswith((".dist-info", ".egg-info"))
                        or "__pycache__" in key or key.endswith((".pyc", ".pyo"))):
                    continue
                paths.append(key)
    need(paths and len(set(paths)) == len(paths), "Liste invalide pour " + name)
    h = hashlib.sha256()
    size = 0
    # Les données sont lues en flux. Les sous-répertoires partagés ne sont contrôlés qu'une fois.
    seen = {"": base}
    for key in sorted(paths):
        sub, _, file = key.rpartition("/")
        if sub not in seen:
            seen[sub] = inside(base, sub)
        p = inside(seen[sub], file)
        need(p.is_file(), f"Fichier manquant dans {name} ({key})")
        n = p.stat().st_size
        h.update(f"{key}\0{n}\0{digest(p)}\n".encode("utf8"))
        size += n
    return {"files": len(paths), "bytes": size, "sha256": h.hexdigest()}

def manifest(name):
    raw = inside(HERE, name).read_bytes().replace(b"\r\n", b"\n")
    need(hashlib.sha256(raw).hexdigest() == CHECKSUMS[name], "Catalogue changé ou incomplet — " + name)
    return json.loads(raw)

def choose(args, models):
    selected = []
    def add(name):
        if name not in selected:
            for dep in models[name]["requires"]:
                add(dep)
            selected.append(name)
    for key in args.modeles or PROFILES[args.profil or "studio"]:
        add(key)
    return selected

def source_json(model):
    """Recréer le relevé de provenance attendu par l'interface VoxCPM2 et le calage."""
    rows = []
    for f in model["files"]:
        row = {"rfilename":f["path"], "blobId":f["git_blob"], "size":f["bytes"]}
        if "lfs_pointer_bytes" in f:
            row["lfs"] = {"sha256":f["sha256"], "size":f["bytes"], "pointerSize":f["lfs_pointer_bytes"]}
        rows.append(row)
    obj = {"repo": model["repo"], "revision": model["revision"], "files": rows}
    data = json.dumps(obj, indent=2).replace("\n", "\r\n").encode("ascii")
    need(hashlib.sha256(data).hexdigest() == model["generated_source_sha256"], "Provenance non conforme")
    return data

def targets(model):
    for f in model["files"]:
        yield inside(ROOT, model["folder"] + "/" + f["path"]), f, None
    if "generated_source_sha256" in model:
        data = source_json(model)
        yield (inside(ROOT, model["folder"] + "/source.json"),
               {"path":"source.json", "bytes":len(data), "sha256":model["generated_source_sha256"]}, data)

def status(path, info, deep):
    if not path.exists():
        return "absent"
    if not path.is_file() or path.stat().st_size != info["bytes"]:
        return "format ou taille"
    return "SHA-256" if deep and digest(path) != info["sha256"] else ""

def verify_models(keys, models, deep):
    bad = 0
    for key in keys:
        model = models[key]
        problems = []
        print(f"{model['repo']}  {model['total_bytes']/1e9:.3f} Go", flush=True)
        for p, f, _ in targets(model):
            what = status(p, f, deep)
            if what:
                problems.append(f"{f['path']} ({what})")
        bad += len(problems)
        print("  " + (", ".join(problems) if problems else "OK"))
    return bad

def verify_packages(packages, deep):
    """Inspecter l'environnement sans activer Python, torch, les .pth ou les moteurs."""
    bad = 0
    cfg = inside(ROOT, VENV + "/pyvenv.cfg")
    exe = inside(ROOT, VENV + "/Scripts/python.exe")
    if cfg.is_file() and exe.is_file():
        text = cfg.read_text("utf-8-sig")
        match = re.search(r"(?mi)^version *= *(\S+)", text)
        v = match[1] if match else "?"
        print(f"Python du studio {v} / référence {packages['python']['python_full_version']}")
        if not v.startswith("3.11.") or not re.search(r"(?mi)^include-system-site-packages *= *false", text):
            bad += 1
            print("  Environnement CPython 3.11 isolé attendu.")
        with exe.open("rb") as f:
            f.seek(0x3C)
            off = int.from_bytes(f.read(4), "little")
            f.seek(off)
            if f.read(6) != b"PE\0\0d\x86":
                bad += 1
                print("  Lanceur Python Windows x64 non reconnu.")
        # Le chemin de l’interpréteur externe n’est jamais suivi.
        if not re.search(r"(?mi)^home *= *\S+", text):
            print("  Champ home manquant dans pyvenv.cfg.")
            bad += 1
    else:
        print("  Environnement absent ou incomplet — " + VENV)
        bad += 1
    for group, folder in LIB.items():
        base = inside(ROOT, folder)
        index = info_dirs(base)
        expected = [(k, r) for k, r in packages["distributions"].items()
                    if r["group"] == group and not r["bootstrap"]]
        if not index:
            print(f"  {folder} absent ou vide ({len(expected)} paquets attendus)")
            bad += len(expected)
            continue
        good = 0
        if deep:
            total = sum(r["installed"]["bytes"] for _,r in expected)
            print(f"  {folder}  {total/1e9:.3f} Go à lire", flush=True)
        for name, rec in expected:
            if name not in index or index[name][1] != rec["version"]:
                print(f"  {name}=={rec['version']} attendu, trouvé {index.get(name, (None,'absent'))[1]}")
                continue
            directory = index[name][0]
            try:
                if deep and name != "sox":
                    meta = inside(base, directory.name + "/METADATA")
                    if digest(meta) != rec["metadata_sha256"]:
                        print("  Métadonnées différentes — " + name)
                        continue
                if deep and fingerprint(base, directory, name) != rec["installed"]:
                    print("  Empreinte des fichiers du paquet différente — " + name)
                    continue
            except (Refus, OSError, csv.Error) as error:
                print(f"  {name} — {error}")
                continue
            good += 1
        print(f"  {folder}  {good}/{len(expected)} conformes", flush=True)
        bad += len(expected) - good
    return bad

def safe_redirects():
    import urllib.request as http
    from urllib.parse import urlsplit
    class HttpsHF(http.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            u = urlsplit(newurl)
            h = u.hostname or ""
            need(u.scheme == "https" and not u.username and not u.password and u.port in (None, 443)
                 and (h in {"huggingface.co", "hf.co"} or h.endswith((".hf.co", ".huggingface.co"))),
                 "Redirection hors des domaines HTTPS de Hugging Face")
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    return http.build_opener(HttpsHF())

def promote(tmp, dest):
    need(not dest.exists(), "Le fichier existe déjà — " + dest.name)
    if os.name == "nt":
        tmp.rename(dest)  # Pas d’écrasement sous Windows.
    else:
        os.link(tmp, dest)
        tmp.unlink()

def fetch(model, info, path, generated, opener=None):
    """Effectuer uniquement une demande de fichier immuable du catalogue, en flux."""
    import urllib.request as http
    from urllib.parse import quote
    path.parent.mkdir(parents=True, exist_ok=True)
    need(inside(ROOT, model["folder"] + "/" + info["path"]) == path and not path.exists(),
         "Destination indisponible ou modifiée")
    tmp = inside(path.parent, path.name + ".part-" + info["sha256"][:12])
    total = info["bytes"]
    if tmp.exists():
        need(tmp.is_file() and tmp.stat().st_nlink == 1 and tmp.stat().st_size <= total,
             "Fichier temporaire non conforme — " + tmp.name)
    start = tmp.stat().st_size if tmp.exists() else 0
    if start < total and generated is not None:
        need(not tmp.exists(), "Provenance temporaire incomplète — " + tmp.name)
        with tmp.open("xb") as f:
            f.write(generated)
    elif start < total:
        url = ("https://huggingface.co/" + model["repo"] + "/resolve/" + model["revision"] + "/"
               + quote(info["path"]) + "?download=true")
        headers = {"Accept-Encoding":"identity", "User-Agent":"StudioVocal/1.0"}
        if start:
            headers["Range"] = f"bytes={start}-"
        reader = opener or safe_redirects()
        with reader.open(http.Request(url, headers=headers), timeout=90) as r:
            if start or r.status == 206:
                need(r.status == 206 and r.headers.get("Content-Range") == f"bytes {start}-{total-1}/{total}",
                     "Reprise incorrecte. La copie temporaire est conservée.")
            else:
                need(r.status == 200, "Réponse HTTP inattendue")
            size = r.headers.get("Content-Length")
            need(size is None or int(size) == total-start, "Longueur HTTP incorrecte")
            sofar = start
            with tmp.open("ab" if tmp.exists() else "xb") as f:
                while block := r.read(1048576):
                    sofar += len(block)
                    need(sofar <= total, "Taille supérieure au catalogue")
                    f.write(block)
    need(not status(tmp, info, True), "Contrôle échoué. Fichier temporaire conservé — " + tmp.name)
    promote(tmp, path)

def retrieve(keys, models, confirmed):
    missing = []
    for key in keys:
        m = models[key]
        print(f"{m['repo']}  {m['revision']}", flush=True)
        for p, f, data in targets(m):
            result = status(p, f, True)
            if result == "absent":
                missing.append((m, f, p, data))
            else:
                need(not result, f"{p.name} différent de la révision attendue. Aucune écriture.")
    amount = sum(f["bytes"] for _, f, _, data in missing if data is None)
    print(f"À récupérer au maximum {amount/1e9:.3f} Go. {len(missing)} fichiers à préparer.")
    if not confirmed:
        print("Simulation hors ligne. L’option --telecharger est nécessaire pour lancer la récupération.")
        return
    need(shutil.disk_usage(ROOT).free >= amount, "Espace disque insuffisant pour la sélection")
    for m, f, p, data in missing:
        print(m["repo"], f["path"], flush=True)
        fetch(m, f, p, data)
    print("Tous les fichiers de la sélection sont conformes.")

def requirement_sets(packages, tools):
    entries = packages["distributions"]
    wheels = {k: v for k, v in entries.items() if not v["bootstrap"] and k not in ("sox", "packaging")}
    return {
        "construction": dict(tools, packaging=entries["packaging"]),
        "moteur": {k: v for k, v in wheels.items() if v["group"] == "moteur"},
        "qwen": {k: v for k, v in wheels.items() if v["group"] == "qwen"},
        "sox": {"sox": entries["sox"]},
    }

def lock_text(items):
    lines = ["# Windows x64 / CPython 3.11. Voir LIRE-MOI.md avant toute installation."]
    for k, v in sorted(items.items()):
        a = v["archive"]
        need(a["url"].startswith(("https://files.pythonhosted.org/",
             "https://download-r2.pytorch.org/", "https://download.pytorch.org/"))
             and re.fullmatch(r"[0-9a-f]{64}", a["sha256"]), "Origine de paquet invalide")
        lines.append(f"# {k}=={v['version']}  {v['license']}")
        lines.append(f"{k} @ {a['url']} --hash=sha256:{a['sha256']}")
    return "\n".join(lines) + "\n"

def check_locks(packages):
    sets = requirement_sets(packages, manifest("outils.json"))
    total = 0
    files = {}
    for name, items in sets.items():
        p = inside(HERE, f"requirements-{name}.txt")
        need(p.read_text("utf8") == lock_text(items), "Fichier d’installation modifié — " + p.name)
        files[name] = p
        total += sum(v["archive"]["bytes"] for v in items.values())
    return files, total

def install(packages, confirmed, runner=None):
    """Opération indépendante des modèles. Uniquement dans une copie sans environnement existant."""
    import subprocess
    files, total = check_locks(packages)
    print(f"59 paquets et 3 outils, {total/1e9:.3f} Go d’archives.")
    print("Le module Python sox est fourni en sources. Son installation exécutera sa procédure de construction.")
    if not confirmed:
        for rel in (VENV, LIB["qwen"]):
            folder = inside(ROOT, rel)
            if folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
                print(f"  {rel} contient déjà des fichiers. Installation impossible dans cette copie.")
        print("Simulation hors ligne. --installer crée un environnement neuf avec les archives officielles.")
        return
    need(os.name == "nt" and sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 11)
         and sys.maxsize > 2**32 and "amd64" in sys.version.lower(), "CPython 3.11 Windows x64 requis")
    target = inside(ROOT, VENV)
    overlay = inside(ROOT, LIB["qwen"])
    for folder in (target, overlay):
        need(not folder.exists() or folder.is_dir() and not any(folder.iterdir()),
             "Dossier existant laissé intact — " + str(folder.relative_to(ROOT)))
    need(shutil.disk_usage(ROOT).free >= 12 * 2**30, "Prévoir 12 Gio libres pour cette installation")
    temp = inside(ROOT, ".analyse/jeu-vocal/temp/installation")
    temp.mkdir(exist_ok=True, parents=True)
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith(("PIP_", "PYTHON"))}
    env.update(TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp), XDG_CACHE_HOME=str(temp),
               PIP_CONFIG_FILE=os.devnull, PIP_DISABLE_PIP_VERSION_CHECK="1", PYTHONNOUSERSITE="1",
               PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", CUDA_VISIBLE_DEVICES="-1")
    runner = runner or subprocess.run
    def execute(cmd):
        runner(cmd, cwd=ROOT, env=env, check=True, stdin=subprocess.DEVNULL)
    # Le mode isolé ignore PYTHONUTF8, y compris sur un Windows utilisant CP1251.
    python_flags = ["-I", "-B", "-X", "utf8"]
    execute([sys.executable, *python_flags, "-m", "venv", "--copies", str(target)])
    py = str(inside(ROOT, VENV + "/Scripts/python.exe"))
    pip = [py, *python_flags, "-m", "pip", "--no-input", "--disable-pip-version-check",
           "--no-cache-dir", "install", "--no-deps", "--no-index", "--no-compile", "--require-hashes"]
    if not sys.stdout.isatty():
        pip += ["--progress-bar", "off"]
    for name, requirements in files.items():
        print("Installation du groupe " + name, flush=True)
        cmd = pip + (["--no-build-isolation"] if name == "sox" else ["--only-binary=:all:"])
        if name in ("qwen", "sox"):
            cmd += ["--target", str(overlay)]
        execute(cmd + ["-r", str(requirements)])
    need(verify_packages(packages, True) == 0, "Vérification des paquets non concluante.")

def parse(argv=None):
    ap = argparse.ArgumentParser(description="Studio vocal — dépendances de base de cette copie locale.",
        allow_abbrev=False)
    ap.add_argument("action", nargs="?", choices=("verifier", "modeles", "paquets"), default="verifier")
    select = ap.add_mutually_exclusive_group()
    select.add_argument("--profil", choices=PROFILES, help="Sélection du studio. Profil studio par défaut.")
    select.add_argument("--modeles", choices=("qwen","regie","vox","ctc","ctc_en","design"), nargs="+",
                        help="Un ou plusieurs modèles pris individuellement.")
    scope = ap.add_mutually_exclusive_group()
    scope.add_argument("--paquets-seuls", action="store_true")
    scope.add_argument("--modeles-seuls", action="store_true")
    ap.add_argument("--express", action="store_true", help="Se limiter aux tailles et aux versions.")
    ap.add_argument("--telecharger", action="store_true", help="Action modeles uniquement, accès à Hugging Face.")
    ap.add_argument("--installer", action="store_true", help="Action paquets uniquement, création d’un venv neuf.")
    a = ap.parse_args(argv)
    if a.telecharger and (a.action != "modeles" or not (a.profil or a.modeles)):
        ap.error("--telecharger exige l’action modeles et une sélection explicite")
    if a.installer and a.action != "paquets":
        ap.error("--installer exige l’action paquets")
    if a.action != "verifier" and (a.express or a.paquets_seuls or a.modeles_seuls):
        ap.error("Options de contrôle réservées à l’action verifier")
    if (a.action == "paquets" or a.paquets_seuls) and (a.profil or a.modeles):
        ap.error("Une sélection de modèles ne s’applique pas aux paquets")
    return a

def main(argv=None):
    args = parse(argv)
    need(HERE.parent.name == "jeu-vocal" and HERE.parent.parent.name == ".analyse",
         "Conserver le script sous .analyse/jeu-vocal/distribution_base")
    if args.action == "paquets":
        install(manifest("paquets.json"), args.installer)
        return 0
    if not args.paquets_seuls:
        model_catalog = manifest("modeles.json")
        selected = choose(args, model_catalog)
        if args.action == "modeles":
            retrieve(selected, model_catalog, args.telecharger)
            return 0
    if not args.modeles_seuls:
        package_catalog = manifest("paquets.json")
        check_locks(package_catalog)
    print("Contrôle local hors ligne", "des tailles et versions" if args.express else "avec SHA-256", flush=True)
    bad = 0
    if not args.paquets_seuls:
        bad += verify_models(selected, model_catalog, not args.express)
    if not args.modeles_seuls:
        bad += verify_packages(package_catalog, not args.express)
    print(f"Écarts avec l’inventaire ({bad})." if bad else "Inventaire conforme.")
    print("Aucun test GPU, d’inférence ou de qualité vocale.")
    return 1 if bad else 0

if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
        sys.stderr.reconfigure(errors="replace")
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("Interruption demandée.", file=sys.stderr)
        raise SystemExit(130)
    except Refus as err:
        print("Arrêt — " + str(err), file=sys.stderr)
        raise SystemExit(2)
    except Exception as exc:
        # Ne pas journaliser les liens temporaires signés de Hugging Face.
        print("Échec — " + type(exc).__name__, getattr(exc, "code", ""), file=sys.stderr)
        raise SystemExit(2)
