from dataclasses import dataclass, field

from . import ast


@dataclass
class ConfigBindings:
    """Configuration captured by a group definition."""

    key: ast.Mode | ast.Inherit | None = None
    meter: ast.Metre | ast.Inherit | None = None
    tempo: int | ast.Inherit | None = None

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
        active = ActiveConfig()
        if self.key is not None:
            active.key = resolve_key(self.key, caller.key)
        if self.meter is not None:
            active.meter = resolve_meter(self.meter, caller.meter)
        if self.tempo is not None:
            active.tempo = resolve_tempo(self.tempo, caller.tempo)
        return active


@dataclass
class ActiveConfig:
    """Configuration currently active while expanding a group."""

    key: ast.Mode | None = None
    meter: ast.Metre | None = None
    tempo: int | None = None

    def set(self, setting: ast.Setting, caller: "ActiveConfig") -> None:
        match setting:
            case ast.KeySetting(value=v):
                self.key = resolve_key(v, caller.key)
            case ast.MeterSetting(value=v):
                self.meter = resolve_meter(v, caller.meter)
            case ast.TempoSetting(value=v):
                self.tempo = resolve_tempo(v, caller.tempo)

    def require_complete(self) -> "ResolvedConfig":
        if self.key is None:
            raise ValueError("Configuration 'key' is not available at measure")
        if self.meter is None:
            raise ValueError("Configuration 'meter' is not available at measure")
        if self.tempo is None:
            raise ValueError("Configuration 'tempo' is not available at measure")
        return ResolvedConfig(key=self.key, meter=self.meter, tempo=self.tempo)


@dataclass(frozen=True)
class ResolvedConfig:
    """The complete configuration required to convert one measure."""

    key: ast.Mode
    meter: ast.Metre
    tempo: int


def resolve_key(value: ast.Mode | ast.Inherit, inherited: ast.Mode | None) -> ast.Mode | None:
    if isinstance(value, ast.Inherit):
        return inherited
    return value


def resolve_meter(value: ast.Metre | ast.Inherit, inherited: ast.Metre | None) -> ast.Metre | None:
    if isinstance(value, ast.Inherit):
        return inherited
    return value


def resolve_tempo(value: int | ast.Inherit, inherited: int | None) -> int | None:
    if isinstance(value, ast.Inherit):
        return inherited
    return value


@dataclass
class BoundGroup:
    bindings: ConfigBindings
    items: "list[ast.Setting | ast.Measure | BoundGroup]"


@dataclass
class DefinitionTable:
    by_path: dict[tuple[str, ...], BoundGroup] = field(default_factory=lambda: {})
    declared_paths: set[tuple[str, ...]] = field(default_factory=lambda: set())

    def reserve(self, path: tuple[str, ...]) -> None:
        if path in self.declared_paths:
            raise ValueError(f"Duplicate group name: {'.'.join(path)}")
        self.declared_paths.add(path)

    def add(self, path: tuple[str, ...], group: BoundGroup) -> None:
        self.by_path[path] = group

    def resolve(self, path: tuple[str, ...], scope: tuple[str, ...]) -> BoundGroup:
        while True:
            group = self.by_path.get(scope + path)
            if group is not None:
                return group
            if not scope:
                break
            scope = scope[:-1]
        raise ValueError(f"Group not found: {'.'.join(path)}")


def bind_music(music: ast.Music) -> BoundGroup:
    root = bind_group(music.root, ConfigBindings(), (), DefinitionTable())
    return root


def bind_group(
    group: ast.Group,
    bindings: ConfigBindings,
    path: tuple[str, ...],
    table: DefinitionTable,
) -> BoundGroup:
    active = bindings.copy()
    items: list[ast.Setting | ast.Measure | BoundGroup] = []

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
            items.append(child)
        elif isinstance(item, ast.Use):
            items.append(table.resolve(item.path, path))
        else:
            items.append(item)

    return BoundGroup(bindings=bindings.copy(), items=items)
