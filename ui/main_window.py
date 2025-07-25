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
    QGroupBox,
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
            self.controller.update_total_token_count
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
        self.copy_tree_button.clicked.connect(self.controller.copy_file_tree)
        self.generate_button.clicked.connect(self.controller.generate_and_copy)

    def closeEvent(self, event):
        """Handle the window close event."""
        self.controller.on_closing()
        super().closeEvent(event)

    def _create_left_pane(self):
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        top_button_layout = QHBoxLayout()
        self.select_dir_button = QPushButton("Select Directory")
        self.refresh_button = QPushButton("Refresh")
        self.settings_button = QPushButton("Settings")
        top_button_layout.addWidget(self.select_dir_button)
        top_button_layout.addWidget(self.refresh_button)
        top_button_layout.addStretch()
        top_button_layout.addWidget(self.settings_button)
        layout.addLayout(top_button_layout)

        self.current_dir_label = QLabel("No directory selected.")
        self.current_dir_label.setStyleSheet("font-size: 9pt; color: #666;")
        self.current_dir_label.setWordWrap(True)
        layout.addWidget(self.current_dir_label)

        filter_group = QGroupBox("Filter Files")
        filter_layout = QVBoxLayout(filter_group)
        self.filter_input = QLineEdit()
        self.filter_input.setPlaceholderText("Filter by name...")
        filter_layout.addWidget(self.filter_input)
        layout.addWidget(filter_group)

        check_button_layout = QHBoxLayout()
        self.check_visible_button = QPushButton("Check Visible")
        self.uncheck_visible_button = QPushButton("Uncheck Visible")
        check_button_layout.addWidget(self.check_visible_button)
        check_button_layout.addWidget(self.uncheck_visible_button)
        layout.addLayout(check_button_layout)

        self.tree = QTreeView()
        header = self.tree.header()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(0, Qt.AscendingOrder)
        layout.addWidget(self.tree)

        return pane

    def _create_right_pane(self):
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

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

        history_group = QGroupBox("History")
        history_layout = QHBoxLayout(history_group)
        self.history_combobox = QComboBox()
        self.history_combobox.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.delete_history_button = QPushButton("Delete")
        history_layout.addWidget(self.history_combobox, 1)
        history_layout.addWidget(self.delete_history_button)
        layout.addWidget(history_group)

        layout.addWidget(QLabel("LLM Instructions:"))
        self.instructions_text = QTextEdit()
        self.instructions_text.setAcceptRichText(False)
        layout.addWidget(self.instructions_text, 1)

        generate_group = QGroupBox("Generate Prompt")
        generate_layout = QVBoxLayout(generate_group)
        self.include_tree_var = QCheckBox("Include file tree in prompt")
        self.include_tree_var.setChecked(True)
        generate_layout.addWidget(self.include_tree_var)
        self.copy_tree_button = QPushButton("Copy File Tree Only")
        generate_layout.addWidget(self.copy_tree_button)
        self.generate_button = QPushButton("Generate & Copy Full Prompt")
        self.generate_button.setStyleSheet(
            "font-weight: bold; background-color: #357ca5; color: white;"
        )
        generate_layout.addWidget(self.generate_button)
        layout.addWidget(generate_group)
        return pane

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
            "color: #D32F2F; font-weight: bold;" if is_over_limit else "color: #388E3C;"
        )
        self.total_tokens_label.setStyleSheet(style)
        self.total_tokens_label.setText(f"Estimated Tokens: {total_tokens:,}")

    def populate_history(self, items: List[Tuple[str, int]]):
        self.history_combobox.blockSignals(True)
        try:
            self.history_combobox.clear()
            for text, data in items:
                self.history_combobox.addItem(text, data)
            self.history_combobox.setCurrentIndex(-1)
        finally:
            self.history_combobox.blockSignals(False)

    def get_selected_history_data(self) -> Any:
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
