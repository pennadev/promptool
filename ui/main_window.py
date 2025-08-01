import os
from typing import Optional, List, Tuple, Any, Set, TYPE_CHECKING, cast

from PySide6.QtCore import Qt, QSize, QRegularExpression
from PySide6.QtGui import QRegularExpressionValidator, QCloseEvent, QStandardItemModel
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QSplitter,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLineEdit,
    QTreeView,
    QTextEdit,
    QComboBox,
    QLabel,
    QCheckBox,
    QMessageBox,
    QFileDialog,
    QHeaderView,
)

from ui.settings_dialog import SettingsDialog

if TYPE_CHECKING:
    from ..app_controller import AppController


class MainWindow(QMainWindow):
    """
    The main window (View) of the application, built with PySide6.
    Responsible for creating widgets and displaying data.
    Delegates all actions to the controller via signals.
    """

    def __init__(self, controller: "AppController"):
        super().__init__()
        self.controller = controller

        self.setWindowTitle("LLM Codebase Prompt Builder")
        self.setGeometry(100, 100, 1200, 800)
        self.setMinimumSize(1200, 800)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(splitter)

        left_pane = self._create_left_pane()
        right_pane = self._create_right_pane()

        splitter.addWidget(left_pane)
        splitter.addWidget(right_pane)
        splitter.setSizes([400, 800])

        # The AppController is now responsible for connecting signals to slots.

    def closeEvent(self, event: QCloseEvent):
        """Handle the window close event."""
        self.controller.on_closing()
        super().closeEvent(event)

    def _create_left_pane(self):
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(5)

        # --- 1. Project Header ---
        project_header_layout = QHBoxLayout()
        self.project_name_label = QLabel("No Project Open")
        self.project_name_label.setObjectName("project_name_label")
        project_header_layout.addWidget(self.project_name_label, 1)

        self.select_dir_button = QPushButton("Open...")
        self.select_dir_button.setToolTip("Open a project folder")
        project_header_layout.addWidget(self.select_dir_button)

        self.settings_button = QPushButton("Settings")
        self.settings_button.setToolTip("Application settings")
        project_header_layout.addWidget(self.settings_button)
        layout.addLayout(project_header_layout)

        self.current_dir_label = QLabel("Select a folder to begin.")
        self.current_dir_label.setObjectName("current_dir_label")
        self.current_dir_label.setWordWrap(True)
        layout.addWidget(self.current_dir_label)

        # --- 2. File Tree Controls ---
        tree_controls_layout = QHBoxLayout()
        self.filter_input = QLineEdit()
        self.filter_input.setPlaceholderText("Filter files...")
        self.filter_input.setClearButtonEnabled(True)
        tree_controls_layout.addWidget(self.filter_input, 1)

        self.check_visible_button = QPushButton("Check")
        self.check_visible_button.setProperty("class", "file_tree_button")
        self.check_visible_button.setToolTip("Check all visible files")
        tree_controls_layout.addWidget(self.check_visible_button)

        self.uncheck_visible_button = QPushButton("Uncheck")
        self.uncheck_visible_button.setProperty("class", "file_tree_button")
        self.uncheck_visible_button.setToolTip("Uncheck all visible files")
        tree_controls_layout.addWidget(self.uncheck_visible_button)
        layout.addLayout(tree_controls_layout)

        # --- File tree view ---
        self.tree = QTreeView()
        self.tree.setAlternatingRowColors(True)
        header = self.tree.header()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        layout.addWidget(self.tree, 1)

        # --- 3. Footer with Token Count ---
        self.total_tokens_label = QLabel("Tokens: 0")
        self.total_tokens_label.setObjectName("total_tokens_label")
        self.total_tokens_label.setContentsMargins(5, 5, 5, 5)
        layout.addWidget(self.total_tokens_label)

        return pane

    def _create_right_pane(self) -> QWidget:
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setSpacing(8)

        self._create_history_section(layout)

        # Splitter for the main content areas (System Prompt and Instructions)
        content_splitter = QSplitter(Qt.Orientation.Vertical)
        layout.addWidget(content_splitter, 1)  # Add with stretch

        system_prompt_widget = self._create_system_prompt_widget()
        instructions_widget = self._create_instructions_widget()

        content_splitter.addWidget(system_prompt_widget)
        content_splitter.addWidget(instructions_widget)
        content_splitter.setSizes([200, 400])  # Initial size ratio

        self._create_actions_section(layout)

        return pane

    def _create_history_section(self, layout: QVBoxLayout):
        history_layout = QHBoxLayout()
        history_layout.addWidget(QLabel("History:"))
        self.history_combobox = QComboBox()
        self.history_combobox.setPlaceholderText("Load from history...")
        self.history_combobox.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToContents
        )
        self.delete_history_button = QPushButton("Delete")
        history_layout.addWidget(self.history_combobox, 1)
        history_layout.addWidget(self.delete_history_button)
        layout.addLayout(history_layout)

    def _create_system_prompt_widget(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        layout.addWidget(QLabel("System Prompt:"))

        system_prompt_actions_layout = QHBoxLayout()
        self.system_prompt_combobox = QComboBox()
        self.system_prompt_combobox.setPlaceholderText("Load a saved system prompt...")
        self.save_system_prompt_button = QPushButton("Save")
        self.delete_system_prompt_button = QPushButton("Delete")
        system_prompt_actions_layout.addWidget(self.system_prompt_combobox, 1)
        system_prompt_actions_layout.addWidget(self.save_system_prompt_button)
        system_prompt_actions_layout.addWidget(self.delete_system_prompt_button)
        layout.addLayout(system_prompt_actions_layout)

        self.system_prompt_text = QTextEdit()
        self.system_prompt_text.setAcceptRichText(False)
        self.system_prompt_text.setPlaceholderText(
            "e.g., You are a helpful AI assistant specializing in Python."
        )
        layout.addWidget(self.system_prompt_text)

        return widget

    def _create_instructions_widget(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        layout.addWidget(QLabel("LLM Instructions (User Query):"))
        self.instructions_text = QTextEdit()
        self.instructions_text.setAcceptRichText(False)
        self.instructions_text.setPlaceholderText(
            "e.g., Analyze the provided code for potential bugs."
        )
        layout.addWidget(self.instructions_text)

        return widget

    def _create_actions_section(self, layout: QVBoxLayout):
        self.include_tree_var = QCheckBox("Include file list in prompt")
        self.include_tree_var.setChecked(True)
        layout.addWidget(self.include_tree_var)

        action_buttons_layout = QHBoxLayout()

        # Secondary actions
        self.copy_system_prompt_button = QPushButton("Copy System Prompt")
        self.copy_file_list_button = QPushButton("Copy File List")

        # Primary actions
        self.apply_patch_button = QPushButton("Apply Patch")
        self.apply_patch_button.setObjectName("apply_button")
        self.generate_button = QPushButton("Generate Prompt")
        self.generate_button.setObjectName("generate_button")

        # Layout: secondary on left, primary on right
        action_buttons_layout.addWidget(self.copy_system_prompt_button)
        action_buttons_layout.addWidget(self.copy_file_list_button)
        action_buttons_layout.addStretch()
        action_buttons_layout.addWidget(self.apply_patch_button)
        action_buttons_layout.addWidget(self.generate_button)

        layout.addLayout(action_buttons_layout)

    # --- Public API for Controller ---

    def set_window_title(self, title: str):
        self.setWindowTitle(title)

    def set_project_display(self, project_name: str, display_path: str):
        self.project_name_label.setText(project_name)
        self.current_dir_label.setText(display_path)
        self.current_dir_label.setToolTip(display_path)

    def get_filter_text(self) -> str:
        return self.filter_input.text()

    def set_instructions(self, text: str):
        self.instructions_text.setPlainText(text)

    def get_instructions(self) -> str:
        return self.instructions_text.toPlainText()

    def set_system_prompt(self, text: str):
        self.system_prompt_text.setPlainText(text)

    def get_system_prompt(self) -> str:
        return self.system_prompt_text.toPlainText()

    def is_include_tree_checked(self) -> bool:
        return self.include_tree_var.isChecked()

    def update_token_label(self, total_tokens: int, limit: int):
        is_over_limit = total_tokens > limit
        # Use a dynamic property to allow styling via QSS
        self.total_tokens_label.setProperty("over_limit", is_over_limit)
        # Re-polish the widget to apply the new stylesheet property
        self.total_tokens_label.style().unpolish(self.total_tokens_label)
        self.total_tokens_label.style().polish(self.total_tokens_label)
        self.total_tokens_label.setText(f"Tokens: {total_tokens:,}")

    def populate_history(self, items: List[Tuple[str, int]]):
        self.history_combobox.blockSignals(True)
        try:
            current_data = self.history_combobox.currentData()
            self.history_combobox.clear()
            # Add a non-selectable placeholder item at the top.
            self.history_combobox.addItem("Load from history...")
            model = cast(QStandardItemModel, self.history_combobox.model())
            item = model.item(0)
            if item:
                item.setEnabled(False)

            for text, data in items:
                self.history_combobox.addItem(text, data)

            # Try to restore selection if it still exists
            idx = self.history_combobox.findData(current_data)
            self.history_combobox.setCurrentIndex(idx if idx != -1 else 0)

        finally:
            self.history_combobox.blockSignals(False)

    def populate_system_prompts(self, items: List[str]):
        self.system_prompt_combobox.blockSignals(True)
        try:
            current_full_prompt = self.system_prompt_combobox.currentData()

            self.system_prompt_combobox.clear()
            self.system_prompt_combobox.addItem("Load a saved system prompt...")
            model = cast(QStandardItemModel, self.system_prompt_combobox.model())
            item = model.item(0)
            if item:
                item.setEnabled(False)

            for full_prompt in items:
                # Use first line for display, truncate if too long
                first_line = full_prompt.strip().split("\n", 1)[0]
                display_text = (
                    first_line[:75] + "..." if len(first_line) > 75 else first_line
                )
                self.system_prompt_combobox.addItem(display_text, full_prompt)

            # Restore selection if it still exists
            if current_full_prompt:
                idx = self.system_prompt_combobox.findData(current_full_prompt)
                self.system_prompt_combobox.setCurrentIndex(idx if idx != -1 else 0)
            else:
                self.system_prompt_combobox.setCurrentIndex(0)
        finally:
            self.system_prompt_combobox.blockSignals(False)

    def get_selected_system_prompt_text(self) -> Optional[str]:
        # Return None if placeholder is selected
        if self.system_prompt_combobox.currentIndex() <= 0:
            return None
        # Return the full prompt text from the item data
        return self.system_prompt_combobox.currentData()

    def get_selected_history_data(self) -> Optional[int]:
        # Return None if placeholder is selected
        if self.history_combobox.currentIndex() <= 0:
            return None
        return self.history_combobox.currentData()

    def get_current_history_index(self) -> int:
        return self.history_combobox.currentIndex()

    def get_history_item_data(self, index: int) -> Any:
        return self.history_combobox.itemData(index)

    def get_history_item_text(self, index: int) -> str:
        return self.history_combobox.itemText(index)

    def show_info(self, title: str, message: str):
        self.statusBar().showMessage(message, 5000)

    def show_warning(self, title: str, message: str):
        # Using an emoji as a visual cue since color is now part of the theme
        self.statusBar().showMessage(f"⚠️ {message}", 5000)

    def show_error(self, title: str, message: str):
        msg_box = QMessageBox(self)
        msg_box.setIcon(QMessageBox.Icon.Critical)
        msg_box.setText(message)
        msg_box.setWindowTitle(title)
        msg_box.setStandardButtons(QMessageBox.StandardButton.Ok)
        msg_box.exec()

    def ask_yes_no(self, title: str, message: str) -> bool:
        reply = QMessageBox.question(
            self,
            title,
            message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return reply == QMessageBox.StandardButton.Yes

    def get_directory_path(self, initial_dir: str) -> Optional[str]:
        return QFileDialog.getExistingDirectory(self, "Select Directory", initial_dir)

    def show_settings_dialog(
        self, ignores: List[str], extensions: List[str], token_limit: int
    ) -> Optional[Tuple[Set[str], Set[str], int]]:
        return SettingsDialog.run(self, ignores, extensions, token_limit)
