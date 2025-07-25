import os
from typing import Optional, List, Tuple, Any, Set

from PySide6.QtCore import Qt, QSize, QRegularExpression
from PySide6.QtGui import QRegularExpressionValidator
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


class MainWindow(QMainWindow):
    """
    The main window (View) of the application, built with PySide6.
    Responsible for creating widgets and displaying data from a model.
    Delegates all actions to the controller via signals.
    """

    def __init__(self, controller, model):
        super().__init__()
        self.controller = controller

        self.setWindowTitle("LLM Codebase Prompt Builder")
        self.setGeometry(100, 100, 1200, 800)
        self.setMinimumSize(800, 600)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        splitter = QSplitter(Qt.Horizontal)
        main_layout.addWidget(splitter)

        left_pane = self._create_left_pane()
        right_pane = self._create_right_pane()

        splitter.addWidget(left_pane)
        splitter.addWidget(right_pane)
        splitter.setSizes([400, 800])

        self.token_limit_input.textChanged.connect(
            lambda: self.controller.update_total_token_count()
        )
        self.tree.setModel(model)

        # Connect signals to controller slots
        self.select_dir_button.clicked.connect(self.controller.prompt_for_directory)
        self.refresh_button.clicked.connect(self.controller.refresh_tree)
        self.settings_button.clicked.connect(self.controller.open_settings)
        self.filter_input.textChanged.connect(self.controller.on_filter_changed)
        self.check_visible_button.clicked.connect(
            lambda: self.controller.toggle_visible_items(True)
        )
        self.uncheck_visible_button.clicked.connect(
            lambda: self.controller.toggle_visible_items(False)
        )
        self.history_combobox.currentIndexChanged.connect(
            self.controller.on_history_select
        )
        self.delete_history_button.clicked.connect(self.controller.delete_history_entry)

        # System Prompt connections
        self.system_prompt_combobox.currentIndexChanged.connect(
            self.controller.on_system_prompt_select
        )
        self.save_system_prompt_button.clicked.connect(
            self.controller.save_system_prompt
        )
        self.delete_system_prompt_button.clicked.connect(
            self.controller.delete_system_prompt
        )

        # Action button connections
        self.apply_patch_button.clicked.connect(self.controller.on_apply_patch_clicked)
        self.copy_system_prompt_button.clicked.connect(
            self.controller.copy_system_prompt
        )
        self.copy_tree_button.clicked.connect(self.controller.copy_file_tree)
        self.generate_button.clicked.connect(self.controller.generate_and_copy)

    def closeEvent(self, event):
        """Handle the window close event."""
        self.controller.on_closing()
        super().closeEvent(event)

    def _create_left_pane(self):
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setSpacing(5)

        # --- Top controls: Directory selection and settings ---
        top_button_layout = QHBoxLayout()
        self.select_dir_button = QPushButton("Open Folder...")
        self.refresh_button = QPushButton("Refresh")
        self.settings_button = QPushButton("Settings")
        top_button_layout.addWidget(self.select_dir_button)
        top_button_layout.addWidget(self.refresh_button)
        top_button_layout.addStretch()
        top_button_layout.addWidget(self.settings_button)
        layout.addLayout(top_button_layout)

        self.current_dir_label = QLabel("No directory selected.")
        self.current_dir_label.setStyleSheet("font-size: 9pt; color: #9E9E9E;")
        self.current_dir_label.setWordWrap(True)
        layout.addWidget(self.current_dir_label)

        # --- Filtering and selection (replaces QGroupBox) ---
        layout.addWidget(QLabel("Filter Files & Folders:"))
        self.filter_input = QLineEdit()
        self.filter_input.setPlaceholderText("Filter by name...")
        self.filter_input.setClearButtonEnabled(True)
        layout.addWidget(self.filter_input)

        check_button_layout = QHBoxLayout()
        self.check_visible_button = QPushButton("Check Visible")
        self.uncheck_visible_button = QPushButton("Uncheck Visible")
        check_button_layout.addWidget(self.check_visible_button)
        check_button_layout.addWidget(self.uncheck_visible_button)
        layout.addLayout(check_button_layout)

        # --- File tree view ---
        self.tree = QTreeView()
        self.tree.setAlternatingRowColors(True)
        header = self.tree.header()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(0, Qt.AscendingOrder)
        layout.addWidget(self.tree)

        return pane

    def _create_right_pane(self) -> QWidget:
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setSpacing(10)

        self._create_token_section(layout)
        self._create_history_section(layout)
        self._create_system_prompt_section(layout)
        self._create_instructions_section(layout)
        self._create_actions_section(layout)

        return pane

    def _create_token_section(self, layout: QVBoxLayout):
        token_layout = QHBoxLayout()
        self.total_tokens_label = QLabel("Estimated Tokens: 0")
        token_layout.addWidget(self.total_tokens_label)
        token_layout.addStretch()
        token_layout.addWidget(QLabel("Warn >"))
        self.token_limit_input = QLineEdit("32000")
        self.token_limit_input.setValidator(
            QRegularExpressionValidator(QRegularExpression("[0-9]+"))
        )
        self.token_limit_input.setMaximumWidth(80)
        token_layout.addWidget(self.token_limit_input)
        layout.addLayout(token_layout)

    def _create_history_section(self, layout: QVBoxLayout):
        history_layout = QHBoxLayout()
        history_layout.addWidget(QLabel("History:"))
        self.history_combobox = QComboBox()
        self.history_combobox.setPlaceholderText("Load from history...")
        self.history_combobox.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.delete_history_button = QPushButton("Delete")
        history_layout.addWidget(self.history_combobox, 1)
        history_layout.addWidget(self.delete_history_button)
        layout.addLayout(history_layout)

    def _create_system_prompt_section(self, layout: QVBoxLayout):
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
        self.system_prompt_text.setMaximumHeight(80)
        layout.addWidget(self.system_prompt_text)

    def _create_instructions_section(self, layout: QVBoxLayout):
        layout.addWidget(QLabel("LLM Instructions (User Query):"))
        self.instructions_text = QTextEdit()
        self.instructions_text.setAcceptRichText(False)
        self.instructions_text.setPlaceholderText(
            "e.g., Analyze the provided code for potential bugs."
        )
        layout.addWidget(self.instructions_text, 1)

    def _create_actions_section(self, layout: QVBoxLayout):
        self.include_tree_var = QCheckBox("Include file tree structure in prompt")
        self.include_tree_var.setChecked(True)
        layout.addWidget(self.include_tree_var)

        action_buttons_layout = QHBoxLayout()
        self.apply_patch_button = QPushButton("Apply Patch...")
        self.copy_system_prompt_button = QPushButton("Copy System Prompt Only")
        self.copy_tree_button = QPushButton("Copy File Tree Only")
        self.generate_button = QPushButton("Generate & Copy Full Prompt")
        self.generate_button.setObjectName("generate_button")

        action_buttons_layout.addWidget(self.apply_patch_button)
        action_buttons_layout.addWidget(self.copy_system_prompt_button)
        action_buttons_layout.addWidget(self.copy_tree_button)
        action_buttons_layout.addStretch()
        action_buttons_layout.addWidget(self.generate_button)
        layout.addLayout(action_buttons_layout)

    # --- Public API for Controller ---

    def set_window_title(self, title: str):
        self.setWindowTitle(title)

    def set_current_directory_display(self, text: str):
        self.current_dir_label.setText(text)
        self.current_dir_label.setToolTip(text)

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

    def update_token_label(self, total_tokens: int):
        is_over_limit = False
        try:
            limit = int(self.token_limit_input.text())
            if total_tokens > limit:
                is_over_limit = True
        except ValueError:
            pass
        style = (
            "color: #E57373; font-weight: bold;"
            if is_over_limit
            else "color: #81C784;"
        )
        self.total_tokens_label.setStyleSheet(style)
        self.total_tokens_label.setText(f"Estimated Tokens: {total_tokens:,}")

    def populate_history(self, items: List[Tuple[str, int]]):
        self.history_combobox.blockSignals(True)
        try:
            current_data = self.history_combobox.currentData()
            self.history_combobox.clear()
            # Add a non-selectable placeholder item at the top.
            self.history_combobox.addItem("Load from history...")
            self.history_combobox.model().item(0).setEnabled(False)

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
            self.system_prompt_combobox.model().item(0).setEnabled(False)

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

    def get_selected_history_data(self) -> Any:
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

    def show_message(self, icon, title, message):
        msg_box = QMessageBox(self)
        msg_box.setIcon(icon)
        msg_box.setText(message)
        msg_box.setWindowTitle(title)
        msg_box.setStandardButtons(QMessageBox.Ok)
        msg_box.exec()

    def show_info(self, title, message):
        self.show_message(QMessageBox.Information, title, message)

    def show_warning(self, title, message):
        self.show_message(QMessageBox.Warning, title, message)

    def show_error(self, title, message):
        self.show_message(QMessageBox.Critical, title, message)

    def ask_yes_no(self, title, message) -> bool:
        reply = QMessageBox.question(
            self, title, message, QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        return reply == QMessageBox.Yes

    def get_directory_path(self, initial_dir: str) -> Optional[str]:
        return QFileDialog.getExistingDirectory(self, "Select Directory", initial_dir)

    def show_settings_dialog(
        self, ignores: List[str], extensions: List[str]
    ) -> Optional[Tuple[Set[str], Set[str]]]:
        return SettingsDialog.run(self, ignores, extensions)
