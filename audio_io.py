"""
Moteur audio : capture le signal d'entrée (interface audio/micro),
le fait passer dans la pile d'effets (Modèle), et le renvoie en sortie.

Utilise `sounddevice` (pip install sounddevice, nécessite PortAudio).

Ce module gère aussi :
- la taille de buffer / latence (pour réduire le délai perçu en jeu),
- le niveau (VU-mètre) d'entrée et de sortie, mis à jour à chaque bloc,
- le gain de sortie (volume final envoyé à la carte son),
- la détection de saturation et de craquements (underruns),
- l'enregistrement de l'entrée/sortie en fichiers WAV,
- une source "fichier audio" à la place de la carte son d'entrée (pour
  jouer avec les effets sans instrument), en boucle ou non,
- l'enregistrement de la sortie seule ("démo").

L'accordeur, lui, est une pédale comme les autres (voir model/tuner.py,
TunerEffect) : il vit dans la pile d'effets et ne nécessite aucune
logique particulière ici.
"""
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple
import datetime
import sys
import wave
import numpy as np

from audio_file import load_audio_file, resample

try:
    import sounddevice as sd
    HAS_SOUNDDEVICE = True
except (ImportError, OSError):
    HAS_SOUNDDEVICE = False


LEVEL_FLOOR_DB = -60.0

BUFFER_SIZES = [64, 128, 256, 512, 1024]
DEFAULT_BUFFER_SIZE = 128

RECORDINGS_DIR = Path(__file__).resolve().parent / "recordings"

SOURCE_DEVICE = "device"
SOURCE_FILE = "file"

# Au-delà de ce délai sans un seul échantillon non nul, l'entrée n'est pas
# « silencieuse » mais coupée : un convertisseur analogique renvoie toujours
# un peu de bruit, jamais des zéros parfaits (voir input_looks_muted()).
MUTED_INPUT_SECONDS = 1.5


@dataclass
class DeviceInfo:
    """Décrit une carte/interface son telle que renvoyée par PortAudio."""
    index: int
    name: str
    max_input_channels: int
    max_output_channels: int
    default_samplerate: float


_NOT_AN_INTERFACE = (
    "built-in", "builtin", "macbook", "imac", "internal", "intégré", "integre",
    "microphone", "micro ", "speaker", "haut-parleur", "headphone", "casque",
    "background music", "blackhole", "soundflower", "loopback", "aggregate",
    "agrégé", "multi-output", "virtual", "zoomaudio", "teams", "realtek",
    "headset", "hands-free", "bluetooth",
    "microsoft sound mapper", "pilote de capture", "primary sound", "default", "pulse",
    "hda intel", "hdmi", "sof-hda", "pch:",
)


def _device_family(name: str) -> str:
    """Nom du boîtier sans le préfixe propre à l'entrée/la sortie :
    « IN (DUO-CAPTURE EX) » et « OUT (DUO-CAPTURE EX) » -> « duo-capture ex » (Windows),
    « DUO-CAPTURE EX: USB Audio (hw:1,0) » -> « duo-capture ex » (Linux)."""
    lowered = name.lower()
    if "(" in lowered and ")" in lowered and not lowered.startswith("("):
        inner = lowered[lowered.index("(") + 1:lowered.rindex(")")]
        if not inner.startswith("hw:"):
            return inner.strip()
    return lowered.split(":")[0].strip()


def is_audio_interface(name: str) -> bool:
    """True si le nom ressemble à une interface audio externe (ex. « DUO-CAPTURE EX »)
    plutôt qu'au micro/haut-parleurs intégrés ou à un périphérique virtuel.

    Sous Linux, une vraie carte a toujours « (hw:… » dans son nom ; les autres
    entrées (default, pulse, front, samplerate…) sont des raccourcis du système.
    """
    lowered = f"{name.lower()} "
    if sys.platform.startswith("linux") and "(hw:" not in lowered:
        return False
    return not any(word in lowered for word in _NOT_AN_INTERFACE)


