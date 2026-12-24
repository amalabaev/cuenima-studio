"""Prise expressive b7 facultative pour le studio, sans charger un autre modèle.

La résolution de la distribution et du fichier de référence reste celle du studio.
Le champ de scène ne permet de choisir ni un chemin audio ni une consigne libre.
"""
from __future__ import annotations
import math

if __package__:
    from . import pilotage as p
else:
    import pilotage as p


# Les noms correspondent aux étiquettes déjà présentes dans la régie.
TONS = {
    "conversation": "ton détendu, comme entre amis",
    "confidence": "à voix basse, presque un murmure",
    "tendre": "ton tendre, voix douce et chaleureuse",
    "ironique": "un brin moqueur, très sérieux en apparence",
    "sourire": "avec le sourire, en retenant un rire",
    "doute": "avec un doute dans la voix",
    "agacement": "ton posé, un peu agacé",
    "appel": "en appelant quelqu’un au loin, mots bien articulés",
    "fragile": "voix un peu tremblante, émue",
    "retenue": "ton très sobre, un peu plus grave",
    "professionnel": "ton courtois et attentif",
    "surprise": "avec une surprise spontanée dans la voix",
}
RYTHMES = {
    "coulé": "débit fluide",
    "vif": "débit vif et clair",
    "posé": "avec des pauses",
    "hésitant": "avec de petites hésitations",
}


def normaliser(valeur):
    """Lire une demande par réplique. Renvoie None si la fonction est désactivée."""
    if valeur is False or valeur is None:
        return None
    if valeur is True:
        valeur = {}
    champs = {"debut", "fin", "centre", "largeur", "methode", "france"}
    p.exiger(isinstance(valeur, dict) and not set(valeur) - champs,
             "Réglage de la prise expressive inconnu.")
    def nombre(cle, defaut):
        x = valeur.get(cle, defaut)
        p.exiger(type(x) in (float, int) and -20 <= x <= 20 and math.isfinite(x),
                 f"Valeur numérique attendue pour {cle}.")
        return float(x)
    debut = nombre("debut", .5)
    courbe = p.Courbe(debut, nombre("fin", debut), nombre("centre", .95), nombre("largeur", .6))
    methode = valeur.get("methode", "flux")
    france = valeur.get("france", False)
    p.exiger(methode in ("flux", "etats"), "Mode de pilotage VoxCPM2 inconnu.")
    p.exiger(type(france) is bool, "L’indication de français de France doit être vraie ou fausse.")
    return dict(debut=courbe.debut, fin=courbe.fin, centre=courbe.centre, largeur=courbe.largeur,
                methode=methode, france=france)


def _style(direction, opt):
    ton, rythme = direction["ton"], direction["rythme"]
    p.exiger(ton in TONS and rythme in RYTHMES, "Indication de régie incompatible.")
    langue = "français de France" if opt["france"] else "en français"
    return ", ".join((langue, TONS[ton], RYTHMES[rythme], "diction naturelle"))


def variante(scene, ligne, base, acteur):
    """Dériver une prise de b1 sans modifier b1, sa graine ni le reste du lot."""
    opt = normaliser(ligne.get("pilotage_vox"))
    if opt is None or not scene.get("casting") or ligne.get("modele_jeu"):
        return None
    if base.get("model") != "vox" or base.get("variant") != 1 or not base["id"].endswith("_b1"):
        return None
    if any(base.get(k) for k in ("amorce", "guide", "continuation")):
        return None
    role = ligne["p"]
    p.exiger(base["p"] == role and base["text"] == ligne["text"] and base["direction"] == ligne["direction"],
             "La prise de départ ne correspond pas à la réplique.")
    profil = scene["casting"][role]
    _, ref, _, _ = acteur(scene, role)
    p.exiger(ref and ref == base.get("ref"), "Le portrait de la distribution diffère de la prise b1.")
    bonus = dict(base, id=base["id"][:-1]+"7", variant=7)
    bonus.pop("style", None)
    bonus["pilotage_vox"] = dict(version=1, profil=profil, ref=ref, reglages=opt,
                                 a="", b=_style(base["direction"], opt))
    return bonus


def jouer(modele, item, texte, wav, checkpoint):
    """Utiliser l'instance du studio, après résolution du portrait et échelle du LoRA.

    Renvoie ([None], sr) si un plafond empêche d'exporter la prise facultative.
    Les interruptions du superviseur et les erreurs du modèle restent visibles.
    """
    cfg = item["pilotage_vox"]
    opt = normaliser(cfg["reglages"])
    p.exiger(item.get("model") == "vox" and item.get("variant") == 7 and cfg["version"] == 1
             and item["id"].endswith("_b7") and cfg["profil"] and wav and cfg["ref"] == item["ref"]
             and not any(item.get(k) for k in ("amorce", "style", "continuation", "guide")),
             "Configuration de prise expressive incohérente.")
    p.exiger(opt and cfg["a"] == "" and cfg["b"] == _style(item["direction"], opt),
             "Indication de jeu incompatible avec la régie.")
    checkpoint()
    sr = modele.sample_rate
    def passer(raison):
        print(item["id"], "prise expressive écartée,", raison, flush=True)
        return [None], sr
    if not 0 < len(texte.strip()) <= 200:
        return passer("réplique trop longue après nettoyage")
    if any(len(modele.text_tokenizer(p._phrase(texte, style))) > 200 for style in (cfg["a"], cfg["b"])):
        return passer("trop de jetons")
    import soundfile as sf
    if sf.info(wav).duration > 10.:
        return passer("portrait de plus de dix secondes")
    param = dict(graine=item["seed"], pas=item["steps"], cfg=item["cfg"], point=checkpoint,
                 limite=min(96, max(32, round(len(texte) * .84) + 26)))
    courbe = p.Courbe(opt["debut"], opt["fin"], opt["centre"], opt["largeur"])
    if courbe.debut == courbe.fin and courbe.debut in (0., 1.):
        mode = "natif"
        style = cfg["a"] if courbe.debut == 0. else cfg["b"]
        prise = p.natif(modele, texte, wav, style, **param)
    else:
        mode = opt["methode"]
        prise = p.piloter(modele, texte, wav, cfg["a"], cfg["b"], courbe, methode=mode, **param)
    checkpoint()
    if not prise.naturel:
        return passer("aucune décision de fin avant le plafond")
    n = len(prise.journal)
    item["pilotage_trace"] = dict(profil=cfg["profil"], methode=mode, reglages=opt,
                                    trames=n, plafond=prise.plafond, p_fin=prise.journal[-1]["p_fin"],
                                    poids_debut=round(courbe.niveau(.08), 4),
                                    poids_fin=round(courbe.niveau(.16*n - .08), 4))
    return [prise.audio], prise.frequence

