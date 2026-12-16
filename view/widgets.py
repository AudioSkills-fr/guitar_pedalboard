"""
Petits widgets Tkinter dessinés à la main, pour donner à chaque effet
l'apparence d'une vraie pédale physique (boîtier, bouton rotatif,
footswitch, LED) et afficher les niveaux (VU-mètre, jauge d'accordeur).
"""
import math
import tkinter as tk

import theme


class LevelMeter(tk.Canvas):
    """VU-mètre horizontal : trois zones de couleur (vert/jaune/rouge)."""

    def __init__(self, parent, width=220, height=12, bg=None,
                 min_db=-60.0, max_db=0.0):
        bg = bg or theme.BG_ELEVATED
        super().__init__(parent, width=width, height=height, bg=bg,
                          highlightthickness=0, bd=0)
        self._width = width
        self._height = height
        self._min_db = min_db
        self._max_db = max_db
        self._level_db = min_db
        self._draw()

    def set_level_db(self, level_db: float) -> None:
        self._level_db = max(self._min_db, min(self._max_db, level_db))
        self._draw()

    def _draw(self):
        self.delete("all")
        span = self._max_db - self._min_db
        ratio = (self._level_db - self._min_db) / span if span else 0.0
        filled_w = max(0.0, min(self._width, ratio * self._width))

        self.create_rectangle(0, 0, self._width, self._height, fill=theme.TRACK, outline="")

        if ratio < 0.7:
            color = theme.SUCCESS
        elif ratio < 0.9:
            color = theme.WARNING
        else:
            color = theme.DANGER

        if filled_w > 0:
            self.create_rectangle(0, 0, filled_w, self._height, fill=color, outline="")


class TunerMeter(tk.Canvas):
    """Jauge d'accordeur : écart en cents (-50..+50) autour de la note cible."""

    RANGE_CENTS = 50

    def __init__(self, parent, width=260, height=40, bg=None,
                 in_tune_color=None, close_color=None, off_color=None):
        bg = bg or theme.SCREEN_BG
        in_tune_color = in_tune_color or theme.SUCCESS
        close_color = close_color or theme.WARNING
        off_color = off_color or theme.DANGER
        super().__init__(parent, width=width, height=height, bg=bg, highlightthickness=0, bd=0)
        self._width = width
        self._height = height
        self._in_tune_color = in_tune_color
        self._close_color = close_color
        self._off_color = off_color
        self._cents = None
        self._draw()

    def set_cents(self, cents):
        """cents=None efface l'indicateur (pas de note détectée)."""
        self._cents = cents
        self._draw()

    def _x_for_cents(self, cents):
        cents = max(-self.RANGE_CENTS, min(self.RANGE_CENTS, cents))
        cx = self._width / 2
        return cx + (cents / self.RANGE_CENTS) * (self._width / 2 - 12)

    def _draw(self):
        self.delete("all")
        h = self._height
        mid_y = h / 2

        self.create_rectangle(0, mid_y - 3, self._width, mid_y + 3, fill=theme.TRACK, outline="")

        x0 = self._x_for_cents(-5)
        x1 = self._x_for_cents(5)
        self.create_rectangle(x0, mid_y - 3, x1, mid_y + 3, fill=self._in_tune_color, outline="")

        cx = self._width / 2
        self.create_line(cx, 2, cx, h - 2, fill=theme.TUNER_TARGET, width=2)

        if self._cents is not None:
            x = self._x_for_cents(self._cents)
            abs_c = abs(self._cents)
            color = self._in_tune_color if abs_c <= 5 else (
                self._close_color if abs_c <= 15 else self._off_color
            )
            self.create_oval(x - 8, mid_y - 8, x + 8, mid_y + 8, fill=color, outline=theme.SCREEN_MARK_OUTLINE, width=1)


