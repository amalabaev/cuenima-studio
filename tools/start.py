"""Local launcher. Planning and verification never start an installation."""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
STUDIO = ROOT / "studio"
A = STUDIO / ".analyse"
SRC = A / "jeu-vocal"
CPU = SRC / "atelier2/legere/demarrer.py"
ENGINE = SRC / "distribution_base/preparer.py"
PY = A / "voix-locales/env/Scripts/python.exe"
PROFILES = ("rapide", "bilingue", "qwen", "studio", "tout")


def run(script, *args):
    cmd = [sys.executable, "-I", "-B", "-S", "-X", "utf8", str(script), *args]
    subprocess.run(cmd, cwd=STUDIO, check=True)


def check():
    run(STUDIO / "controle_kit.py")
    run(STUDIO / "controle_v2.py")


def choose(fr):
    print("\nCuenima Studio    /    0.2.0-alpha.2\n")
    choices = [
        "Écouter les démos" if fr else "Listen to the demos",
        "Écrire hors connexion" if fr else "Edit offline",
        "Préparer ou ouvrir la maquette CPU" if fr else "Set up or open the CPU preview",
        "Préparer ou ouvrir Qwen sur GPU" if fr else "Set up or open Qwen on GPU",
        "Vérifier le kit hors connexion" if fr else "Check the kit offline",
        "Volumes des téléchargements" if fr else "Show download sizes",
    ]
    for n, title in enumerate(choices, 1):
        print(f"  {n}   {title}")
    print("  0   " + ("Quitter" if fr else "Quit"))
    while True:
        response = input("\n> ").strip()
        if response in tuple(str(i) for i in range(7)):
            return ("quit", "demo", "edit", "cpu", "gpu", "check", "plan")[int(response)]


def windows():
    if (sys.platform != "win32" or platform.machine().lower() not in ("amd64","x86_64")
            or sys.version_info[:2] != (3,11) or sys.maxsize < 2**32):
        raise ValueError("Windows x64 + CPython 3.11 x64 required for voice engines.")


def confirm(fr, yes):
    if yes:
        return True
    prompt = "Continuer avec les téléchargements si nécessaires ? [o/N] " if fr else "Allow downloads if needed? [y/N] "
    return input(prompt).strip().lower() in ("o","oui","y","yes")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", nargs="?", choices=("demo","edit","cpu","gpu","check","plan"))
    parser.add_argument("--profile", choices=PROFILES, default="rapide", help="GPU model selection")
    parser.add_argument("--fr", action="store_true", help="Menu en français")
    parser.add_argument("--yes", action="store_true", help="Allow first-time downloads for cpu or gpu")
    parser.add_argument("--install-only", action="store_true", help="Do not open the server after setup")
    args = parser.parse_args(argv)
    action = args.action or choose(args.fr)
    if action == "quit":
        return
    if action in ("demo", "edit"):
        target = ROOT / "demo/index.html" if action == "demo" else STUDIO / "output/Jeu-vocal/studio.html"
        print(target)
        webbrowser.open(target.as_uri())
        return
    if action == "check":
        check()
        return
    windows()
    if action == "plan":
        run(CPU, "--plan")
        run(ENGINE, "paquets")
        run(ENGINE, "modeles", "--profil", args.profile)
        return
    check()
    if action == "cpu":
        ready = CPU.with_name("cpu").is_dir()
        if not ready:
            print("Pocket TTS    540.4 MB    /    3 GiB free · libres    /    PyPI, PyTorch, Hugging Face")
            if not confirm(args.fr, args.yes):
                return
        opts = [] if ready else ["--installer"]
        if args.install_only:
            opts.append("--sans-lancer")
        run(CPU, *opts)
        return
    print("NVIDIA · CUDA 12.8 · BF16    /    PyPI + PyTorch + Hugging Face")
    if not shutil.which("nvidia-smi"):
        raise ValueError("nvidia-smi not found. Verify the NVIDIA driver or try Start.cmd cpu.")
    if not PY.is_file():
        run(ENGINE, "paquets")
    run(ENGINE, "modeles", "--profil", args.profile)
    if not confirm(args.fr, args.yes):
        return
    if not PY.is_file():
        run(ENGINE, "paquets", "--installer")
    run(ENGINE, "verifier", "--paquets-seuls")
    run(ENGINE, "modeles", "--profil", args.profile, "--telecharger")
    run(ENGINE, "verifier", "--profil", args.profile)
    if not args.install_only:
        temp = SRC / "temp"
        temp.mkdir(exist_ok=True)
        env = dict(os.environ)
        for name in ("PYTHONPATH","PYTHONHOME","CUENIMA_LEGER","CUENIMA_POCKET_FR"):
            env.pop(name, None)
        env.update(TMP=str(temp), TEMP=str(temp), TMPDIR=str(temp), PYTHONNOUSERSITE="1",
                   PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
        subprocess.run([str(PY), "-B", "-u", "serveur.py"], cwd=SRC, env=env, check=True)


if __name__ == "__main__":
    # Redirected Windows output may inherit a code page without French glyphs.
    if hasattr(sys.stdout, "reconfigure") and sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError, EOFError, KeyboardInterrupt) as e:
        print("Stopped · Arrêt", str(e), file=sys.stderr)
        raise SystemExit(1)
