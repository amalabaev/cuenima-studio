"""Contrôler les fonctions V2 dans le kit extrait. Aucun son créé, aucun moteur chargé."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
SRC = ROOT / ".analyse" / "jeu-vocal"


def exiger(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(ROOT), str(SRC)]
    from atelier2 import expression, jeu, tempo
    from atelier2.esquisse.parole import preparer
    from atelier2.esquisse.catalogue import DEFAUT
    from atelier2.imports import MAX_OCTETS
    exiger(expression.diagnostic()["pret"], "Palette de jeu V2 absente ou modifiée.")
    with zipfile.ZipFile(expression.FICHIER) as z:
        exiger(sorted(z.namelist()) == ["couches.npy", "noms.npy", "suivi.npy"]
               and z.testzip() is None, "Contenu inattendu dans la palette.")
    exiger(MAX_OCTETS == 24 * 1024**2, "Configuration d’import WAV inattendue.")
    print(f"Palette vérifiée. {len(expression.NOMS)} nuances de jeu disponibles.")
    for nom in ("Exemple.json", "Exemple-jeu.json"):
        scene = json.loads((ROOT / nom).read_text(encoding="utf8"))
        avant = json.dumps(scene, sort_keys=True)
        n = len(scene["lines"])
        fiches = jeu.proposer(scene)["lines"]
        delais = tempo.proposer(scene, mode="conseil")
        exiger(len(fiches) == len(delais) == n, f"Conseils incomplets dans {nom}.")
        for l in scene["lines"]:
            entree = preparer(l)
            exiger(entree.voix == DEFAUT[l["p"]], "Voix de préécoute inattendue.")
        exiger(json.dumps(scene, sort_keys=True) == avant, "Texte modifié pendant le contrôle.")
        print(f"{nom} · {n} répliques, conseils de jeu et de rythme, préparation de la préécoute.")
    exiger(not {"torch", "onnxruntime", "pocket_tts", "voxcpm", "qwen_tts"}.intersection(sys.modules),
           "Un moteur a été chargé pendant le contrôle.")
    print("Contrôle V2 terminé. Les modèles, le matériel et la restitution sonore restent à vérifier.")


if __name__ == "__main__":
    try:
        main()
    except (ImportError, OSError, KeyError, ValueError, zipfile.BadZipFile) as exc:
        print("Contrôle V2 interrompu —", exc, file=sys.stderr)
        raise SystemExit(1)
