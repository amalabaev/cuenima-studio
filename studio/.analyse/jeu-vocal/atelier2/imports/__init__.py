"""Prises WAV de l’auteur, sans synthèse, apprentissage ni identification."""
from ._wav import MAX_OCTETS, MAX_SECONDES, MIN_SECONDES
from ._depot import deposer, consulter, retirer, preparer
from ._montage import selectionner, reglages

__all__ = [
    'MAX_OCTETS', 'MIN_SECONDES', 'MAX_SECONDES', 'deposer', 'consulter',
    'retirer', 'preparer', 'selectionner', 'reglages',
]
