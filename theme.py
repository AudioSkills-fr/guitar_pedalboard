"""
Thème visuel de l'application : couleurs + styles ttk, réunis ici pour que
les Vues restent simples (elles lisent les couleurs du thème, jamais de
couleurs en dur).

Un thème est un dictionnaire de couleurs (THEMES). Deux thèmes au choix,
dans ⚙ Réglages :
    « clair »  : le look des vidéos AudioSkills (papier, encre, orange) ;
    « sombre » : fond bleu nuit, accent violet.
Le thème est choisi au démarrage avec set_theme(), avant de construire l'UI.
"""
import sys
import tkinter as tk
from tkinter import ttk

THEMES = {
    "clair": dict(
        TITRE="Clair",
        BG="#f7f5ef",
        BG_ELEVATED="#ffffff",
        CARD_BG="#efece4",
        BORDER="#d9d5ca",
        TEXT="#1c1c1e",
        TEXT_MUTED="#78746c",
        ACCENT="#e8590c",
        ACCENT_TEXT="#ffffff",
        DANGER="#d00818",
        DANGER_HOVER="#a80614",
        SUCCESS="#2a9d55",
        SUCCESS_HOVER="#238a4a",
        SUCCESS_TEXT="#ffffff",
        WARNING="#b7791f",
        OUTLINE="#1c1c1e",
        TRACK="#e2ded4",
        KNOB_BODY="#f4f2ec",
        KNOB_INDICATOR="#1c1c1e",
        FOOTSWITCH_RING="#d9d5ca",
        FOOTSWITCH_OFF="#b5b0a5",
        LED_ON="#3ddc84",
        LED_OFF="#4a4640",
        SCREW="#8a857b",
        JACK="#1c1c1e",
        PEDAL_FIELD="#ffffff",
        SCREEN_BG="#ffffff",
        SCREEN_BORDER="#1c1c1e",
        LCD_BORDER="#1c1c1e",
        SCREEN_LINE="#e8590c",
        SCREEN_REF="#c9c4b8",
        SCREEN_TEXT="#2a9d55",
        SCREEN_INFO="#1e78c8",
        SCREEN_MARK_OUTLINE="#1c1c1e",
        REC_RING="#d9d5ca", REC_RING_HOVER="#78746c",
        REC_BODY="#ffffff", REC_BODY_HOVER="#f3f1ea",
        REC_DOT="#d00818", REC_BODY_ON="#fde3e5", REC_DOT_DIM="#f0a3a9",
        REC_DISABLED=("#e2ded4", "#f3f1ea", "#e6c3c6"),
        CLIP_OFF="#e2ded4",
        DARK_TEXT="#1c1c1e", LIGHT_TEXT="#ffffff",
        TUNER_TARGET="#1c1c1e",
        PEDALES={"Accordeur": "#2b2b2e", "Mon gain": "#e8590c"},
    ),
    "sombre": dict(
        TITRE="Sombre",
        BG="#1c1d26",
        BG_ELEVATED="#20212c",
        CARD_BG="#2a2b3a",
        BORDER="#3a3c50",
        TEXT="#f2f2f7",
        TEXT_MUTED="#9797ac",
        ACCENT="#7c5cff",
        ACCENT_TEXT="#ffffff",
        DANGER="#ff5c72",
        DANGER_HOVER="#ff2e4f",
        SUCCESS="#3ddc84",
        SUCCESS_HOVER="#2ec46e",
        SUCCESS_TEXT="#0d1f14",
        WARNING="#ffd166",
        OUTLINE="#14151d",
        TRACK="#2a2b3a",
        KNOB_BODY="#2b2c3a",
        KNOB_INDICATOR=None,
        FOOTSWITCH_RING="#3a3c50",
        FOOTSWITCH_OFF="#5a5c70",
        LED_ON="#3ddc84",
        LED_OFF="#14151d",
        SCREW="#1a1a1a",
        JACK="#0d0d12",
        PEDAL_FIELD="#14151d",
        SCREEN_BG="#0d0d12",
        SCREEN_BORDER="#14151d",
        LCD_BORDER="#0d0d12",
        SCREEN_LINE="#f2f2f7",
        SCREEN_REF="#3a3c50",
        SCREEN_TEXT="#3ddc84",
        SCREEN_INFO="#4ad9ff",
        SCREEN_MARK_OUTLINE="#ffffff",
        REC_RING="#3a3c50", REC_RING_HOVER="#5a5c70",
        REC_BODY="#2a2b3a", REC_BODY_HOVER="#34354a",
        REC_DOT="#ff3b4f", REC_BODY_ON="#3a1f27", REC_DOT_DIM="#7a1f2c",
        REC_DISABLED=("#2a2b3a", "#24252f", "#5a3a42"),
        CLIP_OFF="#3a3c50",
        DARK_TEXT="#1c1d26", LIGHT_TEXT="#f5f5f7",
        TUNER_TARGET="#f2f2f7",
        PEDALES={"Accordeur": "#4ad9ff", "Mon gain": "#ff6b4a"},
    ),
}

