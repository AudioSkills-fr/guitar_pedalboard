"""
Contrôleur principal : gère les actions globales sur la pile d'effets
(ajout, suppression, réordonnancement, presets de pedalboard) et
fabrique les contrôleurs d'effets individuels utilisés par la vue.
"""
from typing import List, Optional

from model.pedalboard import EffectsStack
from model.board_presets import BoardPresetStore
from .effect_controller import EffectController


class StackController:
    def __init__(self, stack: EffectsStack, effect_registry: dict,
                 board_preset_store: Optional[BoardPresetStore] = None):
        self.stack = stack
        self.effect_registry = effect_registry
        self.board_preset_store = board_preset_store or BoardPresetStore()

    def add_effect(self, effect_name: str) -> None:
        effect_class = self.effect_registry[effect_name]
        effect = effect_class()
        preset_names = effect.preset_names()
        if preset_names:
            effect.load_preset(preset_names[0])
        self.stack.add_effect(effect)

    def remove_effect(self, index: int) -> None:
        self.stack.remove_effect(index)

    def move_effect(self, from_index: int, to_index: int) -> None:
        self.stack.move_effect(from_index, to_index)

    def make_effect_controller(self, index: int) -> EffectController:
        return EffectController(self, index)

    def board_preset_names(self) -> List[str]:
        return self.board_preset_store.list_names()

    def save_board_preset(self, name: str) -> None:
        self.board_preset_store.save(name, self.stack)

    def load_board_preset(self, name: str) -> None:
        effects = self.board_preset_store.load(name, self.effect_registry)
        self.stack.replace_all(effects)

    def delete_board_preset(self, name: str) -> None:
        self.board_preset_store.delete(name)
