import os
from datetime import datetime
from typing import List, Dict, Any, Set, Tuple

from PySide6.QtCore import Qt, QSortFilterProxyModel
from PySide6.QtGui import QStandardItemModel, QStandardItem
import pyperclip

from constants import (
    DEFAULT_IGNORE_DIRS,
    DEFAULT_SOURCE_FILE_EXTENSIONS,
    DEFAULT_SYSTEM_PROMPT,
)
from services.state_manager import StateManager
from services.file_service import FileService, FileItem
from services import prompt_service
from services.patch_models import FilePatch, FileAction
from ui.main_window import MainWindow
from ui.apply_patch_dialog import ApplyPatchDialog


class AppController:
    """
    The main controller for the LLM Prompt Builder application.
    It connects the UI (View) with the business logic (Services).
    """

    def __init__(self):
        self.state_manager = StateManager()
        self.file_service = FileService()

        # Application state
        self.root_path = ""
        self.file_metadata: Dict[str, FileItem] = {}
        self.source_file_extensions: Set[str] = set()
        self.item_map: Dict[str, QStandardItem] = {}  # Map path to model item

        # Qt Model/View setup
        self.tree_model = QStandardItemModel()
        self.tree_model.setHorizontalHeaderLabels(["File / Folder", "Tokens"])

        self.tree_model.itemChanged.connect(self.on_item_changed)

        self.filter_proxy_model = QSortFilterProxyModel()
        self.filter_proxy_model.setSourceModel(self.tree_model)
        self.filter_proxy_model.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self.filter_proxy_model.setFilterKeyColumn(0)
        self.filter_proxy_model.setRecursiveFilteringEnabled(True)

        self._is_updating_model = False  # Flag to prevent recursive signals

        self.view = MainWindow(self, self.filter_proxy_model)
        self._load_initial_state()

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
            self.open_directory(last_dir, from_startup=True)
        else:
            self.view.set_current_directory_display("No directory selected.")

    # --- UI Event Handlers ---

    def on_closing(self):
        """Handles the window close event, saving the current state."""
        self.state_manager.set("last_system_prompt", self.view.get_system_prompt())
        if self.root_path:
            self.state_manager.set("last_directory", self.root_path)
            self.state_manager.set("last_prompt", self.view.get_instructions())
            self.state_manager.set(
                "checked_paths", self._get_checked_paths_for_history()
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
        # Save current selections before refreshing
        checked_paths = self._get_checked_paths_for_history()
        self.state_manager.set("checked_paths", checked_paths)
        self.open_directory(self.root_path)

    def open_settings(self):
        """Opens the settings dialog and refreshes if changes were made."""
        ignore_set = self.state_manager.get("ignore_patterns", DEFAULT_IGNORE_DIRS)
        extensions_set = self.state_manager.get(
            "source_file_extensions", DEFAULT_SOURCE_FILE_EXTENSIONS
        )

        result = self.view.show_settings_dialog(
            sorted(list(ignore_set)), sorted(list(extensions_set))
        )

        if result is not None:
            new_ignores, new_extensions = result
            self.state_manager.set("ignore_patterns", new_ignores)
            self.state_manager.set("source_file_extensions", new_extensions)
            self.source_file_extensions = new_extensions
            self.state_manager.save()
            self.refresh_tree()

    def on_item_changed(self, item: QStandardItem):
        """Handles checkbox clicks, propagating state to children and parents."""
        if self._is_updating_model:
            return

        self._is_updating_model = True
        try:
            state = item.checkState()
            # Propagate change to all children
            self._set_check_state_recursive(item, state)
            # Update parent states up the hierarchy
            self._update_parent_check_state(item)
        finally:
            self._is_updating_model = False

        self.update_total_token_count()

    def on_filter_changed(self, text: str):
        """Filters the tree view based on the user's query."""
        self.filter_proxy_model.setFilterFixedString(text)

    def toggle_visible_items(self, should_check: bool):
        """Checks or unchecks all currently visible items in the tree."""
        if not self.root_path:
            return

        state = Qt.Checked if should_check else Qt.Unchecked
        proxy_model = self.filter_proxy_model
        source_model = self.tree_model

        self._is_updating_model = True
        try:
            # Iterate through visible items and apply the state change
            for row in range(proxy_model.rowCount()):
                proxy_index = proxy_model.index(row, 0)
                source_index = proxy_model.mapToSource(proxy_index)
                item = source_model.itemFromIndex(source_index)
                if item and item.isCheckable():
                    item.setCheckState(state)
                    self._set_check_state_recursive(item, state)

            # After batch update, resync all parent states
            for row in range(proxy_model.rowCount()):
                proxy_index = proxy_model.index(row, 0)
                source_index = proxy_model.mapToSource(proxy_index)
                item = source_model.itemFromIndex(source_index)
                if item:
                    self._update_parent_check_state(item)

        finally:
            self._is_updating_model = False

        self.update_total_token_count()

    def generate_and_copy(self):
        """Generates the final prompt string and copies it to the clipboard."""
        user_query = self.view.get_instructions().strip()
        checked_files = self._get_checked_files()
        include_tree = self.view.is_include_tree_checked()

        tree_string = prompt_service.generate_tree_structure_string(
            self.root_path, self._get_checked_paths_for_tree()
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

        pyperclip.copy(final_prompt)
        self.view.show_info(
            "Success", f"Prompt for {len(checked_files)} files copied to clipboard!"
        )

    def copy_system_prompt(self):
        """Copies the system prompt text to the clipboard."""
        system_prompt = self.view.get_system_prompt().strip()
        if not system_prompt:
            self.view.show_warning("No Content", "System prompt is empty.")
            return
        pyperclip.copy(system_prompt)
        self.view.show_info("Success", "System prompt copied to clipboard!")

    def copy_file_tree(self):
        """Generates and copies only the file tree structure."""
        tree_string = prompt_service.generate_tree_structure_string(
            self.root_path, self._get_checked_paths_for_tree()
        )
        if not tree_string.strip() or len(tree_string.splitlines()) <= 1:
            self.view.show_warning(
                "No Selection", "Please select files/folders to include in the tree."
            )
            return
        pyperclip.copy(tree_string)
        self.view.show_info("Success", "File tree structure copied to clipboard!")

    def on_history_select(self, index: int):
        """Loads a state from the selected history entry."""
        if index <= 0:  # Also catches the placeholder at index 0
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
        if new_root_path and os.path.isdir(new_root_path):
            # If directory is different, open it, which will then apply checks
            if self.root_path != new_root_path:
                self.state_manager.set("checked_paths", entry.get("checked_paths", []))
                self.open_directory(new_root_path)
            # If same directory, just apply the checks
            else:
                self._apply_checked_paths_to_model(entry.get("checked_paths", []))
                self.update_total_token_count()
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
        if index <= 0:  # Ignore placeholder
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
                # If the deleted prompt is the one in the text box, clear the box
                if self.view.get_system_prompt().strip() == selected_prompt:
                    self.view.set_system_prompt("")
                self._populate_system_prompts_dropdown()
                self.view.show_info("Success", "System prompt deleted.")

    def on_apply_patch_clicked(self):
        """Shows the Apply Patch dialog and orchestrates the patching process."""
        patches = ApplyPatchDialog.run(self.root_path, self.view)
        if patches:
            self._execute_patch(patches)

    # --- Core Logic ---

    def open_directory(self, path: str, from_startup: bool = False):
        """Scans a directory, builds the file model, and populates the UI."""
        self.root_path = os.path.abspath(path)
        self.view.set_window_title(
            f"LLM Prompt Builder - {os.path.basename(self.root_path)}"
        )
        self.view.set_current_directory_display(self._get_display_path(self.root_path))

        ignore_patterns = self.state_manager.get("ignore_patterns", DEFAULT_IGNORE_DIRS)
        self.file_metadata = self.file_service.scan_directory(
            self.root_path, ignore_patterns, self.source_file_extensions
        )

        # On first load, get checked paths from state. Otherwise, it's a new dir.
        checked_paths_to_load = (
            self.state_manager.get("checked_paths", []) if from_startup else []
        )
        if not from_startup:
            self.state_manager.set("checked_paths", [])  # Clear for new dir

        self._populate_tree_model()
        self._apply_checked_paths_to_model(checked_paths_to_load)
        self.update_total_token_count()
        self.on_filter_changed(self.view.get_filter_text())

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

    def _populate_tree_model(self):
        """Populates the QStandardItemModel from the file_metadata structure."""
        self._is_updating_model = True
        self.tree_model.removeRows(0, self.tree_model.rowCount())
        self.item_map.clear()
        parent_map = {"": self.tree_model.invisibleRootItem()}

        sorted_paths = sorted(
            self.file_metadata.keys(), key=lambda p: p.replace(os.sep, "/")
        )

        for rel_path in sorted_paths:
            meta = self.file_metadata[rel_path]
            parent_rel_path = os.path.dirname(rel_path)
            parent_item = (
                parent_map.get(parent_rel_path)
                if parent_rel_path != rel_path
                else parent_map[""]
            )

            name_item = QStandardItem(meta.name)
            name_item.setEditable(False)
            name_item.setCheckable(True)
            name_item.setData(rel_path, Qt.UserRole)

            token_str = f"{meta.token_count:,}" if meta.token_count > 0 else ""
            token_item = QStandardItem(token_str)
            token_item.setEditable(False)
            token_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            parent_item.appendRow([name_item, token_item])
            self.item_map[rel_path] = name_item
            if meta.is_dir:
                parent_map[rel_path] = name_item

        self._is_updating_model = False
        self.view.tree.expandToDepth(0)

    def _apply_checked_paths_to_model(self, paths: List[str]):
        """Sets checkbox states on the model from a list of paths."""
        self._is_updating_model = True
        try:
            # First, uncheck everything
            root = self.tree_model.invisibleRootItem()
            for i in range(root.rowCount()):
                child = root.child(i, 0)
                child.setCheckState(Qt.Unchecked)
                self._set_check_state_recursive(child, Qt.Unchecked)

            # Now, check the specified items
            items_to_update = [self.item_map[p] for p in paths if p in self.item_map]
            for item in items_to_update:
                item.setCheckState(Qt.Checked)

            # Finally, update all parent states
            for item in items_to_update:
                self._update_parent_check_state(item)
        finally:
            self._is_updating_model = False

    def _set_check_state_recursive(
        self, parent_item: QStandardItem, state: Qt.CheckState
    ):
        """Recursively sets the check state for all children of an item."""
        for row in range(parent_item.rowCount()):
            child_item = parent_item.child(row, 0)
            child_item.setCheckState(state)
            if child_item.hasChildren():
                self._set_check_state_recursive(child_item, state)

    def _update_parent_check_state(self, item: QStandardItem):
        """Recursively updates the check state of parent items based on children states."""
        parent = item.parent()
        if not parent:
            return

        checked_count = 0
        partially_checked_count = 0
        child_count = parent.rowCount()

        for row in range(child_count):
            child = parent.child(row, 0)
            state = child.checkState()
            if state == Qt.Checked:
                checked_count += 1
            elif state == Qt.PartiallyChecked:
                partially_checked_count += 1

        if checked_count == 0 and partially_checked_count == 0:
            parent.setCheckState(Qt.Unchecked)
        elif checked_count == child_count:
            parent.setCheckState(Qt.Checked)
        else:
            parent.setCheckState(Qt.PartiallyChecked)

        self._update_parent_check_state(parent)

    def update_total_token_count(self):
        """Calculates and updates the total token count of checked files."""
        total = sum(
            meta.token_count for path, meta in self._get_checked_files().items()
        )
        self.view.update_token_label(total)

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

    def _get_checked_paths_for_tree(self) -> List[str]:
        """Gets all paths that should be rendered in the tree structure (checked or partial)."""
        paths = []
        for rel_path, item in self.item_map.items():
            if item.checkState() in (Qt.Checked, Qt.PartiallyChecked):
                paths.append(rel_path)
        return sorted(paths)

    def _get_checked_paths_for_history(self) -> List[str]:
        """Gets all explicitly checked items to save in history."""
        paths = []
        for rel_path, item in self.item_map.items():
            if item.checkState() == Qt.Checked:
                paths.append(rel_path)
        return sorted(paths)

    def _get_checked_files(self) -> Dict[str, FileItem]:
        """Returns a dictionary of all checked files and their metadata."""
        checked_files = {}
        for rel_path, item in self.item_map.items():
            meta = self.file_metadata.get(rel_path)
            if meta and not meta.is_dir and item.checkState() == Qt.Checked:
                checked_files[rel_path] = meta
        return checked_files

    def _add_current_state_to_history(self) -> bool:
        """Adds the current UI state to the history log."""
        if not self.root_path:
            return False
        updated = self.state_manager.add_to_history(
            root_path=self.root_path,
            prompt_text=self.view.get_instructions(),
            system_prompt_text=self.view.get_system_prompt(),
            checked_paths=self._get_checked_paths_for_history(),
        )
        if updated:
            self.state_manager.save()
        return updated
