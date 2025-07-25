from dataclasses import dataclass
from enum import Enum, auto
from typing import Optional


class FileAction(Enum):
    CREATE = auto()
    MODIFY = auto()
    DELETE = auto()


@dataclass
class FilePatch:
    """A structure to represent a single file change."""

    path: str  # The relative path of the file.
    action: FileAction
    old_content: Optional[str]
    new_content: Optional[str]
