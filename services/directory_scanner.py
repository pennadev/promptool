from typing import Dict, Set

from PySide6.QtCore import QObject, Signal, Slot

from services.file_service import FileService, FileItem


class DirectoryScanner(QObject):
    """
    A worker QObject that scans a directory in a separate thread.
    """

    scan_finished = Signal(dict)  # Emits Dict[str, FileItem]

    def __init__(self, file_service: FileService):
        super().__init__()
        self.file_service = file_service

    @Slot(str, set, set)
    def run_scan(
        self,
        root_path: str,
        ignore_patterns: Set[str],
        source_file_extensions: Set[str],
    ):
        """
        Performs the directory scan and emits the result on completion.
        This method is designed to be run in a separate thread.
        """
        file_metadata = self.file_service.scan_directory(
            root_path, ignore_patterns, source_file_extensions
        )
        self.scan_finished.emit(file_metadata)
