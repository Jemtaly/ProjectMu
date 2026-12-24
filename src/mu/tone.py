from dataclasses import dataclass, field

from .ast import TimedNote


@dataclass(frozen=True)
class TonePart:
    secs: float
    element: TimedNote = field(compare=False)


@dataclass
class Tone:
    pitch: int | None
    parts: list[TonePart] = field(default_factory=lambda: [])

    def extend(self, sec: float, element: TimedNote) -> None:
        self.parts.append(TonePart(sec, element))

    @property
    def total_secs(self) -> float:
        return sum(part.secs for part in self.parts)
