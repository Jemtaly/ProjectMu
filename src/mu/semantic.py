from dataclasses import dataclass, field
from fractions import Fraction
from typing import Iterable

from . import ast
from .source import TextSource


SOLFA: dict[ast.Solfa, int] = {
    "1":  0,
    "2":  2,
    "3":  4,
    "4":  5,
    "5":  7,
    "6":  9,
    "7": 11,
}

ALPHA: dict[ast.Alpha, int] = {
    "C": -9,
    "D": -7,
    "E": -5,
    "F": -4,
    "G": -2,
    "A":  0,
    "B":  2,
}


@dataclass
class ConfigBindings:
    """Configuration captured by a group definition."""

    key: ast.Mode | ast.Inherit = field(default_factory=ast.Inherit)
    meter: ast.Metre | ast.Inherit = field(default_factory=ast.Inherit)
    tempo: int | ast.Inherit = field(default_factory=ast.Inherit)

    def copy(self) -> "ConfigBindings":
        return ConfigBindings(key=self.key, meter=self.meter, tempo=self.tempo)

    def set(self, setting: ast.Setting) -> None:
        match setting:
            case ast.KeySetting(value=v):
                self.key = v
            case ast.MeterSetting(value=v):
                self.meter = v
            case ast.TempoSetting(value=v):
                self.tempo = v

    def resolve(self, caller: "ActiveConfig") -> "ActiveConfig":
        return ActiveConfig(
            key=caller.resolve_key(self.key),
            meter=caller.resolve_meter(self.meter),
            tempo=caller.resolve_tempo(self.tempo),
        )


@dataclass
class ActiveConfig:
    """Configuration currently active while expanding a group."""

    key: ast.Mode | None = None
    meter: ast.Metre | None = None
    tempo: int | None = None

    def set(self, setting: ast.Setting, caller: "ActiveConfig") -> None:
        match setting:
            case ast.KeySetting(value=v):
                self.key = caller.resolve_key(v)
            case ast.MeterSetting(value=v):
                self.meter = caller.resolve_meter(v)
            case ast.TempoSetting(value=v):
                self.tempo = caller.resolve_tempo(v)

    def require_complete(self) -> "ResolvedConfig":
        if self.key is None:
            raise ValueError("Configuration 'key' is not available at measure")
        if self.meter is None:
            raise ValueError("Configuration 'meter' is not available at measure")
        if self.tempo is None:
            raise ValueError("Configuration 'tempo' is not available at measure")
        sao = self.key.sao
        srn = SOLFA[sao.solfa] + (sao.accid if sao.accid is not None else 0) + sao.octav * 12
        aao = self.key.aao
        arn = ALPHA[aao.alpha] + (aao.accid if aao.accid is not None else 0) + aao.octav * 12
        mod = arn - srn
        sec = float(60 / (Fraction(1, 4) * self.tempo))
        mtr = Fraction(self.meter.n, self.meter.d)
        return ResolvedConfig(mod=mod, sec=sec, mtr=mtr)

    def resolve_key(self, value: ast.Mode | ast.Inherit) -> ast.Mode | None:
        if isinstance(value, ast.Inherit):
            return self.key
        return value

    def resolve_meter(self, value: ast.Metre | ast.Inherit) -> ast.Metre | None:
        if isinstance(value, ast.Inherit):
            return self.meter
        return value

    def resolve_tempo(self, value: int | ast.Inherit) -> int | None:
        if isinstance(value, ast.Inherit):
            return self.tempo
        return value


@dataclass(frozen=True)
class ResolvedConfig:
    """The complete configuration required to convert one measure."""

    mod: int
    sec: float
    mtr: Fraction


@dataclass
class ResolvedSAO:
    relative: int


ResolvedNote = ResolvedSAO | ast.Rest | ast.Tied


@dataclass
class ResolvedTimedNote:
    note: ResolvedNote
    duration: Fraction
    origin: ast.TimedNote


@dataclass
class ResolvedMeasure:
    notes: list[ResolvedTimedNote]
    origin: ast.Measure


