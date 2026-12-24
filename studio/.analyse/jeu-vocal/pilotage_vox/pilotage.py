"""Commande réversible de l'interprétation pour VoxCPM2, paquet local 2.0.3.

Deux lectures internes du même texte partagent l'historique acoustique et un
unique tirage de diffusion. Une seule forme d'onde sort du décodeur. Utiliser
une seule génération à la fois par modèle, sans compilation ni continuation.
"""
from __future__ import annotations
from contextlib import contextmanager, ExitStack
from dataclasses import dataclass
import math


def exiger(ok, texte):
    if not ok:
        raise ValueError(texte)


@dataclass(frozen=True)
class Courbe:
    """Poids de la consigne B. Les temps désignent la prise brute en secondes."""
    debut: float
    fin: float | None = None
    centre: float = 1.3
    largeur: float = .8

    def __post_init__(self):
        exiger(0 <= self.debut <= 1 and (self.fin is None or 0 <= self.fin <= 1),
                "Les deux intensités doivent rester entre 0 et 1.")
        exiger(0 <= self.centre <= 20 and .16 <= self.largeur <= 20, "Transition invalide.")

    def niveau(self, position):
        if self.fin is None:
            return float(self.debut)
        u = max(0., min(1., .5 + (position - self.centre) / self.largeur))
        return self.debut + (self.fin - self.debut) * u * u * (3 - 2 * u)


@dataclass
class Prise:
    audio: object
    frequence: int
    naturel: bool
    journal: list
    plafond: int


def niveau_pour_duree(duree_a, duree_b, cible, pas=.16):
    """Hypothèse locale à partir de deux durées complètes, sans extrapolation."""
    exiger(all(math.isfinite(x) and x > 0 for x in (duree_a, duree_b, cible, pas)), "Durées invalides.")
    if abs(duree_a - duree_b) + 1.e-8 < 2 * pas:
        return None
    if not min(duree_a, duree_b) <= cible <= max(duree_a, duree_b):
        return None
    return (cible - duree_a) / (duree_b - duree_a)


def _phrase(texte, style):
    exiger(isinstance(texte, str) and 0 < len(texte.strip()) <= 200, "Une réplique courte est attendue.")
    exiger(isinstance(style, str) and len(style) <= 150 and not any(c in style for c in "()\n"),
            "Indication de jeu trop longue ou mal formée.")
    return (f"({style.strip()})" if style.strip() else "") + texte.strip()


def _verifier(m, graine, limite, pas, cfg):
    exiger(not m.training and m.patch_size == 4 and m.chunk_size == 640 and m.sample_rate == 48000,
            "Modèle VoxCPM2 en mode évaluation attendu.")
    exiger(0 <= graine < 2**32 and 6 <= limite <= 96 and 4 <= pas <= 20 and 0 < cfg <= 4,
            "Paramètres de génération incompatibles.")
    exiger(m.base_lm.kv_cache.max_length >= 384 and m.residual_lm.kv_cache.max_length >= 384,
            "Cache KV d’inférence insuffisant.")


@contextmanager
def _experience(m, graine):
    """Préserve l'état du générateur aléatoire et revient toujours aux caches d'origine."""
    import torch
    device = torch.device(m.device)
    exiger(device.type in ("cuda", "cpu"), "Moteur de calcul non pris en charge.")
    cartes = [device.index if device.index is not None else torch.cuda.current_device()] if device.type == "cuda" else []
    originaux = m.base_lm.kv_cache, m.residual_lm.kv_cache
    with torch.inference_mode(), torch.random.fork_rng(devices=cartes):
        torch.default_generator.manual_seed(graine)
        if cartes:
            with torch.cuda.device(cartes[0]):
                torch.cuda.manual_seed(graine)
        try:
            yield
        finally:
            m.base_lm.kv_cache, m.residual_lm.kv_cache = originaux


def _caches_neufs(m):
    caches = []
    for lm in (m.base_lm, m.residual_lm):
        lm.setup_cache(1, lm.kv_cache.max_length, m.device, m._dtype())
        caches.append(lm.kv_cache)
    return caches


