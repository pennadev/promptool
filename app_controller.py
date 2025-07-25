import os
import pyperclip
from datetime import datetime

from constants import (
    CHECKED_CHAR,
    UNCHECKED_CHAR,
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
        self.tree_item_map = {}  # {tree_id: relative_path}

        # Initialize and configure the view
        self.view = MainWindow(self)
        self._load_initial_state()

    def run(self):
        """Starts the main application loop."""
        self.view.run()

    def _load_initial_state(self):
        """Loads data from the state manager and populates the UI."""
        # Load settings
        last_prompt = self.state_manager.get(
            "last_prompt", "Analyze the provided code files..."
        )
        self.view.set_instructions(last_prompt)
        self._populate_history_dropdown()

        # Open last directory
        last_dir = self.state_manager.get("last_directory")
        if last_dir and os.path.isdir(last_dir):
            self.open_directory(last_dir)

    # --- UI Event Handlers ---

    def on_closing(self):
        """Handles the window close event."""
        if self.root_path:
            self.state_manager.set("last_directory", self.root_path)
            self.state_manager.set("last_prompt", self.view.get_instructions())
            self.state_manager.set("checked_paths", self._get_checked_relative_paths())
        self.state_manager.save()
        self.view.destroy()

    def prompt_for_directory(self):
        """Opens a dialog to select a directory."""
        initial_dir = (
            self.root_path
            or self.state_manager.get("last_directory")
            or os.path.expanduser("~")
        )
        path = self.view.get_directory_path(initial_dir=initial_dir)
        if path:
            # Clear previous selections when opening a new directory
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
        dialog = SettingsDialog(self.view, "Settings", ignore_list)
        if dialog.result is not None:
            self.state_manager.set("ignore_patterns", list(dialog.result))
            self.state_manager.save()
            self.refresh_tree()

    def on_tree_click(self, event):
        """Handles clicks on the treeview to toggle checkbox."""
        region = self.view.tree.identify_region(event.x, event.y)
        column = self.view.tree.identify_column(event.x)
        if region == "cell" and column == "#1":  # Checkbox column
            item_id = self.view.tree.identify_row(event.y)
            if item_id:
                self._toggle_check_recursive(item_id)
                self.update_total_token_count()

    def on_filter_changed(self, *args):
        """
        Filters the tree view based on the user's query.
        This triggers a redraw of the tree with only matching items and their parents.
        """
        query = self.view.filter_var.get().lower()
        self._redisplay_tree(filter_text=query)

    def toggle_visible_items(self, should_check: bool):
        """Checks or unchecks all currently visible items in the tree."""
        if not self.root_path:
            return

        state = CHECKED_CHAR if should_check else UNCHECKED_CHAR

        # Iterate over all items in the visible tree
        for item_id in self.tree_item_map:
            if self.view.tree.exists(item_id):
                self._set_item_check_state(item_id, state)

        self.update_total_token_count()

    def generate_and_copy(self):
        user_query = self.view.get_instructions().strip()
        tree_string = self._generate_tree_string()
        checked_files = self._get_checked_files()

        if not user_query or (
            not checked_files
            and not (
                self.view.include_tree_var.get() and len(tree_string.splitlines()) > 1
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
        if self.view.include_tree_var.get() and len(tree_string.splitlines()) > 1:
            prompt_parts.append(
                f"""<{PROMPT_PROJECT_STRUCTURE_TAG}>
{tree_string}
</{PROMPT_PROJECT_STRUCTURE_TAG}>

"""
            )

        prompt_parts.append(
            f"""<{PROMPT_USER_QUERY_TAG}>
{user_query}
</{PROMPT_USER_QUERY_TAG}>

"""
        )

        if checked_files:
            prompt_parts.append(f"<{PROMPT_FILE_CONTEXT_TAG}>\n")
            for rel_path, meta in sorted(checked_files.items()):
                content, error = self.file_service.get_file_content(meta["path"])
                if error:
                    prompt_parts.append(
                        f"""<error path="{rel_path}">
Could not read file: {error}
</error>

"""
                    )
                else:
                    prompt_parts.append(
                        f"""<{PROMPT_DOCUMENT_TAG} path="{rel_path}">
{content}
</{PROMPT_DOCUMENT_TAG}>

"""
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

    def on_history_select(self, event=None):
        display_text = self.view.get_selected_history_display_text()
        index = self.history_map.get(display_text)
        if index is None:
            return

        history = self.state_manager.get("prompt_history", [])
        if not 0 <= index < len(history):
            return

        entry = history[index]
        self.state_manager.set("checked_paths", entry.get("checked_paths", []))
        self.view.set_instructions(entry.get("prompt_text", ""))

        new_root_path = entry.get("root_path")
        if new_root_path and os.path.isdir(new_root_path):
            # Check if we need to open a new directory or just refresh
            if self.root_path != new_root_path:
                self.open_directory(new_root_path)
            else:
                self._redisplay_tree()  # Refresh selections in current tree
                self.update_total_token_count()
        elif new_root_path:
            self.view.show_error(
                "History Error", f"Directory not found:\n{new_root_path}"
            )

    def delete_history_entry(self):
        display_text = self.view.get_selected_history_display_text()
        index = self.history_map.get(display_text)
        if index is None:
            self.view.show_info(
                "Information", "Please select a history entry to delete."
            )
            return

        prompt_preview = display_text.split("] ", 1)[-1]
        if self.view.ask_yes_no(
            "Confirm Deletion",
            f"Are you sure you want to delete this entry?\n\n'{prompt_preview}'",
        ):
            if self.state_manager.delete_from_history(index):
                self.state_manager.save()
                self._populate_history_dropdown()

    # --- Core Logic ---

    def open_directory(self, path: str):
        """Scans a directory, builds the file model, and populates the UI."""
        self.root_path = path
        self.view.set_window_title(f"LLM Prompt Builder - {os.path.basename(path)}")
        self.file_metadata.clear()

        ignore_patterns = set(
            self.state_manager.get("ignore_patterns", list(DEFAULT_IGNORE_DIRS))
        )
        scanned_items = self.file_service.scan_directory(
            self.root_path, ignore_patterns
        )

        # First pass: build metadata dictionary
        for item in scanned_items:
            rel_path = item["relative_path"]
            self.file_metadata[rel_path] = item
            item["token_count"] = (
                0 if item["is_dir"] else self.file_service.estimate_tokens(item["path"])
            )
            item["children"] = []

        # Second pass: build parent-child relationships and calculate folder tokens
        for rel_path, meta in self.file_metadata.items():
            if not meta["is_dir"]:
                parent_rel_path = os.path.dirname(rel_path)
                while parent_rel_path and parent_rel_path != ".":
                    if parent_rel_path in self.file_metadata:
                        self.file_metadata[parent_rel_path]["token_count"] += meta[
                            "token_count"
                        ]
                    parent_rel_path = os.path.dirname(parent_rel_path)

        # Display the full tree
        self._redisplay_tree()
        self.update_total_token_count()

    def _redisplay_tree(self, filter_text: str = ""):
        """
        Clears and re-populates the treeview based on the file_metadata model and an optional filter.
        """
        self.view.clear_tree()

        visible_paths = None
        if filter_text:
            visible_paths = set()
            for rel_path, meta in self.file_metadata.items():
                if filter_text in meta["name"].lower():
                    # Add the matching item
                    visible_paths.add(rel_path)
                    # Add all its parents to ensure it's visible in the hierarchy
                    parent = os.path.dirname(rel_path)
                    while parent and parent != ".":
                        visible_paths.add(parent)
                        parent = os.path.dirname(parent)

        self._populate_treeview(visible_paths)

    def _populate_treeview(self, visible_paths: set = None):
        """Populates the treeview from the file_metadata structure, optionally filtering items."""
        self.tree_item_map.clear()
        checked_paths_set = set(self.state_manager.get("checked_paths", []))
        parent_map = {"": ""}  # relative_path -> tree_id

        sorted_paths = sorted(
            self.file_metadata.keys(), key=lambda p: p.replace(os.sep, "/")
        )

        for rel_path in sorted_paths:
            # If a filter is active, only show paths in the visible set
            if visible_paths is not None and rel_path not in visible_paths:
                continue

            meta = self.file_metadata[rel_path]
            parent_rel_path = os.path.dirname(rel_path)
            if parent_rel_path == rel_path:
                parent_rel_path = ""  # Root item

            parent_id = parent_map.get(parent_rel_path, "")

            # This check prevents adding an orphan if its parent was filtered out.
            # It shouldn't happen with the current visible_paths logic but is a good safeguard.
            if parent_rel_path and parent_id == "":
                continue

            initial_state = (
                CHECKED_CHAR if rel_path in checked_paths_set else UNCHECKED_CHAR
            )
            tokens = meta["token_count"]
            token_str = f"{tokens:,}" if tokens > 0 else ""

            # A filter is active if `visible_paths` is not None.
            # Only expand nodes if no filter is active.
            should_open = visible_paths is None

            item_id = self.view.insert_tree_item(
                parent_id,
                rel_path,
                meta["name"],
                (initial_state, token_str),
                should_open,
            )
            parent_map[rel_path] = item_id
            self.tree_item_map[item_id] = rel_path

    def update_total_token_count(self):
        """Calculates and updates the total token count of checked files."""
        total = 0
        for rel_path, meta in self._get_checked_files().items():
            total += meta.get("token_count", 0)
        self.view.update_token_label(total)

    def _populate_history_dropdown(self):
        self.history_map = {}
        display_values = []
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
            display_values.append(display_text)
            self.history_map[display_text] = (
                len(history) - 1 - i
            )  # Store original index

        self.view.update_history_dropdown(display_values)

    # --- Helper Methods ---

    def _get_checked_relative_paths(self) -> list:
        """Returns a list of all checked relative paths from the master selection state."""
        checked = []
        for item_id, rel_path in self.tree_item_map.items():
            # Check the actual tree item state if it exists, otherwise fall back to persisted state
            if self.view.tree.exists(item_id):
                state = self.view.get_tree_item_values(item_id)[0]
                if state == CHECKED_CHAR:
                    checked.append(rel_path)
            # This part is important for selections that are currently filtered out
            elif rel_path in self.state_manager.get("checked_paths", []):
                checked.append(rel_path)
        return sorted(list(set(checked)))

    def _get_checked_files(self) -> dict:
        """Returns a dictionary of all checked files and their metadata."""
        files = {}
        for rel_path in self._get_checked_relative_paths():
            meta = self.file_metadata.get(rel_path)
            if meta and not meta["is_dir"]:
                files[rel_path] = meta
        return files

    def _toggle_check_recursive(self, item_id: str):
        """Recursively toggles the check state of a tree item and its children."""
        if not item_id or not self.view.tree.exists(item_id):
            return

        current_values = self.view.get_tree_item_values(item_id)
        current_state = current_values[0]
        new_state = UNCHECKED_CHAR if current_state == CHECKED_CHAR else CHECKED_CHAR

        q = [item_id]
        while q:
            curr_id = q.pop(0)
            self._set_item_check_state(curr_id, new_state)
            q.extend(self.view.get_tree_children(curr_id))

        # Persist checkbox state immediately after toggling
        if self.root_path:
            self.state_manager.set("checked_paths", self._get_checked_relative_paths())

    def _set_item_check_state(self, item_id, state):
        if self.view.tree.exists(item_id):
            values = list(self.view.get_tree_item_values(item_id))
            values[0] = state
            self.view.update_tree_item(item_id, tuple(values))

    def _add_current_state_to_history(self) -> bool:
        """Adds the current UI state to the history log. Returns True if added."""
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
        """Generates an ASCII tree string of the checked files and folders."""
        if not self.root_path:
            return ""
        checked_paths = self._get_checked_relative_paths()
        if not checked_paths:
            return ""

        lines = [f"{os.path.basename(self.root_path)}/"]

        # Create a nested dict structure representing the file tree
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
                if level[item]:  # If it's a directory with children
                    new_prefix = prefix + ("    " if is_last else "│   ")
                    builder(level[item], new_prefix)

        builder(tree_structure)
        return "\n".join(lines)
