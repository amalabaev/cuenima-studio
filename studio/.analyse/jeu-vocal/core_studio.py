"""Cuenima Core 0.2 in Studio. One local Qwen worker, no model downloads."""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
import sys
import hashlib
import time

from garde import ROOT as X, checkpoint
from regie import read, save, safe
from atelier2 import short_lines

SDK = Path(__file__).resolve().parents[3] / "core"
FIELDS = ("language", "direction_bank", "core_seed", "core_takes", "core_retake", "core_voice", "core_short")
VOICES = {
    "ben": "Bold haircut. Wait, you did it yourself?",
    "june": "Nice parking. Wait, is that your car?",
    "leo": "Love the ringtone. Oh, that's your band?",
    "ada": "Genius. Wait, that was your plan?",
    "maya": "I just love hotel Wi-Fi. Oh, you heard that?"
}
LABELS = {
    **short_lines.LABELS,
    "neutral": "Témoin Qwen", "direct": "Prise dirigée", "accent": "Mot accentué",
    "wry": "Ironie sans accent", "standard": "Profil standard",
    "lighter": "Ironie légère", "accent-alt": "Autre accentuation",
    "wry-alt": "Autre lecture sans accent",
}


def sdk():
    # The Studio archive includes its own tested SDK alongside studio/.
    if not (SDK / "cuenima_core/__init__.py").is_file():
        raise ValueError("Dossier core manquant. Extraire le dépôt Studio entier.")
    if str(SDK) not in sys.path:
        sys.path.insert(0, str(SDK))
    import cuenima_core as core
    if Path(core.__file__).resolve().parent != SDK / "cuenima_core":
        raise ValueError("Un autre module cuenima_core est déjà chargé. Relancer le Studio.")
    return core


def required(row):
    return row.get("language", "fr") != "fr" or any(k in row for k in FIELDS[1:])


def reuse_key(row):
    """Compare effective controls, including default values from older scenes."""
    plan = sdk().Plan.from_studio(row)
    return (plan.language, plan.direction_bank, row.get("core_voice"), row.get("core_seed"),
            row.get("core_takes", 0), row.get("core_retake"), row.get("accent"),
            short_lines.enabled(row, plan))


def normalize(row, out):
    core = sdk()
    if row.get("language", "fr") not in ("fr", "en"):
        raise ValueError("Choisir fr ou en pour la langue.")
    plan = core.Plan.from_studio(row)
    if plan.direction_bank not in (("en", "en-wry") if plan.language == "en" else ("fr",)):
        raise ValueError("Profil incompatible avec la langue.")
    if "core_voice" in row and (plan.language != "en" or not isinstance(row["core_voice"], str)
                                or row["core_voice"] not in VOICES):
        raise ValueError("Choisir une voix anglaise de la liste.")
    if "core_short" in row and type(row["core_short"]) is not bool:
        raise ValueError("Le choix des répliques courtes doit être un booléen.")
    count = row.get("core_takes", 0)
    seed = row.get("core_seed", 42)
    if type(count) is not int or count not in (0, 2, 4, 6):
        raise ValueError("Choisir une lecture simple ou 2, 4 ou 6 interprétations.")
    if type(seed) is not int or not 0 <= seed <= 2147483647:
        raise ValueError("Graine attendue entre 0 et 2147483647.")
    if count:
        core.readings(plan, seed=seed, takes=count)
    if "core_retake" in row:
        target = row["core_retake"]
        if (plan.language != "en" or plan.start != "ironique" or plan.end != "excuse"
                or not plan.pivot or not plan.intensity):
            raise ValueError("La reprise demande un passage de l’ironie à la gêne sur un mot anglais.")
        if type(target) not in (float, int) or not 0 <= target <= 100:
            raise ValueError("Intensité de reprise attendue entre 0 et 100.")
        if target == (plan.reaction_intensity if plan.reaction_intensity is not None else plan.intensity):
            raise ValueError("Choisir une intensité différente pour la reprise.")
    out.update({k: row[k] for k in FIELDS if k in row})
    if out.get("core_short") is True:
        out.pop("core_short")  # Auto is the default, also for legacy scenes.
    if row.get("expression") is not None:
        out["expression"] = plan.to_studio()["expression"]


