"""Décisions descriptives, distinctes des coûts de sélection."""
from __future__ import annotations

from math import isfinite, log2

DISCRET = frozenset({"confidence", "secret", "murmure", "chuchote", "chuchotement"})
RIRES = frozenset({"rire", "ricanement", "éclat de rire", "fou rire"})
EXPRESSIF = RIRES | {"appel", "surprise", "sourire", "fragile", "agacement", "colère"}


def neutre(motif):
    return dict(etat="incertain", alertes=[], motifs=[motif], garde=False,
                aigu="incertain", rire="incertain", souffle="incertain",
                timbre="incertain", decalage="incertain", f0_hz=None, ecart_dt=None)


def repere(m, nominal):
    """Le portrait et la hauteur indicative doivent rester compatibles."""
    h = m.get("f0_hz")
    if (not h or not isfinite(h) or not 65 <= nominal <= 425
            or m["voise_s"] < .50 or m["part_voisee"] < .4
            or abs(12 * log2(h / nominal)) > 5):
        return None
    return max(h, nominal)


def _haletement(d):
    """Le son doit durer, se répéter et être isolé de la parole."""
    for z in d["fenetres"]:
        if (not z["groupe"] and z["b"] - z["a"] >= 155 and z["noyaux"] >= 3
                and z["parole"] < .15 and z["halete"] >= .15
                and z["halete"] > 2 * max(z["rire"], z["concurrence"])):
            a = d["m"]["debut_s"]
            return [round(a + z[x] * .01, 3) for x in ("a", "b")]
    return None


def _registre(d, base, ton, r, comparable):
    m, fin = d["m"], d["fin"]
    if not base:
        r["motifs"].append("Portrait trop bref ou hauteur de référence incertaine.")
        return
    if (not m["f0_hz"] or m["voise_s"] < .80 or m["part_voisee"] < .50
            or m["periodicite"] < .70 or not fin.get("f0_q25_hz")
            or fin.get("voise_s", 0.) < .38 or fin.get("periodicite", 0.) < .62):
        r["motifs"].append("Trop peu de vibration stable pour comparer la hauteur.")
        return
    if not comparable and d["gestes"]:
        return
    dt = 12 * log2(m["f0_hz"] / base)
    bas = 12 * log2(m["f0_q25_hz"] / base)
    suite = 12 * log2(fin["f0_q25_hz"] / base)
    r.update(f0_hz=round(float(m["f0_hz"]), 1), ecart_dt=round(dt, 1))
    if not comparable:
        # Sans classification des sons, conserver la mesure de la prise entière
        # mais ne pas la transformer en jugement sur le registre de parole.
        return
    seuil = 14 if ton in EXPRESSIF else 12
    if dt >= seuil and bas >= seuil - 3 and suite >= seuil - 4:
        r["aigu"] = "present"
        r["alertes"].append("Registre très aigu maintenu jusque dans la fin de la prise.")
    elif dt < 7 and suite < 8:
        r["aigu"] = "absent"
    else:
        r["motifs"].append("Inflexion haute ou variable, écoute nécessaire pour juger le registre.")


def conclure(d, *, base, ton, role, externe):
    if not d:
        return neutre("Signal trop bref ou peu exploitable.")
    g, mod = d["gestes"], d["modele"]
    r = neutre("")
    r["motifs"].clear()
    if g and mod and d.get("fenetres"):
        r["observations"] = dict(
            parole=round(mod.get("parole",0.),5),
            cri=round(mod.get("cri",0.),5),
            rire=round(mod.get("rire",0.),5),
            sanglot=round(max(x.get("pleurs",0.) for x in d["fenetres"]),5),
            respiration=round(max(x.get("souffle",0.) for x in d["fenetres"]),5))
    r["rire"] = g.get("rire", {}).get("etat", "incertain")
    if r["rire"] == "present":
        r["rire_s"] = g["rire"]["zone_s"]
    zone = _haletement(d)
    if zone:
        r.update(souffle="present", souffle_s=zone)
        r["alertes"].append("Halètements prolongés possibles. Vérifier que toute la réplique reste audible.")
    if not g:
        r["motifs"].append("Événements vocaux non mesurés.")
    discret = ton in DISCRET or g.get("chuchotement", {}).get("etat") == "present"
    parole = bool(g and mod.get("parole", 0.) >= .45)
    if discret:
        r["motifs"].append("Une voix chuchotée se compare mal au portrait parlé.")
    elif g and not parole:
        r["motifs"].append("Parole mal établie.")
    comparable = parole and not (zone or discret)
    _registre(d, base, ton, r, comparable)
    if not externe:
        r["motifs"].append("Comparaison de timbre indisponible.")
    elif comparable and r["rire"] != "present" and ton not in RIRES:
        r["timbre"] = externe["etat"]
        if r["timbre"] == "a_ecouter":
            r["decalage"] = "a_ecouter"
            r["alertes"].append("Timbre plus proche d’un autre rôle. Vérifier la voix en contexte.")
    if r["timbre"] == "incertain" and externe:
        c = externe["cos"].get(role)
        marge = externe.get("marge")
        if (r["aigu"] == "present" and c is not None and c < .22
                and marge is not None and marge < -.10):
            r["decalage"] = "a_ecouter"
            r["motifs"].append("Le portrait est peu ressemblant sur cette prise très aiguë.")
        elif r["rire"] == "present":
            r["motifs"].append("Le rire fragilise la comparaison de timbre.")
        else:
            r["motifs"].append("Timbre difficile à comparer.")
    if r["alertes"]:
        r["etat"] = "a_ecouter"
    elif r["timbre"] == "coherent" and r["aigu"] == "absent":
        r["etat"] = "coherent"
        r["decalage"] = "coherent"
    # Uniquement un indice candidat. La présence d’une autre prise convenable
    # et l’absence de tout choix imposé sont vérifiées séparément.
    r["garde"] = bool(r["timbre"] == "a_ecouter" and r["aigu"] == "present"
                      and r["rire"] == "absent" and ton not in (DISCRET | RIRES)
                      and mod["parasite"] < .04 and mod["cri"] < .04
                      and mod["parole"] >= .65 and g["chuchotement"]["etat"] == "absent")
    return r
