from . import ast
from .diagnostics import DiagnosticHandler
from .source import ParserError, TextBuffer, TextSource


###################
# Grammar parsers #
###################


def parse_music(src: TextSource, diags: DiagnosticHandler) -> ast.Music:
    buff = TextBuffer(src)
    root = parse_group(buff)
    parse_eof(buff)
    return ast.Music(root=root)


def parse_group(buff: TextBuffer) -> ast.Group:
    items: list[ast.GroupItem] = []

    while True:
        parse_ws(buff)
        if try_parse_kw(buff, "define"):
            parse_ws(buff)
            name = parse_id(buff)
            parse_ws(buff)
            parse_kw(buff, "begin")
            child = parse_group(buff)
            parse_kw(buff, "end")
            items.append(ast.GroupDef(name=name, group=child))
        elif try_parse_kw(buff, "scope"):
            parse_ws(buff)
            parse_kw(buff, "begin")
            child = parse_group(buff)
            parse_kw(buff, "end")
            items.append(ast.Scope(group=child))
        elif try_parse_kw(buff, "meter"):
            parse_ws(buff)
            meter = parse_meter(buff)
            items.append(ast.MeterSetting(meter=meter))
        elif try_parse_kw(buff, "tempo"):
            parse_ws(buff)
            tempo = parse_tempo(buff)
            items.append(ast.TempoSetting(tempo=tempo))
        elif try_parse_kw(buff, "key"):
            parse_ws(buff)
            key = parse_key(buff)
            items.append(ast.KeySetting(key=key))
        elif try_parse_kw(buff, "use"):
            parse_ws(buff)
            start = buff.tell()
            path = tuple(parse_path(buff))
            stop = buff.tell()
            items.append(ast.Use(path=path, span=buff.span(start=start, stop=stop)))
        else:
            told = buff.tell()
            try:
                items.append(parse_measure(buff))
            except ParserError:
                buff.seek(told)
                return ast.Group(items=items)


def parse_path(buff: TextBuffer) -> list[str]:
    path = [parse_id(buff)]
    while True:
        told = buff.tell()
        try:
            parse_ws(buff)
            parse_kw(buff, ".")
            parse_ws(buff)
            path.append(parse_id(buff))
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
    start = buff.tell()
    parse_kw(buff, "|")
    stop = buff.tell()
    return ast.Measure(elements=elements, span=buff.span(start=start, stop=stop))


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
    return ast.TimedNote(note=note, time=time, span=buff.span(start=start, stop=stop))


def parse_braced(buff: TextBuffer) -> ast.Braced:
    parse_kw(buff, "{")
    elements: list[ast.Element] = []
    while True:
        told = buff.tell()
        try:
            parse_ws(buff)
            elements.append(parse_element(buff))
        except ParserError:
            buff.seek(told)
            break
    parse_ws(buff)
    parse_kw(buff, "}")
    return ast.Braced(elements=elements)


def parse_angled(buff: TextBuffer) -> ast.Angled:
    parse_kw(buff, "<")
    elements: list[ast.Element] = []
    while True:
        told = buff.tell()
        try:
            parse_ws(buff)
            elements.append(parse_element(buff))
        except ParserError:
            buff.seek(told)
            break
    parse_ws(buff)
    parse_kw(buff, ">")
    return ast.Angled(elements=elements)


def parse_rated(buff: TextBuffer) -> ast.Rated:
    ratio = parse_ratio(buff)
    parse_ws(buff)
    element = parse_element(buff)
    return ast.Rated(ratio=ratio, element=element)


def parse_ratio(buff: TextBuffer) -> ast.Ratio:
    parse_kw(buff, "[")
    parse_ws(buff)
    n = parse_positive(buff)
    told = buff.tell()
    try:
        parse_ws(buff)
        parse_kw(buff, ":")
        parse_ws(buff)
        d = parse_positive(buff)
    except ParserError:
        buff.seek(told)
        d = None
    parse_ws(buff)
    parse_kw(buff, "]")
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


