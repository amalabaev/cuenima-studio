"""Interface en ligne de commande. Une fiche JSON par réplique terminée."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import DEFAUT, VOIX, Esquisse, diagnostic


def _afficher(objet):
    print(json.dumps(objet, ensure_ascii=False, allow_nan=False), flush=True)


def main():
    for f in (sys.stdout, sys.stderr):
        if hasattr(f, "reconfigure"):
            f.reconfigure(encoding="utf8")
    cli = argparse.ArgumentParser(description="Préécoute française locale, une prise par réplique.")
    cli.add_argument("scene", type=Path, nargs="?", help="Scène au format JSON")
    cli.add_argument("dossier", type=Path, nargs="?", help="Dossier des prises")
    cli.add_argument("--diagnostic", action="store_true", help="Vérifier le catalogue hors ligne")
    cli.add_argument("--complet", action="store_true", help="Contrôler aussi les empreintes des fichiers")
    cli.add_argument("--cache", type=Path, help="Conserver les prises pour les réutiliser")
    cli.add_argument("--ressources", type=Path, help="Dossier autonome des poids et des voix")
    cli.add_argument("--temporaire", type=Path, help="Dossier de travail temporaire")
    cli.add_argument("--variante", type=int, default=0)
    cli.add_argument("--voix", nargs="+", metavar="RÔLE=VOIX",
                     help="Par exemple I=estelle L=paul M=caro_davy")
    args = cli.parse_args()
    if args.diagnostic:
        bilan = diagnostic(args.ressources, complet=args.complet)
        _afficher(bilan)
        return 0 if bilan["pret"] else 1
    if args.scene is None or args.dossier is None:
        cli.error("Indiquer le fichier de scène et le dossier des prises.")
    cast = {}
    for choix in args.voix or ():
        perso, _, voix = choix.partition("=")
        if perso not in DEFAUT or voix not in VOIX or perso in cast:
            cli.error("Distribution invalide. Les voix disponibles sont " + ", ".join(VOIX) + ".")
        cast[perso] = voix
    scene = json.loads(args.scene.read_text(encoding="utf-8-sig"))
    moteur = Esquisse(cache=args.cache, ressources=args.ressources, temporaire=args.temporaire)
    for fiche in moteur.scene(scene, args.dossier, voix=cast, variante=args.variante):
        _afficher(fiche)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, ImportError) as erreur:
        print(f"Préécoute interrompue. {erreur}", file=sys.stderr, flush=True)
        raise SystemExit(1)
