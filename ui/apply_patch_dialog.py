from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QMessageBox,
    QLabel,
    QWidget,
    QHBoxLayout,
    QSplitter,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTextEdit,
    QFrame,
)

from services.patch_models import FilePatch, FileAction
from ui.diff_view import DiffView


class ApplyPatchDialog(QDialog):
    """A dialog for reviewing and applying an LLM-generated patch."""

    def __init__(self, comments: Optional[str], patches: List[FilePatch], parent=None):
        super().__init__(parent)
        self.patches: List[FilePatch] = patches
        self.approved_patches: List[FilePatch] = []

        self.setWindowTitle("Review & Apply LLM Patch")
        self.setMinimumSize(900, 700)
        self.resize(1200, 800)
        self.setWindowState(Qt.WindowState.WindowMaximized)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(10)

        # 1. Optional LLM summary at the top
        if comments:
            main_layout.addWidget(self._create_comment_widget(comments))
            main_layout.addWidget(self._section_divider())

        # 2. Main content splitter for file list and diff view
        splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(splitter, 1)  # Give all stretch to the splitter

        # 2a. Left pane: File list
        left_pane = QWidget()
        left_layout = QVBoxLayout(left_pane)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)
        left_layout.addWidget(QLabel("Files to be changed (uncheck to exclude):"))
        self.file_list = QListWidget()
        left_layout.addWidget(self.file_list)
        splitter.addWidget(left_pane)

        # 2b. Right pane: Diff view
        self.diff_view = DiffView()
        splitter.addWidget(self.diff_view)

        splitter.setSizes([360, 840])

        # Divider before actions
        main_layout.addWidget(self._section_divider())

        # 3. Bottom action buttons
        button_layout = QHBoxLayout()
        button_layout.setContentsMargins(0, 0, 0, 0)
        button_layout.setSpacing(10)

        self.apply_button = QPushButton("Apply Selected Changes")
        self.apply_button.setObjectName("apply_button")
        self.apply_button.clicked.connect(self.apply_changes)
        self.apply_button.setDefault(True)
        cancel_button = QPushButton("Cancel")
        cancel_button.clicked.connect(self.reject)

        button_layout.addStretch()
        button_layout.addWidget(cancel_button)
        button_layout.addWidget(self.apply_button)
        main_layout.addLayout(button_layout)

        # Connect signals and populate
        self.file_list.currentItemChanged.connect(self.on_file_selected)
        self._populate_file_list()
        if self.file_list.count() > 0:
            self.file_list.setCurrentRow(0)

    def _section_divider(self) -> QFrame:
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Plain)
        line.setObjectName("section_divider")
        return line

    def _create_comment_widget(self, comments: str) -> QWidget:
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 10)
        layout.setSpacing(6)

        title = QLabel("LLM Patch Summary:")
        title.setObjectName("dialog_title")
        layout.addWidget(title)

        comment_box = QTextEdit()
        comment_box.setReadOnly(True)
        comment_box.setPlainText(comments)
        comment_box.setAcceptRichText(False)
        comment_box.setMaximumHeight(150)
        layout.addWidget(comment_box)

        return container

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
            item.setData(Qt.ItemDataRole.UserRole, patch)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.file_list.addItem(item)

    def on_file_selected(
        self, current_item: QListWidgetItem, previous_item: QListWidgetItem
    ):
        if not current_item:
            self.diff_view.set_content("", "")
            return

        patch: FilePatch = current_item.data(Qt.ItemDataRole.UserRole)
        # Pass file_path to enable syntax highlighting
        self.diff_view.set_content(patch.old_content, patch.new_content, patch.path)

    def apply_changes(self):
        self.approved_patches = []
        for i in range(self.file_list.count()):
            item = self.file_list.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                patch = item.data(Qt.ItemDataRole.UserRole)
                if patch:
                    self.approved_patches.append(patch)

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
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.accept()

    def get_patches(self) -> List[FilePatch]:
        return self.approved_patches

    @staticmethod
    def run(
        comments: Optional[str], patches: List[FilePatch], parent
    ) -> Optional[List[FilePatch]]:
        dialog = ApplyPatchDialog(comments, patches, parent)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.get_patches()
        return None
