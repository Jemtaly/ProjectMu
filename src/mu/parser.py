from dataclasses import dataclass, field

from . import ast


@dataclass(frozen=True)
class TextSource:
    name: str
    text: str

    def get_row_col(self, idx: int) -> tuple[int, int]:
        row = self.text.count("\n", 0, idx)
        col = idx - (self.text.rfind("\n", 0, idx) + 1)
        return row, col


@dataclass
class ParserError(Exception):
    _src: TextSource
    _idx: int
    _exp: dict[str, None]

    def __str__(self) -> str:
        row, col = self._src.get_row_col(self._idx)
        expected = ", ".join(self._exp)
        return f"at row {row + 1}, col {col + 1}: expected one of {{{expected}}}"


@dataclass
class TextBuffer:
    _src: TextSource
    _idx: int = 0

    _farthest_idx: int = 0
    _farthest_exp: dict[str, None] = field(default_factory=lambda: {})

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


###################
# Grammar parsers #
###################


def parse_music(buff: TextBuffer) -> ast.Music:
    root = parse_group(buff)
    parse_eof(buff)
    return ast.Music(root=root)


def parse_group(buff: TextBuffer) -> ast.Group:
    items: list[ast.GroupItem] = []

    while True:
        parse_ws(buff)
        if try_parse_keyword(buff, "define"):
            parse_ws(buff)
            name = parse_identifier(buff)
            parse_ws(buff)
            parse_keyword(buff, "begin")
            child = parse_group(buff)
            parse_keyword(buff, "end")
            items.append(ast.GroupDef(name=name, group=child))
        elif try_parse_keyword(buff, "scope"):
            parse_ws(buff)
            parse_keyword(buff, "begin")
            child = parse_group(buff)
            parse_keyword(buff, "end")
            items.append(ast.Scope(group=child))
        elif try_parse_keyword(buff, "key"):
            parse_ws(buff)
            items.append(ast.KeySetting(value=parse_mod(buff)))
        elif try_parse_keyword(buff, "meter"):
            parse_ws(buff)
            items.append(ast.MeterSetting(value=parse_mtr(buff)))
        elif try_parse_keyword(buff, "tempo"):
            parse_ws(buff)
            items.append(ast.TempoSetting(value=parse_bmp(buff)))
        elif try_parse_keyword(buff, "use"):
            parse_ws(buff)
            items.append(ast.Use(path=tuple(parse_path(buff))))
        else:
            told = buff.tell()
            try:
                items.append(parse_measure(buff))
            except ParserError:
                buff.seek(told)
                return ast.Group(items=items)


def parse_path(buff: TextBuffer) -> list[str]:
    path = [parse_identifier(buff)]
    while True:
        told = buff.tell()
        try:
            parse_ws(buff)
            parse_ch(buff, ".")
            parse_ws(buff)
            path.append(parse_identifier(buff))
        except ParserError:
            buff.seek(told)
            break
    return path


def parse_measure(buff: TextBuffer) -> ast.Measure:
    elements = [parse_element(buff)]
    while True:
        told = buff.tell()
        try:
            parse_ws(buff)
            elements.append(parse_element(buff))
        except ParserError:
            buff.seek(told)
            break
    parse_ws(buff)
    parse_ch(buff, "|")
    return ast.Measure(elements=elements)


def parse_element(buff: TextBuffer) -> ast.Element:
    told = buff.tell()
    try:
        return parse_timed_note(buff)
    except ParserError:
        buff.seek(told)
    told = buff.tell()
    try:
        return parse_braced(buff)
    except ParserError:
        buff.seek(told)
    told = buff.tell()
    try:
        return parse_angled(buff)
    except ParserError:
        buff.seek(told)
    told = buff.tell()
    try:
        return parse_rated(buff)
    except ParserError:
        buff.seek(told)
    raise buff.create_error()


def parse_timed_note(buff: TextBuffer) -> ast.TimedNote:
    start = buff.tell()
    note = parse_note(buff)
    time = parse_time(buff)
    stop = buff.tell()
    return ast.TimedNote(note=note, time=time, span=ast.Span(start=start, stop=stop))


def parse_braced(buff: TextBuffer) -> ast.Braced:
    parse_ch(buff, "{")
    elements = list[ast.Element]()
    while True:
        told = buff.tell()
        try:
            parse_ws(buff)
            elements.append(parse_element(buff))
        except ParserError:
            buff.seek(told)
            break
    parse_ws(buff)
    parse_ch(buff, "}")
    return ast.Braced(inners=elements)


