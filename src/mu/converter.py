import sys
from fractions import Fraction
from typing import TextIO

from . import ast
from . import semantic
from .tone import Tone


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


def flatten(music: ast.Music, output: TextIO = sys.stderr) -> list[Tone]:
    tones: list[Tone] = []
    measure_num = 0

    def warn(message: str) -> None:
        output.write(f"\033[1;33mWarning:\033[0m {message}\n")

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
                visit_measure(item, config)

    def visit_measure(measure: ast.Measure, config: semantic.ActiveConfig) -> None:
        resolved = config.require_complete()
        mode = resolved.key
        meter = resolved.meter
        tempo = resolved.tempo

        sao = mode.sao
        srn = SOLFA[sao.solfa] + (sao.accid if sao.accid is not None else 0) + sao.octav * 12
        aao = mode.aao
        arn = ALPHA[aao.alpha] + (aao.accid if aao.accid is not None else 0) + aao.octav * 12
        mod = arn - srn
        sec = 60 * meter.d / tempo
        mtr = Fraction(meter.n, meter.d)

        accid: dict[ast.Solfa, int] = {"1": 0, "2": 0, "3": 0, "4": 0, "5": 0, "6": 0, "7": 0}
        ctr = Fraction(0)

        def visit(element: ast.Element, base: Fraction = Fraction(1, 4)):
            nonlocal ctr
            if isinstance(element, ast.TimedNote):
                note = element.note
                if isinstance(note, ast.SAO):
                    if note.accid is not None:
                        accid[note.solfa] = note.accid
                    rel = SOLFA[note.solfa] + accid[note.solfa] + note.octav * 12
                    tones.append(Tone(pitch=mod + rel))
                elif isinstance(note, ast.Rest):
                    tones.append(Tone(pitch=None))
                elif isinstance(note, ast.Tied) and len(tones) == 0:
                    warn("A tied note is found at the beginning of the score, which is considered as a rest")
                    tones.append(Tone(pitch=None))
                note_time = element.time
                duration = Fraction(1, 2 ** note_time.und) * (2 - Fraction(1, 2 ** note_time.dot))
                duration *= base
                tones[-1].extend(duration * sec, element)
                ctr += duration
            else:
                if isinstance(element, ast.Rated):
                    ratio = element.ratio
                    ratio_n = ratio.n
                    ratio_d = ratio.d if ratio.d is not None else 2 ** (ratio_n.bit_length() - 1)
                    ratio_value = Fraction(ratio_n, ratio_d)
                    visit(element.inner, base / ratio_value)
                elif isinstance(element, ast.Angled):
                    for inner in element.inners:
                        visit(inner, base / 2)
                elif isinstance(element, ast.Braced):
                    for inner in element.inners:
                        visit(inner, base)

        for element in measure.elements:
            visit(element)
        if ctr != mtr:
            warn(f"Measure {measure_num} has wrong time signature, expected {mtr}, got {ctr}")

    expand(semantic.bind_music(music), semantic.ActiveConfig())
    return tones
