"""Dépôt temporaire et publication atomique des prises WAV du studio."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import re
import secrets
from tempfile import TemporaryDirectory

from ._wav import convertir, MAX_SECONDES, SR

_JETON = re.compile('[0-9a-f]{32}')
_IDENTIFIANT = re.compile('[a-zA-Z][a-zA-Z0-9_-]{0,59}')
_MAX_WAV = 58 + SR * 4 * MAX_SECONDES
MAX_AJOUTS = 100
MAX_OPTIONS = 99  # Les fichiers écoutables du studio sont numérotés sur deux chiffres.


def identifiant(nom):
    if not isinstance(nom, str) or not _IDENTIFIANT.fullmatch(nom) or Path(nom).is_reserved():
        raise ValueError('Identifiant de scène ou de prise incorrect.')
    return nom


def _jeton(token):
    if not isinstance(token, str) or not _JETON.fullmatch(token):
        raise ValueError('Identifiant du WAV incorrect. Choisir à nouveau le fichier.')
    return token


def local(parent, nom):
    """Les dossiers sont fournis par le studio. Aucun lien à suivre à l’intérieur."""
    chemin = parent / nom
    if chemin.is_symlink() or chemin.resolve() != chemin:
        raise ValueError('Le fichier de travail doit rester dans le dossier du studio.')
    return chemin


def _lire(fichier, maximum):
    try:
        with fichier.open('rb') as flux:
            data = flux.read(maximum + 1)
    except OSError as exc:
        raise ValueError('Fichier de travail absent ou inaccessible. Déposer la prise à nouveau.') from exc
    if not data or len(data) > maximum:
        raise ValueError('Taille du fichier de travail incorrecte.')
    return data


def lire_json(fichier):
    try:
        doc = json.loads(_lire(fichier, 256 * 1024).decode('utf-8-sig'))
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError('Fiche de prise illisible. Refaire le dépôt.') from exc
    if not isinstance(doc, dict):
        raise ValueError('Fiche de prise incorrecte.')
    return doc


def _json(fiche):
    return json.dumps(fiche, ensure_ascii=False, allow_nan=False, indent=2)


def _creer(fichier, contenu):
    flux = fichier.open('xb')
    try:
        with flux:
            flux.write(contenu)
    except OSError:
        fichier.unlink(missing_ok=True)
        raise


def deposer(dossier: Path, contenu: bytes) -> dict:
    """Vérifier et convertir le WAV avant de créer le dépôt. Le nom original est inutile."""
    son, info = convertir(contenu)
    token = secrets.token_hex(16)
    fiche = dict(info, token=token, sha256_source=sha256(contenu).hexdigest(),
                 sha256=sha256(son).hexdigest())
    base = Path(dossier).resolve()
    base.mkdir(exist_ok=True, parents=True)
    wav = local(base, token + '.wav')
    meta = local(base, token + '.json')
    _creer(wav, son)
    try:
        _creer(meta, _json(fiche).encode('utf8'))
    except OSError:
        wav.unlink(missing_ok=True)
        raise
    return fiche


def lire_wav(dossier, cle, fiche):
    son = _lire(local(dossier, cle + '.wav'), _MAX_WAV)
    if (not isinstance(fiche, dict) or sha256(son).hexdigest() != fiche.get('sha256')
            or type(fiche.get('echantillons')) is not int
            or len(son) != 58 + 4 * fiche['echantillons']):
        raise ValueError('Le WAV a changé après son dépôt. Choisir à nouveau la prise.')
    return son


def _depot(dossier, token):
    _jeton(token)
    base = Path(dossier).resolve()
    fiche = lire_json(local(base, token + '.json'))
    if fiche.get('token') != token:
        raise ValueError('Le WAV et sa fiche ne correspondent pas.')
    return fiche, lire_wav(base, token, fiche)


def consulter(dossier: Path, token: str, *, audio: bool = False) -> dict | bytes:
    """Lire la fiche ou les octets WAV contrôlés, y compris avant tout calage."""
    fiche, son = _depot(dossier, token)
    return son if audio else fiche


def retirer(dossier: Path, token: str) -> None:
    """Oublier un dépôt sans toucher aux prises déjà publiées."""
    _jeton(token)
    base = Path(dossier).resolve()
    fichiers = [local(base, token + ext) for ext in ('.json', '.wav')]
    for fichier in fichiers:
        fichier.unlink(missing_ok=True)


def lignes(plan):
    if not isinstance(plan, dict):
        raise ValueError('Plan de scène manquant.')
    identifiant(plan.get('id'))
    rows = plan.get('lines')
    if not isinstance(rows, list) or not 1 <= len(rows) <= 50:
        raise ValueError('Prévoir une scène de 1 à 50 répliques.')
    for i, row in enumerate(rows, 1):
        if (not isinstance(row, dict) or type(row.get('i')) is not int or row['i'] != i
                or row.get('p') not in ('I', 'L', 'M')
                or not isinstance(row.get('text'), str) or not row['text'].strip()
                or not isinstance(row.get('direction'), dict)
                or not {'ton', 'entree', 'rythme'} <= row['direction'].keys()):
            raise ValueError(f'Réplique {i} incomplète. Préparer le plan de jeu avant les prises.')
    return {str(r['i']): r for r in rows}


def _demande(plan, ajouts):
    rows = lignes(plan)
    if not isinstance(ajouts, dict) or not ajouts or not ajouts.keys() <= rows.keys():
        raise ValueError('Associer chaque WAV à une réplique existante.')
    demandes = {}
    for numero, row in rows.items():
        if numero not in ajouts:
            continue
        tokens = ajouts[numero]
        if isinstance(tokens, str):
            tokens = [tokens]
        if not isinstance(tokens, list) or not 1 <= len(tokens) <= MAX_OPTIONS:
            raise ValueError(f'Réplique {numero} sans WAV ou avec trop de variantes.')
        if len(demandes) + len(tokens) > MAX_AJOUTS:
            raise ValueError(f'Déposer au maximum {MAX_AJOUTS} prises à la fois.')
        vus = set()
        for variante, token in enumerate(tokens, 1):
            if _jeton(token) in vus:
                raise ValueError(f'Le même WAV figure deux fois dans la réplique {numero}.')
            vus.add(token)
            cle = f"{plan['id'][:48]}_{row['i']:02d}_w{variante:02d}"
            texte = row['text']
            source = dict(id=cle, scene=plan['id'], line=row['i'], p=row['p'],
                          variant=variante, direction=row['direction'], model='import',
                          ref='', amorce='', original=texte, text=texte, texte_final=texte,
                          sr=SR, origin='import', depot_sig=sha256(token.encode('ascii')).hexdigest())
            demandes[cle] = (token, source)
    return demandes


def _verifier_lot(cible, demandes):
    attendus = {cle + ext for cle in demandes for ext in ('.json', '.wav')}
    if not cible.is_dir() or {p.name for p in cible.iterdir()} != attendus:
        raise ValueError('Le lot existe déjà avec d’autres prises. Choisir un nouveau lot.')
    for cle, (_, source) in demandes.items():
        fiche = lire_json(local(cible, cle + '.json'))
        if any(fiche.get(k) != v for k, v in source.items()):
            raise ValueError('Les répliques ou les fichiers du lot ont changé. Créer un nouveau lot.')
        lire_wav(cible, cle, fiche.get('import_audio', {}))


def preparer(racine: Path, dossier: Path, plan: dict, ajouts: dict[str, list[str]], *,
             lot: str | None = None) -> str:
    """Publier un lot que les jobs aligner.py et mesurer.py pourront traiter.

    Les jetons et l’ordre des variantes font partie de la demande. Un lot nommé
    déjà complet est réutilisé même si la réserve temporaire a été vidée.
    """
    demandes = _demande(plan, ajouts)
    if lot is None:
        lot = plan['id'][:36] + '_wav_' + secrets.token_hex(8)
    identifiant(lot)
    parent = local(Path(racine).resolve(), 'takes')
    cible = local(parent, lot)
    if cible.exists():
        _verifier_lot(cible, demandes)
        return lot

    parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=parent, prefix='.depot-') as tmp:
        futur = Path(tmp) / lot
        futur.mkdir()
        for cle, (token, source) in demandes.items():
            fiche, son = _depot(dossier, token)
            fiche.pop('token')
            prise = dict(source, import_audio=fiche, origin_sig=fiche['sha256_source'],
                         duration=fiche['echantillons'] / SR, peak=fiche['crete'])
            (futur / (cle + '.wav')).write_bytes(son)
            (futur / (cle + '.json')).write_text(_json(prise), encoding='utf8')
        try:
            futur.rename(cible)
        except OSError:
            if not cible.exists():
                raise
            _verifier_lot(cible, demandes)
    return lot
