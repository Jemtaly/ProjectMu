from functools import partial
from typing import Iterable

from .terminal import Console, Event, Terminal, TerminalFactory
from .tone import FlattenedMusic, Tone


wdct = {0: 0, 1: 2, 2: 4, 3: 5, 4: 7, 5: 9, 6: 11}
bdct = {0: 1, 1: 3, 3: 6, 4: 8, 5: 10}
wlst = [None if i % 7 not in wdct else wdct[i % 7] + i // 7 * 12 for i in range(-23, 29)]
blst = [None if i % 7 not in bdct else bdct[i % 7] + i // 7 * 12 for i in range(-23, 28)]


class Piano(Terminal):
    def __init__(
        self,
        output: Console,
        *,
        T: int = 0,  # Top position
        L: int = 0,  # Left position
        W: int = 2,  # Width of white keys
        D: int = 3,  # Height of white keys
        B: int = 1,  # Width of black keys
        U: int = 2,  # Height of black keys
        white_off: int = 7,
        white_on: int = 4,
        black_off: int = 0,
        black_on: int = 3,
    ):
        super().__init__(output)
        self.position = T, L
        self.white_scale = W, D
        self.black_scale = B, U
        self.white_off = white_off
        self.white_on = white_on
        self.black_off = black_off
        self.black_on = black_on

    def events(self, tone: Tone) -> Iterable[Event]:
        yield Event(tone.total_secs, partial(self.show, tone.pitch))

    def get_grid(self, p: int | None):
        W, D = self.white_scale
        B, U = self.black_scale
        grid = [[[9, 9] for _ in range(W * 52 * 2)] for _ in range(max(U, D))]
        for i, v in enumerate(wlst):
            if v is None:
                continue
            x = self.white_on if p == v else self.white_off
            for k in range(D):
                for j in range(0, W * 2 - 1):
                    grid[k][i * 2 * W + j][0] = grid[k][i * 2 * W + j][1] = x
                grid[k][i * 2 * W + W * 2 - 1][0] = x
        for i, v in enumerate(blst):
            if v is None:
                continue
            x = self.black_on if p == v else self.black_off
            for k in range(U):
                for j in range(2 * W - B, 2 * W + B - 1):
                    grid[k][i * 2 * W + j][0] = grid[k][i * 2 * W + j][1] = x
                grid[k][i * 2 * W + 2 * W + B - 1][0] = x
        return grid

    def show(self, p: int | None):
        grid = self.get_grid(p)
        T, L = self.position
        self.output.write("\033[2J")
        w, h = self.output.size
        for i, line in enumerate(grid, T):
            if i < 0 or i >= h:
                continue
            self.output.write("\033[{};{}H".format(i + 1, L + 1))
            for j, ((a, b), (c, d)) in enumerate(zip(line[0::2], line[1::2]), L):
                if j < 0 or j >= w:
                    continue
                if a == 9:
                    self.output.write("\033[{};{}m".format(30 + d, 40 + a))
                    self.output.write(" " if a == b == c == d else "▕" if a == b == c else "▐" if a == b and c == d else "?")
                else:
                    self.output.write("\033[{};{}m".format(30 + a, 40 + d))
                    self.output.write("█" if a == b == c == d else "▉" if a == b == c else "▌" if a == b and c == d else "▍" if b == c == d else "?")
            self.output.write("\033[0m")
        self.output.flush()


class PianoFactory(TerminalFactory):
    def create(self, music: FlattenedMusic) -> Terminal:
        return Piano(self.output)
