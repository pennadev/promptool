import json
import os
from datetime import datetime
from typing import Dict, Any, List, Set

from constants import (
    SETTINGS_FILE,
    MAX_HISTORY_ENTRIES,
    MAX_SYSTEM_PROMPTS,
    DEFAULT_IGNORE_DIRS,
    DEFAULT_SOURCE_FILE_EXTENSIONS,
    DEFAULT_SYSTEM_PROMPT,
    DEFAULT_TOKEN_WARNING_LIMIT,
)


class StateManager:
    """Manages loading and saving application state to a JSON file."""

    _SET_KEYS = {"ignore_patterns", "source_file_extensions"}

    def __init__(self, settings_path: str = SETTINGS_FILE):
        self.settings_path = settings_path
        self.state = self._load_or_initialize()

    def _load_or_initialize(self) -> Dict[str, Any]:
        """Loads state from file, or returns a default structure if file doesn't exist or is invalid."""
        try:
            if os.path.exists(self.settings_path):
                with open(self.settings_path, "r", encoding="utf-8") as f:
                    state = json.load(f)

                    state.setdefault("prompt_history", [])
                    state.setdefault("ignore_patterns", list(DEFAULT_IGNORE_DIRS))
                    state.setdefault(
                        "source_file_extensions", list(DEFAULT_SOURCE_FILE_EXTENSIONS)
                    )
                    state.setdefault("system_prompts", [])
                    state.setdefault("last_system_prompt", DEFAULT_SYSTEM_PROMPT)
                    state.setdefault("token_warning_limit", DEFAULT_TOKEN_WARNING_LIMIT)
                    # New persisted UI state
                    state.setdefault("tree_column_widths", [])
                    state.setdefault("tree_sort_column", 0)
                    state.setdefault("tree_sort_order", 0)
                    return state
        except (IOError, json.JSONDecodeError) as e:
            print(f"Could not load settings file: {e}. Using default settings.")

        return {
            "last_directory": None,
            "last_prompt": "Analyze the provided code files...",
            "last_system_prompt": DEFAULT_SYSTEM_PROMPT,
            "checked_paths": [],
            "prompt_history": [],
            "system_prompts": [],
            "ignore_patterns": list(DEFAULT_IGNORE_DIRS),
            "source_file_extensions": list(DEFAULT_SOURCE_FILE_EXTENSIONS),
            "token_warning_limit": DEFAULT_TOKEN_WARNING_LIMIT,
            # New persisted UI defaults
            "tree_column_widths": [],
            "tree_sort_column": 0,
            "tree_sort_order": 0,
        }

    def save(self):
        """Saves the current state to the settings file."""
        try:
            with open(self.settings_path, "w", encoding="utf-8") as f:
                json.dump(self.state, f, indent=2)
        except (IOError, TypeError) as e:
            print(f"Error saving state to {self.settings_path}: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        """
        Gets a value from the state.
        Transparently converts lists to sets for specific keys.
        """
        value = self.state.get(key, default)
        if key in self._SET_KEYS and isinstance(value, list):
            return set(value)
        return value

    def set(self, key: str, value: Any):
        """
        Sets a value in the state.
        Transparently converts sets to sorted lists for JSON compatibility.
        """
        if key in self._SET_KEYS and isinstance(value, set):
            self.state[key] = sorted(list(value))
        else:
            self.state[key] = value

    def add_to_history(
        self,
        root_path: str,
        prompt_text: str,
        system_prompt_text: str,
        checked_paths: List[str],
    ) -> bool:
        """Adds a new entry to the prompt history if it's different from the last one."""
        history = self.get("prompt_history", [])

        new_entry = {
            "timestamp": datetime.now().isoformat(),
            "root_path": root_path,
            "prompt_text": prompt_text,
            "system_prompt_text": system_prompt_text,
            "checked_paths": checked_paths,
        }

        if history:
            last = history[-1]
            if (
                last.get("prompt_text") == new_entry["prompt_text"]
                and last.get("system_prompt_text") == new_entry["system_prompt_text"]
                and last.get("root_path") == new_entry["root_path"]
                and set(last.get("checked_paths", []))
                == set(new_entry["checked_paths"])
            ):
                return False

        history.append(new_entry)
        self.set("prompt_history", history[-MAX_HISTORY_ENTRIES:])
        return True

    def delete_from_history(self, index: int) -> bool:
        """Deletes a history entry by its index."""
        history = self.get("prompt_history", [])
        if 0 <= index < len(history):
            history.pop(index)
            self.set("prompt_history", history)
            return True
        return False

    def get_system_prompts(self) -> List[str]:
        """Returns the list of saved system prompts."""
        return self.get("system_prompts", [])

    def add_system_prompt(self, prompt_text: str) -> bool:
        """Adds a new system prompt if it doesn't already exist."""
        prompts = self.get_system_prompts()
        if prompt_text and prompt_text not in prompts:
            prompts.append(prompt_text)

            self.set("system_prompts", sorted(prompts)[-MAX_SYSTEM_PROMPTS:])
            return True
        return False

    def delete_system_prompt(self, prompt_text: str) -> bool:
        """Deletes a system prompt by its text content."""
        prompts = self.get_system_prompts()
        if prompt_text in prompts:
            prompts.remove(prompt_text)
            self.set("system_prompts", prompts)
            return True
        return False
