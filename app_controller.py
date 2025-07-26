import os
from datetime import datetime
from typing import List, Dict, Any, Set, Tuple, Optional

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QGuiApplication

from constants import (
    DEFAULT_IGNORE_DIRS,
    DEFAULT_SOURCE_FILE_EXTENSIONS,
    DEFAULT_SYSTEM_PROMPT,
    DEFAULT_TOKEN_WARNING_LIMIT,
)
from controllers.tree_controller import TreeController
from services.state_manager import StateManager
from services.file_service import FileService
from services import prompt_service
from services.patch_models import FilePatch
from services.patch_parser import parse
from ui.main_window import MainWindow
from ui.apply_patch_dialog import ApplyPatchDialog


class AppController:
    """
    The main controller for the LLM Prompt Builder application.
    It orchestrates the UI, state, services, and sub-controllers.
    """

    def __init__(self):
        self.state_manager = StateManager()
        self.file_service = FileService()
        self.root_path = ""
        self.source_file_extensions: Set[str] = set()

        self.view = MainWindow(self)
        self.tree_controller = TreeController(self.view.tree)

        self._connect_signals()
        self._load_initial_state()

    def _connect_signals(self):
        """Connects signals from UI and controllers to slots."""
        # Tree controller -> App controller
        self.tree_controller.token_count_changed.connect(self.on_token_count_changed)

        # UI -> App controller (for app logic)
        self.view.select_dir_button.clicked.connect(self.prompt_for_directory)
        self.view.refresh_button.clicked.connect(self.refresh_tree)
        self.view.settings_button.clicked.connect(self.open_settings)
        self.view.history_combobox.currentIndexChanged.connect(self.on_history_select)
        self.view.delete_history_button.clicked.connect(self.delete_history_entry)
        self.view.system_prompt_combobox.currentIndexChanged.connect(
            self.on_system_prompt_select
        )
        self.view.save_system_prompt_button.clicked.connect(self.save_system_prompt)
        self.view.delete_system_prompt_button.clicked.connect(self.delete_system_prompt)
        self.view.apply_patch_button.clicked.connect(self.on_apply_patch_clicked)
        self.view.copy_system_prompt_button.clicked.connect(self.copy_system_prompt)
        self.view.copy_tree_button.clicked.connect(self.copy_file_tree)
        self.view.generate_button.clicked.connect(self.generate_and_copy)

        # UI -> Tree controller (for tree logic)
        self.view.filter_input.textChanged.connect(
            self.tree_controller.on_filter_changed
        )
        self.view.check_visible_button.clicked.connect(
            lambda: self.tree_controller.toggle_visible_items(True)
        )
        self.view.uncheck_visible_button.clicked.connect(
            lambda: self.tree_controller.toggle_visible_items(False)
        )

    def run(self):
        """Starts the main application loop by showing the main window."""
        self.view.show()

    def _load_initial_state(self):
        """Loads data from the state manager and populates the UI."""
        self.source_file_extensions = self.state_manager.get(
            "source_file_extensions", DEFAULT_SOURCE_FILE_EXTENSIONS
        )
        last_prompt = self.state_manager.get(
            "last_prompt", "Analyze the provided code files..."
        )
        last_system_prompt = self.state_manager.get(
            "last_system_prompt", DEFAULT_SYSTEM_PROMPT
        )
        self.view.set_instructions(last_prompt)
        self.view.set_system_prompt(last_system_prompt)

        self._populate_history_dropdown()
        self._populate_system_prompts_dropdown()

        last_dir = self.state_manager.get("last_directory")
        if last_dir and os.path.isdir(last_dir):
            checked_paths = self.state_manager.get("checked_paths", [])
            self.open_directory(last_dir, restore_checked_paths=checked_paths)
        else:
            self.view.set_current_directory_display("No directory selected.")

    def on_closing(self):
        """Handles the window close event, saving the current state."""
        self.state_manager.set("last_system_prompt", self.view.get_system_prompt())
        if self.root_path:
            self.state_manager.set("last_directory", self.root_path)
            self.state_manager.set("last_prompt", self.view.get_instructions())
            self.state_manager.set(
                "checked_paths", self.tree_controller.get_checked_paths_for_history()
            )
        self.state_manager.save()

    def prompt_for_directory(self):
        """Opens a dialog to select a directory."""
        initial_dir = (
            self.root_path
            or self.state_manager.get("last_directory")
            or os.path.expanduser("~")
        )
        path = self.view.get_directory_path(initial_dir=initial_dir)
        if path:
            self.open_directory(path)

    def refresh_tree(self):
        """Refreshes the file tree, preserving current selections."""
        if not self.root_path:
            return

        checked_paths = self.tree_controller.get_checked_paths_for_history()
        self.open_directory(self.root_path, restore_checked_paths=checked_paths)

    def open_settings(self):
        """Opens the settings dialog and refreshes if changes were made."""
        ignore_set = self.state_manager.get("ignore_patterns", DEFAULT_IGNORE_DIRS)
        extensions_set = self.state_manager.get(
            "source_file_extensions", DEFAULT_SOURCE_FILE_EXTENSIONS
        )
        token_limit = self.state_manager.get(
            "token_warning_limit", DEFAULT_TOKEN_WARNING_LIMIT
        )

        result = self.view.show_settings_dialog(
            sorted(list(ignore_set)), sorted(list(extensions_set)), token_limit
        )

        if result is not None:
            new_ignores, new_extensions, new_token_limit = result
            self.state_manager.set("ignore_patterns", new_ignores)
            self.state_manager.set("source_file_extensions", new_extensions)
            self.state_manager.set("token_warning_limit", new_token_limit)
            self.source_file_extensions = new_extensions
            self.state_manager.save()
            self.refresh_tree()

    @Slot(int)
    def on_token_count_changed(self, total_tokens: int):
        """Updates the token count label in the status bar."""
        limit = self.state_manager.get(
            "token_warning_limit", DEFAULT_TOKEN_WARNING_LIMIT
        )
        self.view.update_token_label(total_tokens, limit)

    def generate_and_copy(self):
        """Generates the final prompt string and copies it to the clipboard."""
        user_query = self.view.get_instructions().strip()
        checked_files = self.tree_controller.get_checked_files()
        include_tree = self.view.is_include_tree_checked()

        tree_string = prompt_service.generate_tree_structure_string(
            self.root_path, self.tree_controller.get_checked_paths_for_tree()
        )

        if (
            not user_query
            and not checked_files
            and not (include_tree and len(tree_string.splitlines()) > 1)
        ):
            self.view.show_warning(
                "Missing Input",
                "Please provide an instruction and select at least one file, or include the file tree.",
            )
            return

        if self._add_current_state_to_history():
            self._populate_history_dropdown()

        final_prompt = prompt_service.generate_prompt_string(
            user_query=user_query,
            tree_string=tree_string,
            checked_files=checked_files,
            get_file_content_func=self.file_service.get_file_content,
            include_tree=include_tree,
        )

        QGuiApplication.clipboard().setText(final_prompt)
        self.view.show_info(
            "Success", f"Prompt for {len(checked_files)} files copied to clipboard!"
        )

    def copy_system_prompt(self):
        """Copies the system prompt text to the clipboard."""
        system_prompt = self.view.get_system_prompt().strip()
        if not system_prompt:
            self.view.show_warning("No Content", "System prompt is empty.")
            return
        QGuiApplication.clipboard().setText(system_prompt)
        self.view.show_info("Success", "System prompt copied to clipboard!")

    def copy_file_tree(self):
        """Generates and copies only the file tree structure."""
        tree_string = prompt_service.generate_tree_structure_string(
            self.root_path, self.tree_controller.get_checked_paths_for_tree()
        )
        if not tree_string.strip() or len(tree_string.splitlines()) <= 1:
            self.view.show_warning(
                "No Selection", "Please select files/folders to include in the tree."
            )
            return
        QGuiApplication.clipboard().setText(tree_string)
        self.view.show_info("Success", "File tree structure copied to clipboard!")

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
            if self.root_path != new_root_path:
                self.open_directory(new_root_path, restore_checked_paths=checked_paths)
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
                self._populate_history_dropdown()

    def on_system_prompt_select(self, index: int):
        """Loads a saved system prompt into the text edit."""
        if index <= 0:
            return
        selected_prompt = self.view.get_selected_system_prompt_text()
        if selected_prompt:
            self.view.set_system_prompt(selected_prompt)

    def save_system_prompt(self):
        """Saves the current system prompt text to the list."""
        prompt_text = self.view.get_system_prompt().strip()
        if not prompt_text:
            self.view.show_warning("Cannot Save", "System prompt cannot be empty.")
            return

        if self.state_manager.add_system_prompt(prompt_text):
            self.state_manager.save()
            self._populate_system_prompts_dropdown()
            self.view.show_info("Success", "System prompt saved.")
        else:
            self.view.show_info("Information", "This system prompt is already saved.")

    def delete_system_prompt(self):
        """Deletes the selected system prompt from the list."""
        selected_prompt = self.view.get_selected_system_prompt_text()
        if not selected_prompt:
            self.view.show_info(
                "Information",
                "Please select a system prompt from the dropdown to delete.",
            )
            return

        if self.view.ask_yes_no(
            "Confirm Deletion",
            f"Are you sure you want to delete this system prompt?\n\n'{selected_prompt[:80]}...'",
        ):
            if self.state_manager.delete_system_prompt(selected_prompt):
                self.state_manager.save()

                if self.view.get_system_prompt().strip() == selected_prompt:
                    self.view.set_system_prompt("")
                self._populate_system_prompts_dropdown()
                self.view.show_info("Success", "System prompt deleted.")

    def on_apply_patch_clicked(self):
        """
        Reads a patch from the clipboard, parses it, and shows the review dialog.
        """
        if not self.root_path:
            self.view.show_warning("No Project", "Please open a project folder first.")
            return

        patch_text = QGuiApplication.clipboard().text()
        if not patch_text or not patch_text.strip():
            self.view.show_warning(
                "Clipboard Empty", "No patch text found in the clipboard."
            )
            return

        try:
            patches = parse(patch_text, self.root_path)
            if not patches:
                self.view.show_info(
                    "No Changes Found",
                    "The patch from the clipboard was parsed, but it resulted in no file changes.",
                )
                return

            approved_patches = ApplyPatchDialog.run(patches, self.view)
            if approved_patches:
                self._execute_patch(approved_patches)

        except ValueError as e:
            self.view.show_error(
                "Patch Parse Error", f"Could not parse patch from clipboard:\n\n{e}"
            )

    def open_directory(
        self, path: str, restore_checked_paths: Optional[List[str]] = None
    ):
        """
        Scans a directory and populates the file tree.
        """
        self.root_path = os.path.abspath(path)
        self.view.set_window_title(
            f"LLM Prompt Builder - {os.path.basename(self.root_path)}"
        )
        self.view.set_current_directory_display(self._get_display_path(self.root_path))

        ignore_patterns = self.state_manager.get("ignore_patterns", DEFAULT_IGNORE_DIRS)
        file_metadata = self.file_service.scan_directory(
            self.root_path, ignore_patterns, self.source_file_extensions
        )

        checked_paths_to_load = (
            restore_checked_paths if restore_checked_paths is not None else []
        )

        if restore_checked_paths is None:
            self.state_manager.set("checked_paths", [])

        self.tree_controller.populate_from_metadata(
            file_metadata, checked_paths_to_load, self.view.get_filter_text()
        )

    def _execute_patch(self, patches: List[FilePatch]):
        """Orchestrates applying a patch by calling the file service and handling UI feedback."""
        try:
            self.file_service.apply_patches(self.root_path, patches)
            self.view.show_info(
                "Success", f"Successfully applied changes to {len(patches)} file(s)."
            )
            self.refresh_tree()

        except (IOError, OSError) as e:
            self.view.show_error(
                "File Error", f"An error occurred while applying the patch:\n{e}"
            )

    def _get_display_path(self, path: str) -> str:
        """Formats a path for display in the UI."""
        if not path:
            return "No directory selected."
        home = os.path.expanduser("~")
        abs_path = os.path.abspath(path)
        if abs_path.startswith(home) and os.name != "nt":
            return os.path.join("~", os.path.relpath(abs_path, home))
        return abs_path

    def _populate_history_dropdown(self):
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

    def _populate_system_prompts_dropdown(self):
        """Gets system prompts from state and tells view to display them."""
        prompts = self.state_manager.get_system_prompts()
        self.view.populate_system_prompts(prompts)

    def _add_current_state_to_history(self) -> bool:
        """Adds the current UI state to the history log."""
        if not self.root_path:
            return False
        updated = self.state_manager.add_to_history(
            root_path=self.root_path,
            prompt_text=self.view.get_instructions(),
            system_prompt_text=self.view.get_system_prompt(),
            checked_paths=self.tree_controller.get_checked_paths_for_history(),
        )
        if updated:
            self.state_manager.save()
        return updated