@dataclass
class ResolvedUse:
    group: "ResolvedGroup"
    origin: ast.Use | None = None


@dataclass
class ResolvedGroup:
    bindings: ConfigBindings
    items: "list[ast.Setting | ResolvedMeasure | ResolvedUse]"


@dataclass
class ResolvedMusic:
    root: ResolvedGroup
    source: TextSource


@dataclass
class DefinitionTable:
    by_path: dict[tuple[str, ...], ResolvedGroup] = field(default_factory=lambda: {})
    declared_paths: set[tuple[str, ...]] = field(default_factory=lambda: set())

    def reserve(self, path: tuple[str, ...]) -> None:
        if path in self.declared_paths:
            raise ValueError(f"Duplicate group name: {'.'.join(path)}")
        self.declared_paths.add(path)

    def add(self, path: tuple[str, ...], group: ResolvedGroup) -> None:
        self.by_path[path] = group

    def resolve(self, path: tuple[str, ...], scope: tuple[str, ...]) -> ResolvedGroup:
        while True:
            group = self.by_path.get(scope + path)
            if group is not None:
                return group
            if not scope:
                break
            scope = scope[:-1]
        raise ValueError(f"Group not found: {'.'.join(path)}")


def resolve_measure(measure: ast.Measure) -> ResolvedMeasure:
    accid: dict[ast.Solfa, int] = {solfa: 0 for solfa in SOLFA}

    def visit(element: ast.Element, base: Fraction = Fraction(1, 4)) -> Iterable[ResolvedTimedNote]:
        match element:
            case ast.TimedNote(note=note, time=note_time):
                match note:
                    case ast.SAO(solfa=solfa, accid=acc, octav=octav):
                        if acc is not None:
                            accid[solfa] = acc
                        rel = SOLFA[solfa] + accid[solfa] + octav * 12
                        resolved_note = ResolvedSAO(relative=rel)
                    case _:
                        resolved_note = note
                duration = Fraction(1, 2 ** note_time.und) * (2 - Fraction(1, 2 ** note_time.dot))
                duration *= base
                yield ResolvedTimedNote(note=resolved_note, duration=duration, origin=element)
            case ast.Rated(ratio=ratio, inner=inner):
                ratio_n = ratio.n
                ratio_d = ratio.d if ratio.d is not None else 2 ** (ratio_n.bit_length() - 1)
                ratio_value = Fraction(ratio_n, ratio_d)
                yield from visit(inner, base / ratio_value)
            case ast.Angled(inners=inners):
                for inner in inners:
                    yield from visit(inner, base / 2)
            case ast.Braced(inners=inners):
                for inner in inners:
                    yield from visit(inner, base)

    return ResolvedMeasure(notes=[note for element in measure.elements for note in visit(element)], origin=measure)


def bind_group(
    group: ast.Group,
    bindings: ConfigBindings,
    path: tuple[str, ...],
    table: DefinitionTable,
) -> ResolvedGroup:
    active = bindings.copy()
    items: list[ast.Setting | ResolvedMeasure | ResolvedUse] = []
    for item in group.items:
        if isinstance(item, ast.Setting):
            active.set(item)
            items.append(item)
        elif isinstance(item, ast.GroupDef):
            child_path = (*path, item.name)
            table.reserve(child_path)
            child = bind_group(item.group, active.copy(), child_path, table)
            table.add(child_path, child)
        elif isinstance(item, ast.Scope):
            child = bind_group(item.group, active.copy(), path, table)
            items.append(ResolvedUse(group=child))
        elif isinstance(item, ast.Use):
            items.append(ResolvedUse(group=table.resolve(item.path, path), origin=item))
        else:
            items.append(resolve_measure(item))
    return ResolvedGroup(bindings=bindings, items=items)


def bind_music(music: ast.Music) -> ResolvedMusic:
    root = bind_group(music.root, ConfigBindings(), (), DefinitionTable())
    return ResolvedMusic(root=root, source=music.source)
