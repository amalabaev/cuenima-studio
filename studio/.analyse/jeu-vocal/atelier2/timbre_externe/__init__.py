"""Contrôle de timbre WeSpeaker facultatif, limité aux prises synthétiques du studio."""
from .ressources import diagnostic

__all__ = ['diagnostic', 'Controle']


def __getattr__(nom):
    if nom == 'Controle':
        from .controle import Controle
        return Controle
    raise AttributeError(nom)
