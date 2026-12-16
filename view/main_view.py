"""
Vue principale : affiche la pile d'effets comme un vrai pedalboard —
les pédales sont alignées horizontalement, dans l'ordre du signal
(gauche = entrée, droite = sortie), avec une flèche entre chacune.

Pour rester lisible par des débutants, le trajet du son se lit de gauche
à droite : un panneau fixe « Entrée » à gauche (d'où vient le son), les
pédales au centre (elles défilent si elles sont nombreuses, et occupent
toute la hauteur disponible), un panneau fixe « Sortie » à droite (où va
le son). Chaque pédale est numérotée dans l'ordre où le signal la
traverse — l'idée à faire passer : l'ordre des pédales change le son.

Les panneaux `input_panel` et `output_panel` sont créés vides ici et
remplis par main.py (cartes son, fichier, volume, niveaux...).

Permet d'ajouter/supprimer/réordonner les effets (partie UI, pattern MVC).
"""
import tkinter as tk
from tkinter import ttk

import theme
from .effect_views import VIEW_REGISTRY
from .base_view import EffectView, PEDAL_HEIGHT, pedal_size_for_height

BOARD_HEIGHT = 490
PEDAL_HEADER_HEIGHT = 74
SIDE_PANEL_WIDTH = 142


class StackView(ttk.Frame):
    def __init__(self, parent, stack_controller, effect_registry, preset_parent):
        """`preset_parent` : cadre où placer la barre des presets de pedalboard
        (main.py la met dans l'en-tête, au centre de la page)."""
        super().__init__(parent, style="TFrame", padding=(20, 4, 20, 12))
        self._preset_parent = preset_parent
        self.stack_controller = stack_controller
        self.effect_registry = effect_registry
        self._pedal_height = PEDAL_HEIGHT
        self._resize_job = None
        self.pack(fill="both", expand=True)

        self._build_toolbar()
        self._build_scrollable_area()

        self._pedal_columns = []
        self._drag_index = None
        self._drag_active = False
        self.bind_all("<B1-Motion>", self._on_pedal_drag_motion, add="+")
        self.bind_all("<ButtonRelease-1>", self._on_pedal_drag_end, add="+")

        self.stack_controller.stack.add_listener(self.refresh)
        self.refresh()

    def _build_toolbar(self):
        toolbar = ttk.Frame(self._preset_parent, style="Toolbar.TFrame", padding=(12, 8))
        toolbar.pack()
        self._build_board_preset_row(toolbar)

    def _build_board_preset_row(self, toolbar):
        row = ttk.Frame(toolbar, style="Toolbar.TFrame")
        row.pack(fill="x")

        center = ttk.Frame(row, style="Toolbar.TFrame")
        center.pack(anchor="center")

        ttk.Label(center, text="Preset", style="Toolbar.TLabel").pack(side="left")

        self.board_preset_var = tk.StringVar()
        self.board_preset_combo = ttk.Combobox(
            center, textvariable=self.board_preset_var, style="Toolbar.TCombobox",
            values=self.stack_controller.board_preset_names(), width=20,
        )
        self.board_preset_combo.pack(side="left", padx=10)

        ttk.Button(
            center, text=theme.icone("💾", " ") + "Enregistrer", style="Refresh.TButton",
            command=self._on_save_board_preset,
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            center, text=theme.icone("📂", " ") + "Charger", style="Refresh.TButton",
            command=self._on_load_board_preset,
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            center, text=theme.icone("🗑", " ") + "Supprimer", style="Danger.TButton",
            command=self._on_delete_board_preset,
        ).pack(side="left")

        self.board_preset_status = ttk.Label(row, text="", style="ToolbarMuted.TLabel")
        self.board_preset_status.pack(anchor="e", pady=(4, 0))

    def _refresh_board_preset_list(self):
        self.board_preset_combo["values"] = self.stack_controller.board_preset_names()

    def _on_save_board_preset(self):
        name = self.board_preset_var.get().strip()
        if not name:
            self.board_preset_status.config(text="Donnez un nom au preset avant d'enregistrer.")
            return
        try:
            self.stack_controller.save_board_preset(name)
        except OSError:
            self.board_preset_status.config(text="Impossible d'enregistrer le preset.")
            return
        self._refresh_board_preset_list()
        self.board_preset_status.config(text=f"« {name} » enregistré.")

    def _on_load_board_preset(self):
        name = self.board_preset_var.get().strip()
        if not name:
            self.board_preset_status.config(text="Choisissez un preset à charger.")
            return
        try:
            self.stack_controller.load_board_preset(name)
            self.board_preset_status.config(text=f"« {name} » chargé.")
        except (KeyError, TypeError, ValueError, AttributeError):
            self.board_preset_status.config(text=f"« {name} » est introuvable ou illisible.")

    def _on_delete_board_preset(self):
        name = self.board_preset_var.get().strip()
        if not name:
            return
        try:
            self.stack_controller.delete_board_preset(name)
        except OSError:
            self.board_preset_status.config(text="Impossible de supprimer le preset.")
            return
        self._refresh_board_preset_list()
        self.board_preset_status.config(text=f"« {name} » supprimé.")

    def _build_scrollable_area(self):
        container = ttk.Frame(self, style="TFrame")
        container.pack(fill="both", expand=True)

        # Les polices sont en points : selon l'OS, un point fait 1 ou 1,33 pixel.
        panel_width = round(SIDE_PANEL_WIDTH * self.winfo_fpixels("1p"))
        self.input_panel = ttk.Frame(container, style="Toolbar.TFrame", padding=(7, 12),
                                     width=panel_width)
        self.input_panel.pack(side="left", fill="y", padx=(0, 10))
        self.input_panel.pack_propagate(False)
        self.output_panel = ttk.Frame(container, style="Toolbar.TFrame", padding=(7, 12),
                                      width=panel_width)
        self.output_panel.pack(side="right", fill="y", padx=(10, 0))
        self.output_panel.pack_propagate(False)

        self._canvas = tk.Canvas(container, borderwidth=0, highlightthickness=0, bg=theme.BG, height=BOARD_HEIGHT)
        self.pedals_frame = ttk.Frame(self._canvas, style="TFrame")

        self.pedals_frame.bind("<Configure>", lambda e: self._update_scrollregion())
        self._pedals_window = self._canvas.create_window((0, 0), window=self.pedals_frame, anchor="nw")
        self._canvas.bind("<Configure>", self._on_canvas_resize)

        self._canvas.bind_all("<MouseWheel>", self._on_mousewheel)
        self._canvas.bind_all("<Shift-MouseWheel>", self._on_mousewheel)
        self._canvas.bind_all("<Button-4>", self._on_mousewheel)
        self._canvas.bind_all("<Button-5>", self._on_mousewheel)
        if tk.TkVersion >= 9.0:
            self._canvas.bind_all("<TouchpadScroll>", self._on_touchpad)

        self._canvas.bind("<ButtonPress-1>", self._on_drag_start)
        self._canvas.bind("<B1-Motion>", self._on_drag_move)

        self._canvas.pack(side="top", fill="both", expand=True)

    def _on_mousewheel(self, event):
        if event.num == 4:
            delta = -1
        elif event.num == 5:
            delta = 1
        elif getattr(event, "delta", 0):
            delta = -1 if event.delta > 0 else 1
        else:
            delta = 0
        if delta:
            self._canvas.xview_scroll(delta, "units")

    def _on_touchpad(self, event):
        """Pavé tactile sous Tk 9 : un événement à part, envoyé très souvent
        (on en garde un sur cinq)."""
        if event.serial % 5:
            return
        dx, dy = self.tk.call("tk::PreciseScrollDeltas", event.delta)
        step = dx or dy
        if step:
            self._canvas.xview_scroll(-1 if step > 0 else 1, "units")

    def _on_drag_start(self, event):
        self._canvas.scan_mark(event.x, 0)

    def _on_drag_move(self, event):
        self._canvas.scan_dragto(event.x, 0, gain=1)

    def _on_canvas_resize(self, event):
        self._update_scrollregion()
        wanted = pedal_size_for_height(event.height - PEDAL_HEADER_HEIGHT - 8)[1]
        if abs(wanted - self._pedal_height) < 12:
            return
        if self._resize_job is not None:
            self.after_cancel(self._resize_job)

        def apply():
            self._resize_job = None
            self._pedal_height = wanted
            self.refresh()

        self._resize_job = self.after(150, apply)

    def _update_scrollregion(self):
        free_height = self._canvas.winfo_height() - self.pedals_frame.winfo_reqheight()
        self._canvas.coords(self._pedals_window, 0, max(0, free_height // 2))

        bbox = self._canvas.bbox("all")
        if bbox is None:
            return
        self._canvas.configure(scrollregion=bbox)

        content_width = bbox[2] - bbox[0]
        visible_width = self._canvas.winfo_width()
        if content_width <= visible_width:
            self._canvas.xview_moveto(0)

    def refresh(self):
        for child in self.pedals_frame.winfo_children():
            child.destroy()

        self._pedal_columns = []
        effects = self.stack_controller.stack.effects

        for index, effect in enumerate(effects):
            self._add_signal_arrow()
            self._add_pedal_column(index, effect)

        self._add_signal_arrow()
        self._add_effect_mockup()
        self._add_signal_arrow()

    def _on_pedal_drag_start(self, index):
        self._drag_index = index
        self._drag_active = True

    def _on_pedal_drag_motion(self, event):
        """La pédale change de place dès que la souris passe sur une autre colonne."""
        if not self._drag_active or self._drag_index is None:
            return
        x_root = event.x_root
        for target_index, col in enumerate(self._pedal_columns):
            if not col.winfo_exists():
                continue
            col_left = col.winfo_rootx()
            col_right = col_left + col.winfo_width()
            if col_left <= x_root <= col_right:
                if target_index != self._drag_index:
                    self.stack_controller.move_effect(self._drag_index, target_index)
                    self._drag_index = target_index
                break

    def _on_pedal_drag_end(self, event):
        self._drag_active = False
        self._drag_index = None

    def _add_signal_arrow(self):
        tk.Label(
            self.pedals_frame, text="→", bg=theme.BG, fg=theme.ACCENT,
            font=(theme.FONT_FAMILY, 22, "bold"),
        ).pack(side="left", padx=2, pady=(PEDAL_HEADER_HEIGHT + self._pedal_height // 2 - 20, 0))

    def _add_effect_mockup(self):
        """
        "Pédale fantôme" : maquette en pointillés qui prend la place où le
        prochain effet ajouté apparaîtra. Cliquer dessus ouvre la liste des
        effets disponibles, directement là où l'effet viendra se placer.
        """
        col = tk.Frame(self.pedals_frame, bg=theme.BG)
        col.pack(side="left", padx=4)

        ttk.Label(col, text=" ", style="Muted.TLabel").pack(pady=(0, 2))
        spacer = ttk.Frame(col, style="TFrame", height=28)
        spacer.pack(pady=(0, 6))
        spacer.pack_propagate(False)

        width, height = pedal_size_for_height(self._pedal_height)
        canvas = tk.Canvas(
            col, width=width, height=height, bg=theme.BG,
            highlightthickness=0, bd=0, cursor="hand2",
        )
        canvas.pack()

        dash_color = theme.TEXT_MUTED
        canvas.create_rectangle(
            4, 4, width - 4, height - 4,
            outline=dash_color, width=2, dash=(6, 4),
        )
        canvas.create_text(
            width / 2, height / 2 - 34, text="+",
            fill=dash_color, font=(theme.FONT_FAMILY, 46, "bold"),
        )
        canvas.create_text(
            width / 2, height / 2 + 22, text="Ajouter un effet",
            fill=dash_color, font=(theme.FONT_FAMILY, 12, "bold"),
        )
        canvas.create_text(
            width / 2, height / 2 + 46, text="cliquez pour choisir",
            fill=dash_color, font=(theme.FONT_FAMILY, 9),
        )

        canvas.bind("<Button-1>", self._show_add_effect_menu)

    def _show_add_effect_menu(self, event):
        menu = tk.Menu(
            self, tearoff=0, bg=theme.CARD_BG, fg=theme.TEXT,
            activebackground=theme.ACCENT, activeforeground=theme.ACCENT_TEXT,
            font=(theme.FONT_FAMILY, 10),
        )
        for effect_name in self.effect_registry:
            menu.add_command(
                label=effect_name,
                command=lambda name=effect_name: self.stack_controller.add_effect(name),
            )
        menu.tk_popup(event.x_root, event.y_root)

    def _add_pedal_column(self, index, effect):
        col = ttk.Frame(self.pedals_frame, style="TFrame")
        col.pack(side="left", padx=4)
        self._pedal_columns.append(col)

        step_label = ttk.Label(
            col, text=f"⠿ Étape {index + 1}", style="Muted.TLabel", cursor="fleur",
        )
        step_label.pack(pady=(0, 2))
        step_label.bind("<ButtonPress-1>", lambda e, i=index: self._on_pedal_drag_start(i))

        toolbar = ttk.Frame(col, style="TFrame")
        toolbar.pack(pady=(0, 6))
        ttk.Button(
            toolbar, text="◀", style="Icon.TButton", width=2,
            command=lambda i=index: self.stack_controller.move_effect(i, i - 1),
        ).pack(side="left", padx=(0, 2))
        ttk.Button(
            toolbar, text="✕", style="Danger.TButton", width=2,
            command=lambda i=index: self.stack_controller.remove_effect(i),
        ).pack(side="left", padx=2)
        ttk.Button(
            toolbar, text="▶", style="Icon.TButton", width=2,
            command=lambda i=index: self.stack_controller.move_effect(i, i + 1),
        ).pack(side="left", padx=(2, 0))

        effect_controller = self.stack_controller.make_effect_controller(index)
        view_class = VIEW_REGISTRY.get(effect.name, EffectView)
        effect_view = view_class(col, effect, effect_controller, height=self._pedal_height)
        effect_view.pack()
