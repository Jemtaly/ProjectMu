from dataclasses import dataclass
from fractions import Fraction
from typing import Iterable

from . import ast
from . import semantic
from .diagnostics import DiagnosticWarning, WarningReporter
from .source import TextSpan
from .tone import FlattenedMusic, Tone, TonePart


@dataclass(frozen=True)
class TracedWarning(DiagnosticWarning):
    span: TextSpan
    trace: tuple[ast.Use, ...]

    def details(self) -> Iterable[str]:
        rc = self.span.start.row_col
        yield f"at {rc}"
        for use in reversed(self.trace):
            rc = use.span.start.row_col
            yield f"in use at {rc}"


@dataclass(frozen=True)
class LeadingTieWarning(TracedWarning):
    def message(self) -> str:
        return "A tied note is found at the beginning of the score, which is considered as a rest"


@dataclass(frozen=True)
class MeasureDurationWarning(TracedWarning):
    mtr: Fraction
    ctr: Fraction

    def message(self) -> str:
        return f"Measure has wrong time signature, expected {self.mtr}, got {self.ctr}"


def flatten_music(music: semantic.ResolvedMusic, warnings: WarningReporter) -> FlattenedMusic:
    tones: list[Tone] = []

    def expand(group: semantic.ResolvedGroup, caller: semantic.RuntimeConfig, trace: tuple[ast.Use, ...]) -> None:
        config = group.config.resolve(caller)

        for item in group.items:
            match item:
                case semantic.ResolvedUse(group=child, origin=origin):
                    expand(child, config, (*trace, origin) if origin is not None else trace)
                case semantic.ResolvedMeasure(notes=notes, origin=origin):
                    ctr = Fraction(0)
                    mtr = config.require_mtr()
                    spd = config.require_spd()
                    mod = config.require_mod()
                    for timed_note in notes:
                        if isinstance(timed_note.note, semantic.ResolvedSAO):
                            tones.append(Tone(pitch=mod + timed_note.note.relative))
                        elif isinstance(timed_note.note, ast.Rest):
                            tones.append(Tone(pitch=None))
                        elif len(tones) == 0:
                            warnings.report(LeadingTieWarning(span=timed_note.origin.span, trace=trace))
                            tones.append(Tone(pitch=None))
                        tones[-1].extend(TonePart(timed_note.duration * spd, trace, timed_note.origin))
                        ctr += timed_note.duration
                    if ctr != mtr:
                        warnings.report(MeasureDurationWarning(span=origin.span, trace=trace, mtr=mtr, ctr=ctr))
                case _:
                    config.set(item, caller)

    expand(music.root, semantic.RuntimeConfig(), ())
    return FlattenedMusic(tones=tones)
