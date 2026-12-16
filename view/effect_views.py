"""
Vues spécifiques par effet.

Une pédale absente de VIEW_REGISTRY utilise la vue générique EffectView :
des boutons rotatifs générés depuis ses Parameter, sur un boîtier de
pédale. C'est le cas de « Mon gain ».

TunerView montre comment faire une vue à part : l'Accordeur n'a rien à
régler, sa vue affiche à la place un petit écran avec la note détectée.
"""
import tkinter as tk

import theme
from .base_view import EffectView
from .widgets import TunerMeter

TUNER_REFRESH_MS = 40


class TunerView(EffectView):
    """Remplace les boutons rotatifs (l'Accordeur n'a aucun réglage) par un
    petit écran façon LCD : note détectée, fréquence, jauge en cents."""

    def _build_ecran(self, body):
        """L'écran LCD de l'Accordeur : note, fréquence et jauge en cents, relus toutes les 40 ms."""
        screen_bg = theme.SCREEN_BG
        screen = tk.Frame(body, bg=screen_bg, highlightbackground=theme.LCD_BORDER, highlightthickness=2)
        screen.pack(pady=(4, 8), padx=14, fill="x", expand=True)

        self.note_label = tk.Label(
            screen, text="—", bg=screen_bg, fg=theme.SCREEN_TEXT,
            font=(theme.FONT_FAMILY, int(22 * self._scale), "bold"),
        )
        self.note_label.pack(pady=(8, 0))

        self.freq_label = tk.Label(
            screen, text="Jouez une corde", bg=screen_bg, fg=theme.SCREEN_INFO,
            font=(theme.FONT_FAMILY, self._font(8)),
        )
        self.freq_label.pack(pady=(0, 4))

        self.tuner_meter = TunerMeter(screen, width=self.largeur_ecran - 46, height=int(20 * self._scale), bg=screen_bg)
        self.tuner_meter.pack(pady=(0, 10))

        self._refresh_job = None
        self._last_reading_key = object()
        self.bind("<Destroy>", self._on_destroy)
        self._schedule_refresh()

    def _build_controls(self, body):
        """L'Accordeur n'a aucun réglage : son écran est construit par _build_ecran."""

    def _schedule_refresh(self):
        self._update_reading()
        self._refresh_job = self.after(TUNER_REFRESH_MS, self._schedule_refresh)

    def _update_reading(self):
        reading = self.effect.get_reading()
        cache_key = (reading.note, round(reading.cents, 1) if reading.note else None)
        if cache_key == self._last_reading_key:
            return
        self._last_reading_key = cache_key

        if reading.note is not None:
            self.note_label.config(text=reading.note)
            self.freq_label.config(text=f"{reading.frequency:.1f} Hz  ({reading.cents:+.0f}¢)")
            self.tuner_meter.set_cents(reading.cents)
        else:
            self.note_label.config(text="—")
            self.freq_label.config(text="Jouez une corde")
            self.tuner_meter.set_cents(None)

    def _on_destroy(self, event):
        if event.widget is self and self._refresh_job is not None:
            self.after_cancel(self._refresh_job)
            self._refresh_job = None


VIEW_REGISTRY = {
    "Accordeur": TunerView,
}