def validate(scene, preset, params):
    if not isinstance(params, dict):
        raise ValueError("Paramètres d’écoute incorrects.")
    for row in scene["lines"]:
        if preset != "core":
            if required(row):
                raise ValueError("Choisir le mode Core 0.2 pour les répliques en anglais et les auditions Core.")
            continue
        for key in ("lier", "modele_jeu", "amorce", "pilotage_vox", "contraste", "inflexions", "ecoute"):
            if row.get(key):
                raise ValueError(f"Réplique {row['i']} · retirer le réglage « {key} » en mode Core.")
        if row.get("core_voice") and row.get("jeu_air"):
            raise ValueError("Retirer le geste vocal français sur une voix anglaise.")
        if row.get("language") == "en" and row.get("accent"):
            raise ValueError("Placer le mot anglais à accentuer dans la palette Core.")
        sdk().Plan.from_studio(row)
    if preset == "core" and (params.get("imports") or params.get("conseils")):
        raise ValueError("Désactiver les variantes françaises et retirer les WAV importés en mode Core.")


def perform(api, prompt, row, reset, progress):
    """Return the originals, fallback and optional ending for one line."""
    core = sdk()
    plan = core.Plan.from_studio(row)
    seed = row.get("core_seed", 42)
    warnings = {}
    takes = []
    report = {}
    short = short_lines.enabled(row, plan)
    speakers = {}
    def collect(take):
        takes.append(take)
        progress()
    if short:
        for name, variant, trial_seed in short_lines.variants(plan, seed):
            reset(trial_seed)
            (wavs, sr), trace = core.generate(api, prompt, variant, live=False)
            if sr != 24000 or len(wavs) != 1:
                raise ValueError("Une seule prise à 24 kHz est attendue.")
            take = core.Take(core.Reading(name, variant, trial_seed), wavs[0], sr, trace)
            try:
                speakers[name] = short_lines.speaker_match(api, prompt, take)
            except short_lines.InvalidRecording:
                if name == "direct":
                    # Do not substitute an alternate and call it the original.
                    raise
                report.setdefault("skipped", []).append(name)
                progress()
                continue
            collect(take)
        # The final recommendation is only made after checking usable recordings.
        chosen = takes[0]
        report.update(short=True, pending_alignment=True)
    elif row.get("core_takes"):
        session = core.audition(api, prompt, plan, seed=seed, takes=row["core_takes"],
                                reset_seed=reset, on_take=collect)
        report = session.report()
        chosen = session.selected.take if session.selected else session.control
        for review in session.ranked:
            if not review.eligible:
                warnings[review.take.name] = "Prise écartée par le contrôle automatique."
            elif review.warnings:
                warnings[review.take.name] = "Vérifier le timbre et les silences."
        if not session.selected:
            warnings[chosen.name] = "Aucune prise validée. Témoin conservé."
    else:
        reset(seed)
        (wavs, sr), trace = core.generate(api, prompt, plan, live=bool(plan.pivot))
        if sr != 24000 or len(wavs) != 1:
            raise ValueError("Une seule prise à 24 kHz est attendue.")
        chosen = core.Take(core.Reading("direct", plan, seed), wavs[0], sr, trace)
        collect(chosen)
    preserved = 0
    parent = None
    if "core_retake" in row and chosen.name != "neutral":
        source_plan = chosen.reading.plan
        prior = source_plan.reaction_intensity
        target = row["core_retake"]
        try:
            if target == (source_plan.intensity if prior is None else prior):
                raise core.RetakeError("Selected reading already has this intensity.")
            edit = core.retake(api, prompt, chosen, reset_seed=reset, reaction_intensity=target)
        except ValueError as exc:  # Includes RetakeError and invalid candidate audio.
            report["retake_refused"] = str(exc)
            warnings[chosen.name] = "Reprise impossible à valider. Original conservé."
        else:
            parent = chosen.name
            preserved = edit.preserved_samples
            chosen = edit.take
            collect(chosen)
    result = []
    for take in takes:
        trace = asdict(take.trace) if take.trace else {}
        trace["pivot"] = take.reading.plan.pivot
        meta = dict(version=core.__version__, seed=take.reading.seed, reading=take.name,
                    label=LABELS.get(take.name, "Réaction reprise"), selected=take is chosen,
                    voice=row.get("core_voice"),
                    warning=warnings.get(take.name, ""), trace=trace)
        if short:
            meta.update(short=True, portrait=speakers[take.name],
                        performance=take.reading.plan.to_studio())
        if preserved and take is chosen:
            meta.update(preserved_samples=preserved, source=parent)
        result.append((take, meta))
    return result, report


