"""
Modèle de la pile d'effets ("pedalboard").
Gère l'ajout/suppression/réordonnancement des effets, et le traitement
du signal en chaîne (chaque effet actif traite la sortie du précédent).
"""
from __future__ import annotations
from typing import Callable, List
import numpy as np
from .base_effect import AudioEffect


class EffectsStack:
    def __init__(self):
        self.effects: List[AudioEffect] = []
        self._listeners: List[Callable[[], None]] = []

    def add_effect(self, effect: AudioEffect, index: int | None = None) -> None:
        if index is None:
            self.effects.append(effect)
        else:
            self.effects.insert(index, effect)
        self._notify()

    def remove_effect(self, index: int) -> AudioEffect:
        effect = self.effects.pop(index)
        self._notify()
        return effect

    def move_effect(self, from_index: int, to_index: int) -> None:
        if not (0 <= from_index < len(self.effects)):
            return
        if not (0 <= to_index < len(self.effects)):
            return
        effect = self.effects.pop(from_index)
        self.effects.insert(to_index, effect)
        self._notify()

    def replace_all(self, effects: List[AudioEffect]) -> None:
        """Remplace toute la pile d'un coup (utilisé pour charger un preset de pedalboard)."""
        self.effects = list(effects)
        self._notify()

    def process(self, buffer: np.ndarray, sample_rate: int) -> np.ndarray:
        for effect in tuple(self.effects):
            if effect.enabled:
                buffer = effect.process(buffer, sample_rate)
        return buffer

    def add_listener(self, callback: Callable[[], None]) -> None:
        self._listeners.append(callback)

    def _notify(self) -> None:
        for cb in self._listeners:
            cb()
