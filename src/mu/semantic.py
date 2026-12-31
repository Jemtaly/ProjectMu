from dataclasses import dataclass, field
from fractions import Fraction
from typing import Iterable

from . import ast
from .diagnostics import DiagnosticHandler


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
class CapturedConfig:
    """Configuration captured by a group definition."""

    meter: ast.Metre | ast.Inherit = field(default_factory=ast.Inherit)
    tempo: ast.Tempo | ast.Inherit = field(default_factory=ast.Inherit)
    key: ast.Key | ast.Inherit = field(default_factory=ast.Inherit)

    def copy(self) -> "CapturedConfig":
        return CapturedConfig(meter=self.meter, tempo=self.tempo, key=self.key)

    def set(self, setting: ast.Setting) -> None:
        match setting:
            case ast.MeterSetting(meter=meter):
                self.meter = meter
            case ast.TempoSetting(tempo=tempo):
                self.tempo = tempo
            case ast.KeySetting(key=key):
                self.key = key

    def resolve(self, caller: "RuntimeConfig") -> "RuntimeConfig":
        return RuntimeConfig(
            meter=caller.resolve_meter(self.meter),
            tempo=caller.resolve_tempo(self.tempo),
            key=caller.resolve_key(self.key),
        )


@dataclass
class RuntimeConfig:
    """Configuration currently active while expanding a group."""

    meter: ast.Metre | None = None
    tempo: ast.Tempo | None = None
    key: ast.Key | None = None

    def set(self, setting: ast.Setting, caller: "RuntimeConfig") -> None:
        match setting:
            case ast.MeterSetting(meter=meter):
                self.meter = caller.resolve_meter(meter)
            case ast.TempoSetting(tempo=tempo):
                self.tempo = caller.resolve_tempo(tempo)
            case ast.KeySetting(key=key):
                self.key = caller.resolve_key(key)

    def require_mtr(self) -> Fraction:
        if self.meter is None:
            raise ValueError("Configuration 'meter' is not available at measure")
        return Fraction(self.meter.n, self.meter.d)

    def require_spd(self) -> float:
        if self.tempo is None:
            raise ValueError("Configuration 'tempo' is not available at measure")
        return float(60 / (Fraction(1, 4) * self.tempo.bpm))

    def require_mod(self) -> int:
        if self.key is None:
            raise ValueError("Configuration 'key' is not available at measure")
        sao = self.key.sao
        srn = SOLFA[sao.solfa] + (sao.accid if sao.accid is not None else 0) + sao.octav * 12
        aao = self.key.aao
        arn = ALPHA[aao.alpha] + (aao.accid if aao.accid is not None else 0) + aao.octav * 12
        return arn - srn

    def resolve_meter(self, meter: ast.Metre | ast.Inherit) -> ast.Metre | None:
        if isinstance(meter, ast.Inherit):
            return self.meter
        return meter

    def resolve_tempo(self, tempo: ast.Tempo | ast.Inherit) -> ast.Tempo | None:
        if isinstance(tempo, ast.Inherit):
            return self.tempo
        return tempo

    def resolve_key(self, key: ast.Key | ast.Inherit) -> ast.Key | None:
        if isinstance(key, ast.Inherit):
            return self.key
        return key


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
    config: CapturedConfig
    items: "list[ast.Setting | ResolvedMeasure | ResolvedUse]"


@dataclass
class ResolvedMusic:
    root: ResolvedGroup


@dataclass
class DefinitionTable:
    by_path: dict[tuple[str, ...], ResolvedGroup] = field(default_factory=lambda: {})

    def add(self, path: tuple[str, ...], group: ResolvedGroup) -> None:
        if self.by_path.setdefault(path, group) is not group:
            raise ValueError(f"Duplicate group name: {'.'.join(path)}")

    def resolve(self, path: tuple[str, ...], scope: tuple[str, ...]) -> ResolvedGroup:
        while True:
            group = self.by_path.get(scope + path)
            if group is not None:
                return group
            if not scope:
                break
            scope = scope[:-1]
        raise ValueError(f"Group not found: {'.'.join(path)}")


class MeasureResolveContext:
    def __init__(self, diags: DiagnosticHandler) -> None:
        self._diags = diags
        self._accid: dict[ast.Solfa, int] = {solfa: 0 for solfa in SOLFA}

    def resolve_element(self, element: ast.Element, base: Fraction = Fraction(1, 4)) -> Iterable[ResolvedTimedNote]:
        match element:
            case ast.TimedNote(note=note, time=time):
                match note:
                    case ast.SAO(solfa=solfa, accid=acc, octav=octav):
                        if acc is not None:
                            self._accid[solfa] = acc
                        rel = SOLFA[solfa] + self._accid[solfa] + octav * 12
                        resolved_note = ResolvedSAO(relative=rel)
                    case _:
                        resolved_note = note
                duration = Fraction(1, 2 ** time.und) * (2 - Fraction(1, 2 ** time.dot))
                duration *= base
                yield ResolvedTimedNote(note=resolved_note, duration=duration, origin=element)
            case ast.Rated(ratio=ratio, element=child):
                ratio_n = ratio.n
                ratio_d = ratio.d if ratio.d is not None else 2 ** (ratio_n.bit_length() - 1)
                ratio_value = Fraction(ratio_n, ratio_d)
                yield from self.resolve_element(child, base / ratio_value)
            case ast.Angled(elements=children):
                yield from self.resolve_elements(children, base / 2)
            case ast.Braced(elements=children):
                yield from self.resolve_elements(children, base)

    def resolve_elements(self, elements: list[ast.Element], base: Fraction = Fraction(1, 4)) -> Iterable[ResolvedTimedNote]:
        for element in elements:
            yield from self.resolve_element(element, base)


class MusicResolveContext:
    def __init__(self, diags: DiagnosticHandler) -> None:
        self._diags = diags
        self._table = DefinitionTable()

    def resolve_group(
        self,
        group: ast.Group,
        config: CapturedConfig,
        scope: tuple[str, ...],
    ) -> ResolvedGroup:
        active = config.copy()
        items: list[ast.Setting | ResolvedMeasure | ResolvedUse] = []
        for item in group.items:
            if isinstance(item, ast.GroupDef):
                inner = (*scope, item.name)
                child = self.resolve_group(item.group, active.copy(), inner)
                self._table.add(inner, child)
            elif isinstance(item, ast.Scope):
                child = self.resolve_group(item.group, active.copy(), scope)
                items.append(ResolvedUse(group=child))
            elif isinstance(item, ast.Use):
                child = self._table.resolve(item.path, scope)
                items.append(ResolvedUse(group=child, origin=item))
            elif isinstance(item, ast.Measure):
                element_resolver = MeasureResolveContext(self._diags)
                notes = list(element_resolver.resolve_elements(item.elements))
                items.append(ResolvedMeasure(notes=notes, origin=item))
            else:
                active.set(item)
                items.append(item)
        return ResolvedGroup(config=config, items=items)


def resolve_music(music: ast.Music, diags: DiagnosticHandler) -> ResolvedMusic:
    ctx = MusicResolveContext(diags)
    root = ctx.resolve_group(music.root, CapturedConfig(), ())
    return ResolvedMusic(root=root)