def parse_rest(buff: TextBuffer) -> ast.Rest:
    parse_kw(buff, "0")
    return ast.Rest()


def parse_tied(buff: TextBuffer) -> ast.Tied:
    parse_kw(buff, "-")
    return ast.Tied()


def parse_sao(buff: TextBuffer) -> ast.SAO:
    accid = parse_accid(buff, prefix=True)
    solfa = parse_solfa(buff)
    octav = parse_octav(buff)
    return ast.SAO(solfa=solfa, accid=accid, octav=octav)


def parse_aao(buff: TextBuffer) -> ast.AAO:
    alpha = parse_alpha(buff)
    accid = parse_accid(buff)
    octav = parse_octav(buff)
    return ast.AAO(alpha=alpha, accid=accid, octav=octav)


def parse_meter(buff: TextBuffer) -> ast.Metre | ast.Inherit:
    if try_parse_kw(buff, "inherit"):
        return ast.Inherit()
    n = parse_positive(buff)
    parse_ws(buff)
    parse_kw(buff, "/")
    parse_ws(buff)
    d = parse_positive(buff)
    return ast.Metre(n=n, d=d)


def parse_tempo(buff: TextBuffer) -> ast.Tempo | ast.Inherit:
    if try_parse_kw(buff, "inherit"):
        return ast.Inherit()
    bpm = parse_positive(buff)
    return ast.Tempo(bpm=bpm)


def parse_key(buff: TextBuffer) -> ast.Key | ast.Inherit:
    if try_parse_kw(buff, "inherit"):
        return ast.Inherit()
    sao = parse_sao(buff)
    parse_ws(buff)
    parse_kw(buff, "=")
    parse_ws(buff)
    aao = parse_aao(buff)
    return ast.Key(sao=sao, aao=aao)


def parse_accid(buff: TextBuffer, *, prefix: bool = False) -> int | None:
    told = buff.tell()
    try:
        if prefix is False:
            parse_ws(buff)
        parse_kw(buff, "@")
        if prefix is True:
            parse_ws(buff)
        return 0
    except ParserError:
        buff.seek(told)
    told = buff.tell()
    try:
        if prefix is False:
            parse_ws(buff)
        parse_kw(buff, "#")
        if prefix is True:
            parse_ws(buff)
        i = +1
        while True:
            told = buff.tell()
            try:
                if prefix is False:
                    parse_ws(buff)
                parse_kw(buff, "#")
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
        parse_kw(buff, "b")
        if prefix is True:
            parse_ws(buff)
        i = -1
        while True:
            told = buff.tell()
            try:
                if prefix is False:
                    parse_ws(buff)
                parse_kw(buff, "b")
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
        parse_kw(buff, "'")
        i = +1
        while True:
            told = buff.tell()
            try:
                parse_ws(buff)
                parse_kw(buff, "'")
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
        parse_kw(buff, ",")
        i = -1
        while True:
            told = buff.tell()
            try:
                parse_ws(buff)
                parse_kw(buff, ",")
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
            parse_kw(buff, "_")
            und += 1
        except ParserError:
            buff.seek(told)
            break
    dot = 0
    while True:
        told = buff.tell()
        try:
            parse_ws(buff)
            parse_kw(buff, ".")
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


def parse_id(buff: TextBuffer) -> str:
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


def peek_kw(buff: TextBuffer, keyword: str) -> bool:
    return buff.peek(len(keyword)) == keyword


def parse_kw(buff: TextBuffer, keyword: str) -> None:
    buff.set_expected(repr(keyword))
    if buff.peek(len(keyword)) != keyword:
        raise buff.create_error()
    buff.move(len(keyword))


def try_parse_kw(buff: TextBuffer, keyword: str) -> bool:
    told = buff.tell()
    try:
        parse_kw(buff, keyword)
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
