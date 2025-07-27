import os
from typing import List, Set, Optional

from PySide6.QtCore import Slot, QFileSystemWatcher, QTimer
from PySide6.QtGui import QGuiApplication

from constants import (
    DEFAULT_IGNORE_DIRS,
    DEFAULT_SOURCE_FILE_EXTENSIONS,
    DEFAULT_SYSTEM_PROMPT,
    DEFAULT_TOKEN_WARNING_LIMIT,
)
from controllers.history_controller import HistoryController
from controllers.patch_controller import PatchController
from controllers.system_prompt_controller import SystemPromptController
from controllers.tree_controller import TreeController
from services import prompt_service
from services.file_service import FileService
from services.state_manager import StateManager
from ui.main_window import MainWindow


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
        self.history_controller = HistoryController(self)
        self.system_prompt_controller = SystemPromptController(self)
        self.patch_controller = PatchController(self)

        self.fs_watcher = QFileSystemWatcher(self.view)
        self.refresh_timer = QTimer(self.view)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.setInterval(300)  # Coalesce fs events

        self._connect_signals()
        self._load_initial_state()

    def _connect_signals(self):
        """Connects signals from UI and controllers to slots."""
        # Tree controller -> App controller
        self.tree_controller.token_count_changed.connect(self.on_token_count_changed)

        # UI -> App controller (for app logic)
        self.view.select_dir_button.clicked.connect(self.prompt_for_directory)
        self.view.settings_button.clicked.connect(self.open_settings)
        self.view.copy_system_prompt_button.clicked.connect(self.copy_system_prompt)
        self.view.copy_tree_button.clicked.connect(self.copy_file_tree)
        self.view.generate_button.clicked.connect(self.generate_and_copy)

        # Filesystem watcher for live updates
        self.fs_watcher.directoryChanged.connect(self.schedule_refresh)
        self.fs_watcher.fileChanged.connect(self.schedule_refresh)
        self.refresh_timer.timeout.connect(self.refresh_tree)

        # UI -> Sub-controllers
        self.view.history_combobox.currentIndexChanged.connect(
            self.history_controller.on_history_select
        )
        self.view.delete_history_button.clicked.connect(
            self.history_controller.delete_history_entry
        )
        self.view.system_prompt_combobox.currentIndexChanged.connect(
            self.system_prompt_controller.on_system_prompt_select
        )
        self.view.save_system_prompt_button.clicked.connect(
            self.system_prompt_controller.save_system_prompt
        )
        self.view.delete_system_prompt_button.clicked.connect(
            self.system_prompt_controller.delete_system_prompt
        )
        self.view.apply_patch_button.clicked.connect(
            self.patch_controller.on_apply_patch_clicked
        )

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

        self.history_controller.populate_dropdown()
        self.system_prompt_controller.populate_dropdown()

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

    @Slot(str)
    def schedule_refresh(self, path: str):
        """Schedules a refresh of the file tree to coalesce multiple signals."""
        # The path from QFileSystemWatcher is usually absolute.
        # self.root_path is also absolute.
        if self.root_path and os.path.abspath(path).startswith(self.root_path):
            self.refresh_timer.start()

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

        if self.history_controller.add_current_state_to_history():
            self.history_controller.populate_dropdown()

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

    def open_directory(
        self, path: str, restore_checked_paths: Optional[List[str]] = None
    ):
        """
        Scans a directory, populates the file tree, and sets up file system watcher.
        """
        # Remove old paths from watcher to avoid watching non-existent or old dirs
        if self.fs_watcher.directories():
            self.fs_watcher.removePaths(self.fs_watcher.directories())
        if self.fs_watcher.files():
            self.fs_watcher.removePaths(self.fs_watcher.files())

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

        # Add new paths to watcher
        dirs_to_watch = [self.root_path]
        files_to_watch = []
        for item in file_metadata.values():
            if item.is_dir:
                dirs_to_watch.append(item.path)
            else:
                files_to_watch.append(item.path)

        self.fs_watcher.addPaths(dirs_to_watch)
        self.fs_watcher.addPaths(files_to_watch)

    def _get_display_path(self, path: str) -> str:
        """Formats a path for display in the UI."""
        if not path:
            return "No directory selected."
        home = os.path.expanduser("~")
        abs_path = os.path.abspath(path)
        if abs_path.startswith(home) and os.name != "nt":
            return os.path.join("~", os.path.relpath(abs_path, home))
        return abs_path
