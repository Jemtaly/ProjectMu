from abc import ABC, abstractmethod
from typing import Iterable, TextIO


class DiagnosticWarning(ABC):
    @abstractmethod
    def message(self) -> str:
        raise NotImplementedError

    def details(self) -> Iterable[str]:
        return ()


class WarningReporter(ABC):
    @abstractmethod
    def report(self, warning: DiagnosticWarning) -> None:
        raise NotImplementedError


class StreamWarningReporter(WarningReporter):
    def __init__(self, output: TextIO):
        self.output = output

    def report(self, warning: DiagnosticWarning) -> None:
        self.output.write(f"\033[1;33mWarning:\033[0m {warning.message()}\n")
        for detail in warning.details():
            self.output.write(f"         {detail}\n")
