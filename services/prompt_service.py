import os
from typing import List, Dict, Callable, Tuple, Optional

from services.file_service import FileItem


def generate_tree_structure_string(root_path: str, checked_paths: List[str]) -> str:
    """Generates a git-like file list string from the provided file paths."""
    if not root_path or not checked_paths:
        return ""

    # Paths are relative. Normalize to use forward slashes for consistency.
    normalized_paths = [path.replace(os.sep, "/") for path in checked_paths]

    return "\n".join(normalized_paths)


def generate_prompt_string(
    user_query: str,
    tree_string: str,
    checked_files: Dict[str, FileItem],
    get_file_content_func: Callable[[str], Tuple[str, Optional[str]]],
    include_tree: bool,
) -> str:
    """Assembles the final prompt string from all its components."""
    prompt_parts = []

    if include_tree and tree_string:
        prompt_parts.append(
            f"{{{{project_structure}}}}\n"
            f"```text\n{tree_string}\n```\n"
            f"{{{{/project_structure}}}}"
        )

    prompt_parts.append(f"{{{{user_query}}}}\n{user_query}\n{{{{/user_query}}}}")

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
                    f'{{{{document path="{rel_path}"}}}}\n'
                    f"```{lang}\n{content}\n```\n"
                    f"{{{{/document}}}}"
                )

        if file_contents:
            prompt_parts.append(
                f"{{{{file_context}}}}\n"
                + "\n\n".join(file_contents)
                + f"\n{{{{/file_context}}}}"
            )

    return "\n\n".join(prompt_parts).strip()
