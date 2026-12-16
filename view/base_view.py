"""
Vue de base pour un effet (partie UI, pattern MVC).

Rendu "pédale" façon stompbox plutôt qu'un simple formulaire : un
boîtier coloré (PedalEnclosure), un nom imprimé en haut, des boutons
rotatifs générés automatiquement à partir des `Parameter` du modèle
(aucune duplication entre modèle audio et UI), et en bas un footswitch
avec LED témoin (allumée = pédale active) plus, si l'effet en a, un
petit sélecteur de presets.
"""
import tkinter as tk
from tkinter import ttk

import theme
from .widgets import PedalEnclosure, Knob, FootSwitch, LED, TransferCurveWidget

PEDAL_WIDTH = 250
PEDAL_HEIGHT = 430
MAX_SCALE = 1.3


def pedal_size_for_height(height: int):
    """(largeur, hauteur) d'une pédale qui occupe au plus `height` pixels de haut.

    Les proportions d'origine (250 x 430) sont toujours conservées, pour que
    ça ressemble à une vraie pédale d'effet et pas à une colonne étirée.
    """
    scale = max(1.0, min(MAX_SCALE, height / PEDAL_HEIGHT))
    return int(PEDAL_WIDTH * scale), int(PEDAL_HEIGHT * scale)


