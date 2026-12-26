from dataclasses import dataclass, field
from typing import Literal

from .source import TextSource


Solfa = Literal["1", "2", "3", "4", "5", "6", "7"]
Alpha = Literal["C", "D", "E", "F", "G", "A", "B"]
ConfigName = Literal["key", "meter", "tempo"]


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
class KeySetting:
    value: "Mode | Inherit"


@dataclass
class MeterSetting:
    value: "Metre | Inherit"


@dataclass
class TempoSetting:
    value: "int | Inherit"


Setting = KeySetting | MeterSetting | TempoSetting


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
    inners: "list[Element]"


@dataclass
class Angled:
    inners: "list[Element]"


@dataclass
class Rated:
    ratio: "Ratio"
    inner: "Element"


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
class Mode:
    sao: SAO
    aao: AAO


@dataclass
class Metre:
    n: int
    d: int


@dataclass
class Time:
    und: int
    dot: int


GroupItem = Setting | GroupDef | Scope | Use | Measure
