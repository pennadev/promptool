import os
import re
from typing import List, Tuple, Optional

from services.patch_models import FilePatch, FileAction
from constants import PATCH_ACTION_DELETE


def parse(patch_text: str, root_path: str) -> Tuple[Optional[str], List[FilePatch]]:
    """
    Parses a raw patch string from an LLM into a list of FilePatch objects
    and any comment/prose that precedes the first patch block.
    It expects the custom markdown block format (with '###' headers).
    """
    # Normalize newlines
    patch_text_normalized = patch_text.replace("\r\n", "\n")

    if not patch_text_normalized.strip():
        return None, []

    # Find the start of the first actual patch block
    first_block_match = re.search(r"^###\s", patch_text_normalized, re.MULTILINE)

    if not first_block_match:
        raise ValueError(
            "Invalid patch format. No '###' file headers found in the provided text."
        )

    start_index = first_block_match.start()
    comment_part = patch_text_normalized[:start_index].strip()
    if not comment_part:
        comment_part = None

    patch_content = patch_text_normalized[start_index:]

    # --- It is our markdown format, so parse blocks ---
    patches: List[FilePatch] = []
    file_blocks = re.split(r"(?=^###\s)", patch_content, flags=re.MULTILINE)
    block_pattern = re.compile(
        r"^###\s*(?P<path>.+?)\s*\n```(?P<lang>[^\n]*)?\n(?P<content>.*)```\s*$",
        re.DOTALL,
    )

    abs_root_path = os.path.realpath(root_path)
    found_any_blocks = False
    for block in file_blocks:
        block = block.strip()
        if not block:
            continue
        match = block_pattern.match(block)
        if not match:
            continue

        found_any_blocks = True
        raw_path = match.group("path").strip()
        # The language in the markdown block is ignored, but is good for the LLM.
        content = match.group("content")
        relative_path = os.path.normpath(raw_path)

        # --- Security check for path traversal ---
        full_path = os.path.join(root_path, relative_path)

        # 1. Normalize with abspath and check for ".." traversal.
        abs_full_path = os.path.abspath(full_path)
        if not abs_full_path.startswith(os.path.abspath(root_path)):
            raise ValueError(
                f"Path traversal detected: '{raw_path}' resolves outside the project root via '..'."
            )

        # 2. Check for symlink traversal by resolving the deepest existing path component.
        path_to_check = abs_full_path
        # Walk up the path until we find a component that exists.
        while not os.path.exists(path_to_check) and path_to_check != os.path.dirname(
            path_to_check
        ):
            path_to_check = os.path.dirname(path_to_check)

        if os.path.exists(path_to_check):
            real_path_to_check = os.path.realpath(path_to_check)
            if not real_path_to_check.startswith(abs_root_path):
                raise ValueError(
                    f"Path traversal detected: '{raw_path}' resolves outside the project root via symbolic links."
                )
        # --- End security check ---

        # Handle full content and DELETE action here
        old_content: str | None = None
        if os.path.exists(full_path) and not os.path.isdir(full_path):
            try:
                with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                    old_content = f.read()
            except IOError:
                old_content = None

        action: FileAction
        new_content: str | None

        if content.strip() == PATCH_ACTION_DELETE:
            action = FileAction.DELETE
            new_content = None
            if old_content is None:
                continue  # No-op
        else:  # Full file content
            new_content = content
            action = FileAction.MODIFY if old_content is not None else FileAction.CREATE

        patches.append(
            FilePatch(
                path=relative_path,
                action=action,
                old_content=old_content,
                new_content=new_content,
            )
        )

    if not found_any_blocks:
        raise ValueError("Input contains '###' but no valid patch blocks were found.")

    return comment_part, patches
