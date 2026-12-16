"""
Réglages de l'application mémorisés d'une session à l'autre (cartes son
choisies, taille de buffer, thème), dans un petit fichier JSON du dossier
personnel : ~/.guitar_pedalboard/settings.json (Windows, macOS, Linux).

Les cartes son sont retenues par leur NOM, pas par leur numéro : les
numéros attribués par PortAudio changent quand on branche ou débranche
une interface.

Toute erreur de lecture/écriture est ignorée : au pire, l'application
repart sur les réglages par défaut.
"""
import json
from pathlib import Path
from typing import Any, Dict

from theme import DEFAULT_THEME, THEMES

SETTINGS_PATH = Path.home() / ".guitar_pedalboard" / "settings.json"


def load_settings(path: Path = SETTINGS_PATH) -> Dict[str, Any]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    return _ranger_theme(data)


def _ranger_theme(data: Dict[str, Any]) -> Dict[str, Any]:
    """Range le thème sous la clé « theme ».

    Un ancien fichier l'appelait « style » (et avait une clé « skin », qui
    ne sert plus). Un thème inconnu devient le thème par défaut.
    """
    ancien = data.pop("style", None)
    data.pop("skin", None)
    nom = data.get("theme", ancien)
    if not isinstance(nom, str) or nom not in THEMES:
        nom = DEFAULT_THEME
    data["theme"] = nom
    return data


def save_settings(updates: Dict[str, Any], path: Path = SETTINGS_PATH) -> None:
    """Fusionne `updates` dans les réglages enregistrés."""
    data = load_settings(path)
    data.update(updates)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError:
        pass
