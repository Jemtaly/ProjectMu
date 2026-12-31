import argparse
import sys
from pathlib import Path

from .source import TextBuffer, TextSource
from .parser import parse_music
from .semantic import resolve_music
from .converter import flatten_music
from .diagnostics import LEVELS, StreamDiagnosticHandler
from .audio import FUNCS, AudioSettings
from .terminal import STDOUT
from .piano import PianoFactory
from .score import ScoreFactory


def add_audio_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("-t", "--timbre", metavar="TIMBRE", type=str, choices=FUNCS, default=next(iter(FUNCS)), help="timbre of the output sound (choices: %(choices)s, default: %(default)s)")
    parser.add_argument("-r", "--sample-rate", type=int, default=44100, help="sample rate of the output sound (default: %(default)s)")
    parser.add_argument("-w", "--sample-width", type=int, default=2, choices=[1, 2], help="sample width of the output sound (default: %(default)s)")
    parser.add_argument("-a", "--attack", type=float, default=0.02, help="attack time of the output sound (default: %(default)s)")
    parser.add_argument("-d", "--decay", type=float, default=0.02, help="decay time of the output sound (default: %(default)s)")
    parser.add_argument("-v", "--volume", type=float, default=0.8, help="volume of the output sound (default: %(default)s)")
    parser.add_argument("-l", "--level", metavar="LEVEL", type=str, choices=LEVELS, default=next(iter(LEVELS)), help="diagnostic level (choices: %(choices)s, default: %(default)s)")


def audio_settings(args: argparse.Namespace) -> AudioSettings:
    return AudioSettings(
        func=FUNCS[args.timbre],
        attack=args.attack,
        decay=args.decay,
        volume=args.volume,
        sr=args.sample_rate,
        sw=args.sample_width,
    )


def main():
    parser = argparse.ArgumentParser(description="ProjectMu - A Numbered Musical Notation Tool")
    parser.add_argument("filename", type=Path, help="path to the input numbered notation score file")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("-o", "--output", type=Path, help="output wav file path")
    mode.add_argument("-s", "--score", dest="view", action="store_const", const="score", help="play with score highlighting")
    mode.add_argument("-p", "--piano", dest="view", action="store_const", const="piano", help="play with piano display")
    add_audio_arguments(parser)

    args = parser.parse_args()

    file = args.filename.resolve()
    name = file.name
    text = file.read_text(encoding="utf-8")
    source = TextSource(name=name, text=text)
    diagnostic_handler = StreamDiagnosticHandler(sys.stderr, level=LEVELS[args.level])
    parsed_music = parse_music(TextBuffer(source))
    resolved_music = resolve_music(parsed_music)
    flattened_music = flatten_music(resolved_music, diagnostic_handler)

    settings = audio_settings(args)
    if args.output is not None:
        settings.save(flattened_music, args.output)
    elif args.view == "score":
        settings.play(flattened_music, ScoreFactory(STDOUT))
    elif args.view == "piano":
        settings.play(flattened_music, PianoFactory(STDOUT))

if __name__ == "__main__":
    main()
