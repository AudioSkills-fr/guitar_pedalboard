"""
Modèle de base pour un effet audio (pattern MVC - partie MODELE).

Chaque pédale (voir mon_gain.py) expose :
    - une liste de `Parameter` (bornes min/max, valeur par défaut, unité)
    - un dict `presets` : nom de preset -> valeurs de paramètres
    - une méthode `process(buffer, sample_rate)` qui transforme le signal

C'est la seule classe que toute nouvelle pédale doit sous-classer.
"""
from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, List
import numpy as np


@dataclass
class Parameter:
    """Décrit un paramètre réglable d'un effet (utilisé pour générer l'UI).

    log=True : le potard suit une échelle logarithmique.
    """
    name: str
    label: str
    min_value: float
    max_value: float
    default: float
    unit: str = ""
    log: bool = False


class AudioEffect(ABC):
    """Classe abstraite représentant un effet audio (pédale)."""

    name: str = "Effet"
    description: str = ""
    parameters: List[Parameter] = []
    presets: Dict[str, Dict[str, float]] = {}

    def __init__(self):
        self.values: Dict[str, float] = {p.name: p.default for p in self.parameters}
        self.enabled: bool = True
        self._on_change_callbacks = []

    def set_param(self, name: str, value: float) -> None:
        param = self._get_param_def(name)
        value = max(param.min_value, min(param.max_value, float(value)))
        if self.values.get(name) == value:
            return
        self.values[name] = value
        self._notify_change()

    def get_param(self, name: str) -> float:
        return self.values[name]

    def _get_param_def(self, name: str) -> Parameter:
        for p in self.parameters:
            if p.name == name:
                return p
        raise KeyError(f"Paramètre inconnu pour {self.name}: {name}")

    def load_preset(self, preset_name: str) -> None:
        if preset_name not in self.presets:
            raise KeyError(f"Preset inconnu pour {self.name}: {preset_name}")
        for name, value in self.presets[preset_name].items():
            self.set_param(name, value)

    def preset_names(self) -> List[str]:
        return list(self.presets.keys())

    def add_change_listener(self, callback) -> None:
        """callback(effect) sera appelé après tout set_param/load_preset."""
        self._on_change_callbacks.append(callback)

    def clear_change_listeners(self) -> None:
        """Retire tous les listeners (utilisé par la Vue quand elle se reconstruit)."""
        self._on_change_callbacks.clear()

    def _notify_change(self) -> None:
        for cb in self._on_change_callbacks:
            cb(self)

    @abstractmethod
    def process(self, buffer: np.ndarray, sample_rate: int) -> np.ndarray:
        """
        Traite un buffer audio MONO (np.float32, valeurs dans [-1, 1])
        et retourne le buffer transformé (même longueur).
        """
        raise NotImplementedError

    def get_transfer_curve(self):
        """
        Renvoie (xs, ys) décrivant la fonction de transfert STATIQUE de
        l'effet (entrée -> sortie), pour l'afficher sur la pédale.
        None si l'effet n'a pas de courbe statique pertinente (un écho,
        par exemple : sa sortie à un instant donné ne dépend pas que de
        l'entrée à cet instant, une courbe figée n'aurait pas de sens).
        """
        return None

    def __repr__(self) -> str:
        return f"<{self.name} enabled={self.enabled} values={self.values}>"
