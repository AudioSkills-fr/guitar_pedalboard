"""
Point d'entrée de l'application "Guitar Pedalboard" (pattern MVC).

    Modèle     -> model/pedalboard.py (EffectsStack) + model/registry.py (les pédales)
    Vue        -> view/main_view.py (StackView) + view/effect_views.py
    Contrôleur -> controller/stack_controller.py + effect_controller.py
    Thème      -> theme.py (couleurs + styles ttk, appliqué une fois au démarrage)

Lancement : python main.py
"""
import datetime
import os
import subprocess
import sys
import time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import theme
from model.pedalboard import EffectsStack
from model.registry import EFFECT_REGISTRY
from controller.stack_controller import StackController
from view.main_view import StackView
from view.widgets import LevelMeter, LED, Knob, RecordButton
from audio_io import (
    AudioEngine, HAS_SOUNDDEVICE, BUFFER_SIZES, DEFAULT_BUFFER_SIZE,
    RECORDINGS_DIR, SOURCE_DEVICE, SOURCE_FILE, pick_default_devices, is_audio_interface,
)
import macos_audio
from app_settings import load_settings, save_settings
from audio_file import file_dialog_patterns

MUTED_INPUT_HELP = (
    "⚠  Rien n'arrive de la carte son : vérifiez l'entrée choisie ci-contre, "
    "le branchement de la guitare et que la carte n'est pas en sourdine."
)

METER_REFRESH_MS = 40
IDLE_POLL_MS = 300
CLIP_HOLD_FRAMES = 15


def build_app() -> tk.Tk:
    root = tk.Tk()
    root.title("Guitar Pedalboard")
    # 1650 x 980 si l'écran est assez grand, sinon un peu moins que l'écran.
    width = min(1650, root.winfo_screenwidth() - 30)
    height = min(980, root.winfo_screenheight() - 70)
    root.geometry(f"{width}x{height}")
    root.minsize(min(1100, width), min(680, height))
    if sys.platform == "win32" and root.winfo_screenheight() < 1100:
        # Sous Windows, sur un écran de portable : fenêtre agrandie d'office.
        root.state("zoomed")

    theme.set_theme(load_settings().get("theme", theme.DEFAULT_THEME))
    theme.apply_theme(root)

    preset_slot = _build_title_bar(root)

    stack = EffectsStack()

    stack_controller = StackController(stack, EFFECT_REGISTRY)

    engine = AudioEngine(stack)

    bottom_bar = ttk.Frame(root, style="Toolbar.TFrame", padding=(20, 10))
    bottom_bar.pack(fill="x", side="bottom")

    stack_view = StackView(root, stack_controller, EFFECT_REGISTRY, preset_parent=preset_slot)

    _build_audio_controls(root, engine, bottom_bar, stack_view.input_panel, stack_view.output_panel)
    return root


def _build_title_bar(root: tk.Tk) -> ttk.Frame:
    """En-tête en trois colonnes : titre | presets | colonne vide.

    Les deux colonnes latérales ont toujours la même largeur (uniform), donc
    celle du milieu — la barre des presets de pedalboard, ajoutée par
    StackView — est centrée sur la page, sans jamais chevaucher le titre.
    Renvoie le cadre central où placer cette barre.
    """
    header = ttk.Frame(root, style="Header.TFrame", padding=(20, 12, 20, 8))
    header.pack(fill="x", side="top")
    header.grid_columnconfigure(0, weight=1, uniform="header_side")
    header.grid_columnconfigure(1, weight=0)
    header.grid_columnconfigure(2, weight=1, uniform="header_side")

    title_block = ttk.Frame(header, style="Header.TFrame")
    title_block.grid(row=0, column=0, sticky="w")
    ttk.Label(title_block, text=theme.icone("🎸") + "Guitar Pedalboard", style="Title.TLabel").pack(anchor="w")
    ttk.Label(
        title_block, text="Chaîne d'effets — glissez, réglez, enchaînez",
        style="Subtitle.TLabel",
    ).pack(anchor="w", pady=(2, 0))

    preset_slot = ttk.Frame(header, style="Header.TFrame")
    preset_slot.grid(row=0, column=1)
    ttk.Frame(header, style="Header.TFrame").grid(row=0, column=2)
    return preset_slot


