from dataclasses import dataclass, field


@dataclass(frozen=True)
class TextSource:
    name: str
    text: str

    def get_row_col(self, idx: int) -> tuple[int, int]:
        row = self.text.count("\n", 0, idx) + 1
        col = idx - (self.text.rfind("\n", 0, idx) + 1) + 1
        return row, col

    def span(self, start: int, stop: int) -> "TextSpan":
        return TextSpan(source=self, start=start, stop=stop)


@dataclass
class TextSpan:
    source: TextSource
    start: int
    stop: int

    def start_row_col(self) -> tuple[int, int]:
        return self.source.get_row_col(self.start)

    def stop_row_col(self) -> tuple[int, int]:
        return self.source.get_row_col(self.stop)


@dataclass
class ParserError(Exception):
    _src: TextSource
    _idx: int
    _exp: dict[str, None]

    def __str__(self) -> str:
        row, col = self._src.get_row_col(self._idx)
        expected = ", ".join(self._exp)
        return f"at row {row}, col {col}: expected one of {{{expected}}}"


@dataclass
class TextBuffer:
    _src: TextSource
    _idx: int = 0

    _farthest_idx: int = 0
    _farthest_exp: dict[str, None] = field(default_factory=lambda: {})

    @property
    def source(self) -> TextSource:
        return self._src

    def tell(self) -> int:
        return self._idx

    def seek(self, idx: int) -> None:
        self._idx = idx

    def peek(self, length: int | None = None) -> str:
        if length is None:
            return self._src.text[self._idx :]
        return self._src.text[self._idx : self._idx + length]

    def move(self, length: int) -> None:
        self._idx += length

    def set_expected(self, exp: str) -> None:
        if self._idx > self._farthest_idx:
            self._farthest_idx = self._idx
            self._farthest_exp = {}
        if self._idx == self._farthest_idx:
            self._farthest_exp.setdefault(exp, None)

    def create_error(self) -> ParserError:
        return ParserError(
            _src=self._src,
            _idx=self._farthest_idx,
            _exp=self._farthest_exp,
        )
