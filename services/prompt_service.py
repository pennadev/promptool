import os
from typing import List, Dict, Callable, Tuple, Optional

from services.file_service import FileItem
from constants import (
    PROMPT_PROJECT_STRUCTURE_TAG,
    PROMPT_USER_QUERY_TAG,
    PROMPT_FILE_CONTEXT_TAG,
    PROMPT_DOCUMENT_TAG,
)


def generate_tree_structure_string(root_path: str, checked_paths: List[str]) -> str:
    """Generates a string representation of the selected file tree."""
    if not root_path or not checked_paths:
        return ""

    lines = [f"{os.path.basename(root_path)}/"]
    tree_structure = {}
    for path_str in checked_paths:
        parts = path_str.replace("\\", "/").split("/")
        current_level = tree_structure
        for part in parts:
            current_level = current_level.setdefault(part, {})

    def builder(level, prefix=""):
        items = sorted(level.keys())
        for i, item in enumerate(items):
            is_last = i == len(items) - 1
            connector = "└── " if is_last else "├── "
            lines.append(f"{prefix}{connector}{item}")
            if level[item]:
                new_prefix = prefix + ("    " if is_last else "│   ")
                builder(level[item], new_prefix)

    builder(tree_structure)
    return "\n".join(lines)


def generate_prompt_string(
    user_query: str,
    tree_string: str,
    checked_files: Dict[str, FileItem],
    get_file_content_func: Callable[[str], Tuple[str, Optional[str]]],
    include_tree: bool,
) -> str:
    """Assembles the final prompt string from all its components."""
    prompt_parts = []

    if include_tree and len(tree_string.splitlines()) > 1:
        # For tree structure, a text code block is good for visibility
        prompt_parts.append(
            f"{{{{{PROMPT_PROJECT_STRUCTURE_TAG}}}}}\n"
            f"```text\n{tree_string}\n```\n"
            f"{{{{/{PROMPT_PROJECT_STRUCTURE_TAG}}}}}"
        )

    prompt_parts.append(
        f"{{{{{PROMPT_USER_QUERY_TAG}}}}}\n{user_query}\n{{{{/{PROMPT_USER_QUERY_TAG}}}}}"
    )

    if checked_files:
        file_contents = []
        for rel_path, meta in sorted(checked_files.items()):
            content, error = get_file_content_func(meta.path)
            if error:
                file_contents.append(
                    f'{{{{error path="{rel_path}"}}}}\nCould not read file: {error}\n{{{{/error}}}}'
                )
            else:
                _, ext = os.path.splitext(rel_path)
                lang = ext.lstrip(".") if ext else ""
                file_contents.append(
                    f'{{{{{PROMPT_DOCUMENT_TAG} path="{rel_path}"}}}}\n'
                    f"```{lang}\n{content}\n```\n"
                    f"{{{{/{PROMPT_DOCUMENT_TAG}}}}}"
                )

        if file_contents:
            prompt_parts.append(
                f"{{{{{PROMPT_FILE_CONTEXT_TAG}}}}}\n"
                + "\n\n".join(file_contents)
                + f"\n{{{{/{PROMPT_FILE_CONTEXT_TAG}}}}}"
            )

    return "\n\n".join(prompt_parts).strip()
