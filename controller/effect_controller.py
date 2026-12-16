"""
Contrôleur pour un effet individuel : fait le lien entre la Vue
(boutons rotatifs, footswitch, sélecteur de presets) et le Modèle
(AudioEffect).

Recréé à chaque rafraîchissement de la StackView : son `index` est
donc toujours valide vis-à-vis de la pile au moment de l'affichage.
"""


class EffectController:
    def __init__(self, stack_controller, index: int):
        self.stack_controller = stack_controller
        self.index = index

    @property
    def effect(self):
        return self.stack_controller.stack.effects[self.index]

    def set_param(self, name: str, value: float) -> None:
        self.effect.set_param(name, value)

    def set_enabled(self, enabled: bool) -> None:
        self.effect.enabled = enabled

    def load_preset(self, preset_name: str) -> None:
        if preset_name:
            self.effect.load_preset(preset_name)
