from abc import ABC, abstractmethod
from enum import IntEnum
from typing import ClassVar, Iterable, TextIO


class DiagnosticLevel(IntEnum):
    INFO = 40
    WARNING = 30
    ERROR = 20


LEVELS: dict[str, int] = {
    "info": DiagnosticLevel.INFO,
    "warning": DiagnosticLevel.WARNING,
    "error": DiagnosticLevel.ERROR,
    "quiet": 0
}


class Diagnostic(ABC):
    level: ClassVar[DiagnosticLevel]

    @abstractmethod
    def message(self) -> str:
        raise NotImplementedError

    def details(self) -> Iterable[str]:
        return ()


class DiagnosticInfo(Diagnostic):
    level: ClassVar[DiagnosticLevel] = DiagnosticLevel.INFO


class DiagnosticWarning(Diagnostic):
    level: ClassVar[DiagnosticLevel] = DiagnosticLevel.WARNING


class DiagnosticError(Diagnostic):
    level: ClassVar[DiagnosticLevel] = DiagnosticLevel.ERROR


class DiagnosticHandler(ABC):
    @abstractmethod
    def report(self, warning: Diagnostic) -> None:
        raise NotImplementedError


class StreamDiagnosticHandler(DiagnosticHandler):
    def __init__(self, output: TextIO, *, level: int = DiagnosticLevel.INFO):
        self.output = output
        self.level = level

    def report(self, warning: Diagnostic) -> None:
        if warning.level > self.level:
            return
        match warning.level:
            case DiagnosticLevel.INFO:
                color, label = 2, "Info"
            case DiagnosticLevel.WARNING:
                color, label = 3, "Warning"
            case DiagnosticLevel.ERROR:
                color, label = 1, "Error"
        self.output.write(f"\033[1;{30 + color}m{label}:\033[0m {warning.message()}\n")
        offset = " " * len(label)
        for detail in warning.details():
            self.output.write(f"{offset}- {detail}\n")