class _Lecture:
    """Un préfixe textuel et deux mémoires KV. Les paramètres des réseaux sont communs."""
    def __init__(self, m, ids, ref, limite):
        import torch
        self.caches = _caches_neufs(m)
        tokens = torch.tensor([*ids, m.audio_start_token], dtype=torch.long)
        am = torch.zeros_like(tokens, dtype=torch.int32)
        audio = torch.zeros(len(tokens), m.patch_size, m.feat_dim, dtype=torch.float32)
        if ref is not None:
            tok_ref, sig_ref, _, masque = m._make_ref_prefix(ref, tokens.device)
            tokens = torch.cat((tok_ref, tokens))
            am = torch.cat((masque, am))
            audio = torch.cat((sig_ref, audio), dim=0)
        exiger(len(tokens) + limite < min(c.max_length for c in self.caches), "Séquence trop longue.")
        a = am[None, :, None].to(m.device)
        t = 1 - a
        feed = audio[None].to(m.device, dtype=m._dtype())
        enc = getattr(m, "_feat_encoder_raw", m.feat_encoder)
        son = m.enc_to_lm_proj(enc(feed))
        texte = m.base_lm.embed_tokens(tokens[None].to(m.device))
        if m.config.lm_config.use_mup:
            texte = texte * m.config.lm_config.scale_emb
        h, stockage = m.base_lm(inputs_embeds=t * texte + a * son, is_causal=True)
        self.caches[0].fill_caches(stockage)
        h = m.fsq_layer(h) * a + h * t
        self.lm = h[:, -1, :].clone()
        residu = m.fusion_concat_proj(torch.cat((h, a * son), dim=-1))
        r, stockage = m.residual_lm(inputs_embeds=residu, is_causal=True)
        self.caches[1].fill_caches(stockage)
        self.res = r[:, -1, :].clone()

    def condition(self, m):
        import torch
        return torch.cat((m.lm_to_dit_proj(self.lm), m.res_to_dit_proj(self.res)), dim=-1)

    def fin(self, m):
        logits = m.stop_head(m.stop_actn(m.stop_proj(self.lm))).float()
        return logits[0, 1] - logits[0, 0]

    def avancer(self, m, courant):
        import torch
        m.base_lm.kv_cache, m.residual_lm.kv_cache = self.caches
        positions = [torch.tensor([c.step()], device=courant.device) for c in self.caches]
        self.lm = m.fsq_layer(m.base_lm.forward_step(courant, positions[0]).clone())
        r = m.fusion_concat_proj(torch.cat((self.lm, courant), dim=-1))
        self.res = m.residual_lm.forward_step(r, positions[1]).clone()


def _interpoler(a, b, niveau):
    """Conserver exactement les bornes. Accumuler l'interpolation en FP32."""
    if niveau == 0:
        return a
    if niveau == 1:
        return b
    import torch
    return torch.lerp(a.float(), b.float(), float(niveau)).to(a.dtype)


@contextmanager
def _flux(estimation, condition_b, niveau):
    """Évalue deux champs de vitesse sur le même bruit, au même temps de diffusion.

    Le solveur natif travaille sur A et la condition vide. Le crochet ajoute B,
    puis restitue la vitesse interpolée et la vitesse vide au guidage natif.
    """
    import torch
    appels = [0]

    def ajouter(_module, args):
        exiger(len(args) == 5 and all(x.shape[0] == 2 for x in args),
                "Le solveur VoxCPM2 ne présente plus la paire de guidage attendue.")
        exiger(args[1][:1].shape == condition_b.shape, "Condition de diffusion incompatible.")
        return tuple(torch.cat((x, condition_b if i == 1 else x[:1]), dim=0) for i, x in enumerate(args))

    def replier(_module, _args, sortie):
        exiger(sortie.shape[0] == 3, "Taille de sortie du décodeur inattendue.")
        appels[0] += 1
        p = _interpoler(sortie[:1], sortie[2:3], niveau)
        return torch.cat((p, sortie[1:2]), dim=0)

    with ExitStack() as nettoyage:
        nettoyage.callback(estimation.register_forward_pre_hook(ajouter).remove)
        nettoyage.callback(estimation.register_forward_hook(replier).remove)
        yield appels


def _produire(m, a, b, niveau, methode, precedent, pas, cfg):
    options = dict(cond=precedent, n_timesteps=pas, patch_size=m.patch_size, cfg_value=cfg)
    if methode == "flux" and 0 < niveau < 1:
        with _flux(m.feat_decoder.estimator, b, niveau) as appels:
            y = m.feat_decoder(mu=a, **options)
            exiger(appels[0] == pas - 1, "Nombre de pas de diffusion inattendu.")
            return y
    return m.feat_decoder(mu=_interpoler(a, b, niveau), **options)


def _decider(marge_a, marge_b, niveau):
    """Une fin n’est possible que si l'une des lectures la prévoit effectivement."""
    def proba(marge):
        return 1. / (1. + math.exp(-max(-80., min(80., marge))))
    exiger(math.isfinite(marge_a) and math.isfinite(marge_b), "Prédiction de fin invalide.")
    p, q = proba(marge_a), proba(marge_b)
    fin = (1. - niveau) * p + niveau * q
    choix = marge_a > 0 if niveau == 0 else marge_b > 0 if niveau == 1 else fin > .5 + 1.e-12
    return choix, (p, q, fin)


