from dataclasses import dataclass

from . import ast

RESERVED_NAMES = {"group", "use", "end", "key", "meter", "tempo", "inherit"}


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


def resolve_key(value: ast.Mode | ast.Inherit, inherited: ast.Mode | None) -> ast.Mode:
    if isinstance(value, ast.Inherit):
        if inherited is None:
            raise ValueError("Configuration 'key' is not available at call site")
        return inherited
    return value


def resolve_meter(value: ast.Metre | ast.Inherit, inherited: ast.Metre | None) -> ast.Metre:
    if isinstance(value, ast.Inherit):
        if inherited is None:
            raise ValueError("Configuration 'meter' is not available at call site")
        return inherited
    return value


def resolve_tempo(value: int | ast.Inherit, inherited: int | None) -> int:
    if isinstance(value, ast.Inherit):
        if inherited is None:
            raise ValueError("Configuration 'tempo' is not available at call site")
        return inherited
    return value


@dataclass
class BoundUse:
    group: "BoundGroup"


@dataclass
class BoundGroup:
    bindings: ConfigBindings
    items: "list[ast.Setting | ast.Measure | BoundUse]"


@dataclass
class GroupReference:
    group: BoundGroup
    scope: "Scope"


@dataclass
class Scope:
    groups: "dict[str, GroupReference]"


def bind_music(music: ast.Music) -> BoundGroup:
    root, _ = bind_group(music.root, ConfigBindings(), True)
    return root


def bind_group(
    group: ast.Group,
    bindings: ConfigBindings,
    root: bool = False,
) -> tuple[BoundGroup, Scope]:
    active = bindings.copy()
    items: list[ast.Setting | ast.Measure | BoundUse] = []
    groups: dict[str, GroupReference] = {}

    for item in group.items:
        if isinstance(item, ast.Setting):
            active.set(item)
            items.append(item)
        elif isinstance(item, ast.GroupDef):
            if item.name in RESERVED_NAMES or (root and item.name == "main"):
                raise ValueError(f"Invalid group name: {item.name}")
            if item.name in groups:
                raise ValueError(f"Duplicate group name: {item.name}")
            child, scope = bind_group(item.group, active.copy())
            groups[item.name] = GroupReference(group=child, scope=scope)
        elif isinstance(item, ast.Use):
            target = resolve_path(groups, item.path)
            items.append(BoundUse(group=target))
        else:
            items.append(item)

    return BoundGroup(bindings=bindings.copy(), items=items), Scope(groups=groups)


def resolve_path(groups: dict[str, GroupReference], path: tuple[str, ...]) -> BoundGroup:
    reference = groups.get(path[0])
    if reference is None:
        raise ValueError(f"Group not found: {'.'.join(path)}")
    for name in path[1:]:
        reference = reference.scope.groups.get(name)
        if reference is None:
            raise ValueError(f"Group not found: {'.'.join(path)}")
    return reference.group
