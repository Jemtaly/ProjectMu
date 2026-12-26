from dataclasses import dataclass, field

from . import ast
from .source import TextSource


@dataclass(frozen=True)
class TonePart:
    secs: float
    trace: tuple[ast.Use, ...]
    origin: ast.TimedNote = field(compare=False)


@dataclass
class Tone:
    pitch: int | None
    parts: list[TonePart] = field(default_factory=lambda: [])

    def extend(self, part: TonePart) -> None:
        self.parts.append(part)

    @property
    def total_secs(self) -> float:
        return sum(part.secs for part in self.parts)


@dataclass
class FlattenedMusic:
    tones: list[Tone]
    source: TextSource