def parse_angled(buff: TextBuffer) -> ast.Angled:
    parse_ch(buff, "<")
    elements = list[ast.Element]()
    while True:
        told = buff.tell()
        try:
            parse_ws(buff)
            elements.append(parse_element(buff))
        except ParserError:
            buff.seek(told)
            break
    parse_ws(buff)
    parse_ch(buff, ">")
    return ast.Angled(inners=elements)


def parse_rated(buff: TextBuffer) -> ast.Rated:
    rat = parse_rat(buff)
    parse_ws(buff)
    inner = parse_element(buff)
    return ast.Rated(ratio=rat, inner=inner)


def parse_rat(buff: TextBuffer) -> ast.Ratio:
    parse_ch(buff, "[")
    parse_ws(buff)
    n = parse_positive(buff)
    told = buff.tell()
    try:
        parse_ws(buff)
        parse_ch(buff, ":")
        parse_ws(buff)
        d = parse_positive(buff)
    except ParserError:
        buff.seek(told)
        d = None
    parse_ws(buff)
    parse_ch(buff, "]")
    return ast.Ratio(n=n, d=d)


def parse_note(buff: TextBuffer) -> ast.Note:
    told = buff.tell()
    try:
        return parse_sao(buff)
    except ParserError:
        buff.seek(told)
    told = buff.tell()
    try:
        return parse_rest(buff)
    except ParserError:
        buff.seek(told)
    told = buff.tell()
    try:
        return parse_tied(buff)
    except ParserError:
        buff.seek(told)
    raise buff.create_error()


def parse_sao(buff: TextBuffer) -> ast.SAO:
    accid = parse_accid(buff, prefix=True)
    solfa = parse_solfa(buff)
    octav = parse_octav(buff)
    return ast.SAO(solfa=solfa, accid=accid, octav=octav)


def parse_rest(buff: TextBuffer) -> ast.Rest:
    parse_ch(buff, "0")
    return ast.Rest()


def parse_tied(buff: TextBuffer) -> ast.Tied:
    parse_ch(buff, "-")
    return ast.Tied()


def parse_aao(buff: TextBuffer) -> ast.AAO:
    alpha = parse_alpha(buff)
    accid = parse_accid(buff)
    octav = parse_octav(buff)
    return ast.AAO(alpha=alpha, accid=accid, octav=octav)


def parse_mod(buff: TextBuffer) -> ast.Mode | ast.Inherit:
    if try_parse_keyword(buff, "inherit"):
        return ast.Inherit()
    sao = parse_sao(buff)
    parse_ws(buff)
    parse_ch(buff, "=")
    parse_ws(buff)
    aao = parse_aao(buff)
    return ast.Mode(sao=sao, aao=aao)


def parse_mtr(buff: TextBuffer) -> ast.Metre | ast.Inherit:
    if try_parse_keyword(buff, "inherit"):
        return ast.Inherit()
    n = parse_positive(buff)
    parse_ws(buff)
    parse_ch(buff, "/")
    parse_ws(buff)
    d = parse_positive(buff)
    return ast.Metre(n=n, d=d)


def parse_bmp(buff: TextBuffer) -> int | ast.Inherit:
    if try_parse_keyword(buff, "inherit"):
        return ast.Inherit()
    return parse_positive(buff)


def parse_accid(buff: TextBuffer, *, prefix: bool = False) -> int | None:
    told = buff.tell()
    try:
        if prefix is False:
            parse_ws(buff)
        parse_ch(buff, "@")
        if prefix is True:
            parse_ws(buff)
        return 0
    except ParserError:
        buff.seek(told)
    told = buff.tell()
    try:
        if prefix is False:
            parse_ws(buff)
        parse_ch(buff, "#")
        if prefix is True:
            parse_ws(buff)
        i = +1
        while True:
            told = buff.tell()
            try:
                if prefix is False:
                    parse_ws(buff)
                parse_ch(buff, "#")
                i += 1
                if prefix is True:
                    parse_ws(buff)
            except ParserError:
                buff.seek(told)
                break
        return i
    except ParserError:
        buff.seek(told)
    told = buff.tell()
    try:
        if prefix is False:
            parse_ws(buff)
        parse_ch(buff, "b")
        if prefix is True:
            parse_ws(buff)
        i = -1
        while True:
            told = buff.tell()
            try:
                if prefix is False:
                    parse_ws(buff)
                parse_ch(buff, "b")
                i -= 1
                if prefix is True:
                    parse_ws(buff)
            except ParserError:
                buff.seek(told)
                break
        return i
    except ParserError:
        buff.seek(told)
    return None


