"""Mesurer une prise locale et imprimer du JSON sur la sortie standard."""
from __future__ import annotations

import argparse
import json

from . import analyser, profiler


def main():
    p = argparse.ArgumentParser(
        description="Mesurer une réplique isolée de 24 s au plus. Aucun accès réseau.")
    p.add_argument("audio", help="Fichier audio local.")
    p.add_argument("-r", "--reference", action="append", default=[], metavar="WAV",
                   help="Autre phrase ordinaire de la même voix. Répéter l’option pour chaque prise.")
    p.add_argument("--sans-evenements", action="store_true",
                   help="Calcul acoustique seul, sans le modèle d’événements.")
    args = p.parse_args()
    try:
        profil = profiler(args.reference) if args.reference else None
        resultat = analyser(args.audio, profil, evenements=not args.sans_evenements)
    except (ValueError, TypeError, OSError, RuntimeError) as e:
        p.error(str(e))
    if profil is not None:
        resultat["profil"] = profil
    print(json.dumps(resultat, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
