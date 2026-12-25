import argparse
import io
import json
import os
import subprocess
import sys
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from mu.audio import AudioSettings
from mu.cli import add_audio_arguments, audio_settings
from mu.converter import flatten
from mu.parser import TextBuffer, TextSource, parse_music
from mu.piano import Piano
from mu.score import Score
from mu.terminal import Terminal
from mu.tone import Tone


@contextmanager
def terminal_size(columns: int, lines: int):
    previous = {key: os.environ.get(key) for key in ("COLUMNS", "LINES")}
    os.environ["COLUMNS"] = str(columns)
    os.environ["LINES"] = str(lines)
    try:
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


@dataclass
class DemoSettings:
    audio: AudioSettings
    agg: str
    ffmpeg: str
    cols: int
    rows: int
    theme: str
    font_family: str
    font_size: int
    line_height: float
    prompt: str = f"\033[1;32muser@host\033[0m:\033[1;34m~/{ROOT.name}\033[0m$ "
    prefix: float = 0.6
    suffix: float = 0.4
    after: float = 0.25
    delay: float = 0.035
    end: float = 0.1

    def transcribe(
        self,
        tones: list[Tone],
        factory: Callable[[io.StringIO], Terminal],
        write: Callable[[float, str], None],
        start: float,
    ) -> None:
        buffer = io.StringIO()
        view = factory(buffer)

        def collect(count: int) -> None:
            write(start + count / self.audio.sr, buffer.getvalue())
            buffer.seek(0)
            buffer.truncate()

        with view:
            collect(0)
            total = 0
            for tone in tones:
                elapsed = 0.0
                for event in view.events(tone):
                    event.show()
                    offset = int(self.audio.sr * elapsed)
                    collect(total + offset)
                    elapsed += event.secs
                total += self.audio.sample_count(tone)
        collect(total)

    def save_cast(
        self,
        tones: list[Tone],
        factory: Callable[[io.StringIO], Terminal],
        command: str,
        output: Path,
    ) -> float:
        with output.open("w", encoding="utf-8", newline="\n") as file:
            header: dict[str, int | dict[str, str]] = {
                "version": 2,
                "width": self.cols,
                "height": self.rows,
                "env": {"TERM": "xterm-256color"},
            }
            file.write(json.dumps(header) + "\n")

            def write(at: float, data: str) -> None:
                if data:
                    file.write(json.dumps([at, "o", data], ensure_ascii=False) + "\n")

            start = 0.0
            write(start, self.prompt)
            start += self.prefix
            for char in command:
                write(start, char)
                start += self.delay
            start += self.suffix
            write(start, "\r\n")
            start += self.after

            with terminal_size(self.cols, self.rows):
                self.transcribe(tones, factory, write, start)

        return start

    def render(
        self, 
        tones: list[Tone],
        factory: Callable[[io.StringIO], Terminal],
        command: str,
        wave: Path,
        cast: Path,
        gif: Path,
        video: Path,
    ) -> None:
        # Save the audio for the given tones to the specified WAV file
        self.audio.save(tones, wave)
        # Save the terminal demo as a cast file and get the start time and duration
        start = self.save_cast(tones, factory, command, cast)
        # Render the terminal demo as a GIF using the agg executable
        subprocess.run([
            self.agg,
            "--quiet",
            "--text-font-family", self.font_family,
            "--font-size", str(self.font_size),
            "--line-height", str(self.line_height),
            "--theme", self.theme,
            "--idle-time-limit", "inf",
            "--last-frame-duration", str(self.end),
            cast,
            gif,
        ], check=True)
        # Combine the GIF and WAV into the final video using ffmpeg
        subprocess.run([
            self.ffmpeg,
            "-hide_banner",
            "-loglevel", "warning",
            "-y",
            "-ignore_loop", "1",
            "-i", gif,
            "-i", wave,
            "-vf", "fps=30,pad=ceil(iw/2)*2:ceil(ih/2)*2",
            "-af", f"adelay={round(start * 1000)}:all=1",
            "-c:v", "libx264",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "128k",
            "-movflags", "+faststart",
            video,
        ], check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate terminal demo videos and GIF previews")
    parser.add_argument("filename", type=Path, nargs="?", default=ROOT / "examples" / "Pathétique.μ")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("-s", "--score", dest="view", action="store_const", const="score", help="record score highlighting")
    mode.add_argument("-p", "--piano", dest="view", action="store_const", const="piano", help="record piano display")
    add_audio_arguments(parser)
    parser.add_argument("--output", type=Path, required=True, help="output directory")
    parser.add_argument("--agg", default="agg", help="path to the agg executable")
    parser.add_argument("--ffmpeg", default="ffmpeg", help="path to the ffmpeg executable")
    parser.add_argument("--keep-intermediates", action="store_true", help="also save the cast files and WAV")
    parser.add_argument("--cols", type=int, default=80, help="number of terminal columns")
    parser.add_argument("--rows", type=int, default=24, help="number of terminal rows")
    parser.add_argument("--theme", default="dracula", help="agg color theme")
    parser.add_argument("--font-family", "--text-font-family", default="Consolas,DejaVu Sans Mono", help="comma-separated text font families")
    parser.add_argument("--font-size", type=int, default=20, help="font size in pixels")
    parser.add_argument("--line-height", type=float, default=1.4, help="line height multiplier")

    args = parser.parse_args()

    file = args.filename.resolve()
    name = file.name
    text = file.read_text(encoding="utf-8")
    source = TextSource(name=name, text=text)
    music = parse_music(TextBuffer(source))
    tones = flatten(music)

    try:
        shown_filename = file.relative_to(ROOT).as_posix()
    except ValueError:
        shown_filename = file.name
    command_args = ["mu", f"--{args.view}"]
    for option, name in (
        ("-t", "timbre"),
        ("-r", "sample_rate"),
        ("-w", "sample_width"),
        ("-a", "attack"),
        ("-d", "decay"),
        ("-v", "volume"),
    ):
        value = getattr(args, name)
        if value != parser.get_default(name):
            command_args.extend((option, str(value)))
    command_args.extend(("--", f'"{shown_filename}"'))
    command = " ".join(command_args)

    settings = DemoSettings(
        audio=audio_settings(args),
        agg=args.agg,
        ffmpeg=args.ffmpeg,
        cols=args.cols,
        rows=args.rows,
        theme=args.theme,
        font_family=args.font_family,
        font_size=args.font_size,
        line_height=args.line_height,
    )
    work = args.output
    work.mkdir(parents=True, exist_ok=True)
    wave = work / "demo.wav"
    cast = work / "demo.cast"
    gif = work / "demo.gif"
    video = work / "demo.mp4"
    mode = args.view
    factory: Callable[[io.StringIO], Terminal]
    if mode == "piano":
        factory = lambda output: Piano(output)
    else:
        factory = lambda output: Score(output, text)
    settings.render(tones, factory, command, wave, cast, gif, video)


if __name__ == "__main__":
    main()
