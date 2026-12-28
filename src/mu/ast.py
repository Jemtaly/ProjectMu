from dataclasses import dataclass, field
from typing import Literal

from .source import TextSource


Solfa = Literal["1", "2", "3", "4", "5", "6", "7"]
Alpha = Literal["C", "D", "E", "F", "G", "A", "B"]


@dataclass
class Span:
    start: int
    stop: int


@dataclass
class Music:
    root: "Group"
    source: TextSource


@dataclass
class Group:
    items: "list[GroupItem]"


@dataclass
class MeterSetting:
    meter: "Metre | Inherit"


@dataclass
class TempoSetting:
    tempo: "Tempo | Inherit"


@dataclass
class KeySetting:
    key: "Key | Inherit"


Setting = MeterSetting | TempoSetting | KeySetting


@dataclass
class GroupDef:
    name: str
    group: Group


@dataclass
class Scope:
    group: Group


@dataclass
class Use:
    path: "tuple[str, ...]"
    span: "Span" = field(compare=False)


@dataclass
class Measure:
    elements: "list[Element]"
    span: "Span" = field(compare=False)


@dataclass
class TimedNote:
    note: "Note"
    time: "Time"
    span: "Span" = field(compare=False)


@dataclass
class Braced:
    elements: "list[Element]"


@dataclass
class Angled:
    elements: "list[Element]"


@dataclass
class Rated:
    ratio: "Ratio"
    element: "Element"


@dataclass
class Ratio:
    n: int
    d: "int | None"


@dataclass
class Inherit:
    pass


@dataclass
class Rest:
    pass


@dataclass
class Tied:
    pass


@dataclass
class SAO:
    solfa: "Solfa"
    accid: "int | None"
    octav: int


Note = Rest | Tied | SAO
Element = TimedNote | Braced | Angled | Rated


@dataclass
class AAO:
    alpha: "Alpha"
    accid: "int | None"
    octav: int


@dataclass
class Metre:
    n: int
    d: int


@dataclass
class Tempo:
    bpm: int


@dataclass
class Key:
    sao: SAO
    aao: AAO


@dataclass
class Time:
    und: int
    dot: int


GroupItem = Setting | GroupDef | Scope | Use | Measure
