"""
Détection de hauteur (pitch) pour l'accordeur — indépendant du reste du
modèle audio, réutilisable/testable tout seul.

Algorithme : autocorrélation sur une fenêtre glissante, restreinte à la
plage de fréquences utile pour une guitare, avec interpolation
parabolique pour affiner le pic. Suffisant pour un accordeur (pas besoin
d'un YIN/CREPE complet), tant que le signal d'entrée n'est pas trop
faible ou trop bruité.
"""
from dataclasses import dataclass
from typing import Optional
import math
import time
import numpy as np

from .base_effect import AudioEffect

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

WINDOW_SIZE = 4096
HOP_SIZE = 2048

FREQ_MIN = 70.0
FREQ_MAX = 500.0

SILENCE_RMS = 0.01


@dataclass
class TunerReading:
    note: Optional[str]
    frequency: float
    cents: float


NO_READING = TunerReading(note=None, frequency=0.0, cents=0.0)


def frequency_to_note(frequency: float) -> TunerReading:
    """Convertit une fréquence en note tempérée la plus proche + écart en cents."""
    if frequency <= 0:
        return NO_READING

    midi = 69 + 12 * math.log2(frequency / 440.0)
    nearest_midi = round(midi)
    cents = (midi - nearest_midi) * 100
    note_index = int(nearest_midi) % 12
    octave = int(nearest_midi) // 12 - 1
    note_name = f"{NOTE_NAMES[note_index]}{octave}"
    return TunerReading(note=note_name, frequency=frequency, cents=cents)


def estimate_pitch(buffer: np.ndarray, sample_rate: int,
                    fmin: float = FREQ_MIN, fmax: float = FREQ_MAX) -> Optional[float]:
    """Estime la fréquence fondamentale d'un buffer mono, ou None si indétectable."""
    if buffer.size == 0:
        return None

    signal = np.asarray(buffer, dtype=np.float64)
    signal = signal - np.mean(signal)

    rms = float(np.sqrt(np.mean(np.square(signal))))
    if rms < SILENCE_RMS:
        return None

    windowed = signal * np.hanning(len(signal))
    n = len(windowed)
    spectrum = np.fft.rfft(windowed, 2 * n)
    corr = np.fft.irfft(spectrum * np.conj(spectrum), 2 * n)[:n]

    lag_min = max(1, int(sample_rate / fmax))
    lag_max = min(int(sample_rate / fmin), len(corr) - 1)
    if lag_min >= lag_max:
        return None

    segment = corr[lag_min:lag_max]
    if segment.size == 0:
        return None
    peak_lag = lag_min + int(np.argmax(segment))

    if 0 < peak_lag < len(corr) - 1:
        alpha, beta, gamma = corr[peak_lag - 1], corr[peak_lag], corr[peak_lag + 1]
        denom = alpha - 2 * beta + gamma
        if denom != 0:
            peak_lag = peak_lag + 0.5 * (alpha - gamma) / denom

    if peak_lag <= 0:
        return None

    freq = sample_rate / peak_lag
    if fmin <= freq <= fmax:
        return freq
    return None


class PitchDetector:
    """
    Maintient une fenêtre glissante du signal d'entrée et ré-estime la
    hauteur détectée à intervalles réguliers (pas à chaque callback audio,
    pour rester léger).
    """

    def __init__(self, sample_rate: int, window_size: int = WINDOW_SIZE, hop_size: int = HOP_SIZE):
        self.sample_rate = sample_rate
        self.window_size = window_size
        self.hop_size = hop_size
        self._buffer = np.zeros(window_size, dtype=np.float32)
        self._samples_since_analysis = 0
        self._reading = NO_READING

    def push(self, block: np.ndarray) -> None:
        """Ajoute un nouveau bloc audio (mono) à la fenêtre glissante."""
        n = len(block)
        if n >= self.window_size:
            self._buffer[:] = block[-self.window_size:]
        else:
            self._buffer = np.roll(self._buffer, -n)
            self._buffer[-n:] = block

        self._samples_since_analysis += n
        if self._samples_since_analysis >= self.hop_size:
            self._samples_since_analysis = 0
            self._analyze()

    def _analyze(self) -> None:
        freq = estimate_pitch(self._buffer, self.sample_rate)
        self._reading = frequency_to_note(freq) if freq else NO_READING

    def get_reading(self) -> TunerReading:
        return self._reading


class TunerEffect(AudioEffect):
    """
    Accordeur sous forme de "pédale" : comme toute pédale, on peut
    l'ajouter/la déplacer/la supprimer dans la pile, et la couper avec son
    footswitch (dans ce cas l'analyse est simplement suspendue).

    Contrairement aux autres effets, `process()` ne modifie JAMAIS le
    signal : il se contente d'alimenter le détecteur de hauteur en tâche
    de fond et renvoie le buffer strictement inchangé. Sa position dans
    la chaîne n'a donc aucune incidence sur le son.
    """

    name = "Accordeur"
    description = "Écoute la note jouée sans toucher au son, pour accorder l'instrument."
    parameters = []
    presets = {}

    def __init__(self):
        super().__init__()
        self._detector: Optional[PitchDetector] = None
        self._detector_sample_rate: Optional[int] = None
        self._last_block = 0.0

    def process(self, buffer: np.ndarray, sample_rate: int) -> np.ndarray:
        if self._detector is None or self._detector_sample_rate != sample_rate:
            # Fenêtre deux fois plus longue à 96 kHz, pour rester aussi précis.
            factor = max(1, round(sample_rate / 48000))
            self._detector = PitchDetector(sample_rate, WINDOW_SIZE * factor, HOP_SIZE * factor)
            self._detector_sample_rate = sample_rate
        self._detector.push(buffer)
        self._last_block = time.monotonic()
        return buffer

    def get_reading(self) -> TunerReading:
        """La note détectée. Rien si la pédale est coupée ou si le son est arrêté."""
        if self._detector is None or not self.enabled:
            return NO_READING
        if time.monotonic() - self._last_block > 0.5:
            return NO_READING
        return self._detector.get_reading()
