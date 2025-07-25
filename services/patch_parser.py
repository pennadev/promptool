import os
import re
from typing import List

from services.patch_models import FilePatch, FileAction
from constants import PATCH_ACTION_DELETE


def parse(patch_text: str, root_path: str) -> List[FilePatch]:
    """
    Parses a raw patch string into a list of FilePatch objects.
    This version is designed to handle multiple file blocks robustly.

    Args:
        patch_text: The raw string containing the patch from the LLM.
        root_path: The absolute path to the project's root directory.

    Returns:
        A list of FilePatch objects representing the changes.

    Raises:
        ValueError: If the patch text is malformed or contains no file blocks.
    """
    patches: List[FilePatch] = []

    # Split the entire text into blocks, where each block should start with "###"
    # The lookahead `(?=...)` ensures the delimiter "### " is part of the next block.
    file_blocks = re.split(r"(?=^###\s)", patch_text.strip(), flags=re.MULTILINE)

    # Regex to parse a single file block.
    # `path` is non-greedy. `content` is greedy to correctly handle ``` in code.
    block_pattern = re.compile(
        # The (?:[^\n]*)? handles an optional language tag.
        r"^###\s*(?P<path>.+?)\s*\n```(?:[^\n]*)?\n(?P<content>.*)```\s*$",
        re.DOTALL,
    )

    found_any_blocks = False
    for block in file_blocks:
        block = block.strip()
        if not block:
            continue

        match = block_pattern.match(block)
        if not match:
            # This skips any text that doesn't match the file block format,
            # such as a preamble before the first ### block.
            continue

        found_any_blocks = True
        raw_path = match.group("path").strip()
        new_content_raw = match.group("content")

        relative_path = os.path.normpath(raw_path)
        full_path = os.path.join(root_path, relative_path)

        action: FileAction
        old_content: str | None = None
        new_content: str | None = new_content_raw

        try:
            if os.path.exists(full_path) and not os.path.isdir(full_path):
                with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                    old_content = f.read()
        except IOError:
            old_content = None

        if new_content_raw.strip() == PATCH_ACTION_DELETE:
            action = FileAction.DELETE
            new_content = None
            if old_content is None:
                # Deleting a non-existent file is a no-op, so we skip it.
                continue
        elif old_content is not None:
            action = FileAction.MODIFY
        else:
            action = FileAction.CREATE

        patches.append(
            FilePatch(
                path=relative_path,
                action=action,
                old_content=old_content,
                new_content=new_content,
            )
        )

    if not found_any_blocks and patch_text.strip():
        raise ValueError("Invalid patch format. No file modification blocks found.")

    return patches
