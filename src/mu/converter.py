import sys
from fractions import Fraction
from typing import TextIO

from . import ast
from . import semantic
from .tone import Tone


def flatten(music: semantic.ResolvedMusic, output: TextIO = sys.stderr) -> list[Tone]:
    tones: list[Tone] = []

    def expand(group: semantic.ResolvedGroup, caller: semantic.ActiveConfig, path: tuple[ast.Use, ...]) -> None:
        config = group.bindings.resolve(caller)

        def warn(message: str, span: ast.Span) -> None:
            output.write(f"\033[1;33mWarning:\033[0m {message}\n")
            row, col = music.source.get_row_col(span.start)
            output.write(f"         at {music.source.name}:{row}:{col}\n")
            for use in path[::-1]:
                row, col = music.source.get_row_col(use.span.start)
                output.write(f"         in use at {music.source.name}:{row}:{col}\n")

        for item in group.items:
            match item:
                case semantic.ResolvedUse(group=used, origin=use):
                    expand(used, config, (*path, use) if use is not None else path)
                case semantic.ResolvedMeasure(notes=notes):
                    resolved = config.require_complete()
                    mod = resolved.mod
                    sec = resolved.sec
                    mtr = resolved.mtr
                    ctr = Fraction(0)
                    for timed_note in notes:
                        if isinstance(timed_note.note, semantic.ResolvedSAO):
                            tones.append(Tone(pitch=mod + timed_note.note.relative))
                        elif isinstance(timed_note.note, ast.Rest):
                            tones.append(Tone(pitch=None))
                        elif len(tones) == 0:
                            warn("A tied note is found at the beginning of the score, which is considered as a rest", timed_note.origin.span)
                            tones.append(Tone(pitch=None))
                        tones[-1].extend(timed_note.duration * sec, timed_note.origin, path)
                        ctr += timed_note.duration
                    if ctr != mtr:
                        warn(f"Measure has wrong time signature, expected {mtr}, got {ctr}", item.origin.span)
                case _:
                    config.set(item, caller)

    expand(music.root, semantic.ActiveConfig(), ())
    return tones
