import sys
from fractions import Fraction
from typing import TextIO

from . import ast
from . import semantic
from .tone import Tone


def flatten(music: semantic.BoundMusic, output: TextIO = sys.stderr) -> list[Tone]:
    measure_num = 0
    tones: list[Tone] = []

    def warn(message: str, span: ast.Span | None = None) -> None:
        if span is not None:
            row, col = music.source.get_row_col(span.start)
            position = f"{music.source.name}:{row}:{col}"
        else:
            position = f"{music.source.name}"
        output.write(f"\033[1;33mWarning:\033[0m {position}: {message}\n")

    def expand(group: semantic.BoundGroup, caller: semantic.ActiveConfig) -> None:
        nonlocal measure_num
        config = group.bindings.resolve(caller)

        for item in group.items:
            if isinstance(item, ast.Setting):
                config.set(item, caller)
            elif isinstance(item, semantic.BoundGroup):
                expand(item, config)
            else:
                measure_num += 1
                resolved = config.require_complete()
                mod = resolved.mod
                sec = resolved.sec
                mtr = resolved.mtr
                ctr = Fraction(0)
                for timed_note in item.notes:
                    if isinstance(timed_note.note, semantic.ResolvedSAO):
                        tones.append(Tone(pitch=mod + timed_note.note.relative))
                    elif isinstance(timed_note.note, ast.Rest):
                        tones.append(Tone(pitch=None))
                    elif len(tones) == 0:
                        warn("A tied note is found at the beginning of the score, which is considered as a rest", timed_note.element.span)
                        tones.append(Tone(pitch=None))
                    tones[-1].extend(timed_note.duration * sec, timed_note.element)
                    ctr += timed_note.duration
                if ctr != mtr:
                    warn(f"Measure {measure_num} has wrong time signature, expected {mtr}, got {ctr}")

    expand(music.root, semantic.ActiveConfig())
    return tones
