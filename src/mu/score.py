import unicodedata
from bisect import bisect_right
from dataclasses import dataclass, field
from functools import partial
from typing import Iterable

from .source import TextSource
from .terminal import Console, Event, Terminal, TerminalFactory
from .tone import FlattenedMusic, Tone, TonePart


@dataclass
class Row:
    offset: int
    lineno: int | None = None
    chars: list[str] = field(default_factory=lambda: [])


class Score(Terminal):
    def __init__(self, output: Console):
        super().__init__(output)
        self.source = TextSource("", "")
        self.size = (0, 0)
        self.rows: list[Row] = []
        self.screen: list[str] = []

    def events(self, tone: Tone) -> Iterable[Event]:
        for part in tone.parts:
            yield Event(part.secs, partial(self.show, part))

    def layout(self, width: int) -> None:
        # Keep one entry per source character, even for tabs and wide characters.
        lineno = 1
        self.rows = [Row(0, lineno)]
        col = 0
        for i, ch in enumerate(self.source.text):
            if ch == "\n":
                lineno += 1
                self.rows.append(Row(i + 1, lineno))
                col = 0
                continue
            if ch == "\t":
                cells = min(4 - col % 4, width - col or width)
                ch = " " * cells
            else:
                if not ch.isprintable():
                    ch = " "
                cells = 2 if unicodedata.east_asian_width(ch) in "WF" else 1
                if unicodedata.combining(ch):
                    cells = 0
            if col + cells > width:
                self.rows.append(Row(i))
                col = 0
            self.rows[-1].chars.append(ch)
            col += cells

    def show(self, part: TonePart) -> None:
        size = self.output.size
        source = part.origin.span.source
        width, height = size
        if self.size != size or self.source is not source:
            self.size = size
            self.source = source
            self.layout(width - 6)
            self.output.write("\033[2J")
            self.screen = [""] * height

        row = bisect_right(self.rows, part.origin.span.start_idx, key=lambda r: r.offset) - 1
        top = max(min(row - height // 2, len(self.rows) - height), 0)
        highlights = [part.origin.span, *(use.span for use in part.trace if use.span.source is source)]
        highlights = sorted(highlights, key=lambda span: span.start_idx)
        for i, r in enumerate(self.rows[top : top + height]):
            line = ""
            cursor = 0
            for selected in highlights:
                start = max(selected.start_idx - r.offset, cursor)
                stop = min(selected.stop_idx - r.offset, len(r.chars))
                if start < stop:
                    prefix = "".join(r.chars[cursor:start])
                    active = "".join(r.chars[start:stop])
                    line += f"{prefix}\033[1;30;107m{active}\033[0m"
                    cursor = stop
            suffix = "".join(r.chars[cursor:])
            line += suffix
            if r.lineno is not None:
                label = str(r.lineno)[:3].rjust(3)
            else:
                label = "   "
            line = f"{label} | {line}"
            if line != self.screen[i]:
                self.output.write(f"\033[{i + 1};1H\033[2K{line}")
                self.screen[i] = line
        self.output.flush()


class ScoreFactory(TerminalFactory):
    def create(self, music: FlattenedMusic) -> Terminal:
        return Score(self.output)
