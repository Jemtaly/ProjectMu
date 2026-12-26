import io
import shutil
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Callable, Iterable

from .tone import FlattenedMusic, Tone


class Console(ABC):
    @property
    @abstractmethod
    def size(self) -> tuple[int, int]:
        raise NotImplementedError

    @abstractmethod
    def write(self, text: str) -> int:
        raise NotImplementedError

    @abstractmethod
    def flush(self) -> None:
        raise NotImplementedError


class BufferConsole(Console):
    def __init__(self, size: tuple[int, int]):
        self._size = size
        self._buffer = io.StringIO()

    @property
    def size(self) -> tuple[int, int]:
        return self._size

    def write(self, text: str) -> int:
        return self._buffer.write(text)

    def flush(self) -> None:
        self._buffer.flush()

    def drain(self) -> str:
        text = self._buffer.getvalue()
        self._buffer.seek(0)
        self._buffer.truncate()
        return text


class StdoutConsole(Console):
    @property
    def size(self) -> tuple[int, int]:
        return shutil.get_terminal_size()

    def write(self, text: str) -> int:
        return sys.stdout.write(text)

    def flush(self) -> None:
        sys.stdout.flush()


STDOUT = StdoutConsole()


@dataclass
class Event:
    secs: float
    show: Callable[[], None]


class Terminal(ABC):
    def __init__(self, output: Console):
        self.output = output

    @abstractmethod
    def events(self, tone: Tone) -> Iterable[Event]:
        raise NotImplementedError

    def __enter__(self):
        self.output.write("\033[?1049h\033[?25l")
        self.output.flush()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.output.write("\033[?1049l\033[?25h")
        self.output.flush()


class TerminalFactory(ABC):
    def __init__(self, output: Console):
        self.output = output

    @abstractmethod
    def create(self, music: FlattenedMusic) -> Terminal:
        raise NotImplementedError
