import os
from datetime import datetime
from typing import List, Tuple, TYPE_CHECKING

from constants import DEFAULT_SYSTEM_PROMPT

if TYPE_CHECKING:
    from ..app_controller import AppController


class HistoryController:
    """Handles logic related to prompt history."""

    def __init__(self, app_controller: "AppController"):
        self.app = app_controller
        self.view = app_controller.view
        self.state_manager = app_controller.state_manager
        self.tree_controller = app_controller.tree_controller

    def on_history_select(self, index: int):
        """Loads a state from the selected history entry."""
        if index <= 0:
            return

        history_data = self.view.get_selected_history_data()
        if not isinstance(history_data, int):
            return

        history = self.state_manager.get("prompt_history", [])
        if not 0 <= history_data < len(history):
            return

        entry = history[history_data]
        self.view.set_instructions(entry.get("prompt_text", ""))
        self.view.set_system_prompt(
            entry.get("system_prompt_text", DEFAULT_SYSTEM_PROMPT)
        )

        new_root_path = entry.get("root_path")
        checked_paths = entry.get("checked_paths", [])
        if new_root_path and os.path.isdir(new_root_path):
            if self.app.root_path != new_root_path:
                self.app.open_directory(
                    new_root_path, restore_checked_paths=checked_paths
                )
            else:
                self.tree_controller.apply_checked_paths(checked_paths)
        elif new_root_path:
            self.view.show_error(
                "History Error", f"Directory not found:\n{new_root_path}"
            )

    def delete_history_entry(self):
        """Deletes the currently selected history entry."""
        index = self.view.get_current_history_index()
        if index <= 0:
            self.view.show_info(
                "Information", "Please select a history entry to delete."
            )
            return

        history_index = self.view.get_history_item_data(index)
        prompt_preview = self.view.get_history_item_text(index).split("] ", 1)[-1]

        if self.view.ask_yes_no(
            "Confirm Deletion",
            f"Are you sure you want to delete this entry?\n\n'{prompt_preview}'",
        ):
            if self.state_manager.delete_from_history(history_index):
                self.state_manager.save()
                self.populate_dropdown()

    def populate_dropdown(self):
        """Prepares history data and tells the view to display it."""
        history = self.state_manager.get("prompt_history", [])
        history_items: List[Tuple[str, int]] = []

        for i, entry in enumerate(reversed(history)):
            try:
                dt = datetime.fromisoformat(entry["timestamp"])
                ts_str = dt.strftime("%Y-%m-%d %H:%M")
            except (ValueError, KeyError):
                ts_str = "Unknown Date"
            prompt_preview = entry.get("prompt_text", "").strip().split("\n")[0]
            display_text = f"[{ts_str}] {prompt_preview[:60]}" + (
                "..." if len(prompt_preview) > 60 else ""
            )
            original_index = len(history) - 1 - i
            history_items.append((display_text, original_index))

        self.view.populate_history(history_items)

    def add_current_state_to_history(self) -> bool:
        """Adds the current UI state to the history log."""
        if not self.app.root_path:
            return False
        updated = self.state_manager.add_to_history(
            root_path=self.app.root_path,
            prompt_text=self.view.get_instructions(),
            system_prompt_text=self.view.get_system_prompt(),
            checked_paths=self.tree_controller.get_checked_paths_for_history(),
        )
        if updated:
            self.state_manager.save()
        return updated
