import os
from typing import List, Dict, Any, Set
from constants import TEXT_EXTENSIONS


class FileService:
    """Handles all file system operations like scanning directories and reading files."""

    def estimate_tokens(self, filepath: str) -> int:
        """
        Estimates the number of tokens in a text file using its size for performance.
        """
        _, ext = os.path.splitext(filepath)
        if ext.lower() not in TEXT_EXTENSIONS:
            return 0
        try:
            # Using file size is much faster and more memory-efficient than reading
            # the entire file content. The approximation of 1 token ~= 4 bytes is
            # generally sufficient for this purpose.
            size_in_bytes = os.path.getsize(filepath)
            return size_in_bytes // 4
        except (IOError, OSError):
            return 0

    def get_file_content(self, filepath: str) -> (str, str | None):
        """Reads and returns the content of a file."""
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                return f.read(), None
        except Exception as e:
            return "", str(e)

    def scan_directory(
        self, root_path: str, ignore_patterns: Set[str]
    ) -> List[Dict[str, Any]]:
        """
        Recursively scans a directory and returns a list of file/folder information.

        Args:
            root_path: The absolute path to the directory to scan.
            ignore_patterns: A set of file/folder names to ignore.

        Returns:
            A list of dictionaries, where each dictionary represents a file or folder.
        """
        items = []
        for dirpath, dirnames, filenames in os.walk(root_path, topdown=True):
            # Filter ignored directories in-place
            dirnames[:] = [
                d
                for d in dirnames
                if d not in ignore_patterns and not d.startswith(".")
            ]
            filenames = [
                f
                for f in filenames
                if f not in ignore_patterns and not f.startswith(".")
            ]

            # Sort to keep directories first, then files, all alphabetically
            all_entries = sorted(dirnames) + sorted(filenames)

            for name in all_entries:
                full_path = os.path.join(dirpath, name)
                relative_path = os.path.normpath(os.path.relpath(full_path, root_path))

                item_info = {
                    "name": name,
                    "path": full_path,
                    "relative_path": relative_path,
                    "is_dir": os.path.isdir(full_path),
                }
                items.append(item_info)

        return items
