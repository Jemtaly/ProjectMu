from typing import TextIO


wdct = {0: 0, 1: 2, 2: 4, 3: 5, 4: 7, 5: 9, 6: 11}
bdct = {0: 1, 1: 3, 3: 6, 4: 8, 5: 10}
wlst = [None if i % 7 not in wdct else wdct[i % 7] + i // 7 * 12 for i in range(-23, 29)]
blst = [None if i % 7 not in bdct else bdct[i % 7] + i // 7 * 12 for i in range(-23, 28)]


class Piano:
    def __init__(
        self,
        output: TextIO,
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
        self.output = output
        self.position = T, L
        self.white_scale = W, D
        self.black_scale = B, U
        self.white_off = white_off
        self.white_on = white_on
        self.black_off = black_off
        self.black_on = black_on

    def __enter__(self):
        self.output.write("\033[?1049h")
        self.output.write("\033[?25l")
        self.output.flush()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.output.write("\033[?1049l")
        self.output.write("\033[?25h")
        self.output.flush()

    def get_grid(self, h: int | None):
        W, D = self.white_scale
        B, U = self.black_scale
        grid = [[[9, 9] for _ in range(W * 52 * 2)] for _ in range(max(U, D))]
        for i, v in enumerate(wlst):
            if v is None:
                continue
            x = self.white_on if h == v else self.white_off
            for k in range(D):
                for j in range(0, W * 2 - 1):
                    grid[k][i * 2 * W + j][0] = grid[k][i * 2 * W + j][1] = x
                grid[k][i * 2 * W + W * 2 - 1][0] = x
        for i, v in enumerate(blst):
            if v is None:
                continue
            x = self.black_on if h == v else self.black_off
            for k in range(U):
                for j in range(2 * W - B, 2 * W + B - 1):
                    grid[k][i * 2 * W + j][0] = grid[k][i * 2 * W + j][1] = x
                grid[k][i * 2 * W + 2 * W + B - 1][0] = x
        return grid

    def show(self, h: int | None):
        grid = self.get_grid(h)
        T, L = self.position
        self.output.write("\033[2J")
        for i, line in enumerate(grid):
            self.output.write("\033[{};{}H".format(T + i + 1, L + 1))
            for (a, b), (c, d) in zip(line[0::2], line[1::2]):
                if a == 9:
                    self.output.write("\033[{};{}m".format(30 + d, 40 + a))
                    self.output.write(" " if a == b == c == d else "▕" if a == b == c else "▐" if a == b and c == d else "?")
                else:
                    self.output.write("\033[{};{}m".format(30 + a, 40 + d))
                    self.output.write("█" if a == b == c == d else "▉" if a == b == c else "▌" if a == b and c == d else "▍" if b == c == d else "?")
            self.output.write("\033[0m")
        self.output.flush()