DEFAULT_THEME = "clair"
FONT_FAMILY = "Segoe UI"


def set_theme(nom: str) -> None:
    """Choisit le thème (« clair » par défaut si `nom` est inconnu). À appeler
    AVANT de construire l'UI : les vues lisent les couleurs en se créant."""
    global THEME_ACTIF
    if nom not in THEMES:
        nom = DEFAULT_THEME
    THEME_ACTIF = nom
    globals().update(THEMES[nom])


def lister_themes():
    """Les thèmes proposés : [(nom, titre)], « clair » en premier."""
    return [(nom, couleurs["TITRE"]) for nom, couleurs in THEMES.items()]


set_theme(DEFAULT_THEME)


def icone(symbole: str, espace: str = "  ") -> str:
    """Un symbole à mettre devant un texte : icone("🎸") + "Guitare".

    Sous Linux on s'en passe : certaines versions plantent en dessinant
    un émoji en couleur.
    """
    if sys.platform.startswith("linux"):
        return ""
    return symbole + espace


def effect_color(effect_name: str) -> str:
    """Couleur du boîtier d'une pédale (l'accent du thème si elle n'en a pas)."""
    return PEDALES.get(effect_name, ACCENT)


def contrasting_text_color(hex_color: str) -> str:
    """Noir ou blanc (approx.) selon la luminosité de hex_color, pour rester lisible
    quelle que soit la couleur de la pédale (texte imprimé sur le boîtier)."""
    hex_color = hex_color.lstrip("#")
    r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    return DARK_TEXT if luminance > 150 else LIGHT_TEXT


