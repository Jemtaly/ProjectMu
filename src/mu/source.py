from dataclasses import dataclass, field


@dataclass(frozen=True)
class TextSource:
    name: str
    text: str


@dataclass(frozen=True)
class RowCol:
    name: str
    row: int
    col: int

    def __str__(self) -> str:
        return f"{self.name}:{self.row}:{self.col}"


@dataclass(frozen=True)
class TextPosition:
    source: TextSource
    idx: int

    @property
    def row_col(self) -> RowCol:
        row = self.source.text.count("\n", 0, self.idx) + 1
        col = self.idx - (self.source.text.rfind("\n", 0, self.idx) + 1) + 1
        return RowCol(name=self.source.name, row=row, col=col)


@dataclass(frozen=True)
class TextSpan:
    source: TextSource
    start_idx: int
    stop_idx: int

    @property
    def start(self) -> TextPosition:
        return TextPosition(source=self.source, idx=self.start_idx)

    @property
    def stop(self) -> TextPosition:
        return TextPosition(source=self.source, idx=self.stop_idx)


@dataclass
class ParserError(Exception):
    _pos: TextPosition
    _exp: dict[str, None]

    def __str__(self) -> str:
        rc = self._pos.row_col
        expected = ", ".join(self._exp)
        return f"at {rc}: expected one of {{{expected}}}"


@dataclass
class TextBuffer:
    _src: TextSource
    _idx: int = 0

    _farthest_idx: int = 0
    _farthest_exp: dict[str, None] = field(default_factory=lambda: {})

    def position(self, idx: int) -> TextPosition:
        return TextPosition(source=self._src, idx=idx)

    def span(self, start: int, stop: int) -> TextSpan:
        return TextSpan(source=self._src, start_idx=start, stop_idx=stop)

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
            _pos=self.position(self._farthest_idx),
            _exp=self._farthest_exp,
        )
