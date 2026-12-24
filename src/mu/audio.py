import sys
import wave
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from threading import Timer
from typing import Callable, Iterator, TextIO, TypeVar

import numpy as np

from .piano import Piano
from .score import Score
from .terminal import Terminal
from .tone import Tone

Func = Callable[[np.ndarray, float], np.ndarray]


FUNCS: dict[str, Func] = {
    "sn": lambda t, freq: np.sin(2 * np.pi * freq * t),
    "pl": lambda t, freq, delta=5.0: np.sin(2 * np.pi * (freq - delta / 2) * t) / 3 - np.sin(2 * np.pi * (freq + delta / 2) * t) / 3 * 2,
    "sq": lambda t, freq, n=8: np.sum([np.sin(2 * np.pi * (2 * i + 1) * freq * t) / (2 * i + 1) for i in range(n)], 0) * 4 / np.pi,
    "tr": lambda t, freq, n=8: np.sum([np.sin(2 * np.pi * (2 * i + 1) * freq * t) / (2 * i + 1) ** 2 * (-1) ** i for i in range(n)], 0) * 8 / np.pi**2,
    "st": lambda t, freq, n=8: np.sum([np.sin(2 * np.pi * (i + 1) * freq * t) / (i + 1) for i in range(n)], 0) * 2 / np.pi,
    # 'sq': lambda t, freq: np.sign(np.sin(2 * np.pi * freq * t)),
    # 'tr': lambda t, freq: np.fabs(np.fmod(freq * t + 0.75, 1.0) * 4.0 - 2.0) - 1.0,
    # 'st': lambda t, freq: np.fabs(np.fmod(freq * t + 0.50, 1.0) * 2.0 - 0.0) - 1.0,
}


T = TypeVar("T", bound=Terminal)
Event = tuple[float, Callable[[], None]]


@dataclass
class AudioSettings:
    func: Func
    attack: float
    decay: float
    volume: float
    sr: int
    sw: int

    def gen_wave(self, tone: Tone) -> bytes:
        secs = tone.total_secs
        fw = np.linspace(0, secs, int(self.sr * secs))
        bw = np.linspace(secs, 0, int(self.sr * secs))
        freq = 440.0 * 2 ** (tone.pitch / 12) if tone.pitch is not None else 0.0
        data = self.func(fw, freq) * np.fmin(np.fmin(fw / self.attack, bw / self.decay), 1.0) * self.volume
        return (np.int16(data * 32767) if self.sw == 2 else np.uint8(data * 127 + 128)).tobytes()

    def save(self, tones: list[Tone], output: Path) -> None:
        with wave.open(output.as_posix(), "wb") as file:
            file.setnchannels(1)
            file.setsampwidth(self.sw)
            file.setframerate(self.sr)
            for tone in tones:
                file.writeframes(self.gen_wave(tone))

    def play(self, tones: list[Tone], view: T, events: Callable[[T, Tone], Iterator[Event]]) -> None:
        try:
            from pyaudio import PyAudio  # type: ignore
        except ImportError:
            print("pyaudio is not installed; cannot play audio.", file=sys.stderr)
            return
        pa = PyAudio()
        try:
            stream = pa.open(format=pa.get_format_from_width(self.sw), channels=1, rate=self.sr, output=True)
            try:
                with view:
                    for tone in tones:
                        data = self.gen_wave(tone)
                        elapsed = 0.0
                        start = 0
                        for chunk, show in events(view, tone):
                            elapsed += chunk
                            stop = len(data) if elapsed >= tone.total_secs else int(self.sr * elapsed) * self.sw
                            show_timer = Timer(stream.get_output_latency(), show)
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

    def play_score(self, tones: list[Tone], text: str, output: TextIO = sys.stdout) -> None:
        def events(view: Score, tone: Tone) -> Iterator[Event]:
            for part in tone.parts:
                yield part.secs, partial(view.show, part.element.span)

        self.play(tones, Score(output, text), events)

    def play_piano(self, tones: list[Tone], output: TextIO = sys.stdout) -> None:
        def events(view: Piano, tone: Tone) -> Iterator[Event]:
            yield tone.total_secs, partial(view.show, tone.pitch)

        self.play(tones, Piano(output), events)
