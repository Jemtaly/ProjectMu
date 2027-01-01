import sys
import wave
from dataclasses import dataclass
from pathlib import Path
from threading import Timer
from typing import Callable

import numpy as np

from .terminal import TerminalFactory
from .tone import FlattenedMusic, Tone


Func = Callable[[np.ndarray, float], np.ndarray]


FUNCS: dict[str, Func] = {
    "sine": lambda t, freq: np.sin(2 * np.pi * freq * t),
    "detuned": lambda t, freq, delta=5.0: np.sin(2 * np.pi * (freq - delta / 2) * t) / 3 - np.sin(2 * np.pi * (freq + delta / 2) * t) / 3 * 2,
    "square": lambda t, freq, n=8: np.sum([np.sin(2 * np.pi * (2 * i + 1) * freq * t) / (2 * i + 1) for i in range(n)], 0) * 4 / np.pi,
    "triangle": lambda t, freq, n=8: np.sum([np.sin(2 * np.pi * (2 * i + 1) * freq * t) / (2 * i + 1) ** 2 * (-1) ** i for i in range(n)], 0) * 8 / np.pi**2,
    "sawtooth": lambda t, freq, n=8: np.sum([np.sin(2 * np.pi * (i + 1) * freq * t) / (i + 1) for i in range(n)], 0) * 2 / np.pi,
    # 'square': lambda t, freq: np.sign(np.sin(2 * np.pi * freq * t)),
    # 'triangle': lambda t, freq: np.fabs(np.fmod(freq * t + 0.75, 1.0) * 4.0 - 2.0) - 1.0,
    # 'sawtooth': lambda t, freq: np.fabs(np.fmod(freq * t + 0.50, 1.0) * 2.0 - 0.0) - 1.0,
}


@dataclass
class AudioSettings:
    func: Func
    attack: float
    decay: float
    volume: float
    sr: int
    sw: int

    def sample_count(self, tone: Tone) -> int:
        return int(self.sr * tone.total_secs)

    def gen_wave(self, tone: Tone) -> bytes:
        secs = tone.total_secs
        samples = self.sample_count(tone)
        fw = np.linspace(0, secs, samples)
        envelope = np.ones_like(fw)
        if self.attack > 0:
            np.fmin(envelope, fw / self.attack, out=envelope)
        if self.decay > 0:
            bw = np.linspace(secs, 0, samples)
            np.fmin(envelope, bw / self.decay, out=envelope)

        freq = 440.0 * 2 ** (tone.pitch / 12) if tone.pitch is not None else 0.0
        data = self.func(fw, freq) * envelope * self.volume
        # Harmonic sums can overshoot full scale even at unit volume.
        np.clip(data, -1.0, 1.0, out=data)
        return (np.int16(data * 32767) if self.sw == 2 else np.uint8(data * 127 + 128)).tobytes()

    def save(self, music: FlattenedMusic, output: Path) -> None:
        with wave.open(output.as_posix(), "wb") as file:
            file.setnchannels(1)
            file.setsampwidth(self.sw)
            file.setframerate(self.sr)
            for tone in music.tones:
                file.writeframes(self.gen_wave(tone))

    def play(self, music: FlattenedMusic, factory: TerminalFactory) -> None:
        try:
            from pyaudio import PyAudio  # type: ignore
        except ImportError:
            print("pyaudio is not installed; cannot play audio.", file=sys.stderr)
            return
        pa = PyAudio()
        view = factory.create(music)
        try:
            stream = pa.open(format=pa.get_format_from_width(self.sw), channels=1, rate=self.sr, output=True)
            try:
                with view:
                    for tone in music.tones:
                        data = self.gen_wave(tone)
                        elapsed = 0.0
                        start = 0
                        for event in view.events(tone):
                            elapsed += event.secs
                            stop = int(self.sr * elapsed) * self.sw
                            show_timer = Timer(stream.get_output_latency(), event.show)
                            show_timer.start()
                            try:
                                stream.write(data[start:stop])
                            finally:
                                show_timer.join()
                            start = stop
                        stream.write(data[start:])
                stream.stop_stream()
            finally:
                stream.close()
        finally:
            pa.terminate()