def pick_default_devices(inputs: List["DeviceInfo"], outputs: List["DeviceInfo"],
                         system_in: Optional[int], system_out: Optional[int],
                         saved_in: Optional[str] = None,
                         saved_out: Optional[str] = None) -> Tuple[Optional[int], Optional[int]]:
    """Choisit les cartes présélectionnées au démarrage (index PortAudio).

    1. La carte choisie lors de la dernière session (retrouvée par son nom).
    2. Sinon, pour l'entrée : une interface audio externe plutôt que le micro
       intégré (c'est elle qui reçoit la guitare), en priorité celle qui sert
       déjà de sortie par défaut au système.
    3. Sinon, la carte par défaut du système.
    """
    def by_name(devices, name):
        if not name:
            return None
        return next((d for d in devices if d.name == name), None)

    def by_index(devices, index):
        return next((d for d in devices if d.index == index), None)

    chosen_in = by_name(inputs, saved_in)
    if chosen_in is None:
        output_dev = by_index(outputs, system_out)
        candidates = []
        if output_dev is not None:
            candidates.append(by_index(inputs, output_dev.index))
        candidates.append(by_index(inputs, system_in))
        candidates += [d for d in inputs if d.max_output_channels > 0]
        candidates += list(inputs)
        chosen_in = next((d for d in candidates if d is not None and is_audio_interface(d.name)), None)
    if chosen_in is None:
        chosen_in = by_index(inputs, system_in) or (inputs[0] if inputs else None)

    chosen_out = by_name(outputs, saved_out)
    if chosen_out is None:
        chosen_out = by_index(outputs, system_out)
        if (chosen_in is not None and is_audio_interface(chosen_in.name)
                and (chosen_out is None or not is_audio_interface(chosen_out.name))):
            same_box = by_index(outputs, chosen_in.index) or next(
                (d for d in outputs if _device_family(d.name) == _device_family(chosen_in.name)), None,
            )
            chosen_out = same_box or chosen_out
    if chosen_out is None and outputs:
        chosen_out = outputs[0]

    return (chosen_in.index if chosen_in else None,
            chosen_out.index if chosen_out else None)


