from typing import Optional, Tuple, List, Set
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QTextEdit,
    QDialogButtonBox,
    QLabel,
    QGroupBox,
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
        self.setMinimumSize(400, 500)
        self.resize(450, 600)

        layout = QVBoxLayout(self)
        self.setLayout(layout)

        # Ignore patterns group
        ignore_group = QGroupBox("Ignored Files and Directories")
        ignore_layout = QVBoxLayout(ignore_group)
        ignore_layout.addWidget(
            QLabel("Ignored names (one per line, supports folder names):")
        )
        self.ignore_text_edit = QTextEdit()
        self.ignore_text_edit.setPlainText("\n".join(sorted(initial_ignore_list)))
        self.ignore_text_edit.setAcceptRichText(False)
        ignore_layout.addWidget(self.ignore_text_edit)
        layout.addWidget(ignore_group)

        # Source file extensions group
        extensions_group = QGroupBox("Source File Extensions")
        extensions_layout = QVBoxLayout(extensions_group)
        extensions_layout.addWidget(
            QLabel("Recognized source file extensions/names (one per line):")
        )
        self.extensions_text_edit = QTextEdit()
        self.extensions_text_edit.setPlainText(
            "\n".join(sorted(initial_extensions_list))
        )
        self.extensions_text_edit.setAcceptRichText(False)
        extensions_layout.addWidget(self.extensions_text_edit)
        layout.addWidget(extensions_group)

        button_box = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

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
    ) -> Optional[Tuple[List[str], List[str]]]:
        """
        Creates, runs the dialog, and returns the result.
        Returns a tuple of (ignore_list, extensions_list) on success, None on cancellation.
        """
        dialog = SettingsDialog(parent, initial_ignore_list, initial_extensions_list)
        if dialog.exec() == QDialog.Accepted:
            ignore_set, extensions_set = dialog.get_settings()
            return sorted(list(ignore_set)), sorted(list(extensions_set))
        return None
