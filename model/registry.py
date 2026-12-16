"""
Registre des pédales : le menu « Ajouter un effet » propose celles-ci,
dans cet ordre. La Vue et le Contrôleur restent génériques, il n'y a
rien d'autre à modifier.

Pour ajouter ta pédale (par exemple model/ma_pedale.py, classe MaPedale) :
    from .ma_pedale import MaPedale            <- en haut, avec les autres
    "Ma pédale": MaPedale,                     <- dans EFFECT_REGISTRY
"""
from .tuner import TunerEffect
from .mon_gain import MonGain

EFFECT_REGISTRY = {
    "Accordeur": TunerEffect,
    "Mon gain": MonGain,
}
