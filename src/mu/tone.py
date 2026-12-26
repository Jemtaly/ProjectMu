from dataclasses import dataclass, field

from . import ast


@dataclass(frozen=True)
class TonePart:
    secs: float
    path: tuple[ast.Use, ...]
    origin: ast.TimedNote = field(compare=False)


@dataclass
class Tone:
    pitch: int | None
    parts: list[TonePart] = field(default_factory=lambda: [])

    def extend(self, sec: float, origin: ast.TimedNote, path: tuple[ast.Use, ...]) -> None:
        self.parts.append(TonePart(sec, path, origin))

    @property
    def total_secs(self) -> float:
        return sum(part.secs for part in self.parts)
