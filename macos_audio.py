"""Vérifie, sous macOS, que le pedalboard a le droit d'écouter l'entrée audio.

macOS protège toute entrée audio — le micro intégré comme une interface
branchée en USB — derrière l'autorisation « Microphone ». Une application
qui ne l'a pas ne reçoit pas d'erreur : le flux audio démarre normalement,
les diodes de la carte son réagissent, mais pas un seul échantillon non nul
n'arrive. Le VU-mètre d'entrée reste désespérément vide, sans explication.

Pire : un refus est définitif. macOS ne repose plus jamais la question, il
se contente de servir du silence à chaque lancement.

Le piège, c'est que cette autorisation appartient à l'application **qui
lance** le pedalboard (Terminal, PyCharm, VS Code…), pas à Python. Chercher
« Python » dans les Réglages Système ne donne donc rien.

D'où les deux questions auxquelles répond ce module :

- `microphone_status()` : ce que macOS répond, via AVFoundation. On
  l'interroge avec `ctypes`, inclus dans Python : rien à installer ;
- `launching_app()` : le nom de l'application à autoriser, retrouvé en
  remontant de parent en parent la liste des processus.

Sur les autres systèmes (Windows, Linux), il n'y a pas d'équivalent : les
fonctions renvoient `STATUS_UNKNOWN` et `None`, et l'appelant se rabat sur
la détection par le silence (voir `AudioEngine.input_looks_muted`).
"""
import ctypes
import ctypes.util
import os
import subprocess
import sys
from typing import Optional

IS_MACOS = sys.platform == "darwin"

STATUS_GRANTED = "autorise"
STATUS_DENIED = "refuse"
STATUS_NOT_ASKED = "jamais_demande"
STATUS_RESTRICTED = "restreint"
STATUS_UNKNOWN = "inconnu"

# Valeurs renvoyées par AVCaptureDevice.authorizationStatusForMediaType:
_AV_STATUS = {
    0: STATUS_NOT_ASKED,
    1: STATUS_RESTRICTED,   # bridé par un contrôle parental ou une politique d'entreprise
    2: STATUS_DENIED,
    3: STATUS_GRANTED,
}

# Les bibliothèques système, chargées une seule fois (voir _objc_runtime).
_runtime = None


def _objc_runtime():
    """Charge AVFoundation et le moteur Objective-C, ou None si c'est impossible.

    AVFoundation doit être chargé pour que la classe AVCaptureDevice existe ;
    libobjc fournit de quoi appeler une méthode Objective-C depuis Python.
    """
    global _runtime
    if _runtime is None:
        ctypes.cdll.LoadLibrary(
            "/System/Library/Frameworks/AVFoundation.framework/AVFoundation")
        objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]
        _runtime = objc
    return _runtime


def microphone_status() -> str:
    """Ce que macOS répond à « cette application peut-elle écouter l'audio ? ».

    Renvoie une des constantes STATUS_*. La question est posée à AVFoundation,
    qui fait autorité : c'est le même verdict que celui appliqué au flux audio.
    Toute erreur (autre système, framework indisponible…) donne STATUS_UNKNOWN,
    jamais une exception : savoir est un confort, pas une condition pour jouer.
    """
    if not IS_MACOS:
        return STATUS_UNKNOWN
    try:
        objc = _objc_runtime()

        # [NSString stringWithUTF8String:"soun"] -> AVMediaTypeAudio
        send = objc["objc_msgSend"]
        send.restype = ctypes.c_void_p
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p]
        media_type = send(objc.objc_getClass(b"NSString"),
                          objc.sel_registerName(b"stringWithUTF8String:"),
                          b"soun")

        # [AVCaptureDevice authorizationStatusForMediaType:AVMediaTypeAudio]
        send = objc["objc_msgSend"]
        send.restype = ctypes.c_long
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        code = send(objc.objc_getClass(b"AVCaptureDevice"),
                    objc.sel_registerName(b"authorizationStatusForMediaType:"),
                    ctypes.c_void_p(media_type))
        return _AV_STATUS.get(int(code), STATUS_UNKNOWN)
    except Exception:
        return STATUS_UNKNOWN