def lot_name(ident):
    return safe(ident) + "_core"


def pending(config):
    return [l for l in config["scene"]["lines"] if str(l["i"]) not in config.get("reprises", {})]


def prompt_for(engine, ref, row):
    # Only the five synthetic clips from the public listening room are packaged.
    if "core_voice" not in row:
        return engine.prompt(ref, False)
    import soundfile as sf
    name = row["core_voice"]
    text = VOICES[name]
    if ref not in engine.prompts:
        path = X.parents[1] / "output/Jeu-vocal/interface/audio" / f"en-{name}.wav"
        engine.prompts[ref] = engine.model.create_voice_clone_prompt(
            ref_audio=sf.read(path, dtype="float32"), ref_text=text, x_vector_only_mode=False)[0]
    return engine.prompts[ref]


def fingerprints(folder, ids):
    result = {}
    for code in ids:
        for suffix in (".wav", ".json"):
            name = safe(code) + suffix
            with (folder / name).open("rb") as stream:
                result[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    return result


def verify_line(folder, index):
    ids = index["ids"]
    if (not ids or len(set(ids)) != len(ids)
            or fingerprints(folder, ids) != index.get("sha256")):
        raise ValueError("Prises Core modifiées depuis le rendu. Créer une nouvelle scène.")


def verify_choices(options):
    """Resolve the original take group, even for a copy of a copy."""
    if not options:
        raise ValueError("Groupe de prises vide.")
    name = options[0]["name"]
    lot, code = name.split("/")
    key = code.rpartition("_")[0]
    folder = X / "takes" / safe(lot)
    try:
        index = read(folder / (safe(key) + ".json"))
        if "sha256" in index:
            verify_line(folder, index)
        else:
            # Early single-take projects only signed audio + authored text
            # at alignment time. Check those records without upgrading in place.
            for item in index["ids"]:
                base = safe(item)
                info = read(folder / (base + ".json"))
                q = read(X / "qualite" / lot / (base + ".json"))
                audio = (folder / (base + ".wav")).read_bytes()
                digest = hashlib.sha256(audio + q["text"].encode()).hexdigest()
                if info["id"] != base or info["text"] != q["text"] or q["sig"] != digest:
                    raise ValueError("Ancienne prise Core modifiée depuis le rendu.")
    except (FileNotFoundError, KeyError) as exc:
        raise ValueError("Prises Core incomplètes. Créer une nouvelle scène.") from exc
    if [lot + "/" + item for item in index["ids"]] != [opt["name"] for opt in options]:
        raise ValueError("Groupe de prises Core modifié. Créer une nouvelle scène.")


def render(ident, cfg):
    from atelier import controle, etat
    from distribution import acteur
    from voix import Qwen, seed_all, write_take
    import torch
    rows = pending(cfg)
    lot = lot_name(ident)
    folder = X / "takes" / lot
    engine = None
    for index, row in enumerate(rows):
        checkpoint()
        controle(ident)
        number = row["i"]
        ref = ("en/" + row["core_voice"] if "core_voice" in row
               else acteur(cfg["scene"], row["p"])[1])
        key = f"line{number:03d}"
        done = folder / (key + ".json")
        job = dict(line=row, ref=ref, version=sdk().__version__)
        if done.is_file():
            saved = read(done)
            if saved["job"] != job:
                raise ValueError("La ligne a changé depuis la dernière lecture.")
            verify_line(folder, saved)
            continue
        if engine is None:
            engine = Qwen()
        count = 0
        authored = sdk().Plan.from_studio(row)
        total = (4 if short_lines.enabled(row, authored) else
                 1 + row.get("core_takes", 0) + int("core_retake" in row))
        def progress():
            nonlocal count
            count += 1
            # GPU limits remain per take. User pause is honoured once the
            # whole line is recorded, so resuming never discards a good group.
            checkpoint()
            etat(ident, 5 + 68 * (index + count/total) / len(rows),
                 f"Core · réplique {number} · prise {count}/{total}")
        start = time.monotonic()
        with torch.inference_mode():
            prompt = prompt_for(engine, ref, row)
            results, report = perform(engine.model, prompt, row, seed_all, progress)
        elapsed = time.monotonic() - start
        ids = []
        for k, (take, meta) in enumerate(results):
            code = key + f"_{k:02d}"
            item = dict(id=code, ref=ref, seed=meta["seed"], model="qwen", core=meta,
                        **(authored if meta.get("short") else take.reading.plan).to_studio())
            write_take(lot, item, take.samples, take.sample_rate, elapsed / len(results))
            ids.append(code)
        save(done, dict(job=job, ids=ids, report=report, sha256=fingerprints(folder, ids)))
        controle(ident)



def options(ident, row, model=None, english=(None, "missing")):
    from aligner import signature
    from atelier2.core_timing import evaluate
    sdk()
    lot = lot_name(ident)
    folder = X / "takes" / lot
    index = read(folder / f"line{row['i']:03d}.json")
    verify_line(folder, index)
    choices, measurements = [], []
    for code in index["ids"]:
        checkpoint()
        safe(code)
        audio = folder / (code + ".wav")
        info = read(audio.with_suffix(".json"))
        meta = info["core"]
        if info["text"] != sdk().Plan.from_studio(row).text:
            raise ValueError("Texte de prise inattendu.")
        if row.get("language") == "en":
            quality = evaluate(audio, info["text"], meta["trace"], english)
            meta.update(alignment=quality["alignment"], alignment_reason=quality.get("alignment_reason", ""))
        else:
            quality = model.evaluate(audio, info["text"])
        if meta.get("short"):
            import soundfile as sf
            from atelier2.short_listen import measure
            samples, sr = sf.read(audio, dtype="float32")
            measurements.append(measure(samples, sr, quality, meta["portrait"]))
        quality["sig"] = signature(audio, info["text"])
        save(X / "qualite" / lot / (code + ".json"), quality)
        alerts = [meta["warning"]] if meta["warning"] else []
        if quality["cer"] is not None and quality["cer"] > .28:
            alerts.append("Vérifier les mots prononcés.")
        choices.append(dict(name=lot + "/" + code, modele="qwen", ref=info["ref"], core=meta,
            expression=info["expression"],
            entendu=quality["heard"], cer=quality["cer"], revoir=alerts, signaux=[],
            var=len(choices), duree=round(quality["end"] - quality["start"], 4),
            ton=row["direction"]["ton"], cout=0 if meta["selected"] else 1,
            pitch=0, motifs={}, continuite={}))
    if measurements:
        from atelier2.short_listen import apply_reviews
        apply_reviews(sdk().Plan.from_studio(row).start, choices, measurements)
    return choices


def align(ident, cfg):
    from atelier import controle
    from aligner import CTC
    plan = read(X / "scenario" / (ident + ".plan.json"))
    from atelier2.english_ctc import optional
    ctc = None
    english = optional() if any(l.get("language") == "en" for l in pending(cfg)) else (None, "missing")
    groups = {}
    for row in pending(cfg):
        controle(ident)
        if row.get("language", "fr") == "fr" and ctc is None:
            ctc = CTC()
        groups[str(row["i"])] = options(ident, plan["lines"][row["i"] - 1], ctc, english)
    save(X / "studio" / (ident + "-core.json"), groups)


def montage(ident, reuse, picks):
    from continuite import recaler
    plan = read(X / "scenario" / (ident + ".plan.json"))
    groups = read(X / "studio" / (ident + "-core.json")) if len(reuse) != len(plan["lines"]) else {}
    for row in plan["lines"]:
        k = str(row["i"])
        if k in reuse:
            choices = reuse[k]["options"]
            default = reuse[k]["key"]
        else:
            choices = groups[k]
            default, = [opt["name"] for opt in choices if opt["core"]["selected"]]
        desired = (picks or {}).get(k, default)
        chosen = next((opt for opt in choices if opt["name"] == desired), None)
        if chosen is None:
            raise ValueError(f"Choix Core absent à la ligne {k}.")
        row.update(choix=chosen, options=choices)
    recaler(plan["lines"])
    return plan


if __name__ == "__main__":
    from atelier import controle_id
    task, name = sys.argv[1:]
    config = read(X / "studio" / (controle_id(name) + "-projet.json"))
    if config["preset"] != "core":
        raise ValueError("Ce projet n’utilise pas Core.")
    {"render": render, "align": align}[task](name, config)