def apply_theme(root: tk.Tk) -> None:
    """À appeler une seule fois, juste après la création de la fenêtre racine."""
    root.configure(bg=BG)

    root.option_add("*TCombobox*Listbox.background", CARD_BG)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
    root.option_add("*TCombobox*Listbox.selectForeground", ACCENT_TEXT)
    root.option_add("*TCombobox*Listbox.font", (FONT_FAMILY, 10))

    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")

    default_font = (FONT_FAMILY, 10)
    title_font = (FONT_FAMILY, 16, "bold")
    subtitle_font = (FONT_FAMILY, 9)
    small_font = (FONT_FAMILY, 9)

    style.configure(".", background=BG, foreground=TEXT, font=default_font)

    style.configure("TFrame", background=BG)
    style.configure("Toolbar.TFrame", background=BG_ELEVATED)
    style.configure("Header.TFrame", background=BG)

    style.configure("TLabel", background=BG, foreground=TEXT, font=default_font)
    style.configure("Muted.TLabel", background=BG, foreground=TEXT_MUTED, font=small_font)
    style.configure("Title.TLabel", background=BG, foreground=TEXT, font=title_font)
    style.configure("Subtitle.TLabel", background=BG, foreground=TEXT_MUTED, font=subtitle_font)
    style.configure("Toolbar.TLabel", background=BG_ELEVATED, foreground=TEXT, font=default_font)
    style.configure("ToolbarMuted.TLabel", background=BG_ELEVATED, foreground=TEXT_MUTED, font=small_font)

    style.configure(
        "TButton", background=CARD_BG, foreground=TEXT, borderwidth=0,
        focuscolor=CARD_BG, padding=6, font=default_font,
    )
    style.map("TButton", background=[("active", BORDER)])

    style.configure(
        "Danger.TButton", background=CARD_BG, foreground=DANGER_HOVER,
        borderwidth=0, focuscolor=CARD_BG, padding=(8, 4), font=(FONT_FAMILY, 10, "bold"),
    )
    style.map("Danger.TButton", background=[("active", DANGER)], foreground=[("active", ACCENT_TEXT)])

    style.configure(
        "Icon.TButton", background=CARD_BG, foreground=TEXT_MUTED,
        borderwidth=0, focuscolor=CARD_BG, padding=2, font=(FONT_FAMILY, 8),
    )
    style.map("Icon.TButton", background=[("active", BORDER)], foreground=[("active", TEXT)])

    style.configure(
        "Refresh.TButton", background=BG_ELEVATED, foreground=TEXT_MUTED,
        borderwidth=1, bordercolor=BORDER, focuscolor=BG_ELEVATED, padding=(8, 5), font=small_font,
    )
    style.map(
        "Refresh.TButton",
        background=[("active", BORDER)], foreground=[("active", TEXT)],
    )

    big_font = (FONT_FAMILY, 13, "bold")
    style.configure(
        "Play.TButton", background=SUCCESS, foreground=SUCCESS_TEXT,
        borderwidth=0, focuscolor=SUCCESS, padding=(22, 10), font=big_font,
    )
    style.map(
        "Play.TButton",
        background=[("disabled", BORDER), ("active", SUCCESS_HOVER)],
        foreground=[("disabled", TEXT_MUTED)],
    )
    style.configure(
        "Playing.TButton", background=DANGER, foreground=ACCENT_TEXT,
        borderwidth=0, focuscolor=DANGER, padding=(22, 10), font=big_font,
    )
    style.map("Playing.TButton", background=[("active", DANGER_HOVER)])

    style.configure(
        "Source.Toolbutton", background=CARD_BG, foreground=TEXT,
        borderwidth=0, padding=(14, 7), font=default_font, anchor="center",
    )
    style.map(
        "Source.Toolbutton",
        background=[("selected", ACCENT), ("active", BORDER)],
        foreground=[("selected", ACCENT_TEXT)],
    )

    style.configure("PanelTitle.TLabel", background=BG_ELEVATED, foreground=TEXT,
                    font=(FONT_FAMILY, 13, "bold"))
    style.configure("PanelField.TLabel", background=BG_ELEVATED, foreground=TEXT_MUTED,
                    font=(FONT_FAMILY, 9, "bold"))
    style.configure("Status.TLabel", background=BG_ELEVATED, foreground=TEXT, font=(FONT_FAMILY, 11))
    style.configure("Warning.TLabel", background=BG_ELEVATED, foreground=WARNING, font=small_font)
    style.configure("Advanced.TFrame", background=BG)
    style.configure("Advanced.TLabel", background=BG, foreground=TEXT_MUTED, font=small_font)
    style.configure("AdvancedTitle.TLabel", background=BG, foreground=TEXT, font=small_font)

    style.configure(
        "TCombobox", fieldbackground=CARD_BG, background=CARD_BG,
        foreground=TEXT, arrowcolor=TEXT_MUTED, borderwidth=0, padding=6,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", CARD_BG), ("disabled", BG_ELEVATED)],
        foreground=[("readonly", TEXT), ("disabled", TEXT_MUTED)],
    )
    # Champ de saisie des fenêtres « Ouvrir » / « Enregistrer » sous Linux.
    style.configure("TEntry", fieldbackground=CARD_BG, foreground=TEXT, insertcolor=TEXT)

    style.configure(
        "Toolbar.TCombobox", fieldbackground=BG_ELEVATED, background=BG_ELEVATED,
        foreground=TEXT, arrowcolor=TEXT_MUTED, borderwidth=1, padding=5,
        postoffset=(0, 0, 110, 0), insertcolor=TEXT,
    )
    style.map(
        "Toolbar.TCombobox",
        fieldbackground=[("readonly", BG_ELEVATED), ("disabled", BG_ELEVATED)],
        foreground=[("disabled", TEXT_MUTED)],
    )

    style.configure(
        "Pedal.TCombobox", fieldbackground=PEDAL_FIELD, background=PEDAL_FIELD,
        foreground=TEXT, arrowcolor=TEXT_MUTED, borderwidth=0, padding=3,
    )
    style.map("Pedal.TCombobox", fieldbackground=[("readonly", PEDAL_FIELD)])

