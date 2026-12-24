"""Calcul local dans le processus de préécoute, sans toucher à l'environnement Python du studio."""
from __future__ import annotations

import ctypes
import functools
import json
import os
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from .catalogue import ICI, SR, STUDIO, CONFIG, activer_lib, diagnostic, emplacements
from .parole import MOTS

_VERROU = threading.Lock()
TEMPERATURE = {"conversation": .295, "confidence": .245, "tendre": .268, "ironique": .322,
               "sourire": .345, "doute": .30, "agacement": .323, "appel": .305,
               "fragile": .285, "retenue": .232, "professionnel": .235, "surprise": .36}


def memoire():
    if os.name == "nt":
        class Etat(ctypes.Structure):
            _fields_ = [("longueur", ctypes.c_uint32), ("taux", ctypes.c_uint32)] + [
                (nom, ctypes.c_uint64) for nom in ("total", "libre", "pf", "apf", "v", "av", "ext")]
        etat = Etat()
        etat.longueur = ctypes.sizeof(etat)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(etat)):
            raise RuntimeError("Mesure de la mémoire indisponible.")
        return int(etat.libre // 1048576)
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_AVPHYS_PAGES") // 1048576
    except (OSError, ValueError, AttributeError):
        return None


def verifier(marge=750):
    if (STUDIO / "STOP").exists():
        raise InterruptedError("Arrêt demandé dans le studio.")
    libre = memoire()
    if libre is not None and libre < marge:
        raise RuntimeError(f"Mémoire insuffisante pour la préécoute ({libre} Mio disponibles).")


@contextmanager
def exclusif(temp):
    """Une prise à la fois, également entre deux lancements indépendants du studio."""
    with _VERROU:
        temp.mkdir(exist_ok=True, parents=True)
        with (temp / "esquisse.lock").open("a+b") as f:
            try:
                if os.name == "nt":
                    import msvcrt
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise RuntimeError("Une autre préécoute est en cours.") from exc
            yield


def environnement(temp):
    # Le studio lance ce module dans son propre processus. Pas de chdir.
    temp.mkdir(exist_ok=True, parents=True)
    sys.dont_write_bytecode = True
    for cle in ("TEMP", "TMP", "TMPDIR", "HF_HOME", "TORCH_HOME", "XDG_CACHE_HOME",
                "MPLCONFIGDIR", "PIP_CACHE_DIR", "NUMBA_CACHE_DIR", "CUDA_CACHE_PATH",
                "TORCHINDUCTOR_CACHE_DIR", "TRITON_CACHE_DIR"):
        os.environ[cle] = str(temp)
    tempfile.tempdir = str(temp)
    os.environ.update(CUDA_VISIBLE_DEVICES="-1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
                      PYTHONDONTWRITEBYTECODE="1", TOKENIZERS_PARALLELISM="false",
                      OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
                      NUMEXPR_NUM_THREADS="1", RAYON_NUM_THREADS="1",
                      POCKET_TTS_SAVE_WEIGHTS="0", DEBUG_MIMI="0")


def importer(torch):
    # Pocket 4.0.1 charge le compilateur de PyTorch via le décorateur d'une
    # routine réservée à l'entraînement. En processus isolé, appliquer ce
    # décorateur au premier usage de la routine. Restaurer PyTorch aussitôt.
    if threading.active_count() > 1 or "torch._dynamo" in sys.modules or "pocket_tts" in sys.modules:
        from pocket_tts import TTSModel
        return TTSModel
    original = torch.compiler.disable

    def differe(fn):
        if fn.__module__ != "pocket_tts.modules.attention" or fn.__name__ != "_cached_causal_mask":
            return original(fn)
        decorateur = None

        @functools.wraps(fn)
        def appliquer(*args, **options):
            nonlocal decorateur
            if decorateur is None:
                decorateur = original(fn)
            return decorateur(*args, **options)
        return appliquer

    try:
        torch.compiler.disable = differe
        from pocket_tts import TTSModel
    finally:
        torch.compiler.disable = original
    return TTSModel


class Calcul:
    def __init__(self, ressources=None, temporaire=None):
        self.ressources = ressources
        self.temp = Path(temporaire or ICI / "_temp").resolve()
        self.modele = None
        self.etats = {}
        self.chargement_s = 0.

    def charger(self):
        if self.modele is not None:
            return
        debut = time.perf_counter()
        verifier(1680)
        environnement(self.temp)
        bilan = diagnostic(self.ressources, complet=True)
        if not bilan["pret"]:
            raise RuntimeError(" ".join(bilan["erreurs"]))
        self.voix = bilan["voix"]
        self.fichiers, lib = emplacements(self.ressources)
        if lib is None or str(lib) != bilan["lib"]:
            raise RuntimeError("La bibliothèque de préécoute a changé pendant la vérification.")
        activer_lib(lib)
        import torch
        TTSModel = importer(torch)
        # Deux étapes simultanées dans Pocket (génération, décodage), un fil chacune.
        torch.set_num_threads(1)
        if torch.get_num_interop_threads() != 1:
            torch.set_num_interop_threads(1)
        import yaml
        config = yaml.safe_load((lib / CONFIG).read_text("utf8"))
        config["weights_path"] = str(self.fichiers["model.safetensors"])
        config["weights_path_without_voice_cloning"] = None
        config["flow_lm"]["lookup_table"]["tokenizer_path"] = str(self.fichiers["tokenizer.json"])
        # Données locales absolues. Aucun essai de chargement du modèle avec clonage.
        with tempfile.TemporaryDirectory(dir=self.temp) as tmp:
            cfg = Path(tmp) / "fr.yaml"
            cfg.write_text(json.dumps(config, ensure_ascii=False), "utf8")
            quantifie = bool({"fbgemm", "x86"} & set(torch.backends.quantized.supported_engines))
            modele = TTSModel.load_model(config=cfg, quantize=quantifie)
        modele.has_voice_cloning = False
        modele.eval()
        modele.max_decoder_frames_per_call = 1  # Quantité déterministe, indépendante de la charge.
        if modele.device.type != "cpu" or modele.sample_rate != SR:
            raise RuntimeError("Le moteur doit produire du 24 kHz sur processeur.")
        self.torch, self.modele = torch, modele
        self.precision = "int8" if quantifie else "float32"
        self.chargement_s = round(time.perf_counter() - debut, 6)

    def _generer(self, voix, texte, seed, temperature, suite):
        if voix not in self.voix:
            raise RuntimeError(f"Le profil local {voix} manque ou a été modifié.")
        if voix not in self.etats:
            self.etats[voix] = self.modele.get_state_for_audio_prompt(self.fichiers[voix + ".safetensors"])
        morceaux = []
        self.modele.temp = temperature
        # Ne jamais appeler torch.manual_seed, qui touche également les générateurs GPU.
        self.torch.random.default_generator.manual_seed(seed)
        arret = threading.Event()
        debut = time.perf_counter()
        with self.torch.no_grad():
            for morceau in self.modele.generate_audio_stream(
                    self.etats[voix], texte, frames_after_eos=suite, stop=arret):
                if not morceaux:
                    premier = time.perf_counter() - debut
                morceaux.append(morceau)
                if len(morceaux) % 12 == 0 and (STUDIO / "STOP").exists():
                    arret.set()
        if arret.is_set():
            raise InterruptedError("Arrêt demandé dans le studio.")
        if not morceaux:
            raise RuntimeError("Le moteur n’a rendu aucun son.")
        return self.torch.cat(morceaux).numpy().reshape(-1), premier

    def synthetiser(self, r):
        # Le verrou reste commun si deux tâches demandent des dossiers
        # temporaires différents pour leurs bibliothèques.
        with exclusif(ICI / "_temp"):
            self.charger()
            from .son import assembler, bornes, nettoyer

            debut = time.perf_counter()
            parties, graines, alertes = [], [], []
            essais = 0
            for k, texte in enumerate(r.parties):
                verifier()
                n = len(MOTS.findall(texte))
                temp = .27 if r.hum else TEMPERATURE[r.ton]
                if not r.hum and n <= 2:
                    temp = min(temp, .26)
                suite = 5 if n <= 2 else (4 if n <= 4 else 3)
                seed = r.seed(k)
                for tentative in range(2):
                    y, latence = self._generer(r.voix, texte, seed, temp, suite)
                    if not essais:
                        premiere = latence
                    essais += 1
                    try:
                        a, b, _ = bornes(y)
                    except ValueError:
                        if tentative:
                            raise
                        seed = r.seed(k, 1)
                        continue
                    duree = (b-a) / SR
                    coupe = len(y)-b < .026 * SR
                    atypique = duree < max(.075, .070 * n) or (n <= 2 and duree > .775 * n + .25)
                    if not (coupe or atypique):
                        break
                    if tentative:
                        alertes.append("Fin à vérifier." if coupe else "Durée de parole inhabituelle.")
                    elif coupe:
                        suite += 5
                    else:
                        seed = r.seed(k, 1)
                parties.append(nettoyer(y, r))
                graines.append(seed)
            wav, meta = assembler(parties, r)
            meta.update(seed=graines[0], graines=graines, essais=essais, alertes=alertes,
                        premier_bloc_s=round(premiere, 5), precision=self.precision,
                        synthese_s=round(time.perf_counter() - debut, 6))
            return wav, meta
