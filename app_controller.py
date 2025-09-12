import os
from typing import List, Set, Optional, Dict

from PySide6.QtCore import Slot, QFileSystemWatcher, QTimer, QObject, Signal, QThread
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
from controllers.chat_controller import ChatController
from services import prompt_service
from services.directory_scanner import DirectoryScanner
from services.file_service import FileService, FileItem
from services.state_manager import StateManager
from ui.main_window import MainWindow


class AppController(QObject):
    """
    The main controller for the LLM Prompt Builder application.
    It orchestrates the UI, state, services, and sub-controllers.
    """

    scan_requested = Signal(str, set, set)

    def __init__(self):
        super().__init__()
        self.state_manager = StateManager()
        self.file_service = FileService()
        self.root_path = ""
        self.source_file_extensions: Set[str] = set()
        self._pending_checked_paths: List[str] = []

        self.view = MainWindow(self)
        self.tree_controller = TreeController(self.view.tree)
        self.history_controller = HistoryController(self)
        self.system_prompt_controller = SystemPromptController(self)
        self.patch_controller = PatchController(self)
        self.chat_controller = ChatController(self)

        self.fs_watcher = QFileSystemWatcher(self.view)
        self.refresh_timer = QTimer(self.view)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.setInterval(300)  # Coalesce fs events

        # Background thread for directory scanning
        self.scanner_thread = QThread()
        self.directory_scanner = DirectoryScanner(self.file_service)
        self.directory_scanner.moveToThread(self.scanner_thread)
        self.scan_requested.connect(self.directory_scanner.run_scan)
        self.directory_scanner.scan_finished.connect(self.on_scan_finished)
        self.scanner_thread.start()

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
        self.view.copy_file_list_button.clicked.connect(self.copy_file_list)
        self.view.generate_button.clicked.connect(self.generate_and_copy)
        # Chat panel
        self.view.chat_send_button.clicked.connect(
            self.chat_controller.on_send_to_web_clicked
        )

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

        # New toolbar controls
        self.view.extension_filter_combo.currentTextChanged.connect(
            self._on_extension_filter_changed
        )
        self.view.show_only_source_check.toggled.connect(
            self._on_show_only_source_toggled
        )
        # Expand/Collapse handled in view via helper methods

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

        # Restore tree state if available
        col_widths = self.state_manager.get("tree_column_widths", [])
        sort_col = self.state_manager.get("tree_sort_column", 0)
        sort_order = self.state_manager.get("tree_sort_order", 0)
        if isinstance(col_widths, list):
            try:
                self.view.restore_tree_state(col_widths, int(sort_col), int(sort_order))
            except Exception:
                pass

        self.history_controller.populate_dropdown()
        self.system_prompt_controller.populate_dropdown()

        last_dir = self.state_manager.get("last_directory")
        if last_dir and os.path.isdir(last_dir):
            checked_paths = self.state_manager.get("checked_paths", [])
            self.open_directory(last_dir, restore_checked_paths=checked_paths)
        else:
            self.view.set_project_display(
                "No Project Open", "Select a folder to begin."
            )

    def on_closing(self):
        """Handles the window close event, saving the current state."""
        try:
            # Stop bridge if running
            if hasattr(self, "chat_controller") and self.chat_controller and getattr(
                self.chat_controller, "bridge", None
            ):
                self.chat_controller.bridge.stop()
        except Exception:
            pass
        self.scanner_thread.quit()
        self.scanner_thread.wait()

        # Save tree UI state
        try:
            widths, sort_col, sort_order = self.view.save_tree_state()
            self.state_manager.set("tree_column_widths", widths)
            self.state_manager.set("tree_sort_column", sort_col)
            self.state_manager.set("tree_sort_order", sort_order)
        except Exception:
            pass

        self.state_manager.set("last_system_prompt", self.view.get_system_prompt())
        if self.root_path:
            self.state_manager.set("last_directory", self.root_path)
            self.state_manager.set("last_prompt", self.view.get_instructions())
            if self.tree_controller.item_map:  # Only save if tree has been populated
                self.state_manager.set(
                    "checked_paths",
                    self.tree_controller.get_checked_paths_for_history(),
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
            if self.root_path:
                self.refresh_tree()
            # Update "Show only source" to reflect new extensions list
            self._refresh_extension_filter_menu()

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

        file_paths_for_structure = sorted(list(checked_files.keys()))
        tree_string = prompt_service.generate_tree_structure_string(
            self.root_path, file_paths_for_structure
        )

        if not user_query and not checked_files and not (include_tree and tree_string):
            self.view.show_warning(
                "Missing Input",
                "Please provide an instruction and select at least one file, or include the file list.",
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

    def copy_file_list(self):
        """Generates and copies only the file list structure."""
        checked_files = self.tree_controller.get_checked_files()
        file_paths = sorted(list(checked_files.keys()))

        tree_string = prompt_service.generate_tree_structure_string(
            self.root_path, file_paths
        )
        if not tree_string.strip():
            self.view.show_warning(
                "No Selection", "Please select files to include in the list."
            )
            return
        QGuiApplication.clipboard().setText(tree_string)
        self.view.show_info("Success", "File list structure copied to clipboard!")

    def open_directory(
        self, path: str, restore_checked_paths: Optional[List[str]] = None
    ):
        """
        Triggers an asynchronous scan of a directory. The UI is populated
        when the scan_finished signal is received.
        """
        project_name = os.path.basename(os.path.abspath(path))
        self.view.set_project_display(
            f"Scanning: {project_name}", f"Scanning {self._get_display_path(path)}..."
        )
        self.view.select_dir_button.setEnabled(False)
        self.view.settings_button.setEnabled(False)
        self.view.check_visible_button.setEnabled(False)
        self.view.uncheck_visible_button.setEnabled(False)
        self.view.filter_input.setEnabled(False)
        self.view.extension_filter_combo.setEnabled(False)
        self.view.show_only_source_check.setEnabled(False)
        self.tree_controller.tree_model.removeRows(
            0, self.tree_controller.tree_model.rowCount()
        )

        # Remove old paths from watcher to avoid watching non-existent or old dirs
        if self.fs_watcher.directories():
            self.fs_watcher.removePaths(self.fs_watcher.directories())
        if self.fs_watcher.files():
            self.fs_watcher.removePaths(self.fs_watcher.files())

        self.root_path = os.path.abspath(path)

        self._pending_checked_paths = (
            restore_checked_paths if restore_checked_paths is not None else []
        )
        if restore_checked_paths is None:
            self.state_manager.set("checked_paths", [])

        ignore_patterns = self.state_manager.get("ignore_patterns", DEFAULT_IGNORE_DIRS)
        self.scan_requested.emit(
            self.root_path, ignore_patterns, self.source_file_extensions
        )

    @Slot(dict)
    def on_scan_finished(self, file_metadata: Dict[str, FileItem]):
        """
        Handles the result from the directory scanner, populating the tree
        and updating the file system watcher. This runs on the main thread.
        """
        self.view.set_window_title(
            f"LLM Prompt Builder - {os.path.basename(self.root_path)}"
        )
        project_name = os.path.basename(self.root_path)
        self.view.set_project_display(
            project_name, self._get_display_path(self.root_path)
        )

        self.tree_controller.populate_from_metadata(
            file_metadata, self._pending_checked_paths, self.view.get_filter_text()
        )
        self._pending_checked_paths = []

        # Populate extension filter menu (based on current files)
        self._refresh_extension_filter_menu()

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

        # Restore UI to normal state
        self.view.select_dir_button.setEnabled(True)
        self.view.settings_button.setEnabled(True)
        self.view.check_visible_button.setEnabled(True)
        self.view.uncheck_visible_button.setEnabled(True)
        self.view.filter_input.setEnabled(True)
        self.view.extension_filter_combo.setEnabled(True)
        self.view.show_only_source_check.setEnabled(True)

    def _refresh_extension_filter_menu(self):
        """Refresh the extension dropdown from current metadata and settings."""
        combo = self.view.extension_filter_combo
        current = combo.currentData()
        combo.blockSignals(True)
        try:
            combo.clear()
            combo.addItem("All Extensions", userData="*")
            exts: Set[str] = set()
            for meta in self.tree_controller.file_metadata.values():
                if meta.is_dir:
                    continue
                _, ext = os.path.splitext(meta.name)
                if ext:
                    exts.add(ext.lower())
            for ext in sorted(exts):
                combo.addItem(ext, userData=ext)
            # try to restore previous selection
            if current is not None:
                idx = combo.findData(current)
                if idx != -1:
                    combo.setCurrentIndex(idx)
        finally:
            combo.blockSignals(False)

    def _on_extension_filter_changed(self, _text: str):
        """Filter the tree by extension on top of text filter."""
        selected = self.view.extension_filter_combo.currentData()
        # Implement by adjusting the proxy filter using a regex pattern match on column 0
        # We will refine via the name held in column 0 text and extension filter.
        # Since QSortFilterProxyModel here filters only column 0 text, we integrate with TreeController:
        # Reuse text filter and rely on controller-level filtering by name + ext
        self.tree_controller.on_extension_filter_changed(
            selected or "*",
            self.view.show_only_source_check.isChecked(),
            set(
                self.state_manager.get(
                    "source_file_extensions", DEFAULT_SOURCE_FILE_EXTENSIONS
                )
            ),
        )

    def _on_show_only_source_toggled(self, checked: bool):
        selected = self.view.extension_filter_combo.currentData()
        self.tree_controller.on_extension_filter_changed(
            selected or "*",
            checked,
            set(
                self.state_manager.get(
                    "source_file_extensions", DEFAULT_SOURCE_FILE_EXTENSIONS
                )
            ),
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