def launching_app() -> Optional[str]:
    """Nom de l'application à autoriser : « Terminal », « PyCharm »…

    C'est elle qui détient l'autorisation, pas Python. On remonte les
    processus parents jusqu'à tomber sur une application macOS (un dossier
    « …app »), par exemple :

        python main.py
          └─ -bash
               └─ login
                    └─ /System/Applications/Utilities/Terminal.app/… -> « Terminal »

    Renvoie None si aucun parent n'est une application (lancement par SSH,
    par un service…) ou sur un autre système : l'appelant donne alors un
    message générique.
    """
    if not IS_MACOS:
        return None
    pid = os.getpid()
    for _ in range(12):            # garde-fou : jamais de boucle infinie
        try:
            ligne = subprocess.run(
                ["ps", "-o", "ppid=,comm=", "-p", str(pid)],
                capture_output=True, text=True, timeout=2,
            ).stdout.strip()
        except Exception:
            return None
        if not ligne:
            return None
        ppid, _, chemin = ligne.partition(" ")
        nom = _app_name(chemin.strip())
        if nom:
            return nom
        try:
            pid = int(ppid)
        except ValueError:
            return None
        if pid <= 1:               # launchd : on est remonté jusqu'en haut
            return None
    return None


def _app_name(chemin: str) -> Optional[str]:
    """« /Applications/PyCharm.app/Contents/MacOS/pycharm » -> « PyCharm »."""
    for morceau in chemin.split("/"):
        if morceau.endswith(".app"):
            return morceau[:-len(".app")]
    return None


def permission_message(status: Optional[str] = None) -> Optional[str]:
    """Explication et marche à suivre, prêtes à afficher. None si tout va bien.

    Le nom de l'application à autoriser est inséré dans le texte quand on a
    pu le retrouver : c'est la seule information que l'utilisateur ne peut
    pas deviner, puisque les Réglages Système ne parlent jamais de Python.
    """
    if status is None:
        status = microphone_status()
    if status in (STATUS_GRANTED, STATUS_UNKNOWN):
        return None

    app = launching_app()
    cible = f"« {app} »" if app else "l'application qui lance le pedalboard (Terminal, PyCharm…)"

    if status == STATUS_NOT_ASKED:
        return ("macOS va demander l'autorisation d'utiliser l'entrée audio au premier "
                f"clic sur ▶ Jouer, pour {cible} : réponds « Autoriser ». "
                "Si tu refuses, la question ne sera plus jamais posée et le pedalboard "
                "ne recevra plus que du silence.")

    if status == STATUS_RESTRICTED:
        return ("macOS interdit l'accès à l'entrée audio sur cet ordinateur (contrôle "
                "parental ou réglage d'entreprise). Le pedalboard ne recevra que du "
                "silence : utilise la source « Fichier audio » en attendant, ou "
                "demande la levée de cette restriction.")

    quitter = f"Quitte complètement {app} (⌘Q)" if app else "Quitte complètement cette application (⌘Q)"
    return (
        "Le pedalboard n'a pas le droit d'écouter l'entrée audio : macOS lui envoie du "
        "silence, sans erreur. La carte son, elle, reçoit bien la guitare — ses diodes "
        "réagissent normalement.\n\n"
        f"L'autorisation appartient à {cible}, pas à Python : inutile de chercher "
        "« Python » dans les Réglages Système.\n\n"
        "1.  Ouvre  Réglages Système › Confidentialité et sécurité › Microphone\n"
        f"2.  Active {cible}\n"
        f"3.  {quitter} : fermer la fenêtre ne suffit pas\n"
        "4.  Relance cette application, puis le pedalboard\n\n"
        "En attendant, la source « Fichier audio » (panneau Entrée) fonctionne : elle "
        "ne passe pas par l'entrée de la carte son."
    )