def parse_octav(buff: TextBuffer) -> int:
    told = buff.tell()
    try:
        parse_ws(buff)
        parse_ch(buff, "'")
        i = +1
        while True:
            told = buff.tell()
            try:
                parse_ws(buff)
                parse_ch(buff, "'")
                i += 1
            except ParserError:
                buff.seek(told)
                break
        return i
    except ParserError:
        buff.seek(told)
    told = buff.tell()
    try:
        parse_ws(buff)
        parse_ch(buff, ",")
        i = -1
        while True:
            told = buff.tell()
            try:
                parse_ws(buff)
                parse_ch(buff, ",")
                i -= 1
            except ParserError:
                buff.seek(told)
                break
        return i
    except ParserError:
        buff.seek(told)
    return 0


def parse_time(buff: TextBuffer) -> ast.Time:
    und = 0
    while True:
        told = buff.tell()
        try:
            parse_ws(buff)
            parse_ch(buff, "_")
            und += 1
        except ParserError:
            buff.seek(told)
            break
    dot = 0
    while True:
        told = buff.tell()
        try:
            parse_ws(buff)
            parse_ch(buff, ".")
            dot += 1
        except ParserError:
            buff.seek(told)
            break
    return ast.Time(und=und, dot=dot)


#################
# Token parsers #
#################


def parse_positive(buff: TextBuffer) -> int:
    buff.set_expected("<positive integer>")
    char = buff.peek(1)
    if char not in ("1", "2", "3", "4", "5", "6", "7", "8", "9"):
        raise buff.create_error()
    buff.move(1)
    num = char
    while True:
        char = buff.peek(1)
        if char not in ("0", "1", "2", "3", "4", "5", "6", "7", "8", "9"):
            break
        buff.move(1)
        num += char
    return int(num)


def parse_alpha(buff: TextBuffer) -> ast.Alpha:
    buff.set_expected("<A-G>")
    read = buff.peek(1)
    if read not in ("C", "D", "E", "F", "G", "A", "B"):
        raise buff.create_error()
    buff.move(1)
    return read


def parse_solfa(buff: TextBuffer) -> ast.Solfa:
    buff.set_expected("<1-7>")
    read = buff.peek(1)
    if read not in ("1", "2", "3", "4", "5", "6", "7"):
        raise buff.create_error()
    buff.move(1)
    return read


def parse_ch(buff: TextBuffer, char: str) -> None:
    buff.set_expected(repr(char))
    read = buff.peek(1)
    if read != char:
        raise buff.create_error()
    buff.move(1)


def parse_identifier(buff: TextBuffer) -> str:
    buff.set_expected("<identifier>")
    char = buff.peek(1)
    if not (char.isalpha() or char == "_"):
        raise buff.create_error()
    buff.move(1)
    name = char
    while True:
        char = buff.peek(1)
        if not (char.isalnum() or char == "_"):
            break
        buff.move(1)
        name += char
    return name


def peek_keyword(buff: TextBuffer, keyword: str) -> bool:
    return buff.peek(len(keyword)) == keyword


def parse_keyword(buff: TextBuffer, keyword: str) -> None:
    buff.set_expected(repr(keyword))
    if buff.peek(len(keyword)) != keyword:
        raise buff.create_error()
    buff.move(len(keyword))


def try_parse_keyword(buff: TextBuffer, keyword: str) -> bool:
    told = buff.tell()
    try:
        parse_keyword(buff, keyword)
        return True
    except ParserError:
        buff.seek(told)
        return False


def peek_eof(buff: TextBuffer) -> bool:
    return not buff.peek()


def parse_eof(buff: TextBuffer) -> None:
    buff.set_expected("<EOF>")
    read = buff.peek()
    if read:
        raise buff.create_error()


def parse_ws(buff: TextBuffer) -> None:
    while True:
        while buff.peek(1).isspace():
            buff.move(1)
        if buff.peek(2) != "//":
            return
        while buff.peek(1) not in ("", "\n"):
            buff.move(1)
