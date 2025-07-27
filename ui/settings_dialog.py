from typing import Optional, Tuple, List, Set

from PySide6.QtCore import QRegularExpression
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QTextEdit,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QWidget,
)


class SettingsDialog(QDialog):
    """
    A dialog for editing app settings.
    """

    def __init__(
        self,
        parent: Optional[QWidget],
        initial_ignore_list: List[str],
        initial_extensions_list: List[str],
        initial_token_limit: int,
    ):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumSize(450, 600)
        self.resize(500, 650)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(10)

        # --- Ignore patterns section ---
        ignore_title = QLabel("Ignored Files & Directories")
        ignore_title.setStyleSheet("font-size: 11pt; font-weight: bold;")
        main_layout.addWidget(ignore_title)

        ignore_desc = QLabel(
            "Enter one name per line. Any file or directory with a matching name will be excluded from the file tree."
        )
        ignore_desc.setWordWrap(True)
        ignore_desc.setStyleSheet("font-size: 9pt; color: #9E9E9E;")
        main_layout.addWidget(ignore_desc)

        self.ignore_text_edit = QTextEdit()
        self.ignore_text_edit.setPlainText("\n".join(sorted(initial_ignore_list)))
        self.ignore_text_edit.setAcceptRichText(False)
        main_layout.addWidget(self.ignore_text_edit, 1)  # stretch factor = 1

        main_layout.addSpacing(15)

        # --- Source file extensions section ---
        extensions_title = QLabel("Source File Extensions")
        extensions_title.setStyleSheet("font-size: 11pt; font-weight: bold;")
        main_layout.addWidget(extensions_title)

        extensions_desc = QLabel(
            "Enter one extension (e.g., `.py`) or full filename (e.g., `Dockerfile`) per line. These files will have their tokens counted and will be available for inclusion in the prompt."
        )
        extensions_desc.setWordWrap(True)
        extensions_desc.setStyleSheet("font-size: 9pt; color: #9E9E9E;")
        main_layout.addWidget(extensions_desc)

        self.extensions_text_edit = QTextEdit()
        self.extensions_text_edit.setPlainText(
            "\n".join(sorted(initial_extensions_list))
        )
        self.extensions_text_edit.setAcceptRichText(False)
        main_layout.addWidget(self.extensions_text_edit, 1)  # stretch factor = 1

        main_layout.addSpacing(15)

        # --- Token Warning Limit section ---
        token_title = QLabel("Token Count Warning Threshold")
        token_title.setStyleSheet("font-size: 11pt; font-weight: bold;")
        main_layout.addWidget(token_title)

        token_desc = QLabel(
            "Set a token count. If the estimated tokens for the selected files exceed this number, the token count display will turn red as a warning."
        )
        token_desc.setWordWrap(True)
        token_desc.setStyleSheet("font-size: 9pt; color: #9E9E9E;")
        main_layout.addWidget(token_desc)

        self.token_limit_input = QLineEdit(str(initial_token_limit))
        self.token_limit_input.setValidator(
            QRegularExpressionValidator(QRegularExpression("[0-9]+"))
        )
        self.token_limit_input.setMaximumWidth(120)
        main_layout.addWidget(self.token_limit_input)

        main_layout.addStretch(0)

        # --- Buttons ---
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        main_layout.addWidget(button_box)

    def get_settings(self) -> Tuple[Set[str], Set[str], int]:
        """Processes the input and returns it as a tuple of sets and int."""
        ignore_list_raw = self.ignore_text_edit.toPlainText().split("\n")
        ignore_set = {item.strip() for item in ignore_list_raw if item.strip()}

        extensions_list_raw = self.extensions_text_edit.toPlainText().split("\n")
        extensions_set = {item.strip() for item in extensions_list_raw if item.strip()}

        token_limit_text = self.token_limit_input.text()
        try:
            token_limit = int(token_limit_text)
        except (ValueError, TypeError):
            token_limit = 32000  # A reasonable default

        return ignore_set, extensions_set, token_limit

    @staticmethod
    def run(
        parent: Optional[QWidget],
        initial_ignore_list: List[str],
        initial_extensions_list: List[str],
        initial_token_limit: int,
    ) -> Optional[Tuple[Set[str], Set[str], int]]:
        """
        Creates, runs the dialog, and returns the result.
        Returns a tuple of (ignore_set, extensions_set, token_limit) on success, None on cancellation.
        """
        dialog = SettingsDialog(
            parent, initial_ignore_list, initial_extensions_list, initial_token_limit
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.get_settings()
        return None
