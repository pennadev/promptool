import os
import pyperclip
from datetime import datetime

from PySide6.QtCore import Qt, QSortFilterProxyModel
from PySide6.QtGui import QStandardItemModel, QStandardItem

from constants import (
    DEFAULT_IGNORE_DIRS,
    PROMPT_PROJECT_STRUCTURE_TAG,
    PROMPT_USER_QUERY_TAG,
    PROMPT_FILE_CONTEXT_TAG,
    PROMPT_DOCUMENT_TAG,
)
from services.state_manager import StateManager
from services.file_service import FileService
from ui.main_window import MainWindow
from ui.settings_dialog import SettingsDialog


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
        self.file_metadata = {}  # {relative_path: {path, is_dir, token_count, ...}}

        # Qt Model/View setup
        self.tree_model = QStandardItemModel()
        self.tree_model.setHorizontalHeaderLabels(["File / Folder", "Tokens"])
        self.tree_model.itemChanged.connect(self.on_item_changed)

        self.filter_proxy_model = QSortFilterProxyModel()
        self.filter_proxy_model.setSourceModel(self.tree_model)
        self.filter_proxy_model.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self.filter_proxy_model.setFilterKeyColumn(
            0
        )  # Filter by file/folder name column
        self.filter_proxy_model.setRecursiveFilteringEnabled(True)

        self._is_updating_checks = False  # Flag to prevent recursive signals

        self.view = MainWindow(self, self.filter_proxy_model)
        self._load_initial_state()

    def run(self):
        """Starts the main application loop by showing the main window."""
        self.view.show()

    def _load_initial_state(self):
        """Loads data from the state manager and populates the UI."""
        last_prompt = self.state_manager.get(
            "last_prompt", "Analyze the provided code files..."
        )
        self.view.set_instructions(last_prompt)
        self._populate_history_dropdown()
        last_dir = self.state_manager.get("last_directory")
        if last_dir and os.path.isdir(last_dir):
            self.open_directory(last_dir)

    # --- UI Event Handlers (Connected via Signals/Slots) ---

    def on_closing(self):
        """Handles the window close event."""
        if self.root_path:
            self.state_manager.set("last_directory", self.root_path)
            self.state_manager.set("last_prompt", self.view.get_instructions())
            self.state_manager.set("checked_paths", self._get_checked_relative_paths())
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
            self.state_manager.set("checked_paths", [])
            self.open_directory(path)

    def refresh_tree(self):
        """Refreshes the file tree, preserving the current selections."""
        if not self.root_path:
            return
        self.state_manager.set("checked_paths", self._get_checked_relative_paths())
        self.open_directory(self.root_path)

    def open_settings(self):
        """Opens the settings dialog to edit ignored patterns."""
        ignore_list = self.state_manager.get(
            "ignore_patterns", list(DEFAULT_IGNORE_DIRS)
        )
        result = SettingsDialog.run(self.view, ignore_list)
        if result is not None:
            self.state_manager.set("ignore_patterns", result)
            self.state_manager.save()
            self.refresh_tree()

    def on_item_changed(self, item: QStandardItem):
        """Handles clicks on the treeview checkboxes."""
        if self._is_updating_checks or not item.isCheckable():
            return

        self._is_updating_checks = True
        try:
            state = item.checkState()
            self._set_check_state_recursive(item, state)
            # Update parent states
            parent = item.parent()
            while parent:
                self._update_parent_check_state(parent)
                parent = parent.parent()
        finally:
            self._is_updating_checks = False

        self.update_total_token_count()
        # Persist changes immediately
        self.state_manager.set("checked_paths", self._get_checked_relative_paths())

    def on_filter_changed(self, text: str):
        """Filters the tree view based on the user's query."""
        self.filter_proxy_model.setFilterFixedString(text)

    def toggle_visible_items(self, should_check: bool):
        """Checks or unchecks all currently visible items in the tree."""
        if not self.root_path:
            return

        state = Qt.Checked if should_check else Qt.Unchecked
        self._is_updating_checks = True
        proxy_model = self.filter_proxy_model
        source_model = self.tree_model

        # Iterate through visible items
        for row in range(proxy_model.rowCount()):
            proxy_index = proxy_model.index(row, 0)
            source_index = proxy_model.mapToSource(proxy_index)
            item = source_model.itemFromIndex(source_index)
            if item:
                self._set_check_state_recursive(item, state)

        # Update all parent states after the mass change
        for row in range(source_model.rowCount()):
            self._update_parent_check_state(source_model.item(row))

        self._is_updating_checks = False
        self.update_total_token_count()
        self.state_manager.set("checked_paths", self._get_checked_relative_paths())

    def generate_and_copy(self):
        user_query = self.view.get_instructions().strip()
        tree_string = self._generate_tree_string()
        checked_files = self._get_checked_files()

        if (
            not user_query
            and not checked_files
            and not (
                self.view.include_tree_var.isChecked()
                and len(tree_string.splitlines()) > 1
            )
        ):
            self.view.show_warning(
                "Missing Input",
                "Please provide an instruction and select at least one file, or include the file tree.",
            )
            return

        if self._add_current_state_to_history():
            self._populate_history_dropdown()

        prompt_parts = []
        if self.view.include_tree_var.isChecked() and len(tree_string.splitlines()) > 1:
            prompt_parts.append(
                f"<{PROMPT_PROJECT_STRUCTURE_TAG}>\n{tree_string}\n</{PROMPT_PROJECT_STRUCTURE_TAG}>\n\n"
            )

        prompt_parts.append(
            f"<{PROMPT_USER_QUERY_TAG}>\n{user_query}\n</{PROMPT_USER_QUERY_TAG}>\n\n"
        )

        if checked_files:
            prompt_parts.append(f"<{PROMPT_FILE_CONTEXT_TAG}>\n")
            for rel_path, meta in sorted(checked_files.items()):
                content, error = self.file_service.get_file_content(meta["path"])
                if error:
                    prompt_parts.append(
                        f'<error path="{rel_path}">\nCould not read file: {error}\n</error>\n\n'
                    )
                else:
                    prompt_parts.append(
                        f'<{PROMPT_DOCUMENT_TAG} path="{rel_path}">\n{content}\n</{PROMPT_DOCUMENT_TAG}>\n\n'
                    )
            prompt_parts.append(f"</{PROMPT_FILE_CONTEXT_TAG}>")

        final_prompt = "".join(prompt_parts).strip()
        pyperclip.copy(final_prompt)
        self.view.show_info(
            "Success", f"Prompt for {len(checked_files)} files copied to clipboard!"
        )

    def copy_file_tree(self):
        tree_string = self._generate_tree_string()
        if not tree_string.strip() or len(tree_string.splitlines()) <= 1:
            self.view.show_warning(
                "No Selection", "Please select files/folders to include in the tree."
            )
            return
        pyperclip.copy(tree_string)
        self.view.show_info("Success", "File tree structure copied to clipboard!")

    def on_history_select(self, index: int):
        if index < 0:
            return

        history = self.state_manager.get("prompt_history", [])
        if not 0 <= index < len(history):
            return

        entry = history[index]
        self.state_manager.set("checked_paths", entry.get("checked_paths", []))
        self.view.set_instructions(entry.get("prompt_text", ""))

        new_root_path = entry.get("root_path")
        if new_root_path and os.path.isdir(new_root_path):
            if self.root_path != new_root_path:
                self.open_directory(new_root_path)
            else:  # Just re-apply checks to current tree
                self._apply_checks_from_state()
                self.update_total_token_count()
        elif new_root_path:
            self.view.show_error(
                "History Error", f"Directory not found:\n{new_root_path}"
            )

    def delete_history_entry(self):
        index = self.view.history_combobox.currentIndex()
        if index < 0:
            self.view.show_info(
                "Information", "Please select a history entry to delete."
            )
            return

        history_index = self.view.history_combobox.itemData(index)
        prompt_preview = self.view.history_combobox.itemText(index).split("] ", 1)[-1]

        if self.view.ask_yes_no(
            "Confirm Deletion",
            f"Are you sure you want to delete this entry?\n\n'{prompt_preview}'",
        ):
            if self.state_manager.delete_from_history(history_index):
                self.state_manager.save()
                self._populate_history_dropdown()

    def open_directory(self, path: str):
        """Scans a directory, builds the file model, and populates the UI tree model."""
        self.root_path = path
        self.view.set_window_title(f"LLM Prompt Builder - {os.path.basename(path)}")
        self.file_metadata.clear()

        ignore_patterns = set(
            self.state_manager.get("ignore_patterns", list(DEFAULT_IGNORE_DIRS))
        )
        scanned_items = self.file_service.scan_directory(
            self.root_path, ignore_patterns
        )

        # Pass 1: build metadata dictionary and calculate individual file tokens
        for item in scanned_items:
            rel_path = item["relative_path"]
            self.file_metadata[rel_path] = item
            item["token_count"] = (
                0 if item["is_dir"] else self.file_service.estimate_tokens(item["path"])
            )

        # Pass 2: Aggregate token counts up to parent directories
        for rel_path, meta in self.file_metadata.items():
            if not meta["is_dir"]:
                parent_rel_path = os.path.dirname(rel_path)
                while parent_rel_path and parent_rel_path != ".":
                    if parent_rel_path in self.file_metadata:
                        self.file_metadata[parent_rel_path]["token_count"] += meta[
                            "token_count"
                        ]
                    parent_rel_path = os.path.dirname(parent_rel_path)

        self._populate_tree_model()
        self.update_total_token_count()

        # Re-apply the current filter text after reloading the tree data.
        self.on_filter_changed(self.view.get_filter_text())

    def _populate_tree_model(self):
        """Populates the QStandardItemModel from the file_metadata structure."""
        self._is_updating_checks = True  # Prevent signals during population
        self.tree_model.removeRows(0, self.tree_model.rowCount())

        parent_map = {"": self.tree_model.invisibleRootItem()}
        sorted_paths = sorted(
            self.file_metadata.keys(), key=lambda p: p.replace(os.sep, "/")
        )

        for rel_path in sorted_paths:
            meta = self.file_metadata[rel_path]
            parent_rel_path = os.path.dirname(rel_path)
            if parent_rel_path == rel_path:
                parent_rel_path = ""

            parent_item = parent_map.get(parent_rel_path, None)
            if not parent_item:
                continue  # Should not happen with sorted paths

            # Create items for columns
            name_item = QStandardItem(meta["name"])
            name_item.setEditable(False)
            name_item.setCheckable(True)
            name_item.setData(rel_path, Qt.UserRole)

            tokens = meta["token_count"]
            token_str = f"{tokens:,}" if tokens > 0 else ""
            token_item = QStandardItem(token_str)
            token_item.setEditable(False)
            token_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            parent_item.appendRow([name_item, token_item])
            parent_map[rel_path] = name_item

        self._apply_checks_from_state()
        self._is_updating_checks = False
        self.view.tree.expandToDepth(0)

    def update_total_token_count(self):
        """Calculates and updates the total token count of checked files."""
        total = 0
        for rel_path, meta in self._get_checked_files().items():
            total += meta.get("token_count", 0)
        self.view.update_token_label(total)

    def _apply_checks_from_state(self):
        """Sets the checkbox states on the tree model based on persisted state."""
        checked_paths_set = set(self.state_manager.get("checked_paths", []))
        iterator = self.tree_model.findItems("*", Qt.MatchWildcard | Qt.MatchRecursive)
        for item in iterator:
            rel_path = item.data(Qt.UserRole)
            if rel_path in checked_paths_set:
                item.setCheckState(Qt.Checked)

        # Update parent states after setting children
        for row in range(self.tree_model.rowCount()):
            self._update_parent_check_state(self.tree_model.item(row))

    def _populate_history_dropdown(self):
        self.view.history_combobox.clear()
        history = self.state_manager.get("prompt_history", [])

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
            self.view.history_combobox.addItem(display_text, original_index)

        if self.view.history_combobox.count() > 0:
            self.view.history_combobox.setCurrentIndex(0)

    def _get_checked_relative_paths(self) -> list:
        """Returns a list of all checked relative paths from the model."""
        checked = []
        iterator = self.tree_model.findItems("*", Qt.MatchWildcard | Qt.MatchRecursive)
        for item in iterator:
            if item.checkState() == Qt.Checked:
                checked.append(item.data(Qt.UserRole))
        return sorted(list(set(checked)))

    def _get_checked_files(self) -> dict:
        """Returns a dictionary of all checked files and their metadata."""
        files = {}
        for rel_path in self._get_checked_relative_paths():
            meta = self.file_metadata.get(rel_path)
            if meta and not meta["is_dir"]:
                files[rel_path] = meta
        return files

    def _set_check_state_recursive(self, item: QStandardItem, state: Qt.CheckState):
        """Recursively sets the check state for an item and all its children."""
        item.setCheckState(state)
        for row in range(item.rowCount()):
            child_item = item.child(row, 0)
            self._set_check_state_recursive(child_item, state)

    def _update_parent_check_state(self, parent_item: QStandardItem):
        """Sets the parent's check state based on its children's states."""
        if not parent_item:
            return

        child_count = parent_item.rowCount()
        if child_count == 0:
            return

        checked_count = 0
        for row in range(child_count):
            state = parent_item.child(row, 0).checkState()
            if state == Qt.Checked:
                checked_count += 1
            elif state == Qt.PartiallyChecked:
                parent_item.setCheckState(Qt.PartiallyChecked)
                return

        if checked_count == 0:
            parent_item.setCheckState(Qt.Unchecked)
        elif checked_count == child_count:
            parent_item.setCheckState(Qt.Checked)
        else:
            parent_item.setCheckState(Qt.PartiallyChecked)

    def _add_current_state_to_history(self) -> bool:
        """Adds the current UI state to the history log."""
        if not self.root_path:
            return False
        updated = self.state_manager.add_to_history(
            root_path=self.root_path,
            prompt_text=self.view.get_instructions(),
            checked_paths=self._get_checked_relative_paths(),
        )
        if updated:
            self.state_manager.save()
        return updated

    def _generate_tree_string(self) -> str:
        # This method's logic is UI-independent and remains unchanged.
        if not self.root_path:
            return ""
        checked_paths = self._get_checked_relative_paths()
        if not checked_paths:
            return ""
        lines = [f"{os.path.basename(self.root_path)}/"]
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
