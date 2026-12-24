from typing import TextIO


class Terminal:
    def __init__(self, output: TextIO):
        self.output = output

    def __enter__(self):
        self.output.write("\033[?1049h\033[?25l")
        self.output.flush()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.output.write("\033[0m\033[?1049l\033[?25h")
        self.output.flush()