class EffectView(tk.Frame):
    def __init__(self, parent, effect, controller, height=PEDAL_HEIGHT):
        self.effect = effect
        self.controller = controller
        self._accent = theme.effect_color(effect.name)
        self._text_color = theme.contrasting_text_color(self._accent)
        self._knobs = {}
        self._curve_widget = None

        self.pedal_width, self.pedal_height = pedal_size_for_height(height)
        self._scale = self.pedal_height / PEDAL_HEIGHT
        self.largeur_ecran = self.pedal_width - 44

        super().__init__(parent, bg=theme.BG)

        self.enclosure = PedalEnclosure(
            self, color=self._accent, width=self.pedal_width, height=self.pedal_height,
            bg_outside=theme.BG,
        )
        self.enclosure.pack()
        body = self.enclosure.body

        self._build_nameplate(body)
        self._build_ecran(body)
        self._build_controls(body)
        self._build_footer(body)

        self.effect.clear_change_listeners()
        self.effect.add_change_listener(lambda fx: self._refresh_knobs())

    def _build_nameplate(self, body):
        tk.Label(
            body, text=self.effect.name.upper(), bg=self._accent, fg=self._text_color,
            font=(theme.FONT_FAMILY, self._font(13), "bold"), wraplength=self.pedal_width - 30,
            justify="center",
        ).pack(pady=(int(12 * self._scale), 2))

        if self.effect.description:
            tk.Label(
                body, text=self.effect.description, bg=self._accent, fg=self._text_color,
                font=(theme.FONT_FAMILY, self._font(8)), wraplength=self.pedal_width - 40, justify="center",
            ).pack(pady=(0, 6), padx=8)

    def _build_ecran(self, parent):
        """Construit l'écran de la pédale (la courbe de transfert par défaut).

        Une vue qui a un autre écran (comme l'Accordeur) redéfinit cette
        méthode. L'écran doit faire self.largeur_ecran pixels de large
        (plus son cadre).
        """
        return self._build_transfer_curve(parent)

    def _build_transfer_curve(self, body):
        curve = self.effect.get_transfer_curve()
        if curve is None:
            return
        screen = tk.Frame(body, bg=theme.SCREEN_BG, highlightbackground=theme.SCREEN_BORDER, highlightthickness=2)
        screen.pack(pady=(0, 8), padx=14, fill="x")

        self._curve_widget = TransferCurveWidget(
            screen, width=self.largeur_ecran, height=int(58 * self._scale), bg=theme.SCREEN_BG,
        )
        self._curve_widget.pack(padx=4, pady=4)
        self._curve_widget.set_curve(*curve)

    def _build_controls(self, body):
        if not self.effect.parameters:
            return

        knobs_row = tk.Frame(body, bg=self._accent)
        knobs_row.pack(pady=(4, 8), expand=True)

        count = len(self.effect.parameters)
        knob_size = int(min(46 * self._scale, (self.pedal_width - 34) / count - 14))

        for param in self.effect.parameters:
            col = tk.Frame(knobs_row, bg=self._accent)
            col.pack(side="left", padx=7)

            knob = Knob(
                col, min_value=param.min_value, max_value=param.max_value,
                value=self.effect.get_param(param.name), size=knob_size,
                bg=self._accent, body_color=theme.KNOB_BODY, indicator_color=theme.KNOB_INDICATOR or self._text_color,
                command=lambda v, p=param.name: self._on_knob_change(p, v),
                log=param.log,
            )
            knob.pack()

            tk.Label(
                col, text=param.label, bg=self._accent, fg=self._text_color,
                font=(theme.FONT_FAMILY, self._font(8), "bold"),
            ).pack(pady=(3, 0))

            value_label = tk.Label(
                col, text=self._format_value(param, self.effect.get_param(param.name)),
                bg=self._accent, fg=self._text_color, font=(theme.FONT_FAMILY, self._font(8)),
            )
            value_label.pack()

            self._knobs[param.name] = (knob, value_label, param)

    def _font(self, base_size: int) -> int:
        """Taille de police agrandie en même temps que la pédale (avec modération)."""
        return int(round(base_size * min(self._scale, 1.5)))

    def _on_knob_change(self, name, value):
        self.controller.set_param(name, value)
        knob, value_label, param = self._knobs[name]
        value_label.config(text=self._format_value(param, value))

    @staticmethod
    def _format_value(param, value):
        return f"{value:.2f}{param.unit}"

    def _refresh_knobs(self):
        """Remet chaque bouton et chaque texte de valeur à jour depuis le modèle."""
        for name, (knob, value_label, param) in self._knobs.items():
            value = self.effect.get_param(name)
            knob.set_value(value, notify=False)
            value_label.config(text=self._format_value(param, value))

        if self._curve_widget is not None:
            curve = self.effect.get_transfer_curve()
            if curve is not None:
                self._curve_widget.set_curve(*curve)

    def _build_footer(self, body):
        footer = tk.Frame(body, bg=self._accent)
        footer.pack(side="bottom", pady=(4, 12))

        self.led = LED(footer, size=10, bg=self._accent, on_color=theme.LED_ON, off_color=theme.LED_OFF)
        self.led.pack()
        self.led.set_on(self.effect.enabled)

        self.footswitch = FootSwitch(
            footer, value=self.effect.enabled, bg=self._accent, on_color=theme.LED_ON,
            command=self._on_toggle_enabled, size=int(42 * self._scale),
        )
        self.footswitch.pack(pady=(5, 8))

        combo = self._build_presets(footer)
        if combo is not None:
            combo.pack()

    def _build_presets(self, parent):
        """Le sélecteur de presets de l'effet (None si l'effet n'a pas de preset). L'appelant le place."""
        if not self.effect.preset_names():
            return None
        self.preset_var = tk.StringVar()
        combo = ttk.Combobox(
            parent, textvariable=self.preset_var, values=self.effect.preset_names(),
            state="readonly", style="Pedal.TCombobox", width=13,
        )
        combo.set(self._matching_preset_name() or "")
        combo.bind("<<ComboboxSelected>>", self._on_preset_selected)
        return combo

    def _matching_preset_name(self):
        for preset_name, preset_values in self.effect.presets.items():
            if all(
                abs(self.effect.values.get(name, float("nan")) - value) < 1e-6
                for name, value in preset_values.items()
            ):
                return preset_name
        return None

    def _on_toggle_enabled(self, value: bool):
        """Le footswitch a été actionné : la LED suit."""
        self.controller.set_enabled(value)
        self.led.set_on(value)

    def _on_preset_selected(self, event):
        preset_name = self.preset_var.get()
        self.controller.load_preset(preset_name)