def _resultat(raw, sr, trace, plafond, naturel):
    import numpy as np
    y = raw.detach().float().cpu().numpy().reshape(-1)
    exiger(y.size == len(trace) * 7680, "Nombre d’échantillons incompatible avec la durée latente.")
    exiger(np.isfinite(y).all() and np.max(np.abs(y)) > .0005, "Signal non exploitable.")
    return Prise(y, sr, naturel, trace, plafond)


def natif(m, texte, reference, style, *, graine, pas=10, cfg=2., limite=64, point=lambda: None):
    """Témoin produit par generate(). La tête d'arrêt est seulement observée."""
    _verifier(m, graine, limite, pas, cfg)
    q = _phrase(texte, style)
    ids = m.text_tokenizer(q)
    exiger(len(ids) <= 200, "Trop de jetons pour le témoin.")
    cap = min(limite, len(ids) * 6 + 10)
    trace = []

    def observer(_m, _entree, sortie):
        point()
        z = sortie.float()
        marge = float((z[0, 1] - z[0, 0]).item())
        choix, (_, _, proba) = _decider(marge, marge, 0.)
        trace.append(dict(p_fin=round(proba, 7), decision=bool(choix and len(trace) > 2)))

    with _experience(m, graine), ExitStack() as nettoyage:
        _caches_neufs(m)
        nettoyage.callback(m.stop_head.register_forward_hook(observer).remove)
        raw = m.generate(target_text=q, reference_wav_path=str(reference) if reference else "",
                         min_len=2, max_len=limite, cfg_value=cfg, inference_timesteps=pas, retry_badcase=False)
        exiger(trace, "Aucune prédiction de fin.")
        return _resultat(raw, m.sample_rate, trace, cap, trace[-1]["decision"])


def piloter(m, texte, reference, style_a, style_b, courbe, *, graine, methode="etats",
            pas=10, cfg=2., limite=64, point=lambda: None):
    """Pilote une réplique. L'audio généré n'est ni rééchantillonné ni retouché."""
    import torch
    _verifier(m, graine, limite, pas, cfg)
    exiger(methode in ("etats", "flux") and isinstance(courbe, Courbe), "Type de commande inconnu.")
    ids = [m.text_tokenizer(_phrase(texte, style)) for style in (style_a, style_b)]
    exiger(0 < min(map(len, ids)) and max(map(len, ids)) <= 200, "Trop de jetons dans les consignes.")
    cap = min(limite, min(map(len, ids)) * 6 + 10)
    trace, morceaux, naturel = [], [], False
    with _experience(m, graine):
        point()
        ref = m._encode_wav(str(reference), padding_mode="right") if reference else None
        if ref is not None:
            exiger(1 <= ref.size(0) <= 63, "Référence vocale trop longue.")
        a = _Lecture(m, ids[0], ref, cap)
        point()
        b = _Lecture(m, ids[1], ref, cap)
        precedent = torch.zeros((1, m.feat_dim, m.patch_size), device=m.device, dtype=m._dtype())
        for i in range(cap):
            point()
            k = courbe.niveau((i + .5) * .16)
            ca, cb = a.condition(m), b.condition(m)
            y = _produire(m, ca, cb, k, methode, precedent, pas, cfg)
            morceau = y.transpose(1, 2)
            morceaux.append(morceau)
            precedent = y.contiguous()
            courant = m.enc_to_lm_proj(m.feat_encoder(morceau.unsqueeze(1)))[:, 0, :]
            # Écart de direction des deux conditions, utile pour détecter leur convergence.
            cos = torch.nn.functional.cosine_similarity(ca.float(), cb.float()).squeeze(0)
            valeurs = torch.stack((a.fin(m), b.fin(m), cos)).cpu().tolist()
            choix, (pa, pb, p) = _decider(valeurs[0], valeurs[1], k)
            naturel = bool(i > 2 and choix)
            trace.append(dict(b=round(k, 7), p_a=round(pa, 7), p_b=round(pb, 7), p_fin=round(p, 7),
                              cos_conditions=round(valeurs[2], 7), decision=naturel))
            if naturel:
                break
            if i + 1 < cap:
                # Les deux branches reçoivent le même son, pas deux trajectoires indépendantes.
                a.avancer(m, courant)
                b.avancer(m, courant)
        point()
        latent = torch.cat(morceaux, dim=1).transpose(1, 2)
        raw = m.audio_vae.decode(latent.float()).squeeze(1)
        return _resultat(raw, m.sample_rate, trace, cap, naturel)