def _rounded_rect(canvas: tk.Canvas, x0, y0, x1, y1, radius=18, **kwargs):
    """Dessine un rectangle aux coins arrondis sur un Canvas (technique du polygone lissé)."""
    points = [
        x0 + radius, y0,
        x1 - radius, y0,
        x1, y0,
        x1, y0 + radius,
        x1, y1 - radius,
        x1, y1,
        x1 - radius, y1,
        x0 + radius, y1,
        x0, y1,
        x0, y1 - radius,
        x0, y0 + radius,
        x0, y0,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


class PedalEnclosure(tk.Frame):
    """
    Le "boîtier" visuel d'une pédale : un rectangle aux coins arrondis peint
    dans la couleur de l'effet, avec un liseré, quatre vis décoratives dans
    les coins et deux embases de jack sur les côtés — purement décoratif.

    Le contenu réel (nom, boutons, footswitch...) est empaqueté par
    l'appelant dans `self.body`, un Frame de la même couleur placé
    par-dessus le Canvas, pour que les coins arrondis restent visibles
    tout autour.
    """

    def __init__(self, parent, color, width=220, height=320, bg_outside=None, margin=12):
        bg_outside = bg_outside or theme.BG
        super().__init__(parent, bg=bg_outside)
        canvas = tk.Canvas(self, width=width, height=height, bg=bg_outside,
                            highlightthickness=0, bd=0)
        canvas.pack()

        _rounded_rect(canvas, 2, 2, width - 2, height - 2, radius=22,
                      fill=color, outline=theme.OUTLINE, width=2)

        screw_offset = 24
        for x, y in [
            (screw_offset, screw_offset), (width - screw_offset, screw_offset),
            (screw_offset, height - screw_offset), (width - screw_offset, height - screw_offset),
        ]:
            canvas.create_oval(x - 4, y - 4, x + 4, y + 4, fill=theme.SCREW, outline=theme.JACK)

        for x in (12, width - 12):
            canvas.create_oval(x - 7, height / 2 - 7, x + 7, height / 2 + 7,
                                fill=theme.JACK, outline=theme.JACK, width=1)

        self.body = tk.Frame(canvas, bg=color)
        canvas.create_window(
            margin, margin, anchor="nw", window=self.body,
            width=width - 2 * margin, height=height - 2 * margin,
        )
        self.canvas = canvas
        self.color = color


def course_vers_valeur(course, mini, maxi, log=False):
    """La position du bouton (0 à 1) devient une valeur (échelle linéaire ou log)."""
    if log:
        return mini * (maxi / mini) ** course
    return mini + course * (maxi - mini)


def valeur_vers_course(valeur, mini, maxi, log=False):
    """L'inverse : où est le bouton pour cette valeur (0 à 1) ?"""
    if maxi == mini:
        return 0.0
    if log:
        return math.log(valeur / mini) / math.log(maxi / mini)
    return (valeur - mini) / (maxi - mini)


class Knob(tk.Canvas):
    """
    Bouton rotatif façon pédale : se règle en cliquant-glissant
    verticalement (glisser vers le haut augmente la valeur, comme sur la
    plupart des plugins/consoles audio — beaucoup plus précis au doigt/à
    la souris qu'un vrai geste de rotation).
    """

    ANGLE_MIN = -135
    ANGLE_MAX = 135
    DRAG_RANGE_PX = 150

    def __init__(self, parent, min_value, max_value, value, size=48,
                 bg=None, body_color=None, indicator_color=None, command=None,
                 log=False):
        bg = bg or theme.ACCENT
        body_color = body_color or theme.KNOB_BODY
        indicator_color = indicator_color or theme.KNOB_INDICATOR or theme.TEXT
        super().__init__(parent, width=size, height=size, bg=bg,
                          highlightthickness=0, bd=0, cursor="sb_v_double_arrow")
        self._min = min_value
        self._max = max_value
        self._log = log and min_value > 0
        self._value = value
        self._size = size
        self._body_color = body_color
        self._indicator_color = indicator_color
        self._command = command
        self._drag_start_y = None
        self._drag_start_value = value

        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self._draw()

    def _ratio(self):
        return valeur_vers_course(self._value, self._min, self._max, self._log)

    def _draw(self):
        self.delete("all")
        s = self._size
        cx, cy = s / 2, s / 2
        r = s / 2 - 3

        self.create_oval(cx - r, cy - r, cx + r, cy + r,
                          fill=self._body_color, outline=theme.OUTLINE, width=1)

        angle = math.radians(self.ANGLE_MIN + self._ratio() * (self.ANGLE_MAX - self.ANGLE_MIN))
        r_indic = r * 0.72
        x = cx + r_indic * math.sin(angle)
        y = cy - r_indic * math.cos(angle)
        self.create_line(cx, cy, x, y, fill=self._indicator_color, width=3, capstyle="round")
        self.create_oval(cx - 2.5, cy - 2.5, cx + 2.5, cy + 2.5, fill=self._indicator_color, outline="")

    def _on_press(self, event):
        self._drag_start_y = event.y
        self._drag_start_value = self._value

    def _on_drag(self, event):
        if self._drag_start_y is None:
            return
        delta_y = self._drag_start_y - event.y
        depart = valeur_vers_course(self._drag_start_value, self._min, self._max, self._log)
        course = max(0.0, min(1.0, depart + delta_y / self.DRAG_RANGE_PX))
        new_value = course_vers_valeur(course, self._min, self._max, self._log)
        self.set_value(new_value, notify=True)

    def set_value(self, value, notify=False):
        self._value = value
        self._draw()
        if notify and self._command:
            self._command(value)


class FootSwitch(tk.Canvas):
    """Footswitch façon pédale : anneau métallique + bouton central cliquable."""

    def __init__(self, parent, value=True, bg=None, on_color=None,
                 off_color=None, command=None, size=44):
        bg = bg or theme.ACCENT
        on_color = on_color or theme.LED_ON
        off_color = off_color or theme.FOOTSWITCH_OFF
        super().__init__(parent, width=size, height=size, bg=bg,
                          highlightthickness=0, bd=0, cursor="hand2")
        self._value = bool(value)
        self._on_color = on_color
        self._off_color = off_color
        self._size = size
        self._command = command
        self.bind("<Button-1>", self._on_click)
        self._draw()

    def _draw(self):
        self.delete("all")
        s = self._size
        self.create_oval(2, 2, s - 2, s - 2, fill=theme.FOOTSWITCH_RING, outline=theme.OUTLINE, width=2)
        inset = 9
        color = self._on_color if self._value else self._off_color
        self.create_oval(inset, inset, s - inset, s - inset, fill=color, outline=theme.OUTLINE, width=1)

    def _on_click(self, event):
        self._value = not self._value
        self._draw()
        if self._command:
            self._command(self._value)


class LED(tk.Canvas):
    """Petite diode témoin (allumée = effet actif)."""

    def __init__(self, parent, size=10, bg=None, on_color=None, off_color=None):
        bg = bg or theme.ACCENT
        on_color = on_color or theme.LED_ON
        off_color = off_color or theme.LED_OFF
        super().__init__(parent, width=size, height=size, bg=bg, highlightthickness=0, bd=0)
        self._size = size
        self._on_color = on_color
        self._off_color = off_color
        self._on = False
        self._draw()

    def set_on(self, on: bool) -> None:
        self._on = on
        self._draw()

    def _draw(self):
        self.delete("all")
        s = self._size
        color = self._on_color if self._on else self._off_color
        self.create_oval(1, 1, s - 1, s - 1, fill=color, outline="")


class TransferCurveWidget(tk.Canvas):
    """
    Petit écran façon oscilloscope qui trace la fonction de transfert
    statique d'un effet (entrée -> sortie), avec une diagonale en
    pointillés comme référence "signal inchangé" — l'écart par rapport à
    cette diagonale, c'est ce que l'effet fait concrètement au son.
    """

    def __init__(self, parent, width=140, height=64, bg=None,
                 line_color=None, ref_color=None):
        bg = bg or theme.SCREEN_BG
        line_color = line_color or theme.SCREEN_LINE
        ref_color = ref_color or theme.SCREEN_REF
        super().__init__(parent, width=width, height=height, bg=bg, highlightthickness=0, bd=0)
        self._width = width
        self._height = height
        self._line_color = line_color
        self._ref_color = ref_color
        self._xs = None
        self._ys = None
        self._draw()

    def set_curve(self, xs, ys) -> None:
        self._xs = xs
        self._ys = ys
        self._draw()

    def _draw(self):
        self.delete("all")
        w, h = self._width, self._height
        pad = 6

        self.create_line(pad, h - pad, w - pad, pad, fill=self._ref_color, dash=(3, 2))

        if self._xs is None or len(self._xs) == 0:
            return

        lo = min(min(self._xs), min(self._ys))
        hi = max(max(self._xs), max(self._ys))
        span = (hi - lo) or 1.0

        points = []
        for x, y in zip(self._xs, self._ys):
            px = pad + (x - lo) / span * (w - 2 * pad)
            py = (h - pad) - (y - lo) / span * (h - 2 * pad)
            points.extend([px, py])

        if len(points) >= 4:
            self.create_line(*points, fill=self._line_color, width=2, smooth=True)


class RecordButton(tk.Canvas):
    """
    Bouton d'enregistrement façon magnétophone : un bouton rond avec un rond
    rouge au milieu. Pendant l'enregistrement, l'anneau devient rouge et le
    rond clignote — on voit d'un coup d'œil que ça enregistre.
    """

    BLINK_MS = 500

    def __init__(self, parent, size=46, bg=None, command=None):
        bg = bg or theme.BG_ELEVATED
        super().__init__(parent, width=size, height=size, bg=bg,
                         highlightthickness=0, bd=0, cursor="hand2")
        self._size = size
        self._command = command
        self._recording = False
        self._enabled = True
        self._hover = False
        self._blink_on = True
        self._blink_job = None
        self.bind("<Button-1>", self._on_click)
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<Destroy>", self._on_destroy)
        self._draw()

    def _draw(self):
        self.delete("all")
        s = self._size
        if not self._enabled:
            ring, body, dot = theme.REC_DISABLED
        elif self._recording:
            ring, body = theme.DANGER, theme.REC_BODY_ON
            dot = theme.DANGER_HOVER if self._blink_on else theme.REC_DOT_DIM
        else:
            ring = theme.REC_RING_HOVER if self._hover else theme.REC_RING
            body = theme.REC_BODY_HOVER if self._hover else theme.REC_BODY
            dot = theme.REC_DOT
        self.create_oval(2, 2, s - 2, s - 2, fill=body, outline=ring, width=3)
        r = s * 0.2
        self.create_oval(s / 2 - r, s / 2 - r, s / 2 + r, s / 2 + r, fill=dot, outline="")

    def _set_hover(self, hover):
        self._hover = hover
        self._draw()

    def _on_click(self, _event):
        if self._enabled and self._command:
            self._command()

    def _blink(self):
        self._blink_on = not self._blink_on
        self._draw()
        self._blink_job = self.after(self.BLINK_MS, self._blink)

    def set_recording(self, recording: bool) -> None:
        self._recording = bool(recording)
        if self._blink_job is not None:
            self.after_cancel(self._blink_job)
            self._blink_job = None
        self._blink_on = True
        if self._recording:
            self._blink_job = self.after(self.BLINK_MS, self._blink)
        self._draw()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        self.configure(cursor="hand2" if enabled else "arrow")
        self._draw()

    def _on_destroy(self, event):
        if event.widget is self and self._blink_job is not None:
            self.after_cancel(self._blink_job)
            self._blink_job = None
