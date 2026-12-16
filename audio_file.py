"""
Lecture de fichiers audio utilisés comme SOURCE du pedalboard (à la place
d'une guitare branchée) : pour les personnes sans instrument, ou pour
faire une démo reproductible.

- Avec le paquet `soundfile` (pip install soundfile) : WAV, AIFF, FLAC,
  OGG, et MP3 selon la version de libsndfile.
- Sans lui : WAV PCM uniquement (8, 16, 24 ou 32 bits), via le module
  standard `wave`.

Le signal est toujours renvoyé en MONO float32 dans [-1, 1] (la pile
d'effets travaille en mono) ; un fichier stéréo est mixé (moyenne des canaux).
"""
from pathlib import Path
from typing import Tuple
import wave

import numpy as np

try:
    import soundfile as sf
    HAS_SOUNDFILE = True
except (ImportError, OSError):
    HAS_SOUNDFILE = False


def supported_extensions():
    """Extensions proposées dans la boîte de dialogue d'ouverture."""
    if not HAS_SOUNDFILE:
        return [".wav"]
    try:
        formats = set(sf.available_formats())
    except Exception:
        formats = {"WAV"}
    by_format = {
        "WAV": [".wav"], "AIFF": [".aif", ".aiff"], "FLAC": [".flac"],
        "OGG": [".ogg"], "MP3": [".mp3"],
    }
    return [ext for fmt, exts in by_format.items() if fmt in formats for ext in exts]


def file_dialog_patterns():
    """Motifs pour la boîte de dialogue, en minuscules ET majuscules : sous
    Linux, le filtre distingue la casse (« MUSIQUE.WAV » serait invisible)."""
    exts = supported_extensions()
    return " ".join(f"*{e}" for e in exts) + " " + " ".join(f"*{e.upper()}" for e in exts)


def load_audio_file(path) -> Tuple[np.ndarray, int]:
    """Charge un fichier audio. Renvoie (signal mono float32, fréquence d'échantillonnage).

    Lève ValueError avec un message lisible si le fichier ne peut pas être lu.
    """
    path = Path(path)
    if HAS_SOUNDFILE:
        try:
            data, sample_rate = sf.read(str(path), dtype="float32", always_2d=True)
        except Exception as exc:
            raise ValueError(
                f"Impossible de lire « {path.name} » : format non reconnu ou fichier abîmé."
            ) from exc
        mono = data.mean(axis=1)
    else:
        mono, sample_rate = _load_wav_pcm(path)

    if mono.size == 0:
        raise ValueError(f"« {path.name} » ne contient aucun son.")
    return np.ascontiguousarray(mono, dtype=np.float32), int(sample_rate)


def _load_wav_pcm(path: Path) -> Tuple[np.ndarray, int]:
    try:
        with wave.open(str(path), "rb") as wf:
            channels = wf.getnchannels()
            width = wf.getsampwidth()
            sample_rate = wf.getframerate()
            raw = wf.readframes(wf.getnframes())
    except (wave.Error, EOFError, OSError) as exc:
        raise ValueError(
            f"Impossible de lire « {path.name} » ({exc}). Sans le paquet "
            f"'soundfile', seuls les WAV PCM sont acceptés : pip install soundfile"
        ) from exc

    if width == 1:
        samples = (np.asarray(np.frombuffer(raw, dtype=np.uint8), dtype=np.float32) - 128.0) / 128.0
    elif width == 2:
        samples = np.asarray(np.frombuffer(raw, dtype="<i2"), dtype=np.float32) / 32768.0
    elif width == 3:
        b = np.asarray(np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3), dtype=np.int32)
        ints = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        ints = np.where(ints >= 1 << 23, ints - (1 << 24), ints)
        samples = np.asarray(ints, dtype=np.float32) / float(1 << 23)
    elif width == 4:
        samples = np.asarray(np.frombuffer(raw, dtype="<i4"), dtype=np.float32) / float(1 << 31)
    else:
        raise ValueError(f"« {path.name} » : format WAV non pris en charge ({width * 8} bits).")

    samples = samples[: len(samples) - len(samples) % channels]
    return samples.reshape(-1, channels).mean(axis=1), sample_rate


def resample(audio: np.ndarray, src_rate: int, dst_rate: int) -> np.ndarray:
    """Change la fréquence d'échantillonnage (interpolation linéaire).

    Suffisant pour jouer un fichier de démo à la fréquence de la carte son :
    sans ça, un fichier en 44100 Hz joué sur une carte à 48000 Hz sonnerait
    plus aigu et plus rapide.
    """
    if src_rate == dst_rate or audio.size == 0:
        return np.asarray(audio, dtype=np.float32)
    duration = audio.size / src_rate
    n_out = max(1, int(round(duration * dst_rate)))
    t_out = np.arange(n_out) * (src_rate / dst_rate)
    return np.asarray(np.interp(t_out, np.arange(audio.size), audio), dtype=np.float32)
