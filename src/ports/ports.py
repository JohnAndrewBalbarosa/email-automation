"""Read and write, apart."""
from dataclasses import dataclass

from ports.read import ReadPort
from ports.write import WritePort


@dataclass(frozen=True)
class Ports:
    read: ReadPort
    write: WritePort
