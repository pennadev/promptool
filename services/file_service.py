import os
from typing import List, Dict, Set, Tuple, Optional
from dataclasses import dataclass

from services.patch_models import FilePatch, FileAction


@dataclass
class FileItem:
    """Represents a single file or directory in the scanned project."""

    name: str
    path: str
    relative_path: str
    is_dir: bool
    token_count: int = 0


class FileService:
    """Handles all file system operations like scanning directories and reading files."""

    def _estimate_tokens(self, filepath: str, source_file_extensions: Set[str]) -> int:
        """
        Estimates the number of tokens in a text file using its size for performance.
        Also checks for exact filename matches for files without extensions.
        """
        if os.path.isdir(filepath):
            return 0

        filename = os.path.basename(filepath)
        _, ext = os.path.splitext(filename)

        is_source_file = (
            ext.lower() in source_file_extensions or filename in source_file_extensions
        )

        if not is_source_file:
            return 0

        try:

            size_in_bytes = os.path.getsize(filepath)
            return size_in_bytes // 4
        except (IOError, OSError):
            return 0

    def get_file_content(self, filepath: str) -> Tuple[str, Optional[str]]:
        """Reads and returns the content of a file."""
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                return f.read(), None
        except Exception as e:
            return "", str(e)

    def scan_directory(
        self,
        root_path: str,
        ignore_patterns: Set[str],
        source_file_extensions: Set[str],
    ) -> Dict[str, FileItem]:
        """
        Recursively scans a directory, estimates tokens, aggregates them,
        and returns a flat dictionary of all files and folders.

        Args:
            root_path: The absolute path to the directory to scan.
            ignore_patterns: A set of file/folder names to ignore.
            source_file_extensions: A set of extensions for files to count tokens for.

        Returns:
            A dictionary mapping relative paths to FileItem objects.
        """
        file_items: Dict[str, FileItem] = {}

        for dirpath, dirnames, filenames in os.walk(root_path, topdown=True):
            dirnames[:] = [d for d in dirnames if d not in ignore_patterns]
            filenames[:] = [f for f in filenames if f not in ignore_patterns]

            for name in dirnames:
                full_path = os.path.join(dirpath, name)
                relative_path = os.path.normpath(os.path.relpath(full_path, root_path))
                file_items[relative_path] = FileItem(
                    name=name, path=full_path, relative_path=relative_path, is_dir=True
                )

            for name in filenames:
                full_path = os.path.join(dirpath, name)
                relative_path = os.path.normpath(os.path.relpath(full_path, root_path))
                token_count = self._estimate_tokens(full_path, source_file_extensions)
                file_items[relative_path] = FileItem(
                    name=name,
                    path=full_path,
                    relative_path=relative_path,
                    is_dir=False,
                    token_count=token_count,
                )

        sorted_paths = sorted(
            file_items.keys(), key=lambda p: p.count(os.sep), reverse=True
        )

        for rel_path in sorted_paths:
            item = file_items[rel_path]
            if item.token_count > 0:
                parent_rel_path = os.path.dirname(rel_path)

                if parent_item := file_items.get(parent_rel_path):
                    parent_item.token_count += item.token_count

        return file_items

    def apply_patches(self, root_path: str, patches: List[FilePatch]):
        """
        Applies a list of FilePatch objects to the file system.
        This method performs the actual file write/delete operations.
        Raises IOError or OSError on failure.
        """
        for patch in patches:
            full_path = os.path.join(root_path, patch.path)

            if patch.action in (FileAction.CREATE, FileAction.MODIFY):
                if patch.new_content is None:

                    continue

                parent_dir = os.path.dirname(full_path)
                os.makedirs(parent_dir, exist_ok=True)

                with open(full_path, "w", encoding="utf-8") as f:
                    f.write(patch.new_content)

            elif patch.action == FileAction.DELETE:
                if os.path.exists(full_path) and not os.path.isdir(full_path):
                    os.remove(full_path)
