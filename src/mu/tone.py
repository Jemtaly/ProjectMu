from dataclasses import dataclass, field


@dataclass
class Tone:
    pitch: int | None
    _secs: list[float] = field(default_factory=lambda: [])

    def extend(self, sec: float) -> None:
        self._secs.append(sec)

    @property
    def total_secs(self) -> float:
        return sum(self._secs)
