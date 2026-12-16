"""
Presets de PEDALBOARD (Modèle) : sauvegarder/charger la configuration
COMPLETE de la pile — quels effets, dans quel ordre, avec quelles
valeurs de paramètres et quel état actif/inactif.

À ne pas confondre avec les presets PAR EFFET (`AudioEffect.presets`) :
ceux-là ne concernent qu'une seule pédale isolée ; ceux-ci concernent
tout le pedalboard en une fois.

Stocké en JSON dans board_presets/presets.json, à côté de l'application
(lisible/modifiable à la main si besoin). Le fichier est créé au premier
lancement, avec les presets de BUILTIN_BOARD_PRESETS.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .base_effect import AudioEffect
from .pedalboard import EffectsStack

DEFAULT_PRESETS_PATH = Path(__file__).resolve().parent.parent / "board_presets" / "presets.json"

BUILTIN_BOARD_PRESETS: Dict[str, List[Dict[str, Any]]] = {
    "Accordeur + gain": [
        {"type": "Accordeur", "enabled": True, "values": {}},
        {"type": "Mon gain", "enabled": True, "values": {"gain": 2.0}},
    ],
}


def stack_to_dict(stack: EffectsStack) -> List[Dict[str, Any]]:
    """Sérialise la pile en une structure de données simple (JSON-compatible)."""
    return [
        {
            "type": effect.name,
            "enabled": effect.enabled,
            "values": dict(effect.values),
        }
        for effect in stack.effects
    ]


def stack_from_dict(data: List[Dict[str, Any]], effect_registry: dict) -> List[AudioEffect]:
    """
    Reconstruit une liste d'instances d'effets à partir d'une sérialisation.
    Un effet inconnu (registre différent, version future) ou un paramètre
    inconnu est ignoré proprement plutôt que de faire planter le chargement.
    """
    effects: List[AudioEffect] = []
    for item in data:
        effect_class = effect_registry.get(item.get("type"))
        if effect_class is None:
            continue
        effect = effect_class()
        for name, value in item.get("values", {}).items():
            try:
                effect.set_param(name, value)
            except KeyError:
                pass
        effect.enabled = bool(item.get("enabled", True))
        effects.append(effect)
    return effects


class BoardPresetStore:
    """Gère la sauvegarde/le chargement des presets de pedalboard sur disque."""

    def __init__(self, path: Optional[Path] = None):
        self.path = path or DEFAULT_PRESETS_PATH
        if not self.path.exists():
            try:
                self._save_all(dict(BUILTIN_BOARD_PRESETS))
            except OSError:
                pass

    def _load_all(self) -> Dict[str, Any]:
        if not self.path.exists():
            return {}
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (ValueError, OSError):
            return {}
        return data if isinstance(data, dict) else {}

    def _save_all(self, data: Dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def list_names(self) -> List[str]:
        return sorted(self._load_all().keys())

    def save(self, name: str, stack: EffectsStack) -> None:
        all_presets = self._load_all()
        all_presets[name] = stack_to_dict(stack)
        self._save_all(all_presets)

    def load(self, name: str, effect_registry: dict) -> List[AudioEffect]:
        all_presets = self._load_all()
        if name not in all_presets:
            raise KeyError(f"Preset de pedalboard inconnu : {name}")
        return stack_from_dict(all_presets[name], effect_registry)

    def delete(self, name: str) -> None:
        all_presets = self._load_all()
        if name in all_presets:
            del all_presets[name]
            self._save_all(all_presets)
