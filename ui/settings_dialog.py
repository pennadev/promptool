from typing import Optional, Tuple, List, Set
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QTextEdit,
    QDialogButtonBox,
    QLabel,
)


class SettingsDialog(QDialog):
    """
    A dialog for editing ignored patterns and recognized source file extensions.
    """

    def __init__(
        self, parent, initial_ignore_list: List[str], initial_extensions_list: List[str]
    ):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumSize(450, 550)
        self.resize(500, 600)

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

        # Spacer between sections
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

        # --- Buttons ---
        button_box = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        main_layout.addWidget(button_box)

    def get_settings(self) -> Tuple[Set[str], Set[str]]:
        """Processes the input and returns it as a tuple of sets."""
        ignore_list_raw = self.ignore_text_edit.toPlainText().split("\n")
        ignore_set = {item.strip() for item in ignore_list_raw if item.strip()}

        extensions_list_raw = self.extensions_text_edit.toPlainText().split("\n")
        extensions_set = {item.strip() for item in extensions_list_raw if item.strip()}

        return ignore_set, extensions_set

    @staticmethod
    def run(
        parent, initial_ignore_list: List[str], initial_extensions_list: List[str]
    ) -> Optional[Tuple[Set[str], Set[str]]]:
        """
        Creates, runs the dialog, and returns the result.
        Returns a tuple of (ignore_set, extensions_set) on success, None on cancellation.
        """
        dialog = SettingsDialog(parent, initial_ignore_list, initial_extensions_list)
        if dialog.exec() == QDialog.Accepted:
            return dialog.get_settings()
        return None
