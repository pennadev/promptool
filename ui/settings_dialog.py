from PySide6.QtWidgets import QDialog, QVBoxLayout, QTextEdit, QDialogButtonBox, QLabel


class SettingsDialog(QDialog):
    """A dialog for editing the list of ignored files and directories using PySide6."""

    def __init__(self, parent, initial_ignore_list: list):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumSize(300, 400)
        self.resize(350, 450)

        # Layout
        layout = QVBoxLayout(self)
        self.setLayout(layout)

        # Widgets
        label = QLabel("Ignored names (one per line):", self)
        layout.addWidget(label)

        self.text_edit = QTextEdit(self)
        self.text_edit.setPlainText("\n".join(sorted(initial_ignore_list)))
        self.text_edit.setAcceptRichText(False)
        layout.addWidget(self.text_edit)

        button_box = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def get_ignore_list(self) -> set:
        """Processes the input and returns it as a set."""
        raw_list = self.text_edit.toPlainText().split("\n")
        return {item.strip() for item in raw_list if item.strip()}

    @staticmethod
    def run(parent, initial_ignore_list: list) -> list | None:
        """
        Creates, runs the dialog, and returns the result.
        Returns a list of ignored patterns on success, None on cancellation.
        """
        dialog = SettingsDialog(parent, initial_ignore_list)
        # exec() is blocking and returns QDialog.Accepted or QDialog.Rejected
        if dialog.exec() == QDialog.Accepted:
            return sorted(list(dialog.get_ignore_list()))
        return None