def _build_audio_controls(root: tk.Tk, engine: AudioEngine, bar, input_panel, output_panel) -> None:
    """Commandes audio, placées selon le trajet du son (gauche -> droite) :

        panneau ENTRÉE (gauche)  : guitare ou fichier, carte son d'entrée, niveau
        panneau SORTIE (droite)  : carte son de sortie, volume, niveau, « Trop fort »
        barre du bas             : ▶ Jouer · ● enregistrer · message · ⚙ Réglages

    Le technique (buffer, latence, blocs perdus, enregistrement entrée +
    sortie) est rangé dans « ⚙ Réglages », replié par défaut. La liste des
    cartes son se met à jour quand on branche/débranche une interface :
    toute seule sur macOS, à l'ouverture de la liste sous Windows et Linux.
    """
    settings = load_settings()
    audio_ok = HAS_SOUNDDEVICE
    source_var = tk.StringVar(value=SOURCE_DEVICE)
    devices_state = {"input": [], "output": [], "signature": None}
    # Les polices sont en points : selon l'OS, un point fait 1 ou 1,33 pixel.
    PANEL_TEXT_WIDTH = round(128 * root.winfo_fpixels("1p"))

    def field(parent, text, top=14):
        ttk.Label(parent, text=text, style="PanelField.TLabel").pack(anchor="w", pady=(top, 4))

    ttk.Label(input_panel, text=theme.icone("🎸") + "ENTRÉE", style="PanelTitle.TLabel").pack(anchor="w")
    ttk.Label(input_panel, text="D'où vient le son ?", style="ToolbarMuted.TLabel").pack(anchor="w")

    field(input_panel, "SOURCE")
    for text, value in ((theme.icone("🎸") + "Guitare / micro", SOURCE_DEVICE),
                        (theme.icone("📄") + "Fichier audio", SOURCE_FILE)):
        ttk.Radiobutton(
            input_panel, text=text, value=value, variable=source_var,
            style="Source.Toolbutton", command=lambda: _on_source_change(),
        ).pack(fill="x", pady=(0, 4))

    source_area = ttk.Frame(input_panel, style="Toolbar.TFrame")
    source_area.pack(fill="x")
    source_area.grid_columnconfigure(0, weight=1)

    device_area = ttk.Frame(source_area, style="Toolbar.TFrame")
    device_area.grid(row=0, column=0, sticky="nsew")
    field(device_area, "CARTE SON")
    input_combo = ttk.Combobox(device_area, style="Toolbar.TCombobox", state="readonly", width=11)
    input_combo.pack(anchor="w")
    device_hint = ttk.Label(device_area, text="", style="ToolbarMuted.TLabel",
                            wraplength=PANEL_TEXT_WIDTH, justify="left")
    device_hint.pack(anchor="w", pady=(4, 0))

    file_area = ttk.Frame(source_area, style="Toolbar.TFrame")
    file_area.grid(row=0, column=0, sticky="nsew")
    field(file_area, "FICHIER")
    ttk.Button(file_area, text=theme.icone("📂") + "Choisir un fichier…", style="Refresh.TButton",
               command=lambda: _on_load_file()).pack(fill="x")
    file_label = ttk.Label(file_area, text="Aucun fichier choisi", style="ToolbarMuted.TLabel",
                           wraplength=PANEL_TEXT_WIDTH, justify="left")
    file_label.pack(anchor="w", pady=(6, 6))
    loop_btn = ttk.Button(file_area, text=theme.icone("🔁") + "En boucle", style="Refresh.TButton",
                          command=lambda: _on_toggle_loop())
    loop_btn.pack(fill="x", pady=(0, 4))
    restart_btn = ttk.Button(file_area, text=theme.icone("⏮") + "Revenir au début", style="Refresh.TButton",
                             command=engine.restart_file)
    restart_btn.pack(fill="x")

    input_level = ttk.Frame(input_panel, style="Toolbar.TFrame")
    input_level.pack(side="bottom", fill="x")
    mute_label = ttk.Label(input_level, text="", style="Warning.TLabel",
                           wraplength=PANEL_TEXT_WIDTH, justify="left")
    mute_label.pack(anchor="w", pady=(0, 6))
    field(input_level, "NIVEAU D'ENTRÉE", top=0)
    input_meter = LevelMeter(input_level, width=PANEL_TEXT_WIDTH, height=12, bg=theme.BG_ELEVATED)
    input_meter.pack(anchor="w")

    ttk.Label(output_panel, text=theme.icone("🔊") + "SORTIE", style="PanelTitle.TLabel").pack(anchor="w")
    ttk.Label(output_panel, text="Où va le son ?", style="ToolbarMuted.TLabel").pack(anchor="w")

    field(output_panel, "CARTE SON")
    output_combo = ttk.Combobox(output_panel, style="Toolbar.TCombobox", state="readonly", width=11)
    output_combo.pack(anchor="w")

    field(output_panel, "VOLUME")
    volume_row = ttk.Frame(output_panel, style="Toolbar.TFrame")
    volume_row.pack(anchor="w")
    volume_label = ttk.Label(volume_row, text="", style="Toolbar.TLabel")

    def _on_volume_change(value):
        engine.set_output_gain(value / 100.0)
        volume_label.config(text=f"{value:.0f} %")

    volume_knob = Knob(
        volume_row, min_value=0, max_value=150, value=engine.output_gain * 100.0, size=60,
        bg=theme.BG_ELEVATED, body_color=theme.KNOB_BODY, indicator_color=theme.KNOB_INDICATOR or theme.TEXT,
        command=_on_volume_change,
    )
    volume_knob.pack(side="left")
    volume_label.pack(side="left", padx=(10, 0))
    volume_label.config(text=f"{engine.output_gain * 100:.0f} %")
    ttk.Label(output_panel, text="Cliquez-glissez vers le haut pour monter le son",
              style="ToolbarMuted.TLabel", wraplength=PANEL_TEXT_WIDTH, justify="left").pack(anchor="w", pady=(4, 0))

    output_level = ttk.Frame(output_panel, style="Toolbar.TFrame")
    output_level.pack(side="bottom", fill="x")
    warning_label = ttk.Label(output_level, text="", style="Warning.TLabel",
                              wraplength=PANEL_TEXT_WIDTH, justify="left")
    warning_label.pack(anchor="w")
    clip_row = ttk.Frame(output_level, style="Toolbar.TFrame")
    clip_row.pack(anchor="w", pady=(6, 14))
    clip_led = LED(clip_row, size=10, bg=theme.BG_ELEVATED, on_color=theme.DANGER, off_color=theme.CLIP_OFF)
    clip_led.pack(side="left", padx=(0, 6))
    ttk.Label(clip_row, text="Trop fort", style="ToolbarMuted.TLabel").pack(side="left")
    field(output_level, "NIVEAU DE SORTIE", top=0)
    output_meter = LevelMeter(output_level, width=PANEL_TEXT_WIDTH, height=12, bg=theme.BG_ELEVATED)
    output_meter.pack(anchor="w")

    main_row = ttk.Frame(bar, style="Toolbar.TFrame")
    main_row.pack(fill="x")

    play_btn = ttk.Button(
        main_row, text="▶  Jouer", style="Play.TButton", width=11,
        command=lambda: toggle_play(), state="normal" if audio_ok else "disabled",
    )
    play_btn.pack(side="left", padx=(0, 14))

    record_button = RecordButton(main_row, size=44, bg=theme.BG_ELEVATED, command=lambda: toggle_demo())
    record_button.pack(side="left", padx=(0, 8))
    record_button.set_enabled(audio_ok)
    record_caption = ttk.Label(main_row, text="Enregistrer", style="ToolbarMuted.TLabel", width=26)
    record_caption.pack(side="left", padx=(0, 16))

    settings_btn = ttk.Button(main_row, text="⚙  Réglages", style="Refresh.TButton",
                              command=lambda: toggle_settings())
    settings_btn.pack(side="right")

    status = ttk.Label(main_row, text="", style="Status.TLabel")
    status.pack(side="left", fill="x", expand=True)

    advanced = ttk.Frame(bar, style="Advanced.TFrame", padding=(14, 10))

    def _labeled(parent, title):
        col = ttk.Frame(parent, style="Advanced.TFrame")
        col.pack(side="left", padx=(0, 28), anchor="n")
        ttk.Label(col, text=title, style="AdvancedTitle.TLabel").pack(anchor="w")
        return col

    buf_col = _labeled(advanced, "Buffer (plus petit = moins de décalage,\nplus grand = moins de craquements)")
    saved_buffer = settings.get("buffer_size")
    buffer_var = tk.StringVar(
        value=str(saved_buffer if saved_buffer in BUFFER_SIZES else DEFAULT_BUFFER_SIZE)
    )
    buffer_row = ttk.Frame(buf_col, style="Advanced.TFrame")
    buffer_row.pack(anchor="w", pady=(4, 0))
    buffer_combo = ttk.Combobox(
        buffer_row, textvariable=buffer_var, style="Toolbar.TCombobox",
        state="readonly", width=8, values=[str(b) for b in BUFFER_SIZES],
    )
    buffer_combo.pack(side="left")
    latency_hint = ttk.Label(buffer_row, text="", style="Advanced.TLabel")
    latency_hint.pack(side="left", padx=(10, 0))

    info_col = _labeled(advanced, "Infos techniques")
    tech_label = ttk.Label(info_col, text="Audio arrêté", style="Advanced.TLabel")
    tech_label.pack(anchor="w", pady=(4, 0))
    underrun_label = ttk.Label(info_col, text="Blocs perdus : 0", style="Advanced.TLabel")
    underrun_label.pack(anchor="w")

    rec_col = _labeled(advanced, "Analyse")
    record_btn = ttk.Button(
        rec_col, text="●  Enregistrer entrée + sortie", style="Refresh.TButton",
        command=lambda: toggle_recording(), state="normal" if audio_ok else "disabled",
    )
    record_btn.pack(anchor="w", pady=(4, 2))
    ttk.Label(rec_col, text="2 fichiers dans recordings/ : son brut + son avec effets",
              style="Advanced.TLabel").pack(anchor="w")

    theme_col = _labeled(advanced, "Thème")
    theme_var = tk.StringVar(value=theme.THEME_ACTIF)
    theme_row = ttk.Frame(theme_col, style="Advanced.TFrame")
    theme_row.pack(anchor="w", pady=(4, 0))
    for value, label in theme.lister_themes():
        ttk.Radiobutton(
            theme_row, text=label, value=value, variable=theme_var,
            style="Source.Toolbutton", command=lambda: _on_theme_change(),
        ).pack(side="left", padx=(0, 4))

    def _on_theme_change():
        """Le thème est appliqué à la construction de l'UI : on mémorise le choix
        et on relance l'application."""
        new_theme = theme_var.get()
        if new_theme == theme.THEME_ACTIF:
            return
        if not messagebox.askokcancel(
            "Changer de thème",
            "L'application va redémarrer pour appliquer le nouveau thème.\n"
            "Les pédales qui ne sont pas enregistrées dans un preset seront retirées.",
            parent=root,
        ):
            theme_var.set(theme.THEME_ACTIF)
            return
        save_settings({"theme": new_theme})
        if engine.is_running():
            stop()
        root.destroy()
        command = [sys.executable] + sys.argv
        if sys.platform == "win32":
            # Sous Windows, os.execv coupe les chemins qui contiennent un espace.
            sys.exit(subprocess.call(command))
        os.execv(sys.executable, command)

    def toggle_settings():
        if advanced.winfo_ismapped():
            advanced.pack_forget()
            settings_btn.config(text="⚙  Réglages")
        else:
            advanced.pack(fill="x", pady=(10, 0))
            settings_btn.config(text="⚙  Masquer les réglages")

    def _selected_device_info(combo, devices):
        idx = combo.current()
        if 0 <= idx < len(devices):
            return devices[idx]
        return None

    def _selected_device(combo, devices):
        info = _selected_device_info(combo, devices)
        return info.index if info is not None else None

    def _select_in_combo(combo, devices, wanted_index):
        for i, d in enumerate(devices):
            if d.index == wanted_index:
                combo.current(i)
                return
        if devices:
            combo.current(0)
        else:
            combo.set("")

    def _device_signature():
        return tuple((d.name, d.max_input_channels, d.max_output_channels)
                     for d in engine.list_devices())

    def refresh_devices():
        """Remplit les listes et présélectionne : la carte de la dernière
        session, sinon une interface audio externe plutôt que le micro intégré."""
        devices_state["input"] = engine.list_input_devices()
        devices_state["output"] = engine.list_output_devices()
        devices_state["signature"] = _device_signature()

        input_combo["values"] = [d.name for d in devices_state["input"]]
        output_combo["values"] = [d.name for d in devices_state["output"]]

        system_in, system_out = engine.default_devices()
        saved = load_settings()
        wanted_in, wanted_out = pick_default_devices(
            devices_state["input"], devices_state["output"], system_in, system_out,
            saved_in=saved.get("input_device"), saved_out=saved.get("output_device"),
        )
        _select_in_combo(input_combo, devices_state["input"], wanted_in)
        _select_in_combo(output_combo, devices_state["output"], wanted_out)

        if not devices_state["input"] and source_var.get() == SOURCE_DEVICE:
            source_var.set(SOURCE_FILE)
            engine.set_input_source(SOURCE_FILE)
        _update_source_widgets()

    def check_devices():
        """Quand le son est arrêté : une carte a-t-elle été branchée ou
        débranchée ? (Impossible pendant l'écoute : PortAudio ne peut pas
        relire la liste tant qu'un flux est ouvert.)"""
        if engine.is_running() or not engine.rescan_devices():
            return
        old_names = {name for name, _, _ in (devices_state["signature"] or ())}
        if _device_signature() != devices_state["signature"]:
            refresh_devices()
            new_names = {name for name, _, _ in devices_state["signature"]}
            added, removed = new_names - old_names, old_names - new_names
            if added:
                say(theme.icone("🎛") + f"Carte son branchée : {', '.join(sorted(added))}")
            elif removed:
                say(theme.icone("🎛") + f"Carte son débranchée : {', '.join(sorted(removed))}")

    def watch_devices():
        """Sur macOS : vérifie les cartes son toutes les 2 s."""
        check_devices()
        root.after(2000, watch_devices)

    def _remember_audio_settings():
        updates = {}
        in_dev = _selected_device_info(input_combo, devices_state["input"])
        out_dev = _selected_device_info(output_combo, devices_state["output"])
        if in_dev is not None:
            updates["input_device"] = in_dev.name
        if out_dev is not None:
            updates["output_device"] = out_dev.name
        try:
            updates["buffer_size"] = int(buffer_var.get())
        except ValueError:
            pass
        save_settings(updates)

    def _update_latency_hint():
        try:
            size = int(buffer_var.get())
        except ValueError:
            return
        latency_hint.config(text=f"≈ {size / engine.sample_rate * 1000:.1f} ms par bloc")

    def _on_audio_setting_change(_event=None):
        _remember_audio_settings()
        _update_latency_hint()
        _update_source_widgets()
        _restart_stream_if_running()

    for combo in (input_combo, output_combo, buffer_combo):
        combo.bind("<<ComboboxSelected>>", _on_audio_setting_change)

    def _format_time(seconds):
        seconds = int(seconds)
        return f"{seconds // 60}:{seconds % 60:02d}"

    def _file_label_text():
        name = engine.get_file_name()
        if name is None:
            return "Aucun fichier choisi"
        duration = _format_time(engine.get_file_duration())
        if engine.is_running() and engine.input_source == SOURCE_FILE:
            if engine.is_file_finished():
                return f"{name}\nterminé · « Revenir au début » pour réécouter"
            return f"{name}\n{_format_time(engine.get_file_position())} / {duration}"
        return f"{name}\n{duration}"

    def _update_source_widgets():
        file_mode = source_var.get() == SOURCE_FILE
        if file_mode:
            file_area.tkraise()
            file_label.config(text=_file_label_text())
            state = "normal" if engine.has_file() else "disabled"
            loop_btn.configure(state=state)
            restart_btn.configure(state=state)
        else:
            device_area.tkraise()
            if not audio_ok:
                hint = "Audio indisponible : voir le README (sous Linux : sudo apt install libportaudio2)."
            elif not devices_state["input"]:
                hint = "Aucune entrée trouvée : branchez une carte son, ou choisissez un fichier."
            elif not is_audio_interface(input_combo.get()):
                hint = "Micro de l'ordinateur ? Mettez un casque, sinon le son siffle (larsen)."
            else:
                hint = "Branchez votre guitare sur cette carte son."
            device_hint.config(text=hint)
        if not engine.is_running():
            say(_idle_message())

    def _idle_message():
        if not audio_ok:
            return "L'audio n'est pas disponible sur cet ordinateur (voir README)."
        if source_var.get() == SOURCE_FILE and not engine.has_file():
            return "Choisissez un fichier audio à gauche, puis cliquez sur ▶ Jouer."
        if source_var.get() == SOURCE_FILE:
            return "Prêt. Cliquez sur ▶ Jouer pour écouter le fichier à travers vos pédales."
        return "Prêt. Branchez votre guitare, puis cliquez sur ▶ Jouer."

    def _restart_stream_if_running():
        if engine.is_running():
            engine.stop_realtime()
            start()

    def _on_source_change():
        engine.set_input_source(source_var.get())
        _update_source_widgets()
        _restart_stream_if_running()

    def _on_load_file():
        path = filedialog.askopenfilename(
            title="Choisir un fichier audio",
            filetypes=[("Fichiers audio", file_dialog_patterns()), ("Tous les fichiers", "*")],
        )
        if not path:
            return
        try:
            engine.load_file(path)
        except ValueError as exc:
            say(f"⚠  {exc}")
            return
        if source_var.get() != SOURCE_FILE:
            source_var.set(SOURCE_FILE)
            _on_source_change()
        else:
            _update_source_widgets()
        if not engine.is_running():
            say(f"Fichier prêt : {engine.get_file_name()}. Cliquez sur ▶ Jouer.")

    def _on_toggle_loop():
        engine.file_loop = not engine.file_loop
        if engine.file_loop:
            loop_btn.config(text=theme.icone("🔁") + "En boucle")
        else:
            loop_btn.config(text=theme.icone("➡") + "Une seule fois")

    def say(text):
        status.config(text=text)

    def _resolve_sample_rate(out_device_index, in_device_index):
        """Fréquence native de la carte choisie (sortie en priorité, puis
        entrée) plutôt qu'une valeur fixe."""
        all_devices = devices_state["output"] + devices_state["input"]
        for idx in (out_device_index, in_device_index):
            if idx is None:
                continue
            for d in all_devices:
                if d.index == idx and d.default_samplerate:
                    return int(d.default_samplerate)
        return 44100

    def start():
        if source_var.get() == SOURCE_FILE and not engine.has_file():
            say("Choisissez d'abord un fichier audio (panneau Entrée, à gauche).")
            return
        try:
            in_device = None
            if engine.input_source == SOURCE_DEVICE:
                in_device = _selected_device(input_combo, devices_state["input"])
            out_device = _selected_device(output_combo, devices_state["output"])
            engine.start_realtime(
                input_device=in_device, output_device=out_device,
                block_size=int(buffer_var.get()),
                sample_rate=_resolve_sample_rate(out_device, in_device),
            )
        except Exception as exc:
            say("⚠  Impossible de démarrer le son : essayez une autre carte son, "
                f"ou un buffer plus grand. ({exc})")
            _update_play_button()
            return
        _update_latency_hint()
        latency_ms = engine.get_stream_latency_ms()
        latency_text = f" · latence ≈ {latency_ms:.0f} ms" if latency_ms is not None else ""
        tech_label.config(text=f"{engine.sample_rate} Hz{latency_text}")
        if source_var.get() == SOURCE_FILE:
            say("●  Le fichier passe dans vos pédales : tournez les boutons pour entendre la différence !")
        else:
            say("●  Jouez ! Le son de votre guitare passe dans vos pédales.")
        _update_play_button()

    def stop():
        engine.stop_realtime()
        tech_label.config(text="Audio arrêté")
        say("Arrêté.")
        _update_play_button()
        if engine.is_recording():
            toggle_recording()
        if engine.is_demo_recording():
            toggle_demo()

    def toggle_play():
        if engine.is_running():
            stop()
        else:
            start()

    def _update_play_button():
        if engine.is_running():
            play_btn.config(text="■  Arrêter", style="Playing.TButton")
        else:
            play_btn.config(text="▶  Jouer", style="Play.TButton")

    demo_state = {"started_at": None}

    def toggle_demo():
        """Bouton rond rouge : enregistre le son final (après les effets) dans
        un fichier WAV choisi par l'utilisateur, pour partager une démo."""
        if not engine.is_demo_recording():
            engine.start_demo_recording()
            if not engine.is_running():
                start()
            if not engine.is_running():
                engine.stop_demo_recording()
                return
            demo_state["started_at"] = time.monotonic()
            record_button.set_recording(True)
            record_caption.config(text="0:00 — cliquez pour arrêter")
            say("●  Enregistrement en cours… Le rond rouge clignote tant que ça enregistre.")
            return

        audio = engine.stop_demo_recording()
        demo_state["started_at"] = None
        record_button.set_recording(False)
        record_caption.config(text="Enregistrer")
        if audio is None:
            say("Rien n'a été enregistré : le son n'était pas lancé.")
            return
        try:
            RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
            initial_dir = str(RECORDINGS_DIR)
        except OSError:
            initial_dir = str(Path.home())
        path = filedialog.asksaveasfilename(
            title="Enregistrer le son",
            initialdir=initial_dir,
            initialfile=datetime.datetime.now().strftime("demo_%Y%m%d-%H%M%S.wav"),
            defaultextension=".wav",
            filetypes=[("Fichier WAV", "*.wav")],
        )
        if not path:
            say("Enregistrement abandonné (aucun fichier choisi).")
            return
        try:
            saved = engine.save_wav(path, audio)
        except OSError as exc:
            say(f"⚠  Impossible d'enregistrer le fichier : {exc}")
            return
        say(theme.icone("💾") + f"Enregistré : {saved.name} ({len(audio) / engine.sample_rate:.0f} s)")

    def toggle_recording():
        """(Réglages) Enregistre l'entrée ET la sortie dans deux fichiers,
        pour comparer le son brut et le son avec effets."""
        if engine.is_recording():
            try:
                result = engine.stop_recording()
            except OSError as exc:
                record_btn.config(text="●  Enregistrer entrée + sortie")
                say(f"⚠  Impossible d'écrire dans {RECORDINGS_DIR} : {exc}")
                return
            record_btn.config(text="●  Enregistrer entrée + sortie")
            if result:
                input_path, output_path = result
                say(theme.icone("💾") + f"Enregistré dans recordings/ : {input_path.name} et {output_path.name}")
            else:
                say("Rien à enregistrer (lancez le son d'abord).")
        else:
            engine.start_recording()
            record_btn.config(text="■  Arrêter (entrée + sortie)")
            say("●  Enregistrement entrée + sortie en cours…")

    _update_latency_hint()
    if audio_ok:
        root.after(0, refresh_devices)
        if sys.platform == "darwin":
            root.after(2000, watch_devices)
        else:
            # Sous Windows et Linux, relire la liste des cartes est plus lent :
            # on le fait seulement quand on ouvre une des deux listes.
            input_combo.configure(postcommand=check_devices)
            output_combo.configure(postcommand=check_devices)
    else:
        for combo in (input_combo, output_combo, buffer_combo):
            combo.configure(state="disabled")
    _update_source_widgets()

    meter_state = {"clip_frames": 0, "was_running": False, "underruns": 0, "warn_frames": 0,
               "muted_said": False}

    mic_state = {"told": False}

    def _mic_short_line(app):
        """Résumé d'une ligne pour la barre d'état (les étapes sont dans la fenêtre)."""
        cible = f"« {app} »" if app else "l'application qui lance le pedalboard"
        return (f"⚠  macOS interdit l'entrée audio à {cible} : Réglages Système › "
                "Confidentialité et sécurité › Microphone, puis relancez.")

    def _check_microphone(show_dialog: bool) -> bool:
        """Demande à macOS si le pedalboard a le droit d'écouter l'entrée audio.

        Renvoie True quand l'accès est refusé. Le détail et la marche à suivre
        s'affichent alors dans une fenêtre (une seule fois par session, pour ne
        pas harceler), et un résumé reste dans la barre d'état.

        Hors macOS, et si la question ne peut pas être posée, on ne dit rien :
        c'est la détection par le silence (_update_mute_warning) qui prend le
        relais."""
        status = macos_audio.microphone_status()
        if status in (macos_audio.STATUS_GRANTED, macos_audio.STATUS_UNKNOWN):
            mic_state["told"] = False
            return False

        detail = macos_audio.permission_message(status)
        if status == macos_audio.STATUS_NOT_ASKED:
            say(detail)
            return False

        say(_mic_short_line(macos_audio.launching_app()))
        if show_dialog and not mic_state["told"]:
            mic_state["told"] = True
            messagebox.showwarning("Le pedalboard n'entend pas l'entrée audio", detail)
        return True

    def _microphone_startup_check():
        """Vérification au démarrage : autant prévenir avant le premier ▶ Jouer."""
        if source_var.get() == SOURCE_DEVICE:
            _check_microphone(show_dialog=True)

    def _update_mute_warning():
        """Prévient quand la carte son d'entrée ne renvoie plus rien du tout.

        Sous macOS, une application sans l'autorisation « Microphone » reçoit
        du silence parfait sans le moindre message d'erreur : le flux démarre,
        les diodes de la carte son réagissent, mais le pedalboard ne reçoit
        que des zéros. C'est la cause la plus fréquente d'un VU-mètre
        d'entrée désespérément vide."""
        muted = engine.input_looks_muted()
        short = "⚠  Aucun son n'entre" if muted else ""
        if mute_label.cget("text") != short:
            mute_label.config(text=short)
        if muted and not meter_state["muted_said"]:
            meter_state["muted_said"] = True
            # macOS sait pourquoi : on le lui demande plutôt que de deviner.
            if not _check_microphone(show_dialog=True):
                say(MUTED_INPUT_HELP)
        elif not muted:
            meter_state["muted_said"] = False

    def refresh_meters():
        if engine.has_stopped_alone():
            stop()
            say("⚠  Le son s'est arrêté : une pédale a planté (l'erreur est dans le terminal) "
                "ou la carte son a été débranchée.")
        running = engine.is_running()
        if running and engine.input_source == SOURCE_FILE:
            text = _file_label_text()
            if file_label.cget("text") != text:
                file_label.config(text=text)
        if demo_state["started_at"] is not None:
            elapsed = _format_time(time.monotonic() - demo_state["started_at"])
            caption = f"{elapsed} — cliquez pour arrêter"
            if record_caption.cget("text") != caption:
                record_caption.config(text=caption)
        just_changed = running != meter_state["was_running"]
        meter_state["was_running"] = running
        if just_changed:
            _update_play_button()

        if running or just_changed:
            input_meter.set_level_db(engine.get_input_level_db())
            output_meter.set_level_db(engine.get_output_level_db())

            if running:
                if engine.consume_clip_flag():
                    meter_state["clip_frames"] = CLIP_HOLD_FRAMES
                elif meter_state["clip_frames"] > 0:
                    meter_state["clip_frames"] -= 1
                clip_led.set_on(meter_state["clip_frames"] > 0)

                _update_mute_warning()

                count = engine.get_underrun_count()
                underrun_label.config(text=f"Blocs perdus : {count}")
                if count - meter_state["underruns"] >= 2:
                    meter_state["warn_frames"] = 75
                meter_state["underruns"] = count
            else:
                meter_state["clip_frames"] = 0
                meter_state["underruns"] = 0
                meter_state["muted_said"] = False
                clip_led.set_on(False)
                if mute_label.cget("text"):
                    mute_label.config(text="")

        if meter_state["warn_frames"] > 0:
            meter_state["warn_frames"] -= 1
            if not warning_label.cget("text"):
                warning_label.config(
                    text="⚠  Le son hache : dans ⚙ Réglages (en bas), choisissez un buffer plus grand.")
        elif warning_label.cget("text"):
            warning_label.config(text="")

        root.after(METER_REFRESH_MS if running else IDLE_POLL_MS, refresh_meters)

    refresh_meters()
    root.after(400, _microphone_startup_check)

    def on_close():
        """Fermer la fenêtre arrête le son (et propose d'enregistrer la prise en cours)."""
        if engine.is_running():
            stop()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)


if __name__ == "__main__":
    if tk.TkVersion < 8.6:
        sys.exit("Ce Python utilise un Tk trop ancien (c'est le cas du Python fourni avec macOS). "
                 "Installez Python depuis python.org, supprimez le dossier .venv, "
                 "recréez-le, puis relancez (voir le README).")
    app = build_app()
    app.mainloop()