class AudioEngine:
    def __init__(self, stack, sample_rate: int = 44100, block_size: int = DEFAULT_BUFFER_SIZE):
        self.stack = stack
        self.sample_rate = sample_rate
        self.block_size = block_size
        self.output_gain = 1.0
        self.underrun_count = 0

        self._stream = None
        self._input_level_db = LEVEL_FLOOR_DB
        self._output_level_db = LEVEL_FLOOR_DB

        self._clip_flag = False
        self._zero_input_blocks = 0

        self._recording = False
        self._record_input_chunks: List[np.ndarray] = []
        self._record_output_chunks: List[np.ndarray] = []

        self._demo_recording = False
        self._demo_chunks: List[np.ndarray] = []

        self.input_source = SOURCE_DEVICE
        self.file_loop = True
        self._file_name: Optional[str] = None
        self._file_original: Optional[np.ndarray] = None
        self._file_original_rate: Optional[int] = None
        self._file_play: Optional[np.ndarray] = None
        self._file_play_rate: Optional[int] = None
        self._file_pos = 0
        self._file_restart = False
        self._file_finished = False

    def list_devices(self) -> List[DeviceInfo]:
        """Liste les cartes son vues par PortAudio (entrée et sortie).

        Sous Windows, PortAudio montre chaque carte plusieurs fois (une fois
        par famille de pilotes) : on ne garde que la famille par défaut du
        système. Les index restent ceux de PortAudio.
        """
        if not HAS_SOUNDDEVICE:
            return []
        try:
            raw_devices = sd.query_devices()
            api = sd.default.hostapi
        except Exception:
            return []
        return [
            DeviceInfo(
                index=i,
                name=d.get("name", f"Périphérique {i}"),
                max_input_channels=d.get("max_input_channels", 0),
                max_output_channels=d.get("max_output_channels", 0),
                default_samplerate=d.get("default_samplerate", 44100.0),
            )
            for i, d in enumerate(raw_devices)
            if d.get("hostapi") == api
        ]

    def rescan_devices(self) -> bool:
        """Relit la liste des cartes son auprès du système.

        PortAudio ne voit une carte branchée (ou débranchée) après son
        démarrage qu'en se réinitialisant, ce qui est impossible pendant
        qu'un flux est ouvert : dans ce cas on ne fait rien et on renvoie
        False. Coût mesuré sur macOS : moins de 10 ms. Sous Windows et
        Linux c'est plus lent, d'où un appel moins fréquent (voir main.py).
        """
        if not HAS_SOUNDDEVICE or self._stream is not None:
            return False
        try:
            sd._terminate()
            sd._initialize()
            return True
        except Exception:
            return False

    def list_input_devices(self) -> List[DeviceInfo]:
        return [d for d in self.list_devices() if d.max_input_channels > 0]

    def list_output_devices(self) -> List[DeviceInfo]:
        return [d for d in self.list_devices() if d.max_output_channels > 0]

    def default_devices(self) -> Tuple[Optional[int], Optional[int]]:
        """Renvoie (index carte d'entrée par défaut, index carte de sortie par défaut)."""
        if not HAS_SOUNDDEVICE:
            return None, None
        try:
            default_in, default_out = sd.default.device
            return default_in, default_out
        except Exception:
            return None, None

    def start_realtime(self, input_device=None, output_device=None,
                        block_size: Optional[int] = None, sample_rate: Optional[int] = None):
        if not HAS_SOUNDDEVICE:
            raise RuntimeError(
                "Le module 'sounddevice' n'est pas installé ou PortAudio est "
                "indisponible. Installez-le avec : pip install sounddevice"
            )

        self._close_stream()

        if block_size:
            self.block_size = block_size
        if sample_rate:
            self.sample_rate = int(sample_rate)
        self.underrun_count = 0
        self._clip_flag = False
        self._zero_input_blocks = 0
        self._input_level_db = LEVEL_FLOOR_DB
        self._output_level_db = LEVEL_FLOOR_DB

        use_file = self.input_source == SOURCE_FILE
        if use_file:
            if self._file_original is None:
                raise RuntimeError("Chargez d'abord un fichier audio (bouton « Charger »).")
            self._prepare_file_for_rate(self.sample_rate)
            self._file_restart = True

        out_channels = self._output_channel_count(output_device)

        def count_underrun(status):
            if status:
                self.underrun_count += 1

        def file_callback(outdata, frames, time_info, status):
            count_underrun(status)
            self._process_block(self._next_file_block(frames), outdata)

        def device_callback(indata, outdata, frames, time_info, status):
            count_underrun(status)
            # La guitare peut être sur l'entrée 1 ou 2 de la carte : on additionne.
            self._process_block(indata.sum(axis=1), outdata)

        if use_file:
            self._stream = sd.OutputStream(
                samplerate=self.sample_rate,
                blocksize=self.block_size,
                channels=out_channels,
                dtype="float32",
                device=output_device,
                latency="high",
                callback=file_callback,
            )
        else:
            def open_duplex(in_channels):
                return sd.Stream(
                    samplerate=self.sample_rate,
                    blocksize=self.block_size,
                    channels=(in_channels, out_channels),
                    dtype="float32",
                    device=(input_device, output_device),
                    latency="low",
                    callback=device_callback,
                )
            try:
                self._stream = open_duplex(2)
            except sd.PortAudioError:
                self._stream = open_duplex(1)
        try:
            self._stream.start()
        except Exception:
            self._close_stream()
            raise

    def _process_block(self, mono_in: np.ndarray, outdata) -> None:
        """Traitement commun à toutes les sources : effets, volume, mesures, enregistrements."""
        self._input_level_db = self._compute_level_db(mono_in)
        if mono_in.size and not np.any(mono_in):
            self._zero_input_blocks += 1
        else:
            self._zero_input_blocks = 0

        processed = self.stack.process(mono_in, self.sample_rate)
        processed = processed * self.output_gain
        processed = np.nan_to_num(processed)

        if np.any(np.abs(processed) > 1.0):
            self._clip_flag = True
        np.clip(processed, -1.0, 1.0, out=processed)

        self._output_level_db = self._compute_level_db(processed)

        if self._recording:
            self._record_input_chunks.append(mono_in.copy())
            self._record_output_chunks.append(processed.copy())
        if self._demo_recording:
            self._demo_chunks.append(processed.copy())

        for ch in range(outdata.shape[1]):
            outdata[:, ch] = processed

    @staticmethod
    def _output_channel_count(output_device) -> int:
        try:
            info = sd.query_devices(output_device, "output")
            return max(1, min(2, int(info["max_output_channels"])))
        except Exception:
            return 1

    def stop_realtime(self):
        self._close_stream()
        self._input_level_db = LEVEL_FLOOR_DB
        self._output_level_db = LEVEL_FLOOR_DB

    def _close_stream(self) -> None:
        """Arrête puis ferme le flux en cours, s'il y en a un.

        stop() attend la fin du bloc audio en cours de traitement ; close()
        libère ensuite le flux côté PortAudio. Les deux sont tentés même si
        l'un échoue (carte débranchée...), pour ne jamais laisser un flux
        orphelin derrière soi.
        """
        stream, self._stream = self._stream, None
        if stream is None:
            return
        try:
            stream.stop()
        except Exception:
            pass
        try:
            stream.close()
        except Exception:
            pass

    def is_running(self) -> bool:
        return self._stream is not None

    def has_stopped_alone(self) -> bool:
        """True si le flux s'est arrêté tout seul : erreur dans une pédale,
        carte son débranchée…"""
        if self._stream is None:
            return False
        try:
            return not self._stream.active
        except Exception:
            return True

    def set_input_source(self, source: str) -> None:
        """SOURCE_DEVICE ou SOURCE_FILE. Prend effet au prochain démarrage du flux."""
        if source not in (SOURCE_DEVICE, SOURCE_FILE):
            raise ValueError(f"Source inconnue : {source}")
        self.input_source = source

    def load_file(self, path) -> float:
        """Charge un fichier audio comme source. Renvoie sa durée en secondes.
        Peut être appelé pendant la lecture : le nouveau fichier repart du début."""
        audio, rate = load_audio_file(path)
        self._file_original = audio
        self._file_original_rate = rate
        self._file_name = Path(path).name
        self._file_play = None
        self._prepare_file_for_rate(self.sample_rate)
        self._file_restart = True
        self._file_finished = False
        return audio.size / rate

    def _prepare_file_for_rate(self, rate: int) -> None:
        if self._file_original is None:
            return
        if self._file_play is None or self._file_play_rate != rate:
            self._file_play = resample(self._file_original, self._file_original_rate, rate)
            self._file_play_rate = rate

    def has_file(self) -> bool:
        return self._file_original is not None

    def get_file_name(self) -> Optional[str]:
        return self._file_name

    def get_file_duration(self) -> float:
        if self._file_original is None:
            return 0.0
        return self._file_original.size / self._file_original_rate

    def get_file_position(self) -> float:
        """Position de lecture dans le fichier, en secondes."""
        if self._file_play is None or not self._file_play_rate:
            return 0.0
        return min(self._file_pos, self._file_play.size) / self._file_play_rate

    def restart_file(self) -> None:
        """Revient au début du fichier (traité par le thread audio au prochain bloc)."""
        self._file_restart = True
        self._file_finished = False

    def is_file_finished(self) -> bool:
        """True quand un fichier lu sans boucle est arrivé à la fin."""
        return self._file_finished

    def _next_file_block(self, frames: int) -> np.ndarray:
        """Prochain bloc du fichier (appelé par le thread audio)."""
        block = np.zeros(frames, dtype=np.float32)
        audio = self._file_play
        if self._file_restart:
            self._file_pos = 0
            self._file_restart = False
            self._file_finished = False
        if audio is None or audio.size == 0:
            return block

        pos = self._file_pos
        filled = 0
        while filled < frames:
            if pos >= audio.size:
                if self.file_loop:
                    pos = 0
                    self._file_finished = False
                else:
                    self._file_finished = True
                    break
            n = min(frames - filled, audio.size - pos)
            block[filled:filled + n] = audio[pos:pos + n]
            filled += n
            pos += n
        self._file_pos = pos
        return block

    def set_output_gain(self, gain: float) -> None:
        """gain linéaire, 0.0 = silence, 1.0 = 0 dB (niveau d'origine)."""
        self.output_gain = max(0.0, gain)

    def get_stream_latency_ms(self) -> Optional[float]:
        """Latence entrée+sortie réellement négociée avec PortAudio, en millisecondes."""
        if self._stream is None:
            return None
        try:
            latency = self._stream.latency
            total = sum(latency) if isinstance(latency, (tuple, list)) else latency
            return float(total) * 1000.0
        except Exception:
            return None

    def get_input_level_db(self) -> float:
        return self._input_level_db

    def get_output_level_db(self) -> float:
        return self._output_level_db

    @staticmethod
    def _compute_level_db(buffer: np.ndarray, floor_db: float = LEVEL_FLOOR_DB) -> float:
        if buffer.size == 0:
            return floor_db
        rms = float(np.sqrt(np.mean(np.square(buffer))))
        if rms <= 1e-6:
            return floor_db
        return max(floor_db, 20.0 * np.log10(rms))

    def silent_input_seconds(self) -> float:
        """Depuis combien de temps l'entrée ne renvoie que des zéros parfaits."""
        if not self.block_size or not self.sample_rate:
            return 0.0
        return self._zero_input_blocks * self.block_size / float(self.sample_rate)

    def input_looks_muted(self) -> bool:
        """True quand la carte son d'entrée ne renvoie plus rien du tout.

        Le signe est l'absence totale de signal : pas un échantillon non nul
        pendant plus d'une seconde. Un convertisseur analogique branché
        renvoie toujours un souffle minimal, donc des zéros parfaits ne
        viennent pas de la guitare mais du système, le plus souvent :
        - macOS : l'application qui a lancé le pedalboard (Terminal, PyCharm)
          n'a pas l'autorisation « Microphone », et macOS lui sert du silence
          sans prévenir — les diodes de la carte son, elles, réagissent ;
        - l'entrée choisie n'est pas celle où la guitare est branchée ;
        - la carte son est en sourdine, ou son entrée est débranchée.
        """
        return (self._stream is not None
                and self.input_source == SOURCE_DEVICE
                and self.silent_input_seconds() >= MUTED_INPUT_SECONDS)

    def consume_clip_flag(self) -> bool:
        """Renvoie True s'il y a eu une saturation depuis le dernier appel, puis
        remet le drapeau à zéro (à appeler périodiquement depuis l'UI)."""
        flag = self._clip_flag
        self._clip_flag = False
        return flag

    def get_underrun_count(self) -> int:
        return self.underrun_count

    def start_recording(self) -> None:
        self._recording = True
        self._record_input_chunks = []
        self._record_output_chunks = []

    def is_recording(self) -> bool:
        return self._recording

    def stop_recording(self) -> Optional[Tuple[Path, Path]]:
        """Arrête l'enregistrement et écrit deux fichiers WAV (entrée/sortie).
        Renvoie leurs chemins, ou None s'il n'y avait rien à enregistrer."""
        self._recording = False
        if not self._record_input_chunks:
            return None

        input_audio = np.concatenate(self._record_input_chunks)
        output_audio = np.concatenate(self._record_output_chunks)
        self._record_input_chunks = []
        self._record_output_chunks = []

        RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        input_path = RECORDINGS_DIR / f"{timestamp}_entree.wav"
        output_path = RECORDINGS_DIR / f"{timestamp}_sortie.wav"
        self._write_wav(input_path, input_audio)
        self._write_wav(output_path, output_audio)
        return input_path, output_path

    def start_demo_recording(self) -> None:
        self._demo_chunks = []
        self._demo_recording = True

    def is_demo_recording(self) -> bool:
        return self._demo_recording

    def stop_demo_recording(self) -> Optional[np.ndarray]:
        """Arrête l'enregistrement de la démo et renvoie le son capturé
        (None s'il n'y a rien). À enregistrer ensuite avec save_wav()."""
        self._demo_recording = False
        chunks, self._demo_chunks = self._demo_chunks, []
        if not chunks:
            return None
        return np.concatenate(chunks)

    def save_wav(self, path, audio: np.ndarray) -> Path:
        path = Path(path)
        if path.suffix.lower() != ".wav":
            path = path.with_suffix(".wav")
        path.parent.mkdir(parents=True, exist_ok=True)
        self._write_wav(path, audio)
        return path

    def _write_wav(self, path: Path, audio: np.ndarray) -> None:
        clipped = np.clip(audio, -1.0, 1.0)
        audio_int16 = np.asarray(clipped * 32767.0, dtype=np.int16)
        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(self.sample_rate)
            wf.writeframes(audio_int16.tobytes())
