from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QTextEdit,
    QMessageBox,
    QLabel,
    QWidget,
    QStackedWidget,
    QHBoxLayout,
    QSplitter,
    QListWidget,
    QListWidgetItem,
    QPushButton,
)

from services.patch_models import FilePatch, FileAction
from services.patch_parser import parse
from ui.diff_view import DiffView


class ApplyPatchDialog(QDialog):
    """A dialog for applying an LLM-generated patch with a review step."""

    def __init__(self, root_path: str, parent=None):
        super().__init__(parent)
        self.root_path = root_path
        self.patches: List[FilePatch] = []
        self.approved_patches: List[FilePatch] = []

        self.setWindowTitle("Apply LLM Patch")
        self.setMinimumSize(900, 700)
        self.resize(1000, 800)

        self.main_layout = QVBoxLayout(self)
        self.stacked_widget = QStackedWidget()
        self.main_layout.addWidget(self.stacked_widget)

        # Page 1: Paste and Review
        self.paste_widget = self._create_paste_widget()
        self.stacked_widget.addWidget(self.paste_widget)

        # Page 2: Review and Apply
        self.review_widget = self._create_review_widget()
        self.stacked_widget.addWidget(self.review_widget)

        self.file_list.currentItemChanged.connect(self.on_file_selected)

    def _create_paste_widget(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(QLabel("Paste the raw patch from the LLM response below:"))

        self.paste_text_edit = QTextEdit()
        self.paste_text_edit.setAcceptRichText(False)
        self.paste_text_edit.setFont(QFont("monospace", 10))
        self.paste_text_edit.setPlaceholderText(
            "### file/path.py\n```python\n...code...\n```"
        )
        layout.addWidget(self.paste_text_edit)

        self.status_label = QLabel()
        self.status_label.setStyleSheet("color: #D32F2F;")  # Red color for errors
        layout.addWidget(self.status_label)

        button_layout = QHBoxLayout()
        self.review_button = QPushButton("Review Changes")
        self.review_button.clicked.connect(self.review_changes)
        self.review_button.setDefault(True)
        cancel_button = QPushButton("Cancel")
        cancel_button.clicked.connect(self.reject)
        button_layout.addStretch()
        button_layout.addWidget(cancel_button)
        button_layout.addWidget(self.review_button)
        layout.addLayout(button_layout)

        return widget

    def _create_review_widget(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        splitter = QSplitter(Qt.Horizontal)
        layout.addWidget(splitter)

        # Left pane: File list
        left_pane = QWidget()
        left_layout = QVBoxLayout(left_pane)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(QLabel("Files to be changed (uncheck to exclude):"))
        self.file_list = QListWidget()
        self.file_list.setFont(QFont("monospace", 9))
        left_layout.addWidget(self.file_list)
        splitter.addWidget(left_pane)

        # Right pane: Diff view
        self.diff_view = DiffView()
        splitter.addWidget(self.diff_view)

        splitter.setSizes([300, 700])

        button_layout = QHBoxLayout()
        self.back_button = QPushButton("<- Back")
        self.back_button.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(0))
        self.apply_button = QPushButton("Apply Selected Changes")
        self.apply_button.setStyleSheet("font-weight: bold;")
        self.apply_button.clicked.connect(self.apply_changes)
        self.apply_button.setDefault(True)
        cancel_button = QPushButton("Cancel")
        cancel_button.clicked.connect(self.reject)

        button_layout.addWidget(self.back_button)
        button_layout.addStretch()
        button_layout.addWidget(cancel_button)
        button_layout.addWidget(self.apply_button)
        layout.addLayout(button_layout)

        return widget

    def review_changes(self):
        self.status_label.clear()
        patch_text = self.paste_text_edit.toPlainText()
        if not patch_text.strip():
            self.status_label.setText("Patch text is empty.")
            return

        try:
            self.patches = parse(patch_text, self.root_path)
            if not self.patches:
                self.status_label.setText(
                    "Valid patch format, but no file changes were found."
                )
                return

            self._populate_file_list()
            self.stacked_widget.setCurrentIndex(1)
            # Select the first item to show a diff immediately
            if self.file_list.count() > 0:
                self.file_list.setCurrentRow(0)

        except ValueError as e:
            self.status_label.setText(f"Error parsing patch: {e}")

    def _populate_file_list(self):
        self.file_list.clear()
        action_prefixes = {
            FileAction.CREATE: "[+]",
            FileAction.MODIFY: "[Δ]",
            FileAction.DELETE: "[-]",
        }
        for patch in self.patches:
            item = QListWidgetItem()
            prefix = action_prefixes.get(patch.action, "[?]")
            item.setText(f"{prefix} {patch.path}")
            item.setData(Qt.UserRole, patch)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked)
            self.file_list.addItem(item)

    def on_file_selected(
        self, current_item: QListWidgetItem, previous_item: QListWidgetItem
    ):
        if not current_item:
            self.diff_view.set_content("", "")
            return

        patch: FilePatch = current_item.data(Qt.UserRole)
        self.diff_view.set_content(patch.old_content, patch.new_content)

    def apply_changes(self):
        self.approved_patches = []
        for i in range(self.file_list.count()):
            item = self.file_list.item(i)
            if item.checkState() == Qt.Checked:
                self.approved_patches.append(item.data(Qt.UserRole))

        if not self.approved_patches:
            QMessageBox.warning(
                self, "No Files Selected", "Please check at least one file to apply."
            )
            return

        creates = sum(1 for p in self.approved_patches if p.action == FileAction.CREATE)
        modifies = sum(
            1 for p in self.approved_patches if p.action == FileAction.MODIFY
        )
        deletes = sum(1 for p in self.approved_patches if p.action == FileAction.DELETE)

        summary_parts = []
        if creates > 0:
            summary_parts.append(f"create {creates} file(s)")
        if modifies > 0:
            summary_parts.append(f"modify {modifies} file(s)")
        if deletes > 0:
            summary_parts.append(f"delete {deletes} file(s)")

        summary = (
            f"This will {', '.join(summary_parts)}.\n\n"
            "Are you sure you want to apply these changes?"
        )

        reply = QMessageBox.question(
            self,
            "Confirm Patch Application",
            summary,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.accept()

    def get_patches(self) -> List[FilePatch]:
        return self.approved_patches

    @staticmethod
    def run(root_path: str, parent) -> Optional[List[FilePatch]]:
        if not root_path:
            QMessageBox.warning(
                parent, "No Project", "Please open a project folder first."
            )
            return None

        dialog = ApplyPatchDialog(root_path, parent)
        if dialog.exec() == QDialog.Accepted:
            return dialog.get_patches()
        return None
